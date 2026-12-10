const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const sp = require('../web/study-player.js');

test('module exports pure helpers cleanly in Node without DOM', () => {
  assert.equal(sp.STORAGE_KEY, 'xyallia-study-player-v1');
  assert.deepEqual(sp.VALID_STATES, ['pill', 'card', 'drawer']);
  assert.deepEqual(sp.AMBIENT_IDS.slice(0, 3), ['rain', 'cafe', 'pages_keys']);
  assert.equal(typeof sp.resolvePlayerThemeColors, 'function');
  assert.equal(typeof sp.extractDominantColorFromPixels, 'function');
});

test('extractDominantColorFromPixels handles solid, alpha, accent-weighted, and transparent 8x8 buffers', () => {
  const solidRed = new Uint8ClampedArray(64 * 4);
  for (let i = 0; i < solidRed.length; i += 4) {
    solidRed[i] = 200;
    solidRed[i + 1] = 40;
    solidRed[i + 2] = 60;
    solidRed[i + 3] = 255;
  }
  assert.deepEqual(sp.extractDominantColorFromPixels(solidRed), { r: 200, g: 40, b: 60 });

  const transparent = new Uint8ClampedArray(64 * 4);
  assert.deepEqual(sp.extractDominantColorFromPixels(transparent), { r: 36, g: 48, b: 68 });

  const mixed = new Uint8ClampedArray(64 * 4);
  for (let i = 0; i < 32 * 4; i += 4) {
    mixed[i] = 120;
    mixed[i + 1] = 120;
    mixed[i + 2] = 120;
    mixed[i + 3] = 10; // ignored because alpha < 32
  }
  for (let i = 32 * 4; i < 64 * 4; i += 4) {
    mixed[i] = 16;
    mixed[i + 1] = 180;
    mixed[i + 2] = 140;
    mixed[i + 3] = 255;
  }
  assert.deepEqual(sp.extractDominantColorFromPixels(mixed), { r: 16, g: 180, b: 140 });
});

test('resolvePlayerThemeColors guarantees >= 4.5:1 WCAG contrast across cover extremes and light/dark backdrops', () => {
  const cases = [
    { name: 'pure white', rgb: { r: 255, g: 255, b: 255 } },
    { name: 'pure black', rgb: { r: 0, g: 0, b: 0 } },
    { name: 'bright yellow', rgb: { r: 255, g: 230, b: 0 } },
    { name: 'neon cyan', rgb: { r: 0, g: 245, b: 212 } },
    { name: 'neon magenta', rgb: { r: 255, g: 0, b: 170 } },
    { name: 'mid gray 118', rgb: { r: 118, g: 118, b: 118 } },
    { name: 'mid gray 128', rgb: { r: 128, g: 128, b: 128 } },
    { name: 'warm orange', rgb: { r: 223, g: 75, b: 11 } }
  ];

  const whiteBg = { r: 255, g: 255, b: 255 };
  const blackBg = { r: 0, g: 0, b: 0 };

  for (const c of cases) {
    const res = sp.resolvePlayerThemeColors(c.rgb);
    assert.ok(res.contrastInk >= 4.5, `${c.name} contrastInk=${res.contrastInk} < 4.5`);
    assert.ok(res.contrastMuted >= 4.5, `${c.name} contrastMuted=${res.contrastMuted} < 4.5`);

    const overWhite = sp.blendRgbOverBackground(res.surfaceRgb, whiteBg, 0.88);
    const overBlack = sp.blendRgbOverBackground(res.surfaceRgb, blackBg, 0.88);
    assert.ok(sp.contrastRatio(res.inkRgb, overWhite) >= 4.5, `${c.name} failed over white backdrop`);
    assert.ok(sp.contrastRatio(res.inkRgb, overBlack) >= 4.5, `${c.name} failed over black backdrop`);
  }
});

test('parseStoredState recovers gracefully from corrupt payloads and clamps values', () => {
  const def = sp.defaultPlayerState();
  for (const bad of [null, undefined, '', '{corrupt', '[]', '123', 42, []]) {
    assert.deepEqual(sp.parseStoredState(bad), def);
  }

  const parsed = sp.parseStoredState(JSON.stringify({
    trackId: 'amber-lamp',
    mood: 'focus',
    sceneId: 'late-library',
    viewState: 'invalid-mode',
    wasPlaying: true,
    currentTime: -12,
    volume: 1.8,
    muted: 'nope',
    lowGpu: true,
    playerWidth: 999,
    playerHeight: 1500,
    ambients: { rain: -0.4, cafe: 2.5, pages_keys: 0.45 }
  }));

  assert.equal(parsed.trackId, 'amber-lamp');
  assert.equal(parsed.mood, 'focus');
  assert.equal(parsed.sceneId, 'late-library');
  assert.equal(parsed.viewState, 'pill');
  assert.equal(parsed.wasPlaying, true);
  assert.equal(parsed.currentTime, 0);
  assert.equal(parsed.volume, 1);
  assert.equal(parsed.muted, false);
  assert.equal(parsed.lowGpu, true);
  assert.equal(parsed.playerWidth, 550);
  assert.equal(parsed.playerHeight, 960);
  assert.equal(sp.parseStoredState(JSON.stringify({ playerWidth: 100, playerHeight: 100 })).playerWidth, 300);
  assert.equal(sp.parseStoredState(JSON.stringify({ playerWidth: 100, playerHeight: 100 })).playerHeight, 340);
  assert.deepEqual(parsed.ambients, { rain: 0, cafe: 1, pages_keys: 0.45 });
});

test('validateCatalog validates real web/study-catalog.json and filters/navigates tracks', () => {
  const catalogPath = path.join(__dirname, '../web/study-catalog.json');
  const catalog = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));

  assert.equal(sp.validateCatalog(catalog).valid, true);
  assert.ok(catalog.tracks.length >= 6);
  assert.ok(catalog.scenes.length >= 4);
  assert.deepEqual(catalog.ambients.map((a) => a.id).slice(0, 3), ['rain', 'cafe', 'pages_keys']);

  for (const section of ['tracks', 'scenes', 'ambients']) {
    for (const item of catalog[section]) {
      assert.ok(item.cover.startsWith('data:image/svg+xml'), `${item.id} cover must be inline SVG`);
      assert.ok(!item.cover.includes('#'), `${item.id} SVG cover must escape # as %23`);
    }
  }

  assert.equal(sp.filterTracksByMood(catalog.tracks, 'all').length, catalog.tracks.length);
  const nightTracks = sp.filterTracksByMood(catalog.tracks, 'night');
  assert.ok(nightTracks.length >= 2);
  assert.ok(nightTracks.every((t) => t.mood === 'night'));

  assert.equal(sp.getNextTrackIndex(catalog.tracks, catalog.tracks[catalog.tracks.length - 1].id, 1), 0);
  assert.equal(sp.getNextTrackIndex(catalog.tracks, catalog.tracks[0].id, -1), catalog.tracks.length - 1);
  assert.equal(sp.formatTime(0), '0:00');
  assert.equal(sp.formatTime(185), '3:05');
  assert.equal(sp.formatTime(-5), '0:00');
  assert.equal(sp.formatTime(NaN), '0:00');

  assert.equal(sp.validateCatalog({ tracks: [], scenes: [], ambients: [] }).valid, false);
});

test('shouldAnimateFrame enforces < 15 FPS in lowGpu and pauses on hidden or reducedMotion', () => {
  assert.ok(sp.LOW_GPU_INTERVAL_MS > 1000 / 15, 'Low-GPU interval must stay strictly < 15 FPS');
  assert.equal(sp.shouldAnimateFrame(1000, 1050, { lowGpu: true }).render, false);
  assert.equal(sp.shouldAnimateFrame(1000, 1100, { lowGpu: true }).render, true);
  assert.equal(sp.shouldAnimateFrame(1000, 2000, { lowGpu: false, hidden: true }).render, false);
  assert.equal(sp.shouldAnimateFrame(1000, 2000, { lowGpu: false, reducedMotion: true }).render, false);
});

function createStudyDomEnv(initialStorage, catalogOverride, attachPlayerHelper) {
  const html = fs.readFileSync(path.join(__dirname, '../web/study.html'), 'utf8');
  const catalogData = catalogOverride || JSON.parse(fs.readFileSync(path.join(__dirname, '../web/study-catalog.json'), 'utf8'));

  assert.match(html, /<script\s+src="\/study-player\.js(?:\?[^"]*)?"\s+defer><\/script>/);
  const scriptMatches = [...html.matchAll(/<script(?![^>]*(?:\btype=["']application\/json["']|\bsrc=))[^>]*>([\s\S]*?)<\/script>/gi)];
  assert.equal(scriptMatches.length, 1, 'Expected exactly one inline executable <script> in web/study.html');
  const inlineScript = scriptMatches[0][1];

  const storageMap = new Map();
  if (initialStorage !== undefined) {
    storageMap.set('xyallia-study-player-v1', typeof initialStorage === 'string' ? initialStorage : JSON.stringify(initialStorage));
  }
  const localStorage = {
    getItem(k) { return storageMap.has(k) ? storageMap.get(k) : null; },
    setItem(k, v) { storageMap.set(k, String(v)); },
    removeItem(k) { storageMap.delete(k); }
  };

  let clearRectCount = 0;
  function makeElement(tag, id) {
    const attrs = new Map();
    const listeners = new Map();
    const el = {
      tagName: String(tag || 'div').toUpperCase(),
      id: id || '',
      className: '',
      textContent: '',
      dataset: {},
      style: {},
      hidden: false,
      paused: true,
      width: 640,
      height: 260,
      children: [],
      onclick: null,
      setAttribute(k, v) {
        attrs.set(k, String(v));
        if (k === 'data-preset') el.dataset.preset = String(v);
      },
      getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
      addEventListener(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
      },
      replaceChildren(...nodes) { el.children = nodes; },
      appendChild(node) { el.children.push(node); return node; },
      getBoundingClientRect() { return { width: 640, height: 260 }; },
      getContext() {
        return {
          clearRect() { clearRectCount++; },
          beginPath() {},
          moveTo() {},
          lineTo() {},
          stroke() {},
          arc() {},
          fill() {}
        };
      },
      play() { el.paused = false; return Promise.resolve(); },
      pause() { el.paused = true; }
    };
    return el;
  }

  const ids = [
    'studyBackdrop', 'studyVideo', 'studySceneCanvas', 'studySceneTitle',
    'studySceneCredit', 'studyPerfBadge', 'studyModeTag', 'studySceneChips',
    'studyLowGpuBtn', 'studyOpenPlayerBtn', 'studyAttribution',
    'studyTimerClock', 'studyTimerToggle', 'studyTimerReset'
  ];
  const elements = new Map(ids.map((id) => [id, makeElement(id === 'studyVideo' ? 'video' : 'div', id)]));
  const preset25 = makeElement('button', '');
  preset25.dataset.preset = '25';
  const preset50 = makeElement('button', '');
  preset50.dataset.preset = '50';

  const docListeners = new Map();
  const winListeners = new Map();
  let nowTs = 1000;
  let nextRafId = 1;
  const rafQueue = new Map();
  let fetchCalled = false;

  const documentObj = {
    readyState: 'loading',
    hidden: false,
    getElementById(id) { return elements.get(id) || null; },
    querySelectorAll(sel) { return sel === '[data-preset]' ? [preset25, preset50] : []; },
    createElement(tag) { return makeElement(tag, ''); },
    addEventListener(type, fn, opts) {
      if (!docListeners.has(type)) docListeners.set(type, []);
      docListeners.get(type).push({ fn, once: Boolean(opts && opts.once) });
    },
    dispatchEvent(ev) {
      const list = (docListeners.get(ev.type) || []).slice();
      for (const entry of list) {
        if (entry.once) {
          const arr = docListeners.get(ev.type);
          const idx = arr.indexOf(entry);
          if (idx !== -1) arr.splice(idx, 1);
        }
        entry.fn(ev);
      }
    }
  };

  class CustomEventPoly {
    constructor(type, init) {
      this.type = type;
      this.detail = init && init.detail;
    }
  }

  const windowObj = {
    localStorage,
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener(type, fn) {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    },
    dispatchEvent(ev) {
      const list = winListeners.get(ev.type) || [];
      for (const fn of list) fn(ev);
    },
    CustomEvent: CustomEventPoly
  };

  const context = vm.createContext({
    window: windowObj,
    document: documentObj,
    localStorage,
    CustomEvent: CustomEventPoly,
    Event: CustomEventPoly,
    performance: { now: () => nowTs },
    requestAnimationFrame(fn) {
      const id = nextRafId++;
      rafQueue.set(id, fn);
      return id;
    },
    cancelAnimationFrame(id) {
      rafQueue.delete(id);
    },
    setInterval,
    clearInterval,
    fetch() {
      fetchCalled = true;
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(catalogData)
      });
    },
    Math, Number, String, Boolean, Array, Object, JSON, Promise
  });

  vm.runInContext(inlineScript, context);
  assert.equal(fetchCalled, false, 'study.html inline script must wait for DOMContentLoaded before initializing');
  assert.equal(elements.get('studySceneChips').children.length, 0);

  if (attachPlayerHelper) {
    windowObj.XyalliaStudyPlayer = sp;
  }
  documentObj.readyState = 'interactive';
  documentObj.dispatchEvent({ type: 'DOMContentLoaded' });

  return {
    elements,
    documentObj,
    windowObj,
    localStorage,
    rafQueue,
    stepRaf(deltaMs) {
      nowTs += deltaMs;
      const pending = Array.from(rafQueue.entries());
      rafQueue.clear();
      for (const [, fn] of pending) {
        fn(nowTs);
      }
    },
    getClearRectCount: () => clearRectCount,
    resetClearRectCount: () => { clearRectCount = 0; }
  };
}

test('web/study.html waits for DOMContentLoaded, preserves Mini Player localStorage, throttles Low-GPU <15 FPS, and pauses on visibilitychange', async () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../web/study-catalog.json'), 'utf8'));
  const videoScene = catalog.scenes.find((s) => s.id === 'matcha-cafe');
  videoScene.videoUrl = 'https://example.invalid/matcha.mp4';

  const initial = {
    trackId: 'amber-lamp',
    mood: 'focus',
    sceneId: 'late-library',
    viewState: 'drawer',
    wasPlaying: false,
    currentTime: 42,
    volume: 0.35,
    muted: false,
    lowGpu: true,
    ambients: { rain: 0.8, cafe: 0.5, pages_keys: 0.2 }
  };

  const env = createStudyDomEnv(initial, catalog, true);
  await new Promise((r) => setImmediate(r));

  // Loaded persisted sceneId and lowGpu from localStorage after DOMContentLoaded resolved XyalliaStudyPlayer
  assert.equal(env.elements.get('studySceneTitle').textContent, 'Thư viện đêm');
  assert.equal(env.elements.get('studyLowGpuBtn').getAttribute('aria-pressed'), 'true');
  assert.equal(env.elements.get('studyPerfBadge').textContent, 'Low-GPU · 10 FPS');

  // Across 10 x 16ms (160ms) RAF ticks in lowGpu=true, canvas renders <= 2 frames (< 15 FPS)
  env.resetClearRectCount();
  for (let i = 0; i < 10; i++) {
    env.stepRaf(16);
  }
  assert.ok(env.getClearRectCount() <= 2, `Expected <= 2 frames in 160ms under Low-GPU, got ${env.getClearRectCount()}`);

  // Clicking #studyLowGpuBtn and switching scene via Mini Player preserves all localStorage fields
  env.elements.get('studyLowGpuBtn').onclick();
  env.windowObj.dispatchEvent({ type: 'xyallia-study-scene', detail: { sceneId: 'matcha-cafe' } });

  const saved = JSON.parse(env.localStorage.getItem('xyallia-study-player-v1'));
  assert.equal(saved.trackId, 'amber-lamp');
  assert.equal(saved.mood, 'focus');
  assert.equal(saved.viewState, 'drawer');
  assert.equal(saved.volume, 0.35);
  assert.deepEqual(saved.ambients, { rain: 0.8, cafe: 0.5, pages_keys: 0.2 });
  assert.equal(saved.sceneId, 'late-library');
  assert.equal(saved.lowGpu, false);
  assert.equal(env.elements.get('studySceneTitle').textContent, 'Quán cafe yên tĩnh');

  // With lowGpu=false and a video scene active, visibilitychange pauses #studyVideo and stops RAF
  const videoEl = env.elements.get('studyVideo');
  assert.equal(videoEl.paused, false);
  assert.ok(env.rafQueue.size > 0);

  env.documentObj.hidden = true;
  env.documentObj.dispatchEvent({ type: 'visibilitychange' });
  assert.equal(videoEl.paused, true);
  assert.equal(env.rafQueue.size, 0);
});

test('web/study.html defensive fallback still preserves localStorage and throttles Low-GPU <15 FPS if XyalliaStudyPlayer is absent', async () => {
  const initial = {
    trackId: 'paper-ink',
    mood: 'lofi',
    sceneId: 'late-library',
    viewState: 'card',
    volume: 0.45,
    lowGpu: true,
    ambients: { rain: 0.6, cafe: 0.25, pages_keys: 0.1 }
  };

  const env = createStudyDomEnv(initial, null, false);
  await new Promise((r) => setImmediate(r));

  env.resetClearRectCount();
  for (let i = 0; i < 10; i++) {
    env.stepRaf(16);
  }
  assert.ok(env.getClearRectCount() <= 2, `Expected <= 2 fallback frames in 160ms under Low-GPU, got ${env.getClearRectCount()}`);

  env.elements.get('studyLowGpuBtn').onclick();
  const saved = JSON.parse(env.localStorage.getItem('xyallia-study-player-v1'));
  assert.equal(saved.trackId, 'paper-ink');
  assert.equal(saved.mood, 'lofi');
  assert.equal(saved.viewState, 'card');
  assert.equal(saved.volume, 0.45);
  assert.deepEqual(saved.ambients, { rain: 0.6, cafe: 0.25, pages_keys: 0.1 });
  assert.equal(saved.lowGpu, false);
});

test('study-player.js handles Safari permanently-pending AudioContext.resume() and pre-metadata htmlAudio.currentTime restore', async () => {
  const playerCode = fs.readFileSync(path.join(__dirname, '../web/study-player.js'), 'utf8');
  const catalog = JSON.parse(fs.readFileSync(path.join(__dirname, '../web/study-catalog.json'), 'utf8'));
  catalog.tracks[0].audioUrl = 'https://example.invalid/rainy.mp3';

  const storageMap = new Map([
    ['xyallia-study-player-v1', JSON.stringify({
      trackId: catalog.tracks[0].id,
      viewState: 'card',
      wasPlaying: true,
      currentTime: 37,
      volume: 0.7
    })]
  ]);

  function makeNode(tag) {
    return {
      tagName: String(tag).toUpperCase(),
      className: '',
      textContent: '',
      dataset: {},
      style: { setProperty() {} },
      children: [],
      classList: { toggle() {} },
      setAttribute() {},
      addEventListener() {},
      replaceChildren(...nodes) { this.children = nodes; },
      appendChild(n) { this.children.push(n); return n; },
      querySelector(sel) {
        if (sel === '.xy-sp-resume-note') {
          const walk = (node) => {
            if (!node) return null;
            if (typeof node.className === 'string' && node.className.split(/\s+/).includes('xy-sp-resume-note')) return node;
            for (const c of node.children || []) {
              const hit = walk(c);
              if (hit) return hit;
            }
            return null;
          };
          return walk(this);
        }
        return null;
      },
      getContext() { return null; }
    };
  }

  const audioInstances = [];
  class MockAudio {
    constructor() {
      this.src = '';
      this.readyState = 0;
      this.volume = 1;
      this.muted = false;
      this.paused = true;
      this._currentTime = 0;
      this.setBeforeMetadata = false;
      this._listeners = new Map();
      audioInstances.push(this);
    }
    get currentTime() { return this._currentTime; }
    set currentTime(val) {
      if (this.readyState === 0) this.setBeforeMetadata = true;
      this._currentTime = val;
    }
    addEventListener(type, fn, opts) {
      if (!this._listeners.has(type)) this._listeners.set(type, []);
      this._listeners.get(type).push({ fn, once: Boolean(opts && opts.once) });
    }
    removeEventListener(type, fn) {
      const list = this._listeners.get(type) || [];
      this._listeners.set(type, list.filter((e) => e.fn !== fn));
    }
    dispatchEvent(ev) {
      const list = (this._listeners.get(ev.type) || []).slice();
      for (const entry of list) {
        if (entry.once) this.removeEventListener(ev.type, entry.fn);
        entry.fn(ev);
      }
    }
    play() {
      this.paused = false;
      return Promise.resolve();
    }
    pause() { this.paused = true; }
  }

  class MockAudioContext {
    constructor() {
      this.state = 'suspended';
      this.currentTime = 0;
      this.sampleRate = 44100;
      this.destination = {};
    }
    createGain() { return { gain: { value: 1, setTargetAtTime() {} }, connect() {} }; }
    createAnalyser() { return { fftSize: 64, smoothingTimeConstant: 0.8, frequencyBinCount: 32, connect() {}, getByteFrequencyData() {} }; }
    createBuffer(c, l) { return { getChannelData: () => new Float32Array(l) }; }
    createBufferSource() { return { buffer: null, loop: false, connect() {}, start() {} }; }
    createBiquadFilter() { return { type: '', frequency: { value: 0, setValueAtTime() {} }, Q: { value: 1 }, connect() {} }; }
    createOscillator() { return { type: 'sine', frequency: { value: 0, setValueAtTime() {} }, connect() {}, start() {}, stop() {} }; }
    resume() { return new Promise(() => {}); } // Permanently pending (Safari behavior)
  }

  const winListeners = new Map();
  const bodyNode = makeNode('body');
  const windowObj = {
    AudioContext: MockAudioContext,
    localStorage: {
      getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
      setItem: (k, v) => storageMap.set(k, String(v))
    },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener(type, fn) {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    },
    removeEventListener(type, fn) {
      const list = winListeners.get(type) || [];
      winListeners.set(type, list.filter((f) => f !== fn));
    },
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    cancelAnimationFrame: () => {},
    requestAnimationFrame: () => 1,
    performance: { now: () => 1000 }
  };

  const context = vm.createContext({
    window: windowObj,
    document: {
      readyState: 'complete',
      hidden: false,
      body: bodyNode,
      createElement: (tag) => makeNode(tag),
      addEventListener() {}
    },
    Audio: MockAudio,
    Image: class { set src(_) {} },
    Uint8Array,
    Uint8ClampedArray,
    Float32Array,
    performance: windowObj.performance,
    Math, Number, String, Boolean, Array, Object, JSON, Promise, Error,
    fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve(catalog) }),
    getComputedStyle: () => ({ getPropertyValue: () => '#ffffff' })
  });

  vm.runInContext(playerCode, context);
  await new Promise((r) => setTimeout(r, 220));

  assert.equal(audioInstances.length, 1);
  assert.equal(audioInstances[0].setBeforeMetadata, false, 'currentTime must not be set before loadedmetadata when readyState === 0');
  audioInstances[0].readyState = 1;
  audioInstances[0].dispatchEvent({ type: 'loadedmetadata' });
  assert.equal(audioInstances[0].currentTime, 37);

  const playerNode = bodyNode.children[0];
  assert.ok(playerNode && playerNode.querySelector('.xy-sp-resume-note'), 'Expected .xy-sp-resume-note after Safari pending ctx.resume() timeout');
  assert.ok((winListeners.get('pointerdown') || []).length >= 1, 'Expected pointerdown gesture listener');
  assert.ok((winListeners.get('keydown') || []).length >= 1, 'Expected keydown gesture listener');

  // Clean up intervals/listeners if any via pause or check
  assert.equal(audioInstances[0].paused, true, 'Audio should pause when playback is marked blocked');
});
