(function (globalScope) {
  'use strict';

  const STORAGE_KEY = 'xyallia-study-player-v1';
  const VALID_STATES = ['pill', 'card', 'drawer'];
  const VALID_REPEAT_MODES = ['off', 'all', 'one'];
  const AMBIENT_IDS = [
    'rain', 'cafe', 'pages_keys',
    'bar', 'beach', 'campfire', 'city', 'city_night', 'desert', 'forest',
    'night', 'park', 'plane', 'playground', 'railroad', 'river', 'storm',
    'submarine', 'swamp', 'vinyl', 'waterfall', 'white_noise', 'wind_chimes', 'cat_purring'
  ];
  const DEFAULT_PINNED_AMBIENTS = ['rain', 'cafe', 'pages_keys'];
  const MAX_CUSTOM_TRACKS = 250;
  const LOW_GPU_INTERVAL_MS = 100; // 10 FPS (< 15 FPS)
  const NORMAL_INTERVAL_MS = 33;   // ~30 FPS
  const MIN_PLAYER_W = 280;
  const MAX_PLAYER_W = 820;
  const MIN_PLAYER_H = 190;
  const MAX_PLAYER_H = 980;
  const REQUIRED_CATALOG_FIELDS = ['id', 'title', 'artist', 'cover', 'audioUrl', 'license', 'credit'];

  function clamp(num, min, max) {
    if (!Number.isFinite(num)) return min;
    return Math.min(max, Math.max(min, num));
  }

  function isPlainObject(val) {
    return Boolean(val) && typeof val === 'object' && !Array.isArray(val);
  }

  function sanitizeCustomTrack(raw) {
    if (!isPlainObject(raw)) return null;
    const id = typeof raw.id === 'string' ? raw.id.trim() : '';
    const title = typeof raw.title === 'string' ? raw.title.trim() : '';
    const audioUrl = typeof raw.audioUrl === 'string' ? raw.audioUrl.trim() : '';
    if (!id || !title || !audioUrl) return null;
    if (audioUrl.indexOf('blob:') === 0) return null;
    return {
      id: id,
      title: title.slice(0, 120),
      artist: (typeof raw.artist === 'string' && raw.artist.trim() ? raw.artist.trim() : 'Custom').slice(0, 80),
      cover: typeof raw.cover === 'string' ? raw.cover.trim() : '',
      audioUrl: audioUrl,
      sourceUrl: typeof raw.sourceUrl === 'string' ? raw.sourceUrl.trim() : '',
      shareUrl: typeof raw.shareUrl === 'string' ? raw.shareUrl.trim() : '',
      scTrackId: typeof raw.scTrackId === 'string' ? raw.scTrackId.trim() : '',
      searchQuery: typeof raw.searchQuery === 'string' ? raw.searchQuery.trim() : '',
      license: typeof raw.license === 'string' && raw.license.trim() ? raw.license.trim() : 'Custom',
      credit: typeof raw.credit === 'string' && raw.credit.trim() ? raw.credit.trim() : 'Custom Audio',
      mood: 'custom',
      duration: Number.isFinite(Number(raw.duration)) && Number(raw.duration) > 0 ? Number(raw.duration) : 180,
      fallbackColor: typeof raw.fallbackColor === 'string' && raw.fallbackColor.trim() ? raw.fallbackColor.trim() : '#1d3557',
      isCustom: true,
      isHls: Boolean(raw.isHls)
    };
  }

  function defaultPlayerState() {
    return {
      trackId: '',
      mood: 'all',
      sceneId: 'cozy-cabin-rainy-day',
      viewState: 'pill',
      wasPlaying: false,
      currentTime: 0,
      volume: 0.75,
      muted: false,
      lowGpu: false,
      playerWidth: 0,
      playerHeight: 0,
      posLeft: null,
      posTop: null,
      islandPos: false,
      repeatMode: 'off',
      diRadioV1: true,
      shuffle: false,
      ambientOnly: false,
      ownerTabId: '',
      customTracks: [],
      pinnedAmbients: DEFAULT_PINNED_AMBIENTS.slice(),
      ambients: {
        rain: 0.35,
        cafe: 0,
        pages_keys: 0
      }
    };
  }

  function parseStoredState(raw, fallback) {
    const base = isPlainObject(fallback) ? Object.assign(defaultPlayerState(), fallback) : defaultPlayerState();
    base.ambients = Object.assign({}, defaultPlayerState().ambients, isPlainObject(fallback && fallback.ambients) ? fallback.ambients : {});
    base.customTracks = Array.isArray(fallback && fallback.customTracks) ? fallback.customTracks.slice() : [];

    let parsed = raw;
    if (typeof raw === 'string') {
      if (!raw.trim()) return base;
      try {
        parsed = JSON.parse(raw);
      } catch (_) {
        return base;
      }
    }
    if (!isPlainObject(parsed)) return base;

    const next = Object.assign({}, base);
    if (typeof parsed.trackId === 'string' && parsed.trackId.trim()) {
      next.trackId = parsed.trackId.trim();
    }
    if (typeof parsed.mood === 'string' && parsed.mood.trim()) {
      next.mood = parsed.mood.trim();
    }
    if (typeof parsed.sceneId === 'string' && parsed.sceneId.trim()) {
      next.sceneId = parsed.sceneId.trim();
    }
    if (typeof parsed.viewState === 'string' && VALID_STATES.indexOf(parsed.viewState) !== -1) {
      next.viewState = parsed.viewState;
    }
    if (typeof parsed.wasPlaying === 'boolean') {
      next.wasPlaying = parsed.wasPlaying;
    }
    if (typeof parsed.ownerTabId === 'string') {
      next.ownerTabId = parsed.ownerTabId.trim();
    }
    if (typeof parsed.muted === 'boolean') {
      next.muted = parsed.muted;
    }
    if (typeof parsed.lowGpu === 'boolean') {
      next.lowGpu = parsed.lowGpu;
    }
    if (parsed.diRadioV1 === true && typeof parsed.repeatMode === 'string' && VALID_REPEAT_MODES.indexOf(parsed.repeatMode) !== -1) {
      next.repeatMode = parsed.repeatMode;
    }
    if (typeof parsed.shuffle === 'boolean') {
      next.shuffle = parsed.shuffle;
    }
    if (typeof parsed.ambientOnly === 'boolean') {
      next.ambientOnly = parsed.ambientOnly;
    }
    if (typeof parsed.currentTime === 'number' && Number.isFinite(parsed.currentTime) && parsed.currentTime >= 0) {
      next.currentTime = parsed.currentTime;
    }
    if (typeof parsed.volume === 'number' && Number.isFinite(parsed.volume)) {
      next.volume = clamp(parsed.volume, 0, 1);
    }
    if (typeof parsed.playerWidth === 'number' && Number.isFinite(parsed.playerWidth) && parsed.playerWidth > 0) {
      next.playerWidth = Math.round(clamp(parsed.playerWidth, MIN_PLAYER_W, MAX_PLAYER_W));
    }
    if (typeof parsed.playerHeight === 'number' && Number.isFinite(parsed.playerHeight) && parsed.playerHeight > 0) {
      next.playerHeight = Math.round(clamp(parsed.playerHeight, MIN_PLAYER_H, MAX_PLAYER_H));
    }
    if (parsed.islandPos === true && typeof parsed.posLeft === 'number' && Number.isFinite(parsed.posLeft) && typeof parsed.posTop === 'number' && Number.isFinite(parsed.posTop)) {
      next.posLeft = Math.round(parsed.posLeft);
      next.posTop = Math.round(parsed.posTop);
      next.islandPos = true;
    }
    if (Array.isArray(parsed.customTracks)) {
      const cleaned = [];
      const seen = Object.create(null);
      for (let i = 0; i < parsed.customTracks.length && cleaned.length < MAX_CUSTOM_TRACKS; i++) {
        const item = sanitizeCustomTrack(parsed.customTracks[i]);
        if (item && !seen[item.id]) {
          seen[item.id] = true;
          cleaned.push(item);
        }
      }
      next.customTracks = cleaned;
    }
    const nextAmbients = Object.assign({}, base.ambients);
    if (isPlainObject(parsed.ambients)) {
      for (let i = 0; i < AMBIENT_IDS.length; i++) {
        const key = AMBIENT_IDS[i];
        const v = parsed.ambients[key];
        if (typeof v === 'number' && Number.isFinite(v)) {
          nextAmbients[key] = clamp(v, 0, 1);
        }
      }
    }
    next.ambients = nextAmbients;
    if (Array.isArray(parsed.pinnedAmbients)) {
      const validPinned = [];
      const seenPin = Object.create(null);
      for (let i = 0; i < parsed.pinnedAmbients.length; i++) {
        const pid = parsed.pinnedAmbients[i];
        if (typeof pid === 'string' && AMBIENT_IDS.indexOf(pid) !== -1 && !seenPin[pid]) {
          seenPin[pid] = true;
          validPinned.push(pid);
        }
      }
      next.pinnedAmbients = validPinned.length ? validPinned : DEFAULT_PINNED_AMBIENTS.slice();
    } else {
      next.pinnedAmbients = DEFAULT_PINNED_AMBIENTS.slice();
    }
    return next;
  }

  function formatTime(seconds) {
    if (typeof seconds !== 'number' || !Number.isFinite(seconds) || seconds < 0) {
      return '0:00';
    }
    const total = Math.floor(seconds);
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return mins + ':' + (secs < 10 ? '0' + secs : String(secs));
  }

  function srgbToLinear(c255) {
    const c = clamp(c255, 0, 255) / 255;
    return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }

  function relativeLuminance(rgb) {
    if (!rgb) return 0;
    return (
      0.2126 * srgbToLinear(rgb.r) +
      0.7152 * srgbToLinear(rgb.g) +
      0.0722 * srgbToLinear(rgb.b)
    );
  }

  function contrastRatio(rgbA, rgbB) {
    const lA = relativeLuminance(rgbA);
    const lB = relativeLuminance(rgbB);
    const lighter = Math.max(lA, lB);
    const darker = Math.min(lA, lB);
    return (lighter + 0.05) / (darker + 0.05);
  }

  function blendRgbOverBackground(fg, bg, alpha) {
    const a = clamp(alpha, 0, 1);
    return {
      r: Math.round(clamp(fg.r, 0, 255) * a + clamp(bg.r, 0, 255) * (1 - a)),
      g: Math.round(clamp(fg.g, 0, 255) * a + clamp(bg.g, 0, 255) * (1 - a)),
      b: Math.round(clamp(fg.b, 0, 255) * a + clamp(bg.b, 0, 255) * (1 - a))
    };
  }

  function mixRgb(a, b, t) {
    const k = clamp(t, 0, 1);
    return {
      r: Math.round(a.r + (b.r - a.r) * k),
      g: Math.round(a.g + (b.g - a.g) * k),
      b: Math.round(a.b + (b.b - a.b) * k)
    };
  }

  function parseHexRgb(hex) {
    if (typeof hex !== 'string') return null;
    const cleaned = hex.trim().replace(/^#/, '');
    if (/^[0-9a-fA-F]{3}$/.test(cleaned)) {
      return {
        r: parseInt(cleaned[0] + cleaned[0], 16),
        g: parseInt(cleaned[1] + cleaned[1], 16),
        b: parseInt(cleaned[2] + cleaned[2], 16)
      };
    }
    if (/^[0-9a-fA-F]{6}$/.test(cleaned)) {
      return {
        r: parseInt(cleaned.slice(0, 2), 16),
        g: parseInt(cleaned.slice(2, 4), 16),
        b: parseInt(cleaned.slice(4, 6), 16)
      };
    }
    return null;
  }

  function extractDominantColorFromPixels(pixelData) {
    const fallback = { r: 36, g: 48, b: 68 };
    if (!pixelData || typeof pixelData.length !== 'number' || pixelData.length < 4) {
      return fallback;
    }
    let sumR = 0;
    let sumG = 0;
    let sumB = 0;
    let totalWeight = 0;

    for (let i = 0; i + 3 < pixelData.length; i += 4) {
      const a = pixelData[i + 3];
      if (a < 32) continue;
      const r = pixelData[i];
      const g = pixelData[i + 1];
      const b = pixelData[i + 2];
      const maxC = Math.max(r, g, b);
      const minC = Math.min(r, g, b);
      const chromaBoost = 1 + ((maxC - minC) / 255) * 1.5;
      const weight = (a / 255) * chromaBoost;
      sumR += r * weight;
      sumG += g * weight;
      sumB += b * weight;
      totalWeight += weight;
    }

    if (totalWeight <= 0) return fallback;
    return {
      r: Math.round(clamp(sumR / totalWeight, 0, 255)),
      g: Math.round(clamp(sumG / totalWeight, 0, 255)),
      b: Math.round(clamp(sumB / totalWeight, 0, 255))
    };
  }

  function worstCaseGlassContrast(textRgb, surfaceRgb, glassAlpha) {
    const whiteBg = { r: 255, g: 255, b: 255 };
    const blackBg = { r: 0, g: 0, b: 0 };
    const cOpaque = contrastRatio(textRgb, surfaceRgb);
    const cLight = contrastRatio(textRgb, blendRgbOverBackground(surfaceRgb, whiteBg, glassAlpha));
    const cDark = contrastRatio(textRgb, blendRgbOverBackground(surfaceRgb, blackBg, glassAlpha));
    return Math.min(cOpaque, cLight, cDark);
  }

  function resolvePlayerThemeColors(tintRgb) {
    const tint = isPlainObject(tintRgb)
      ? {
          r: Math.round(clamp(Number(tintRgb.r), 0, 255)),
          g: Math.round(clamp(Number(tintRgb.g), 0, 255)),
          b: Math.round(clamp(Number(tintRgb.b), 0, 255))
        }
      : { r: 36, g: 48, b: 68 };

    const glassAlpha = 0.88;
    const whiteInk = { r: 255, g: 255, b: 255 };
    const darkInk = { r: 11, g: 13, b: 18 };
    const darkAnchor = { r: 14, g: 18, b: 28 };
    const lightAnchor = { r: 248, g: 250, b: 252 };

    const preferDarkInk = contrastRatio(darkInk, tint) >= contrastRatio(whiteInk, tint);
    const ink = preferDarkInk ? darkInk : whiteInk;
    const anchor = preferDarkInk ? lightAnchor : darkAnchor;

    let surface = { r: tint.r, g: tint.g, b: tint.b };
    if (worstCaseGlassContrast(ink, surface, glassAlpha) < 4.5) {
      for (let step = 1; step <= 50; step++) {
        const candidate = mixRgb(tint, anchor, step / 50);
        if (worstCaseGlassContrast(ink, candidate, glassAlpha) >= 4.55) {
          surface = candidate;
          break;
        }
        surface = candidate;
      }
    }

    let muted = mixRgb(ink, surface, 0.22);
    if (worstCaseGlassContrast(muted, surface, glassAlpha) < 4.5) {
      for (let step = 1; step <= 20; step++) {
        const candidate = mixRgb(muted, ink, step / 20);
        if (worstCaseGlassContrast(candidate, surface, glassAlpha) >= 4.55) {
          muted = candidate;
          break;
        }
        muted = candidate;
      }
      if (worstCaseGlassContrast(muted, surface, glassAlpha) < 4.5) {
        muted = ink;
      }
    }

    const contrastInk = worstCaseGlassContrast(ink, surface, glassAlpha);
    const contrastMuted = worstCaseGlassContrast(muted, surface, glassAlpha);
    const isLightSurface = relativeLuminance(surface) > 0.38;

    return {
      tintRgb: tint,
      surfaceRgb: surface,
      inkRgb: ink,
      mutedRgb: muted,
      tintCss: 'rgb(' + tint.r + ', ' + tint.g + ', ' + tint.b + ')',
      surfaceCss: 'rgb(' + surface.r + ', ' + surface.g + ', ' + surface.b + ')',
      surfaceGlassCss: 'rgba(' + surface.r + ', ' + surface.g + ', ' + surface.b + ', ' + glassAlpha + ')',
      inkCss: 'rgb(' + ink.r + ', ' + ink.g + ', ' + ink.b + ')',
      mutedCss: 'rgb(' + muted.r + ', ' + muted.g + ', ' + muted.b + ')',
      borderCss: isLightSurface ? 'rgba(11, 13, 18, 0.18)' : 'rgba(255, 255, 255, 0.22)',
      contrastInk: Number(contrastInk.toFixed(2)),
      contrastMuted: Number(contrastMuted.toFixed(2)),
      isLightSurface: isLightSurface
    };
  }

  function upgradeCoverUrl(url) {
    const raw = String(url || '').trim();
    if (!raw) return '';
    return raw.replace(
      /(https?:\/\/i\.scdn\.co\/image\/ab67616d0000)(?:4851|1e02)([a-f0-9]+)/i,
      '$1b273$2'
    );
  }

  function filterTracksByMood(tracks, mood) {
    if (!Array.isArray(tracks)) return [];
    if (!mood || mood === 'all') return tracks.slice();
    return tracks.filter(function (t) {
      return t && t.mood === mood;
    });
  }

  function getNextTrackIndex(tracks, currentId, direction) {
    if (!Array.isArray(tracks) || tracks.length === 0) return -1;
    let idx = -1;
    for (let i = 0; i < tracks.length; i++) {
      if (tracks[i] && tracks[i].id === currentId) {
        idx = i;
        break;
      }
    }
    if (idx === -1) return 0;
    const step = direction < 0 ? -1 : 1;
    return (idx + step + tracks.length) % tracks.length;
  }

  function getNextTrackIndexWithMode(tracks, currentId, direction, opts) {
    if (!Array.isArray(tracks) || tracks.length === 0) return -1;
    const o = isPlainObject(opts) ? opts : {};
    const repeatMode = VALID_REPEAT_MODES.indexOf(o.repeatMode) !== -1 ? o.repeatMode : 'all';
    const shuffle = Boolean(o.shuffle);
    const isAutoEnd = Boolean(o.isAutoEnd);

    let idx = -1;
    for (let i = 0; i < tracks.length; i++) {
      if (tracks[i] && tracks[i].id === currentId) {
        idx = i;
        break;
      }
    }
    if (idx === -1) return 0;

    if (isAutoEnd && repeatMode === 'one') {
      return idx;
    }
    if (shuffle && tracks.length > 1) {
      const randFn = typeof o.random === 'function' ? o.random : Math.random;
      let pick = Math.floor(clamp(randFn(), 0, 0.999999) * (tracks.length - 1));
      if (pick >= idx) pick += 1;
      return pick;
    }
    const step = direction < 0 ? -1 : 1;
    const rawNext = idx + step;
    if (isAutoEnd && repeatMode === 'off' && rawNext >= tracks.length) {
      return -1;
    }
    return (rawNext + tracks.length) % tracks.length;
  }

  function getRemainingQueueCount(tracks, currentId) {
    if (!Array.isArray(tracks) || tracks.length === 0) return 0;
    let idx = -1;
    for (let i = 0; i < tracks.length; i++) {
      if (tracks[i] && tracks[i].id === currentId) {
        idx = i;
        break;
      }
    }
    if (idx === -1) return 0;
    return Math.max(0, (tracks.length - 1) - idx);
  }

  function shouldPrefetchQueue(tracks, currentId, repeatMode, shuffle, threshold) {
    if (!Array.isArray(tracks) || tracks.length === 0) return false;
    const mode = VALID_REPEAT_MODES.indexOf(repeatMode) !== -1 ? repeatMode : 'all';
    if (mode !== 'off' || Boolean(shuffle)) return false;
    let idx = -1;
    for (let i = 0; i < tracks.length; i++) {
      if (tracks[i] && tracks[i].id === currentId) {
        idx = i;
        break;
      }
    }
    if (idx === -1) return false;
    const limit = Number.isFinite(Number(threshold)) ? Math.max(0, Number(threshold)) : 2;
    return (tracks.length - 1 - idx) <= limit;
  }

  function shouldAnimateFrame(lastTs, nowTs, opts) {
    const o = isPlainObject(opts) ? opts : {};
    if (o.hidden || o.reducedMotion) {
      return { render: false, intervalMs: Infinity };
    }
    const intervalMs = o.lowGpu ? LOW_GPU_INTERVAL_MS : NORMAL_INTERVAL_MS;
    if (lastTs === null || lastTs === undefined || !Number.isFinite(lastTs)) {
      return { render: true, intervalMs: intervalMs };
    }
    const delta = Number(nowTs) - Number(lastTs);
    return {
      render: Number.isFinite(delta) && delta >= intervalMs,
      intervalMs: intervalMs
    };
  }

  function validateCatalog(catalog) {
    const errors = [];
    if (!isPlainObject(catalog)) {
      return { valid: false, errors: ['Catalog must be an object'] };
    }
    ['tracks', 'scenes', 'ambients'].forEach(function (section) {
      const list = catalog[section];
      if (!Array.isArray(list) || list.length === 0) {
        errors.push('Missing or empty array: ' + section);
        return;
      }
      const seen = Object.create(null);
      for (let i = 0; i < list.length; i++) {
        const item = list[i];
        if (!isPlainObject(item)) {
          errors.push(section + '[' + i + '] must be an object');
          continue;
        }
        for (let k = 0; k < REQUIRED_CATALOG_FIELDS.length; k++) {
          const field = REQUIRED_CATALOG_FIELDS[k];
          if (typeof item[field] !== 'string') {
            errors.push(section + '[' + i + '].' + field + ' must be a string');
          } else if (field !== 'audioUrl' && !item[field].trim()) {
            errors.push(section + '[' + i + '].' + field + ' must be non-empty');
          }
        }
        if (typeof item.id === 'string' && item.id) {
          if (seen[item.id]) {
            errors.push('Duplicate id in ' + section + ': ' + item.id);
          }
          seen[item.id] = true;
        }
      }
    });
    return { valid: errors.length === 0, errors: errors };
  }

  const exportsObj = {
    STORAGE_KEY: STORAGE_KEY,
    VALID_STATES: VALID_STATES,
    VALID_REPEAT_MODES: VALID_REPEAT_MODES,
    AMBIENT_IDS: AMBIENT_IDS,
    LOW_GPU_INTERVAL_MS: LOW_GPU_INTERVAL_MS,
    NORMAL_INTERVAL_MS: NORMAL_INTERVAL_MS,
    REQUIRED_CATALOG_FIELDS: REQUIRED_CATALOG_FIELDS,
    defaultPlayerState: defaultPlayerState,
    parseStoredState: parseStoredState,
    formatTime: formatTime,
    srgbToLinear: srgbToLinear,
    relativeLuminance: relativeLuminance,
    contrastRatio: contrastRatio,
    blendRgbOverBackground: blendRgbOverBackground,
    parseHexRgb: parseHexRgb,
    extractDominantColorFromPixels: extractDominantColorFromPixels,
    resolvePlayerThemeColors: resolvePlayerThemeColors,
    filterTracksByMood: filterTracksByMood,
    getNextTrackIndex: getNextTrackIndex,
    getNextTrackIndexWithMode: getNextTrackIndexWithMode,
    getRemainingQueueCount: getRemainingQueueCount,
    shouldPrefetchQueue: shouldPrefetchQueue,
    shouldAnimateFrame: shouldAnimateFrame,
    validateCatalog: validateCatalog
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = exportsObj;
  }
  globalScope.XyalliaStudyPlayer = exportsObj;

  // Browser-only Mini Player Widget & Web Audio Synthesizer
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return;
  }

  const FALLBACK_CATALOG = {
    version: 1,
    moods: ['all', 'focus', 'lofi', 'rainy', 'night'],
    tracks: [
      {
        id: 'rainy-notebook',
        title: 'Rainy Notebook',
        artist: 'Xyallia SoundLab',
        cover: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='128' height='128' viewBox='0 0 128 128'><rect width='128' height='128' rx='20' fill='%231d3557'/><circle cx='88' cy='40' r='22' fill='%238ecae6'/></svg>",
        audioUrl: '',
        license: 'CC0-1.0',
        credit: 'Xyallia Web Audio Procedural Synth',
        mood: 'rainy',
        bpm: 72,
        duration: 180,
        fallbackColor: '#1d3557',
        synthPreset: 'warm_rhodes_rain'
      }
    ],
    scenes: [
      {
        id: 'cozy-cabin-rainy-day',
        title: 'Cozy Cabin Rainy Day',
        artist: 'MrBones03',
        cover: '',
        audioUrl: '',
        license: 'Pixabay License',
        credit: 'MrBones03 · Pixabay',
        sourceUrl: 'https://pixabay.com/videos/live-wallpaper-cozy-cabin-rainy-day-270983/',
        mood: 'rainy',
        videoUrl: '/study-media/cozy-cabin-rainy-day.mp4',
        posterGradient: 'linear-gradient(135deg, #0f172a 0%, #1e293b 48%, #334155 100%)',
        accent: '#7dd3fc',
        particleMode: 'rain'
      }
    ],
    ambients: [
      { id: 'rain', title: 'Mưa rơi', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Rain', synthType: 'rain', defaultVolume: 0.35 },
      { id: 'cafe', title: 'Quán cafe', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Cafe', synthType: 'cafe', defaultVolume: 0 },
      { id: 'pages_keys', title: 'Lật sách / gõ phím', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Pages & Keys', synthType: 'pages_keys', defaultVolume: 0 },
      { id: 'bar', title: 'Quán bar', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Bar', synthType: 'bar', defaultVolume: 0 },
      { id: 'beach', title: 'Bãi biển', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Beach', synthType: 'beach', defaultVolume: 0 },
      { id: 'campfire', title: 'Lửa trại', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Campfire', synthType: 'campfire', defaultVolume: 0 },
      { id: 'city', title: 'Thành phố', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural City', synthType: 'city', defaultVolume: 0 },
      { id: 'city_night', title: 'Phố đêm', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural City Night', synthType: 'city_night', defaultVolume: 0 },
      { id: 'desert', title: 'Sa mạc', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Desert', synthType: 'desert', defaultVolume: 0 },
      { id: 'forest', title: 'Khu rừng', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Forest', synthType: 'forest', defaultVolume: 0 },
      { id: 'night', title: 'Đêm khuya', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Night', synthType: 'night', defaultVolume: 0 },
      { id: 'park', title: 'Công viên', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Park', synthType: 'park', defaultVolume: 0 },
      { id: 'plane', title: 'Cabin máy bay', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Plane', synthType: 'plane', defaultVolume: 0 },
      { id: 'playground', title: 'Sân chơi', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Playground', synthType: 'playground', defaultVolume: 0 },
      { id: 'railroad', title: 'Tàu hỏa', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Railroad', synthType: 'railroad', defaultVolume: 0 },
      { id: 'river', title: 'Dòng suối', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural River', synthType: 'river', defaultVolume: 0 },
      { id: 'storm', title: 'Mưa bão', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Storm', synthType: 'storm', defaultVolume: 0 },
      { id: 'submarine', title: 'Tàu ngầm', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Submarine', synthType: 'submarine', defaultVolume: 0 },
      { id: 'swamp', title: 'Đầm lầy', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Swamp', synthType: 'swamp', defaultVolume: 0 },
      { id: 'vinyl', title: 'Đĩa than', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Vinyl', synthType: 'vinyl', defaultVolume: 0 },
      { id: 'waterfall', title: 'Thác nước', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Waterfall', synthType: 'waterfall', defaultVolume: 0 },
      { id: 'white_noise', title: 'Nhiễu trắng', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural White Noise', synthType: 'white_noise', defaultVolume: 0 },
      { id: 'wind_chimes', title: 'Chuông gió', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Wind Chimes', synthType: 'wind_chimes', defaultVolume: 0 },
      { id: 'cat_purring', title: 'Mèo grừ grừ', artist: 'Xyallia Web Audio', cover: '', audioUrl: '', license: 'CC0-1.0', credit: 'Procedural Cat Purring', synthType: 'cat_purring', defaultVolume: 0 }
    ]
  };

  function tr(text) {
    return typeof window.xyalliaTranslate === 'function' ? window.xyalliaTranslate(text) : text;
  }

  function createSvgFallbackCover(color) {
    const safe = (color || '#1d3557').replace('#', '%23');
    return "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='128' height='128' viewBox='0 0 128 128'><rect width='128' height='128' rx='20' fill='" + safe + "'/></svg>";
  }

  function bootstrapMiniPlayer() {
    if (window.__xyalliaStudyPlayerInit) return;
    try {
      if (window.self !== window.top) {
        if (window.parent && window.parent.__xyalliaShell) {
          if (window.parent.XyalliaStudyRuntime) {
            window.XyalliaStudyRuntime = window.parent.XyalliaStudyRuntime;
          }
          window.addEventListener('xyallia-study-scene', function (ev) {
            if (ev && ev.detail && ev.detail.fromShell) return;
            try {
              window.parent.dispatchEvent(new CustomEvent('xyallia-study-scene', { detail: ev.detail }));
            } catch (_) {}
          });
          window.addEventListener('xyallia-study-lowgpu', function (ev) {
            if (ev && ev.detail && ev.detail.fromShell) return;
            try {
              window.parent.dispatchEvent(new CustomEvent('xyallia-study-lowgpu', { detail: ev.detail }));
            } catch (_) {}
          });
        }
        return;
      }
    } catch (_) {
      return;
    }
    window.__xyalliaStudyPlayerInit = true;

    const motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
    const isReducedMotion = function () {
      return Boolean(motionQuery && motionQuery.matches);
    };

    function loadSavedState() {
      let raw = null;
      try {
        raw = window.localStorage.getItem(STORAGE_KEY);
      } catch (_) {
        raw = null;
      }
      const fallback = defaultPlayerState();
      if (!raw && isReducedMotion()) {
        fallback.lowGpu = true;
      }
      return parseStoredState(raw, fallback);
    }

    let state = loadSavedState();
    let catalog = FALLBACK_CATALOG;
    let isPlaying = false;
    let autoplayBlocked = false;
    let audioCtx = null;
    let musicGain = null;
    let ambientMasterGain = null;
    let analyser = null;
    let analyserData = null;
    let htmlAudio = null;
    let hlsInstance = null;
    let hlsLoadPromise = null;
    let usingHtmlAudio = false;
    let pendingSeekHandler = null;
    let playbackGen = 0;
    let failedGen = -1;
    let hlsFallbackTriedGen = -1;
    let retryTriedGen = -1;
    let lastProgressMoveAt = 0;
    let lastProgressPos = -1;
    let consecutiveStreamErrors = 0;
    let lookaheadTimer = null;
    let progressTimer = null;
    let nextNoteTime = 0;
    let stepIndex = 0;
    let ambientNodes = null;
    let ambientAudioEls = Object.create(null);
    let ambientAudioFailed = Object.create(null);
    let ambientUnlockedByUser = false;
    let noiseCache = null;
    let pagesKeysTimer = null;
    let ambientPickerOpen = false;
    let vizRafId = 0;
    let lastVizTs = null;
    let lastCoverKey = '';
    let gestureHooked = false;
    let sessionBlobTracks = [];
    let addPanelOpen = false;
    let volBarOpen = false;
    let heroIdleTimer = null;
    let heroHovering = false;
    let addInputValue = '';
    let addStatusText = '';
    let addStatusError = false;
    let addBusy = false;
    let recommendPromise = null;
    let recommendWantsAdvance = false;
    let lastPrefetchKey = '';
    let lastPrefetchTs = 0;
    const prewarmedIds = Object.create(null);
    let linkNoticeText = '';
    let linkNoticeTimer = null;
    let lyricsOpen = false;
    let lyricsCache = Object.create(null);
    let lyricsLoadingId = '';
    let lyricsUserScrollUntil = 0;
    let lastActiveLyricIdx = -1;
    let lastLyricsTrackId = '';
    let pipWindow = null;
    let pipRootEl = null;
    let vizRafWin = null;
    let activeInteractionCleanup = null;
    let currentThemeColors = resolvePlayerThemeColors({ r: 36, g: 48, b: 68 });
    let lastMediaMetaKey = '';
    let lastMediaPosSync = 0;
    let mediaSessionBound = false;
    const TAB_ID = Math.random().toString(36).slice(2) + '-' + Date.now();

    const rootEl = document.createElement('aside');
    rootEl.className = 'xy-study-player';
    rootEl.setAttribute('aria-label', tr('Mini Player học tập'));

    function saveState() {
      const persistedCustom = (Array.isArray(state.customTracks) ? state.customTracks : [])
        .map(sanitizeCustomTrack)
        .filter(Boolean)
        .slice(0, MAX_CUSTOM_TRACKS);
      if (isPlaying || autoplayBlocked) {
        state.ownerTabId = TAB_ID;
      }
      const payload = Object.assign({}, state, {
        customTracks: persistedCustom,
        wasPlaying: isPlaying || autoplayBlocked,
        ownerTabId: state.ownerTabId || ''
      });
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
      } catch (_) {}
    }

    function getTracks() {
      const custom = Array.isArray(state.customTracks) ? state.customTracks : [];
      return sessionBlobTracks.concat(custom);
    }

    function getScenes() {
      return Array.isArray(catalog.scenes) && catalog.scenes.length ? catalog.scenes : FALLBACK_CATALOG.scenes;
    }

    function getAmbients() {
      return Array.isArray(catalog.ambients) && catalog.ambients.length ? catalog.ambients : FALLBACK_CATALOG.ambients;
    }

    function getCurrentTrack() {
      const tracks = getTracks();
      if (!tracks.length) {
        return {
          id: '',
          title: tr('Chưa có bài hát'),
          artist: tr('Bấm + để dán link nhạc'),
          cover: '',
          audioUrl: '',
          sourceUrl: '',
          shareUrl: '',
          license: 'Empty',
          credit: 'Xyallia Music',
          mood: 'custom',
          duration: 0,
          fallbackColor: '#1d3557',
          isCustom: false,
          isEmpty: true
        };
      }
      for (let i = 0; i < tracks.length; i++) {
        if (tracks[i].id === state.trackId) return tracks[i];
      }
      state.trackId = tracks[0].id;
      return tracks[0];
    }

    function getTrackDuration(track) {
      if (track && track.isEmpty) return 0;
      if (usingHtmlAudio && htmlAudio && Number.isFinite(htmlAudio.duration) && htmlAudio.duration > 0) {
        return htmlAudio.duration;
      }
      return Number(track && track.duration) > 0 ? Number(track.duration) : 180;
    }

    function applyThemeColorsTo(targetEl, colors) {
      if (!targetEl || !targetEl.style || !colors) return;
      targetEl.style.setProperty('--player-tint', colors.tintCss);
      targetEl.style.setProperty('--player-surface', '#0b0d12');
      targetEl.style.setProperty('--player-surface-glass', 'rgba(11, 13, 18, 0.94)');
      targetEl.style.setProperty('--player-ink', '#ffffff');
      targetEl.style.setProperty('--player-muted', 'rgba(255, 255, 255, 0.72)');
      targetEl.style.setProperty('--player-border', 'rgba(255, 255, 255, 0.16)');
      targetEl.dataset.lightSurface = 'false';
    }

    function applyThemeColors(colors) {
      currentThemeColors = colors;
      applyThemeColorsTo(rootEl, colors);
      if (pipRootEl) applyThemeColorsTo(pipRootEl, colors);
    }

    function extractCoverTint(track) {
      if (!track) return;
      const coverKey = track.id + '|' + (track.cover || '');
      if (coverKey === lastCoverKey) return;
      lastCoverKey = coverKey;

      const fallbackRgb = parseHexRgb(track.fallbackColor) || { r: 36, g: 48, b: 68 };
      applyThemeColors(resolvePlayerThemeColors(fallbackRgb));

      if (!track.cover) return;
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = function () {
        try {
          const canvas = document.createElement('canvas');
          canvas.width = 8;
          canvas.height = 8;
          const ctx2d = canvas.getContext('2d', { willReadFrequently: true });
          if (!ctx2d) return;
          ctx2d.drawImage(img, 0, 0, 8, 8);
          const data = ctx2d.getImageData(0, 0, 8, 8).data;
          const dom = extractDominantColorFromPixels(data);
          applyThemeColors(resolvePlayerThemeColors(dom));
        } catch (_) {
          // Cross-origin fallback already applied via fallbackColor
        }
      };
      img.src = track.cover;
    }

    function ensureAudioEngine() {
      if (audioCtx) return audioCtx;
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
      musicGain = audioCtx.createGain();
      ambientMasterGain = audioCtx.createGain();
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.82;
      analyserData = new Uint8Array(analyser.frequencyBinCount);

      musicGain.connect(analyser);
      analyser.connect(audioCtx.destination);
      ambientMasterGain.connect(audioCtx.destination);
      syncMasterGain();
      setupAmbientChannels();
      return audioCtx;
    }

    function syncMasterGain() {
      const effectiveVol = state.muted ? 0 : clamp(state.volume, 0, 1);
      const musicVol = state.ambientOnly ? 0 : effectiveVol;
      if (htmlAudio) {
        htmlAudio.volume = musicVol;
        htmlAudio.muted = state.muted || state.ambientOnly;
      }
      const ambKeys = Object.keys(ambientAudioEls);
      for (let i = 0; i < ambKeys.length; i++) {
        const aEl = ambientAudioEls[ambKeys[i]];
        if (aEl) {
          aEl.muted = state.muted;
        }
      }
      if (!audioCtx || !musicGain || !ambientMasterGain) return;
      const now = audioCtx.currentTime;
      musicGain.gain.setTargetAtTime(musicVol * 0.55, now, 0.04);
      ambientMasterGain.gain.setTargetAtTime(state.muted ? 0 : 1, now, 0.04);
    }

    function createNoiseBuffer(ctx, kind, seconds) {
      const length = Math.max(1, Math.floor(ctx.sampleRate * seconds));
      const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
      const out = buffer.getChannelData(0);
      if (kind === 'white') {
        for (let i = 0; i < length; i++) {
          out[i] = (Math.random() * 2 - 1) * 0.28;
        }
      } else if (kind === 'pink') {
        let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
        for (let i = 0; i < length; i++) {
          const white = Math.random() * 2 - 1;
          b0 = 0.99886 * b0 + white * 0.0555179;
          b1 = 0.99332 * b1 + white * 0.0750759;
          b2 = 0.96900 * b2 + white * 0.1538520;
          b3 = 0.86650 * b3 + white * 0.3104856;
          b4 = 0.55000 * b4 + white * 0.5329522;
          b5 = -0.7616 * b5 - white * 0.0168980;
          out[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.06;
          b6 = white * 0.115926;
        }
      } else {
        let lastOut = 0;
        for (let i = 0; i < length; i++) {
          const white = Math.random() * 2 - 1;
          out[i] = (lastOut + 0.02 * white) / 1.02;
          lastOut = out[i];
          out[i] *= 1.8;
        }
      }
      return buffer;
    }

    const AMBIENT_PROFILES = {
      rain:        { noise: 'pink',  filter: 'bandpass', freq: 980,  q: 0.65, scale: 0.32 },
      cafe:        { noise: 'brown', filter: 'lowpass',  freq: 420,  q: 0.7,  lfoHz: 0.18, lfoDepth: 95,  scale: 0.35 },
      pages_keys:  { transientOnly: true, scale: 0.45 },
      bar:         { noise: 'brown', filter: 'lowpass',  freq: 520,  q: 0.8,  lfoHz: 0.24, lfoDepth: 110, scale: 0.32, transient: 'bar' },
      beach:       { noise: 'pink',  filter: 'lowpass',  freq: 620,  q: 0.6,  lfoHz: 0.11, lfoDepth: 340, scale: 0.34 },
      campfire:    { noise: 'brown', filter: 'lowpass',  freq: 290,  q: 0.8,  lfoHz: 0.35, lfoDepth: 55,  scale: 0.30, transient: 'campfire' },
      city:        { noise: 'pink',  filter: 'lowpass',  freq: 560,  q: 0.5,  lfoHz: 0.14, lfoDepth: 120, scale: 0.28 },
      city_night:  { noise: 'brown', filter: 'lowpass',  freq: 340,  q: 0.6,  lfoHz: 0.09, lfoDepth: 70,  scale: 0.30 },
      desert:      { noise: 'pink',  filter: 'bandpass', freq: 520,  q: 1.5,  lfoHz: 0.08, lfoDepth: 220, scale: 0.34 },
      forest:      { noise: 'pink',  filter: 'bandpass', freq: 760,  q: 0.9,  lfoHz: 0.12, lfoDepth: 180, scale: 0.24, transient: 'forest' },
      night:       { noise: 'brown', filter: 'lowpass',  freq: 220,  q: 0.7,  scale: 0.18, transient: 'night' },
      park:        { noise: 'pink',  filter: 'bandpass', freq: 880,  q: 0.8,  lfoHz: 0.15, lfoDepth: 160, scale: 0.22, transient: 'park' },
      plane:       { noise: 'brown', filter: 'lowpass',  freq: 250,  q: 0.9,  scale: 0.40 },
      playground:  { noise: 'pink',  filter: 'bandpass', freq: 640,  q: 0.7,  lfoHz: 0.28, lfoDepth: 190, scale: 0.24 },
      railroad:    { noise: 'brown', filter: 'lowpass',  freq: 360,  q: 0.9,  scale: 0.30, transient: 'railroad' },
      river:       { noise: 'pink',  filter: 'bandpass', freq: 1180, q: 0.55, lfoHz: 0.22, lfoDepth: 260, scale: 0.30 },
      storm:       { noise: 'pink',  filter: 'bandpass', freq: 840,  q: 0.55, lfoHz: 0.16, lfoDepth: 200, scale: 0.36, transient: 'storm' },
      submarine:   { noise: 'brown', filter: 'lowpass',  freq: 150,  q: 1.4,  scale: 0.38, transient: 'submarine' },
      swamp:       { noise: 'pink',  filter: 'lowpass',  freq: 460,  q: 0.8,  scale: 0.22, transient: 'swamp' },
      vinyl:       { noise: 'white', filter: 'bandpass', freq: 2600, q: 0.9,  scale: 0.14, transient: 'vinyl' },
      waterfall:   { noise: 'pink',  filter: 'lowpass',  freq: 1550, q: 0.5,  scale: 0.34 },
      white_noise: { noise: 'white', filter: 'lowpass',  freq: 6800, q: 0.5,  scale: 0.22 },
      wind_chimes: { noise: 'pink',  filter: 'bandpass', freq: 680,  q: 1.1,  lfoHz: 0.10, lfoDepth: 160, scale: 0.16, transient: 'wind_chimes' },
      cat_purring: { noise: 'brown', filter: 'lowpass',  freq: 220,  q: 1.6,  lfoHz: 0.38, lfoDepth: 80,  scale: 0.34 }
    };

    function getSharedNoise(kind) {
      if (!audioCtx) return null;
      if (!noiseCache) noiseCache = Object.create(null);
      if (!noiseCache[kind]) {
        noiseCache[kind] = createNoiseBuffer(audioCtx, kind, kind === 'short' ? 0.35 : 3.0);
      }
      return noiseCache[kind];
    }

    function ensureAmbientChannel(id) {
      if (!audioCtx || !ambientMasterGain) return null;
      if (!ambientNodes) ambientNodes = Object.create(null);
      if (ambientNodes[id]) return ambientNodes[id];
      const profile = AMBIENT_PROFILES[id];
      if (!profile) return null;

      const gain = audioCtx.createGain();
      gain.gain.value = 0;
      gain.connect(ambientMasterGain);

      if (!profile.transientOnly) {
        const src = audioCtx.createBufferSource();
        src.buffer = getSharedNoise(profile.noise || 'pink');
        src.loop = true;
        const filter = audioCtx.createBiquadFilter();
        filter.type = profile.filter || 'lowpass';
        filter.frequency.value = profile.freq || 800;
        filter.Q.value = profile.q || 0.7;
        if (profile.lfoHz && profile.lfoDepth) {
          const lfo = audioCtx.createOscillator();
          lfo.frequency.value = profile.lfoHz;
          const lfoGain = audioCtx.createGain();
          lfoGain.gain.value = profile.lfoDepth;
          lfo.connect(lfoGain);
          lfoGain.connect(filter.frequency);
          lfo.start();
        }
        src.connect(filter);
        filter.connect(gain);
        src.start();
      }
      ambientNodes[id] = { gain: gain, profile: profile };
      return ambientNodes[id];
    }

    function setupAmbientChannels() {
      if (!audioCtx) return;
      if (!ambientNodes) ambientNodes = Object.create(null);
      syncAmbientVolumes();
    }

    function playToneBurst(target, freqStart, freqEnd, dur, peak, wave, delay) {
      const now = audioCtx.currentTime + (delay || 0);
      const osc = audioCtx.createOscillator();
      osc.type = wave || 'sine';
      osc.frequency.setValueAtTime(freqStart, now);
      if (freqEnd && freqEnd !== freqStart) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), now + dur);
      }
      const env = audioCtx.createGain();
      env.gain.setValueAtTime(0.0001, now);
      env.gain.linearRampToValueAtTime(peak, now + Math.min(0.02, dur * 0.2));
      env.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(env);
      env.connect(target);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    }

    function playNoiseBurst(target, fStart, fEnd, q, dur, peak, kind, delay) {
      const now = audioCtx.currentTime + (delay || 0);
      const src = audioCtx.createBufferSource();
      src.buffer = getSharedNoise(kind || 'pink');
      const bp = audioCtx.createBiquadFilter();
      bp.type = 'bandpass';
      bp.frequency.setValueAtTime(fStart, now);
      if (fEnd && fEnd !== fStart) {
        bp.frequency.exponentialRampToValueAtTime(Math.max(40, fEnd), now + dur);
      }
      bp.Q.value = q || 1.4;
      const env = audioCtx.createGain();
      env.gain.setValueAtTime(0.0001, now);
      env.gain.linearRampToValueAtTime(peak, now + Math.min(0.03, dur * 0.25));
      env.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      src.connect(bp);
      bp.connect(env);
      env.connect(target);
      src.start(now);
      src.stop(now + dur + 0.03);
    }

    function runAmbientTransients() {
      if (!audioCtx || !ambientNodes || audioCtx.state !== 'running' || state.muted || !isPlaying) return;

      // Pages / Keys
      if (clamp(state.ambients.pages_keys, 0, 1) > 0.01 && ambientNodes.pages_keys) {
        const tgt = ambientNodes.pages_keys.gain;
        if (Math.random() < 0.22) {
          playNoiseBurst(tgt, 1050, 2200, 1.6, 0.2, 0.28, 'pink');
        } else {
          playToneBurst(tgt, 190 + Math.random() * 80, 75, 0.032, 0.16, 'triangle');
        }
      }
      // Campfire crackles
      if (clamp(state.ambients.campfire, 0, 1) > 0.01 && ambientNodes.campfire && Math.random() < 0.55) {
        playNoiseBurst(ambientNodes.campfire.gain, 1800 + Math.random() * 2400, 900, 3.0, 0.035, 0.38, 'white', Math.random() * 0.35);
      }
      // Vinyl crackle pops
      if (clamp(state.ambients.vinyl, 0, 1) > 0.01 && ambientNodes.vinyl && Math.random() < 0.65) {
        playNoiseBurst(ambientNodes.vinyl.gain, 3200 + Math.random() * 2500, 1800, 4.0, 0.018, 0.45, 'white', Math.random() * 0.4);
      }
      // Storm distant thunder
      if (clamp(state.ambients.storm, 0, 1) > 0.01 && ambientNodes.storm && Math.random() < 0.09) {
        playNoiseBurst(ambientNodes.storm.gain, 110, 48, 0.7, 1.9, 0.75, 'brown');
      }
      // Forest & Park soft birds
      ['forest', 'park'].forEach(function (id) {
        if (clamp(state.ambients[id], 0, 1) > 0.01 && ambientNodes[id] && Math.random() < 0.22) {
          const base = id === 'park' ? 2300 + Math.random() * 800 : 1900 + Math.random() * 900;
          playToneBurst(ambientNodes[id].gain, base, base * 1.28, 0.09, 0.12, 'sine');
          playToneBurst(ambientNodes[id].gain, base * 1.15, base * 0.92, 0.11, 0.10, 'sine', 0.11);
        }
      });
      // Night crickets
      if (clamp(state.ambients.night, 0, 1) > 0.01 && ambientNodes.night && Math.random() < 0.5) {
        const t = ambientNodes.night.gain;
        playToneBurst(t, 4150, 4050, 0.04, 0.09, 'sine', 0);
        playToneBurst(t, 4150, 4050, 0.04, 0.09, 'sine', 0.06);
        playToneBurst(t, 4150, 4050, 0.04, 0.08, 'sine', 0.12);
      }
      // Swamp frogs
      if (clamp(state.ambients.swamp, 0, 1) > 0.01 && ambientNodes.swamp && Math.random() < 0.18) {
        playToneBurst(ambientNodes.swamp.gain, 165 + Math.random() * 35, 115, 0.18, 0.22, 'sawtooth');
      }
      // Wind chimes pentatonic notes
      if (clamp(state.ambients.wind_chimes, 0, 1) > 0.01 && ambientNodes.wind_chimes && Math.random() < 0.32) {
        const chimeNotes = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66];
        const f = chimeNotes[Math.floor(Math.random() * chimeNotes.length)];
        playToneBurst(ambientNodes.wind_chimes.gain, f, f, 1.35, 0.18, 'sine', Math.random() * 0.25);
      }
      // Submarine subtle sonar ping
      if (clamp(state.ambients.submarine, 0, 1) > 0.01 && ambientNodes.submarine && Math.random() < 0.14) {
        playToneBurst(ambientNodes.submarine.gain, 1180, 1170, 0.85, 0.12, 'sine');
      }
      // Railroad rhythmic clack-clack
      if (clamp(state.ambients.railroad, 0, 1) > 0.01 && ambientNodes.railroad && Math.random() < 0.55) {
        const t = ambientNodes.railroad.gain;
        playNoiseBurst(t, 280, 140, 1.5, 0.07, 0.34, 'brown', 0);
        playNoiseBurst(t, 260, 130, 1.5, 0.07, 0.28, 'brown', 0.16);
      }
      // Bar subtle glass clink
      if (clamp(state.ambients.bar, 0, 1) > 0.01 && ambientNodes.bar && Math.random() < 0.16) {
        playToneBurst(ambientNodes.bar.gain, 2800 + Math.random() * 600, 2650, 0.14, 0.08, 'sine');
      }
    }

    function getAmbientAudioUrl(id) {
      const list = getAmbients();
      for (let i = 0; i < list.length; i++) {
        if (list[i] && list[i].id === id && typeof list[i].audioUrl === 'string' && list[i].audioUrl.trim()) {
          return list[i].audioUrl.trim();
        }
      }
      return '';
    }

    function syncAmbientVolumes(fromUserGesture) {
      if (fromUserGesture) {
        ambientUnlockedByUser = true;
      }
      const shouldPlayAmbient = (isPlaying || ambientUnlockedByUser) && !state.muted;
      const activeFactor = shouldPlayAmbient ? 1 : 0;
      const now = audioCtx ? audioCtx.currentTime : 0;
      let needsTransientTimer = false;

      if (fromUserGesture && audioCtx && audioCtx.state === 'suspended') {
        try { audioCtx.resume().catch(function () {}); } catch (_) {}
      }

      for (let i = 0; i < AMBIENT_IDS.length; i++) {
        const id = AMBIENT_IDS[i];
        const vol = clamp(Number(state.ambients[id]) || 0, 0, 1);
        const audioUrl = !ambientAudioFailed[id] ? getAmbientAudioUrl(id) : '';

        if (audioUrl && typeof Audio !== 'undefined') {
          if (vol > 0.005 && shouldPlayAmbient) {
            let aEl = ambientAudioEls[id];
            if (!aEl) {
              aEl = new Audio(audioUrl);
              aEl.loop = true;
              aEl.preload = 'auto';
              aEl.addEventListener('error', function () {
                ambientAudioFailed[id] = true;
                try { aEl.pause(); } catch (_) {}
                delete ambientAudioEls[id];
                syncAmbientVolumes(false);
              });
              ambientAudioEls[id] = aEl;
            } else if (aEl.src.indexOf(audioUrl) === -1) {
              aEl.src = audioUrl;
            }
            aEl.volume = clamp(vol * 0.85, 0, 1);
            aEl.muted = state.muted;
            if (aEl.paused) {
              try {
                const p = aEl.play();
                if (p && typeof p.catch === 'function') p.catch(function () {});
              } catch (_) {}
            }
            if (ambientNodes && ambientNodes[id] && audioCtx) {
              ambientNodes[id].gain.gain.setTargetAtTime(0, now, 0.08);
            }
            continue;
          } else {
            const aEl = ambientAudioEls[id];
            if (aEl && !aEl.paused) {
              try { aEl.pause(); } catch (_) {}
            }
            if (ambientNodes && ambientNodes[id] && audioCtx) {
              ambientNodes[id].gain.gain.setTargetAtTime(0, now, 0.08);
            }
            continue;
          }
        }

        // Procedural Web Audio fallback when audioUrl is absent or failed
        if (!audioCtx) continue;
        if (vol > 0.005 && shouldPlayAmbient) {
          const node = ensureAmbientChannel(id);
          if (node) {
            node.gain.gain.setTargetAtTime(vol * (node.profile.scale || 0.3) * activeFactor, now, 0.08);
            if (node.profile.transientOnly || node.profile.transient) {
              needsTransientTimer = true;
            }
          }
        } else if (ambientNodes && ambientNodes[id]) {
          ambientNodes[id].gain.gain.setTargetAtTime(0, now, 0.08);
        }
      }

      if (needsTransientTimer && !pagesKeysTimer) {
        pagesKeysTimer = window.setInterval(runAmbientTransients, 650);
      } else if (!needsTransientTimer && pagesKeysTimer) {
        window.clearInterval(pagesKeysTimer);
        pagesKeysTimer = null;
      }
    }

    function getPresetChords(preset) {
      const banks = {
        warm_rhodes_rain: {
          wave: 'sine',
          cutoff: 920,
          chords: [
            [220.0, 261.63, 329.63, 392.0],
            [174.61, 220.0, 261.63, 349.23],
            [196.0, 246.94, 293.66, 392.0],
            [164.81, 196.0, 246.94, 329.63]
          ]
        },
        matcha_kalimba: {
          wave: 'triangle',
          cutoff: 1350,
          chords: [
            [261.63, 329.63, 392.0, 493.88],
            [220.0, 261.63, 329.63, 440.0],
            [174.61, 220.0, 261.63, 329.63],
            [196.0, 246.94, 293.66, 392.0]
          ]
        },
        amber_pad: {
          wave: 'sine',
          cutoff: 780,
          chords: [
            [196.0, 246.94, 293.66, 369.99],
            [164.81, 196.0, 246.94, 329.63],
            [146.83, 196.0, 220.0, 293.66],
            [174.61, 220.0, 261.63, 349.23]
          ]
        },
        midnight_synth: {
          wave: 'triangle',
          cutoff: 1120,
          chords: [
            [146.83, 220.0, 261.63, 329.63],
            [130.81, 196.0, 246.94, 293.66],
            [110.0, 164.81, 220.0, 261.63],
            [123.47, 196.0, 246.94, 329.63]
          ]
        },
        felt_piano: {
          wave: 'sine',
          cutoff: 860,
          chords: [
            [261.63, 329.63, 392.0, 440.0],
            [246.94, 293.66, 392.0, 493.88],
            [220.0, 261.63, 329.63, 392.0],
            [174.61, 220.0, 261.63, 349.23]
          ]
        },
        deep_drone_bell: {
          wave: 'sine',
          cutoff: 680,
          chords: [
            [110.0, 164.81, 220.0, 293.66],
            [98.0, 146.83, 196.0, 246.94],
            [87.31, 130.81, 174.61, 220.0],
            [98.0, 146.83, 220.0, 261.63]
          ]
        }
      };
      return banks[preset] || banks.warm_rhodes_rain;
    }

    function scheduleSynthStep(time, step) {
      if (!audioCtx || !musicGain || usingHtmlAudio) return;
      const track = getCurrentTrack();
      const bank = getPresetChords(track.synthPreset);
      const chord = bank.chords[Math.floor(step / 4) % bank.chords.length];
      const subStep = step % 4;
      const beatSec = 60 / (Number(track.bpm) || 72);

      if (subStep === 0) {
        // Warm chord bed
        for (let i = 0; i < chord.length; i++) {
          const osc = audioCtx.createOscillator();
          const filter = audioCtx.createBiquadFilter();
          const env = audioCtx.createGain();
          osc.type = bank.wave;
          osc.frequency.setValueAtTime(chord[i], time);
          filter.type = 'lowpass';
          filter.frequency.setValueAtTime(bank.cutoff, time);
          env.gain.setValueAtTime(0.0001, time);
          env.gain.linearRampToValueAtTime(0.055, time + 0.16);
          env.gain.exponentialRampToValueAtTime(0.0001, time + beatSec * 3.8);
          osc.connect(filter);
          filter.connect(env);
          env.connect(musicGain);
          osc.start(time);
          osc.stop(time + beatSec * 3.9);
        }
      }

      // Gentle melodic pluck on steps 0, 2, 3
      if (subStep !== 1) {
        const noteFreq = chord[(step + subStep) % chord.length] * 2;
        const osc = audioCtx.createOscillator();
        const env = audioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(noteFreq, time);
        env.gain.setValueAtTime(0.0001, time);
        env.gain.linearRampToValueAtTime(0.038, time + 0.03);
        env.gain.exponentialRampToValueAtTime(0.0001, time + beatSec * 0.9);
        osc.connect(env);
        env.connect(musicGain);
        osc.start(time);
        osc.stop(time + beatSec);
      }
    }

    function startSynthLoop() {
      stopSynthLoop();
      if (!audioCtx) return;
      nextNoteTime = audioCtx.currentTime + 0.05;
      lookaheadTimer = window.setInterval(function () {
        if (!isPlaying || !audioCtx || audioCtx.state !== 'running' || usingHtmlAudio) return;
        const track = getCurrentTrack();
        const stepSec = (60 / (Number(track.bpm) || 72)) * 0.5;
        while (nextNoteTime < audioCtx.currentTime + 0.35) {
          scheduleSynthStep(nextNoteTime, stepIndex);
          nextNoteTime += stepSec;
          stepIndex = (stepIndex + 1) % 64;
        }
      }, 150);
    }

    function stopSynthLoop() {
      if (lookaheadTimer) {
        window.clearInterval(lookaheadTimer);
        lookaheadTimer = null;
      }
    }

    function seekToTime(nextSec) {
      const track = getCurrentTrack();
      const dur = getTrackDuration(track);
      const clamped = clamp(nextSec, 0, dur);
      state.currentTime = clamped;
      if (usingHtmlAudio && htmlAudio) {
        try { htmlAudio.currentTime = clamped; } catch (_) {}
      } else {
        const stepSec = (60 / (Number(track && track.bpm) || 72)) * 0.5;
        if (stepSec > 0) {
          stepIndex = Math.floor(clamped / stepSec) % 64;
        }
      }
      updateProgressUi();
      saveState();
    }

    function showLinkNotice(msg) {
      linkNoticeText = msg || '';
      if (linkNoticeTimer) {
        window.clearTimeout(linkNoticeTimer);
        linkNoticeTimer = null;
      }
      render();
      if (linkNoticeText) {
        linkNoticeTimer = window.setTimeout(function () {
          linkNoticeTimer = null;
          linkNoticeText = '';
          render();
        }, 2400);
      }
    }

    function copyCurrentTrackLink(track) {
      const rawUrl = (track && (track.shareUrl || track.sourceUrl)) || '';
      const cleanUrl = rawUrl || (track && track.audioUrl && track.audioUrl.indexOf('http') === 0 ? track.audioUrl : '');
      if (!cleanUrl) {
        showLinkNotice(tr('Bài này từ máy hoặc chưa có link ngoài.'));
        return;
      }
      const doneCopy = function () { showLinkNotice(tr('Đã chép link bài hát!')); };
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        navigator.clipboard.writeText(cleanUrl).then(doneCopy).catch(function () {
          showLinkNotice(cleanUrl);
        });
        return;
      }
      try {
        const ta = document.createElement('textarea');
        ta.value = cleanUrl;
        ta.style.cssText = 'position:fixed;opacity:0;pointer-events:none';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        ta.remove();
        doneCopy();
      } catch (_) {
        showLinkNotice(cleanUrl);
      }
    }

    function getQueueSeedTrack(pool) {
      if (!Array.isArray(pool) || !pool.length) return null;
      for (let i = pool.length - 1; i >= 0; i--) {
        const t = pool[i];
        if (t && !t.isEmpty && (t.sourceUrl || t.shareUrl || t.searchQuery || (t.audioUrl && t.audioUrl.indexOf('blob:') !== 0))) {
          return t;
        }
      }
      return getCurrentTrack();
    }

    function prewarmNextTrack() {
      const pool = getTracks();
      if (pool.length < 2) return;
      let curIdx = -1;
      for (let i = 0; i < pool.length; i++) {
        if (pool[i] && pool[i].id === state.trackId) {
          curIdx = i;
          break;
        }
      }
      if (curIdx === -1) return;
      const nextIdx = getNextTrackIndexWithMode(pool, state.trackId, 1, {
        repeatMode: state.repeatMode,
        shuffle: false,
        isAutoEnd: true
      });
      if (nextIdx === -1 || nextIdx === curIdx) return;
      const nextTrack = pool[nextIdx];
      if (!nextTrack || nextTrack.isEmpty || !nextTrack.audioUrl || nextTrack.audioUrl.indexOf('/api/study/stream/') !== 0) {
        return;
      }
      if (!nextTrack.sourceUrl && !nextTrack.searchQuery) return;
      if (prewarmedIds[nextTrack.id] && Date.now() - prewarmedIds[nextTrack.id] < 15 * 60 * 1000) {
        return;
      }
      prewarmedIds[nextTrack.id] = Date.now();
      const params = typeof window.location !== 'undefined' ? new URLSearchParams(window.location.search || '') : null;
      const tok = params ? params.get('token') : '';
      const ep = tok ? '/api/study/prewarm?token=' + encodeURIComponent(tok) : '/api/study/prewarm';
      const sidMatch = /\/api\/study\/stream\/([a-f0-9]{16})/i.exec(nextTrack.audioUrl || '');
      fetch(ep, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          streamId: sidMatch ? sidMatch[1] : '',
          sourceUrl: nextTrack.sourceUrl || '',
          searchQuery: nextTrack.searchQuery || '',
          title: nextTrack.title || '',
          artist: nextTrack.artist || '',
          duration: nextTrack.duration || 0
        })
      })
        .then(function (r) { return r.json().catch(function () { return null; }); })
        .then(function (d) {
          if (d && d.ok && typeof d.isHls === 'boolean') {
            nextTrack.isHls = d.isHls;
          }
        })
        .catch(function () {});
    }

    function requestRecommendBatch(seedTrack, opts) {
      const o = opts || {};
      const advance = Boolean(o.advanceOnComplete);
      const silent = Boolean(o.silent);
      if (!seedTrack || seedTrack.isEmpty) {
        if (advance) {
          state.currentTime = 0;
          pausePlayback();
        }
        return Promise.resolve([]);
      }
      if (recommendPromise) {
        if (advance) {
          recommendWantsAdvance = true;
          showLinkNotice(tr('Đang tìm bài cùng thể loại…'));
        }
        return recommendPromise;
      }
      recommendWantsAdvance = advance;
      if (!silent) {
        showLinkNotice(tr('Đang tìm bài cùng thể loại…'));
      }
      const currentTracks = getTracks();
      const excludeIds = [];
      const excludeTitles = [];
      for (let i = 0; i < currentTracks.length; i++) {
        excludeIds.push(currentTracks[i].id);
        excludeTitles.push(currentTracks[i].title);
      }
      const params = typeof window.location !== 'undefined' ? new URLSearchParams(window.location.search || '') : null;
      const tok = params ? params.get('token') : '';
      const ep = tok ? '/api/study/recommend?token=' + encodeURIComponent(tok) : '/api/study/recommend';

      const reqPromise = fetch(ep, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: seedTrack.title || '',
          artist: seedTrack.artist || '',
          sourceUrl: seedTrack.sourceUrl || '',
          shareUrl: seedTrack.shareUrl || '',
          scTrackId: seedTrack.scTrackId || '',
          searchQuery: seedTrack.searchQuery || '',
          license: seedTrack.license || '',
          duration: Number(seedTrack.duration) || 0,
          excludeIds: excludeIds.slice(-60),
          excludeTitles: excludeTitles.slice(-60)
        })
      })
        .then(function (r) { return r.json().catch(function () { return {}; }); })
        .then(function (data) {
          const shouldAdvanceNow = recommendWantsAdvance;
          const list = Array.isArray(data && data.tracks) ? data.tracks.map(sanitizeCustomTrack).filter(Boolean) : [];
          if (!list.length) {
          if (shouldAdvanceNow) {
              const curPool = getTracks();
              if (curPool.length > 1) {
                selectTrack(curPool[0].id, true);
              } else {
                state.currentTime = 0;
                pausePlayback();
                showLinkNotice(tr('Không tìm thêm được bài tương tự.'));
              }
            }
            return [];
          }
          const existing = Array.isArray(state.customTracks) ? state.customTracks : [];
          const seenIds = Object.create(null);
          for (let i = 0; i < existing.length; i++) seenIds[existing[i].id] = true;
          const fresh = list.filter(function (t) { return !seenIds[t.id]; });
          if (!fresh.length) {
            if (shouldAdvanceNow) {
              const curPool = getTracks();
              if (curPool.length > 1) {
                selectTrack(curPool[0].id, true);
              } else {
                state.currentTime = 0;
                pausePlayback();
              }
            }
            return [];
          }
          state.customTracks = existing.concat(fresh).slice(-MAX_CUSTOM_TRACKS);
          saveState();
          if (shouldAdvanceNow) {
            showLinkNotice(tr('Đề xuất cùng thể loại: ') + fresh[0].title);
            selectTrack(fresh[0].id, true);
          } else {
            render();
            prewarmNextTrack();
          }
          return fresh;
        })
        .catch(function () {
          if (recommendWantsAdvance) {
            const curPool = getTracks();
            if (curPool.length > 1) {
              selectTrack(curPool[0].id, true);
            } else {
              state.currentTime = 0;
              pausePlayback();
            }
          }
          return [];
        })
        .finally(function () {
          recommendPromise = null;
          recommendWantsAdvance = false;
        });

      recommendPromise = reqPromise;
      return reqPromise;
    }

    function maybePrefetchRecommendedTracks() {
      const pool = getTracks();
      if (!shouldPrefetchQueue(pool, state.trackId, state.repeatMode, state.shuffle, 2)) return;
      if (recommendPromise) return;
      const seedTrack = getQueueSeedTrack(pool);
      if (!seedTrack || seedTrack.isEmpty) return;
      const key = seedTrack.id + '|' + pool.length;
      if (key === lastPrefetchKey && Date.now() - lastPrefetchTs < 25000) return;
      lastPrefetchKey = key;
      lastPrefetchTs = Date.now();
      requestRecommendBatch(seedTrack, { advanceOnComplete: false, silent: true });
    }

    function fetchRecommendedAndPlay(seedTrack) {
      requestRecommendBatch(seedTrack, { advanceOnComplete: true, silent: false });
    }

    function handleTrackEnded() {
      const pool = getTracks();
      if (!pool.length) {
        state.currentTime = 0;
        pausePlayback();
        return;
      }
      const nextIdx = getNextTrackIndexWithMode(pool, state.trackId, 1, {
        repeatMode: state.repeatMode,
        shuffle: state.shuffle,
        isAutoEnd: true
      });
      if (nextIdx === -1) {
        fetchRecommendedAndPlay(getCurrentTrack());
        return;
      }
      if (state.repeatMode === 'one' && pool[nextIdx] && pool[nextIdx].id === state.trackId) {
        seekToTime(0);
        if (usingHtmlAudio && htmlAudio) {
          try {
            const p = htmlAudio.play();
            if (p && typeof p.catch === 'function') p.catch(function () {});
          } catch (_) {}
        }
        return;
      }
      if (pool[nextIdx]) {
        selectTrack(pool[nextIdx].id, true);
      }
    }

    function startProgressLoop() {
      if (progressTimer) return;
      progressTimer = window.setInterval(function () {
        if (!isPlaying) return;
        const track = getCurrentTrack();
        const dur = getTrackDuration(track);
        if (usingHtmlAudio && htmlAudio) {
          if (htmlAudio.ended) {
            handleTrackEnded();
            return;
          }
          const curPos = Number(htmlAudio.currentTime) || 0;
          state.currentTime = curPos;
          if (!htmlAudio.paused) {
            if (lastProgressPos < 0 || Math.abs(curPos - lastProgressPos) >= 0.1) {
              lastProgressPos = curPos;
              lastProgressMoveAt = Date.now();
            } else if (
              track &&
              track.audioUrl &&
              track.audioUrl.indexOf('/api/study/stream/') === 0 &&
              lastProgressMoveAt > 0
            ) {
              const stalledMs = Date.now() - lastProgressMoveAt;
              const midTrackStall = curPos > 0.25 && htmlAudio.readyState >= 2 && stalledMs > 15000;
              const coldLoadHang = htmlAudio.readyState === 0 && stalledMs > 28000;
              if (midTrackStall || coldLoadHang) {
                if (retryTriedGen !== playbackGen) {
                  retryTriedGen = playbackGen;
                  lastProgressMoveAt = Date.now();
                  retryCurrentTrackInPlace(track, playbackGen, curPos);
                } else {
                  handleStreamFailure(track, playbackGen);
                }
                return;
              }
            }
          }
        } else {
          state.currentTime += 0.5;
          if (state.currentTime >= dur) {
            handleTrackEnded();
            return;
          }
        }
        updateProgressUi();
        if (Math.floor(state.currentTime * 2) % 6 === 0) {
          saveState();
        }
      }, 500);
    }

    function stopProgressLoop() {
      if (progressTimer) {
        window.clearInterval(progressTimer);
        progressTimer = null;
      }
    }

    function attachFirstGestureResume() {
      if (gestureHooked) return;
      gestureHooked = true;
      const resumeOnce = function (ev) {
        // Ignore clicks inside the Mini Player itself (its own buttons call startPlayback on click,
        // avoiding a pointerdown+click double-fire that cancels the in-flight audio stream).
        if (ev && ev.target && ev.target.closest && ev.target.closest('.xy-study-player')) {
          return;
        }
        window.removeEventListener('pointerdown', resumeOnce);
        window.removeEventListener('keydown', resumeOnce);
        gestureHooked = false;
        if (autoplayBlocked) {
          startPlayback();
        }
      };
      window.addEventListener('pointerdown', resumeOnce, { passive: true });
      window.addEventListener('keydown', resumeOnce);
    }

    function resolveStreamAbsoluteUrl(track, extraParams) {
      let resolvedSrc = track.audioUrl || '';
      const appendParam = function (key, val) {
        if (!val) return;
        const re = new RegExp('[?&]' + key + '=');
        if (re.test(resolvedSrc)) return;
        resolvedSrc += (resolvedSrc.indexOf('?') === -1 ? '?' : '&') + key + '=' + encodeURIComponent(String(val));
      };
      if (resolvedSrc.indexOf('/api/study/stream/') === 0) {
        if (track.sourceUrl) appendParam('source', track.sourceUrl);
        if (track.searchQuery) appendParam('q', track.searchQuery);
        if (track.title) appendParam('title', track.title);
        if (track.artist) appendParam('artist', track.artist);
        if (track.duration) appendParam('dur', track.duration);
        try {
          const urlTok = new URLSearchParams(window.location.search || '').get('token');
          if (urlTok) appendParam('token', urlTok);
        } catch (_) {}
      }
      if (extraParams && typeof extraParams === 'object') {
        const keys = Object.keys(extraParams);
        for (let i = 0; i < keys.length; i++) {
          const k = keys[i];
          const v = extraParams[k];
          if (v !== undefined && v !== null && String(v) !== '') {
            resolvedSrc += (resolvedSrc.indexOf('?') === -1 ? '?' : '&') + encodeURIComponent(k) + '=' + encodeURIComponent(String(v));
          }
        }
      }
      try {
        return new URL(resolvedSrc, window.location.origin).href;
      } catch (_) {
        return resolvedSrc;
      }
    }

    function destroyHls() {
      if (hlsInstance) {
        try { hlsInstance.destroy(); } catch (_) {}
        hlsInstance = null;
      }
    }

    function ensureHlsLib() {
      if (window.Hls) return Promise.resolve(window.Hls);
      if (hlsLoadPromise) return hlsLoadPromise;
      hlsLoadPromise = new Promise(function (resolve) {
        const s = document.createElement('script');
        s.src = 'https://cdn.jsdelivr.net/npm/hls.js@1/dist/hls.min.js';
        s.async = true;
        s.onload = function () { resolve(window.Hls || null); };
        s.onerror = function () { hlsLoadPromise = null; resolve(null); };
        document.head.appendChild(s);
      });
      return hlsLoadPromise;
    }

    function retryCurrentTrackInPlace(track, expectedGen, resumeAt) {
      if (!track || !track.audioUrl || expectedGen !== playbackGen) return;
      const retryUrl = resolveStreamAbsoluteUrl(track, { retry: '1', _r: String(Date.now()) });
      const targetTime = clamp(Number(resumeAt) || 0, 0, getTrackDuration(track));
      startPlayback(retryUrl, targetTime, expectedGen);
    }

    function startPlayback(overrideSrc, overrideTime, reuseGen) {
      const myGen = typeof reuseGen === 'number' ? reuseGen : ++playbackGen;
      if (typeof reuseGen !== 'number') {
        failedGen = -1;
        hlsFallbackTriedGen = -1;
        retryTriedGen = -1;
      }
      lastProgressPos = -1;
      lastProgressMoveAt = 0;
      const track = getCurrentTrack();
      if (!track || track.isEmpty || !track.audioUrl) {
        isPlaying = false;
        autoplayBlocked = false;
        addPanelOpen = true;
        if (state.viewState === 'pill') state.viewState = 'card';
        render();
        return;
      }
      const ctx = ensureAudioEngine();
      usingHtmlAudio = false;
      destroyHls();

      let resumeTimeoutId = null;
      const clearResumeTimeout = function () {
        if (resumeTimeoutId !== null) {
          window.clearTimeout(resumeTimeoutId);
          resumeTimeoutId = null;
        }
      };

      const finishStart = function () {
        clearResumeTimeout();
        if (myGen !== playbackGen) return;
        consecutiveStreamErrors = 0;
        lastProgressPos = Number(htmlAudio && usingHtmlAudio ? htmlAudio.currentTime : state.currentTime) || 0;
        lastProgressMoveAt = Date.now();
        isPlaying = true;
        autoplayBlocked = false;
        syncMasterGain();
        syncAmbientVolumes();
        if (!usingHtmlAudio) {
          startSynthLoop();
        }
        startProgressLoop();
        render();
        scheduleVisualizer();
        saveState();
        prewarmNextTrack();
        maybePrefetchRecommendedTracks();
      };

      const handleBlocked = function () {
        clearResumeTimeout();
        if (myGen !== playbackGen) return;
        isPlaying = false;
        autoplayBlocked = true;
        if (htmlAudio && !htmlAudio.paused) {
          try { htmlAudio.pause(); } catch (_) {}
        }
        attachFirstGestureResume();
        render();
        saveState();
      };

      let activeSrc = overrideSrc || '';
      let activeTargetTime = typeof overrideTime === 'number' ? overrideTime : clamp(state.currentTime, 0, getTrackDuration(track));

      let startProgressiveHtmlAudio;
      let startHlsAudio;

      const onHtmlAudioError = function (errTrack, errGen, errName) {
        if (errGen !== playbackGen || failedGen === errGen) return;
        const targetTrack = errTrack || getCurrentTrack();
        if (!targetTrack) return;
        const mediaErrCode = htmlAudio && htmlAudio.error ? Number(htmlAudio.error.code || 0) : 0;
        const isFormatErr = errName === 'NotSupportedError' || mediaErrCode === 3 || mediaErrCode === 4;
        const isStreamEp = Boolean(targetTrack.audioUrl && targetTrack.audioUrl.indexOf('/api/study/stream/') === 0);
        const canNativeHls = Boolean(htmlAudio && htmlAudio.canPlayType && htmlAudio.canPlayType('application/vnd.apple.mpegurl'));

        if (isFormatErr && isStreamEp && !canNativeHls && hlsFallbackTriedGen !== errGen) {
          hlsFallbackTriedGen = errGen;
          targetTrack.isHls = true;
          startHlsAudio(activeSrc, activeTargetTime, errGen, targetTrack);
          return;
        }
        if (isStreamEp && retryTriedGen !== errGen) {
          retryTriedGen = errGen;
          const retryUrl = resolveStreamAbsoluteUrl(targetTrack, { retry: '1', _r: String(Date.now()) });
          activeSrc = retryUrl;
          destroyHls();
          if (targetTrack.isHls && !canNativeHls) {
            startHlsAudio(retryUrl, activeTargetTime, errGen, targetTrack);
          } else {
            startProgressiveHtmlAudio(retryUrl, activeTargetTime);
          }
          return;
        }
        usingHtmlAudio = false;
        handleStreamFailure(targetTrack, errGen);
      };

      const triggerPlayPromise = function () {
        if (ctx && ctx.state === 'suspended') {
          try { Promise.resolve(ctx.resume()).catch(function () {}); } catch (_) {}
        }
        const playPromise = htmlAudio.play();
        if (playPromise && typeof playPromise.then === 'function') {
          playPromise
            .then(function () {
              if (myGen !== playbackGen) return;
              finishStart();
            })
            .catch(function (err) {
              if (myGen !== playbackGen) return;
              const name = err && err.name ? String(err.name) : '';
              if (name === 'AbortError') return;
              if (name === 'NotAllowedError') {
                handleBlocked();
                return;
              }
              if (!track.isCustom && ctx && ctx.state === 'running') {
                usingHtmlAudio = false;
                finishStart();
              } else {
                onHtmlAudioError(track, myGen, name);
              }
            });
        } else {
          finishStart();
        }
      };

      startProgressiveHtmlAudio = function (absoluteSrc, targetTime) {
        activeSrc = absoluteSrc;
        activeTargetTime = targetTime;
        usingHtmlAudio = true;
        if (htmlAudio.src !== absoluteSrc || htmlAudio.error) {
          htmlAudio.src = absoluteSrc;
          try { htmlAudio.load(); } catch (_) {}
        }
        if (htmlAudio.readyState === 0) {
          if (pendingSeekHandler) {
            htmlAudio.removeEventListener('loadedmetadata', pendingSeekHandler);
            pendingSeekHandler = null;
          }
          pendingSeekHandler = function () {
            pendingSeekHandler = null;
            if (targetTime > 0.5) {
              try { htmlAudio.currentTime = targetTime; } catch (_) {}
            } else if ((htmlAudio.currentTime || 0) > 0.5) {
              try { htmlAudio.currentTime = 0; } catch (_) {}
            }
          };
          htmlAudio.addEventListener('loadedmetadata', pendingSeekHandler, { once: true });
        } else if (htmlAudio.ended || Math.abs((htmlAudio.currentTime || 0) - targetTime) > 1.5) {
          try { htmlAudio.currentTime = targetTime; } catch (_) {}
        }
        triggerPlayPromise();
      };

      startHlsAudio = function (absoluteSrc, targetTime, genId, targetTrack) {
        activeSrc = absoluteSrc;
        activeTargetTime = targetTime;
        usingHtmlAudio = true;
        ensureHlsLib().then(function (HlsLib) {
          if (genId !== playbackGen) return;
          if (!HlsLib || !HlsLib.isSupported()) {
            startProgressiveHtmlAudio(absoluteSrc, targetTime);
            return;
          }
          destroyHls();
          const hls = new HlsLib({
            enableWorker: true,
            fragLoadingMaxRetry: 4,
            manifestLoadingMaxRetry: 3,
            levelLoadingMaxRetry: 3
          });
          hlsInstance = hls;
          let started = false;
          let hlsNetRetries = 0;
          let hlsMediaRetries = 0;
          hls.on(HlsLib.Events.MANIFEST_PARSED, function () {
            if (genId !== playbackGen || hlsInstance !== hls || started) return;
            started = true;
            if (targetTime > 0.5) {
              try { htmlAudio.currentTime = targetTime; } catch (_) {}
            }
            triggerPlayPromise();
          });
          hls.on(HlsLib.Events.ERROR, function (_ev, errData) {
            if (genId !== playbackGen || hlsInstance !== hls) return;
            if (!errData || !errData.fatal) return;
            if (errData.details === 'manifestParsingError') {
              destroyHls();
              startProgressiveHtmlAudio(absoluteSrc, targetTime);
              return;
            }
            if (HlsLib.ErrorTypes && errData.type === HlsLib.ErrorTypes.NETWORK_ERROR && hlsNetRetries < 2) {
              hlsNetRetries += 1;
              try { hls.startLoad(); } catch (_) {}
              return;
            }
            if (HlsLib.ErrorTypes && errData.type === HlsLib.ErrorTypes.MEDIA_ERROR && hlsMediaRetries < 1) {
              hlsMediaRetries += 1;
              try { hls.recoverMediaError(); } catch (_) {}
              return;
            }
            destroyHls();
            if (retryTriedGen !== genId && targetTrack.audioUrl && targetTrack.audioUrl.indexOf('/api/study/stream/') === 0) {
              retryTriedGen = genId;
              const retryUrl = resolveStreamAbsoluteUrl(targetTrack, { retry: '1', _r: String(Date.now()) });
              startHlsAudio(retryUrl, targetTime, genId, targetTrack);
              return;
            }
            usingHtmlAudio = false;
            handleStreamFailure(targetTrack, genId);
          });
          hls.loadSource(absoluteSrc);
          hls.attachMedia(htmlAudio);
        });
      };

      if (track && track.audioUrl) {
        if (!htmlAudio) {
          htmlAudio = new Audio();
          htmlAudio.preload = 'auto';
          htmlAudio.addEventListener('ended', function () {
            handleTrackEnded();
          });
          htmlAudio.addEventListener('error', function () {
            if (!usingHtmlAudio || hlsInstance) return;
            const cur = getCurrentTrack();
            if (cur && cur.isCustom) {
              onHtmlAudioError(cur, playbackGen, '');
              return;
            }
            usingHtmlAudio = false;
            if (isPlaying) startSynthLoop();
          });
        }
        const targetTime = activeTargetTime;
        if (pendingSeekHandler) {
          htmlAudio.removeEventListener('loadedmetadata', pendingSeekHandler);
          pendingSeekHandler = null;
        }
        const absoluteSrc = overrideSrc || resolveStreamAbsoluteUrl(track);
        activeSrc = absoluteSrc;
        const musicVol = state.muted || state.ambientOnly ? 0 : state.volume;
        htmlAudio.volume = musicVol;
        htmlAudio.muted = state.muted || state.ambientOnly;
        usingHtmlAudio = true;

        const wantsHls = Boolean(track.isHls || track.license === 'SoundCloud') && !htmlAudio.canPlayType('application/vnd.apple.mpegurl');
        if (wantsHls) {
          startHlsAudio(absoluteSrc, targetTime, myGen, track);
          return;
        }

        try {
          startProgressiveHtmlAudio(absoluteSrc, targetTime);
        } catch (_) {
          onHtmlAudioError(track, myGen, '');
        }
        return;
      }

      try {
        if (ctx && ctx.state === 'suspended') {
          const resumePromise = Promise.resolve(ctx.resume()).then(
            function (val) {
              clearResumeTimeout();
              return val;
            },
            function (err) {
              clearResumeTimeout();
              throw err;
            }
          );
          const timeoutPromise = new Promise(function (_, reject) {
            resumeTimeoutId = window.setTimeout(function () {
              resumeTimeoutId = null;
              reject(new Error('AudioContext resume timed out'));
            }, 400);
          });
          Promise.race([resumePromise, timeoutPromise])
            .then(function () {
              clearResumeTimeout();
              if (myGen !== playbackGen) return;
              if (ctx.state !== 'running') {
                handleBlocked();
              } else {
                finishStart();
              }
            })
            .catch(function () {
              clearResumeTimeout();
              if (myGen !== playbackGen) return;
              handleBlocked();
            });
          return;
        }

        finishStart();
      } catch (_) {
        handleBlocked();
      }
    }

    function pausePlayback() {
      playbackGen++;
      isPlaying = false;
      autoplayBlocked = false;
      ambientUnlockedByUser = false;
      usingHtmlAudio = false;
      destroyHls();
      stopSynthLoop();
      stopProgressLoop();
      if (htmlAudio && !htmlAudio.paused) {
        try {
          htmlAudio.pause();
        } catch (_) {}
      }
      syncAmbientVolumes();
      stopVisualizer();
      saveState();
      render();
    }

    function handleStreamFailure(failedTrack, expectedGen) {
      if (expectedGen !== playbackGen || failedGen === expectedGen) return;
      failedGen = expectedGen;
      consecutiveStreamErrors += 1;
      const list = filterTracksByMood(getTracks(), state.mood);
      const pool = list.length ? list : getTracks();
      if (failedTrack && failedTrack.isCustom) {
        const maxSkips = Math.min(Math.max(pool.length - 1, 1), 8);
        if (pool.length > 1 && consecutiveStreamErrors <= maxSkips) {
          addStatusText = tr('Không phát được "' + failedTrack.title + '" — đang chuyển sang bài tiếp theo…');
          addStatusError = true;
          showLinkNotice(tr('Bỏ qua "' + failedTrack.title + '" — đang chuyển bài tiếp…'));
          render();
          window.setTimeout(function () {
            if (expectedGen !== playbackGen) return;
            stepTrack(1, true);
          }, 350);
          return;
        }
        addStatusText = tr('Không phát được "' + failedTrack.title + '" (nguồn âm thanh tạm lỗi hoặc hết hạn).');
        addStatusError = true;
        showLinkNotice(tr('Không phát được "' + failedTrack.title + '" — hãy thử bài khác hoặc kiểm tra kết nối.'));
      }
      isPlaying = false;
      stopProgressLoop();
      stopVisualizer();
      render();
    }

    function togglePlayback() {
      consecutiveStreamErrors = 0;
      if (isPlaying) {
        pausePlayback();
      } else {
        startPlayback();
      }
    }

    function selectTrack(trackId, autoPlay) {
      state.trackId = trackId;
      state.currentTime = 0;
      lastProgressPos = -1;
      lastProgressMoveAt = 0;
      stepIndex = 0;
      const track = getCurrentTrack();
      extractCoverTint(track);
      destroyHls();
      if (htmlAudio) {
        try {
          htmlAudio.pause();
          htmlAudio.removeAttribute('src');
        } catch (_) {}
      }
      saveState();
      if (autoPlay || isPlaying) {
        startPlayback();
      } else {
        render();
      }
    }

    function stepTrack(direction, autoPlay) {
      const pool = getTracks();
      if (!pool.length) {
        startPlayback();
        return;
      }
      if (direction > 0 && state.repeatMode === 'off' && !state.shuffle) {
        let curIdx = -1;
        for (let i = 0; i < pool.length; i++) {
          if (pool[i].id === state.trackId) {
            curIdx = i;
            break;
          }
        }
        if (curIdx === pool.length - 1) {
          fetchRecommendedAndPlay(getCurrentTrack());
          return;
        }
      }
      const nextIdx = getNextTrackIndexWithMode(pool, state.trackId, direction, {
        repeatMode: state.repeatMode,
        shuffle: state.shuffle,
        isAutoEnd: false
      });
      if (nextIdx >= 0 && pool[nextIdx]) {
        selectTrack(pool[nextIdx].id, autoPlay);
      }
    }

    function cycleRepeatMode() {
      const idx = VALID_REPEAT_MODES.indexOf(state.repeatMode);
      state.repeatMode = VALID_REPEAT_MODES[(idx + 1) % VALID_REPEAT_MODES.length];
      saveState();
      render();
      if (isPlaying) {
        prewarmNextTrack();
        maybePrefetchRecommendedTracks();
      }
    }

    function toggleShuffle() {
      state.shuffle = !state.shuffle;
      saveState();
      render();
      if (isPlaying) {
        prewarmNextTrack();
        maybePrefetchRecommendedTracks();
      }
    }

    function toggleAmbientOnly() {
      state.ambientOnly = !state.ambientOnly;
      syncMasterGain();
      syncAmbientVolumes();
      saveState();
      render();
      if (isPlaying) {
        prewarmNextTrack();
        maybePrefetchRecommendedTracks();
      }
    }

    function removeCustomTrack(trackId) {
      sessionBlobTracks = sessionBlobTracks.filter(function (t) { return t.id !== trackId; });
      state.customTracks = (state.customTracks || []).filter(function (t) { return t.id !== trackId; });
      if (state.trackId === trackId) {
        const remaining = getTracks();
        state.trackId = remaining[0] ? remaining[0].id : '';
        state.currentTime = 0;
        if (!remaining.length) {
          isPlaying = false;
          if (htmlAudio && !htmlAudio.paused) {
            try { htmlAudio.pause(); } catch (_) {}
          }
        }
      }
      saveState();
      render();
      if (isPlaying) {
        prewarmNextTrack();
        maybePrefetchRecommendedTracks();
      }
    }

    function clearCustomTracks() {
      for (let i = 0; i < sessionBlobTracks.length; i++) {
        const u = sessionBlobTracks[i] && sessionBlobTracks[i].audioUrl;
        if (u && u.indexOf('blob:') === 0 && typeof URL !== 'undefined' && typeof URL.revokeObjectURL === 'function') {
          try { URL.revokeObjectURL(u); } catch (_) {}
        }
      }
      sessionBlobTracks = [];
      state.customTracks = [];
      state.trackId = '';
      state.currentTime = 0;
      isPlaying = false;
      autoplayBlocked = false;
      if (htmlAudio) {
        try {
          htmlAudio.pause();
          htmlAudio.removeAttribute('src');
          htmlAudio.load();
        } catch (_) {}
      }
      saveState();
      render();
    }

    function resolveAndAddMusic(rawQuery) {
      const query = String(rawQuery || '').trim();
      if (!query || addBusy) return;
      addBusy = true;
      addStatusText = tr('Đang tìm & tải luồng nhạc…');
      addStatusError = false;
      render();

      const params = typeof window.location !== 'undefined' ? new URLSearchParams(window.location.search || '') : null;
      const tok = params ? params.get('token') : '';
      const endpoint = tok ? '/api/study/resolve?token=' + encodeURIComponent(tok) : '/api/study/resolve';

      const ctrl = typeof AbortController === 'function' ? new AbortController() : null;
      const reqTimer = ctrl ? setTimeout(function () { ctrl.abort(); }, 38000) : null;

      fetch(endpoint, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query }),
        signal: ctrl ? ctrl.signal : undefined
      })
        .then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (d) { return { ok: r.ok, status: r.status, data: d }; });
        })
        .then(function (res) {
          if (!res.ok || !res.data || (!res.data.track && !Array.isArray(res.data.tracks))) {
            const fallbackMsg = res.status === 403
              ? tr('Phiên đăng nhập đã hết hạn hoặc trình duyệt chặn cookie. Hãy dùng /db mở lại bằng Chrome/Edge/Safari.')
              : tr('Không tìm thấy bài hát từ nguồn này.');
            throw new Error((res.data && res.data.error) || fallbackMsg);
          }
          const incomingRaw = Array.isArray(res.data.tracks) && res.data.tracks.length
            ? res.data.tracks
            : [res.data.track];
          const incoming = incomingRaw.map(sanitizeCustomTrack).filter(Boolean);
          if (!incoming.length) throw new Error(tr('Dữ liệu bài hát không hợp lệ.'));
          const wasAlreadyPlaying = isPlaying && !state.ambientOnly;
          const existing = Array.isArray(state.customTracks) ? state.customTracks : [];
          const existingIds = Object.create(null);
          for (let i = 0; i < existing.length; i++) existingIds[existing[i].id] = true;
          const uniqueIncoming = incoming.filter(function (t) { return !existingIds[t.id]; });

          if (wasAlreadyPlaying) {
            // Keep current track playing uninterrupted; append new tracks to the queue
            state.customTracks = existing.concat(uniqueIncoming).slice(-MAX_CUSTOM_TRACKS);
            addInputValue = '';
            addStatusText = tr('Đã thêm ' + incoming.length + ' bài vào cuối danh sách (đang giữ bài hiện tại).');
            addStatusError = false;
            saveState();
            prewarmNextTrack();
          } else {
            const incomingIds = Object.create(null);
            for (let i = 0; i < incoming.length; i++) incomingIds[incoming[i].id] = true;
            state.customTracks = incoming.concat(
              existing.filter(function (t) { return !incomingIds[t.id]; })
            ).slice(0, MAX_CUSTOM_TRACKS);
            addInputValue = '';
            addStatusText = incoming.length > 1
              ? tr('Đã nạp ' + incoming.length + ' bài từ ' + (res.data.playlistName || 'Playlist') + '!')
              : '';
            addStatusError = false;
            addPanelOpen = false;
            if (state.ambientOnly) state.ambientOnly = false;
            selectTrack(incoming[0].id, true);
          }
        })
        .catch(function (err) {
          if (err && err.name === 'AbortError') {
            addStatusText = tr('Hết thời gian chờ khi lấy nhạc. Hãy thử lại hoặc đổi link khác.');
          } else {
            addStatusText = (err && err.message) || tr('Không thể thêm bài hát.');
          }
          addStatusError = true;
        })
        .finally(function () {
          if (reqTimer) clearTimeout(reqTimer);
          addBusy = false;
          render();
        });
    }

    function addLocalAudioFile(file) {
      if (!file || typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') return;
      const objUrl = URL.createObjectURL(file);
      const cleanName = String(file.name || 'Local Audio').replace(/\.[a-zA-Z0-9]+$/, '').slice(0, 120);
      const track = {
        id: 'local-' + Date.now(),
        title: cleanName || 'Local Audio',
        artist: tr('Tệp trên máy'),
        cover: '',
        audioUrl: objUrl,
        sourceUrl: '',
        license: 'Local',
        credit: file.name || 'Local Audio',
        mood: 'custom',
        duration: 180,
        fallbackColor: '#1d3557',
        isCustom: true
      };
      const wasAlreadyPlaying = isPlaying && !state.ambientOnly;
      if (wasAlreadyPlaying) {
        sessionBlobTracks = sessionBlobTracks.concat([track]).slice(-30);
        addStatusText = tr('Đã thêm "' + track.title + '" vào danh sách phát.');
        addStatusError = false;
        render();
      } else {
        sessionBlobTracks = [track].concat(sessionBlobTracks).slice(0, 30);
        addPanelOpen = false;
        addStatusText = '';
        addStatusError = false;
        if (state.ambientOnly) state.ambientOnly = false;
        selectTrack(track.id, true);
      }
    }

    function setViewState(nextState) {
      if (VALID_STATES.indexOf(nextState) === -1) return;
      state.viewState = nextState;
      saveState();
      render();
      scheduleVisualizer();
    }

    function setScene(sceneId, emitEvent) {
      if (!sceneId) return;
      state.sceneId = sceneId;
      saveState();
      render();
      if (emitEvent !== false) {
        window.dispatchEvent(new CustomEvent('xyallia-study-scene', { detail: { sceneId: sceneId } }));
        try {
          const shellFrame = document.getElementById('xyAppFrame');
          if (shellFrame && shellFrame.contentWindow) {
            shellFrame.contentWindow.dispatchEvent(new CustomEvent('xyallia-study-scene', { detail: { sceneId: sceneId, fromShell: true } }));
          }
        } catch (_) {}
      }
    }

    function setLowGpu(lowGpu, emitEvent) {
      state.lowGpu = Boolean(lowGpu);
      saveState();
      render();
      if (emitEvent !== false) {
        window.dispatchEvent(new CustomEvent('xyallia-study-lowgpu', { detail: { lowGpu: state.lowGpu } }));
        try {
          const shellFrame = document.getElementById('xyAppFrame');
          if (shellFrame && shellFrame.contentWindow) {
            shellFrame.contentWindow.dispatchEvent(new CustomEvent('xyallia-study-lowgpu', { detail: { lowGpu: state.lowGpu, fromShell: true } }));
          }
        } catch (_) {}
      }
    }

    function stopVisualizer() {
      if (vizRafId) {
        const rafOwner = vizRafWin || window;
        try { rafOwner.cancelAnimationFrame(vizRafId); } catch (_) {}
        vizRafId = 0;
        vizRafWin = null;
      }
    }

    function getActivePlayerRoots() {
      const roots = [rootEl];
      if (pipRootEl && pipWindow && !pipWindow.closed) {
        roots.push(pipRootEl);
      }
      return roots;
    }

    function drawVisualizerToCanvas(canvas, ownerRoot, nowTs) {
      if (!canvas) return;
      const ctx2d = canvas.getContext('2d');
      if (!ctx2d) return;
      const rect = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : null;
      const w = Math.max(160, Math.round((rect && rect.width) || canvas.clientWidth || 360));
      const h = Math.max(20, Math.round((rect && rect.height) || canvas.clientHeight || 24));
      const dpr = Math.min((ownerRoot === pipRootEl && pipWindow ? pipWindow.devicePixelRatio : window.devicePixelRatio) || 1, 2);
      const targetW = Math.round(w * dpr);
      const targetH = Math.round(h * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      ctx2d.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx2d.clearRect(0, 0, w, h);

      const bars = 44;
      const gap = 4.5;
      const barW = Math.max(2.6, (w - gap * (bars - 1)) / bars);
      const radius = barW / 2;
      const inkColor = getComputedStyle(ownerRoot).getPropertyValue('--player-ink').trim() || '#ffffff';
      ctx2d.fillStyle = inkColor;

      const mid = (bars - 1) / 2;
      for (let i = 0; i < bars; i++) {
        let barH = 3.5;
        if (isPlaying && !isReducedMotion()) {
          const bin = analyserData ? analyserData[Math.floor((i / bars) * analyserData.length)] / 255 : 0;
          const env = 0.52 + 0.48 * Math.cos(((i - mid) / mid) * Math.PI * 0.62);
          const waveA = (Math.sin(nowTs * 0.0055 + i * 0.58) + 1) * 0.5;
          const waveB = (Math.sin(nowTs * 0.009 - i * 0.95) + 1) * 0.5;
          const synthetic = (waveA * 0.55 + waveB * 0.45) * env;
          const level = clamp(Math.max(bin * 0.95, synthetic * 0.88), 0.14, 1);
          barH = Math.max(4, level * (h - 4));
          ctx2d.globalAlpha = 0.9;
        } else {
          ctx2d.globalAlpha = 0.34;
        }
        const x = i * (barW + gap);
        const y = h - barH - 1;
        if (typeof ctx2d.roundRect === 'function') {
          ctx2d.beginPath();
          ctx2d.roundRect(x, y, barW, barH, radius);
          ctx2d.fill();
        } else {
          ctx2d.fillRect(x, y, barW, barH);
        }
      }
      ctx2d.globalAlpha = 1;
    }

    function drawVisualizerFrame(nowTs) {
      const hasPip = Boolean(pipRootEl && pipWindow && !pipWindow.closed);
      const allHidden = document.hidden && (!hasPip || (pipWindow.document && pipWindow.document.hidden));
      const gate = shouldAnimateFrame(lastVizTs, nowTs, {
        lowGpu: state.lowGpu,
        hidden: allHidden,
        reducedMotion: isReducedMotion()
      });

      if (gate.render || lastVizTs === null) {
        lastVizTs = nowTs;
        if (analyser && analyserData && isPlaying && audioCtx && audioCtx.state === 'running') {
          analyser.getByteFrequencyData(analyserData);
        }
        if (state.viewState !== 'pill') {
          drawVisualizerToCanvas(rootEl.querySelector('.xy-sp-viz'), rootEl, nowTs);
        }
        if (hasPip) {
          drawVisualizerToCanvas(pipRootEl.querySelector('.xy-sp-viz'), pipRootEl, nowTs);
        }
      }

      if (!allHidden && !isReducedMotion() && isPlaying && (state.viewState !== 'pill' || hasPip)) {
        const rafOwner = (hasPip && document.hidden) ? pipWindow : window;
        vizRafWin = rafOwner;
        vizRafId = rafOwner.requestAnimationFrame(drawVisualizerFrame);
      } else {
        vizRafId = 0;
        vizRafWin = null;
      }
    }

    function scheduleVisualizer() {
      stopVisualizer();
      const hasPip = Boolean(pipRootEl && pipWindow && !pipWindow.closed);
      if (state.viewState === 'pill' && !hasPip) return;
      lastVizTs = null;
      drawVisualizerFrame(window.performance ? performance.now() : Date.now());
    }

    function updateProgressUi() {
      const track = getCurrentTrack();
      const dur = getTrackDuration(track);
      const cur = clamp(state.currentTime, 0, dur);
      const pct = dur > 0 ? clamp((cur / dur) * 100, 0, 100) : 0;
      const roots = getActivePlayerRoots();
      for (let i = 0; i < roots.length; i++) {
        const r = roots[i];
        const seekEl = r.querySelector('.xy-sp-seek');
        const fillEl = r.querySelector('.xy-sp-seek-fill');
        const thumbEl = r.querySelector('.xy-sp-seek-thumb');
        const curEl = r.querySelector('.xy-sp-time-cur');
        const durEl = r.querySelector('.xy-sp-time-dur');
        const diFillEl = r.querySelector('.xy-di-progress-fill');
        if (seekEl) {
          seekEl.max = String(dur);
          seekEl.value = String(cur);
        }
        if (fillEl) fillEl.style.width = pct.toFixed(2) + '%';
        if (thumbEl) thumbEl.style.left = pct.toFixed(2) + '%';
        if (diFillEl) diFillEl.style.width = pct.toFixed(2) + '%';
        if (curEl) curEl.textContent = formatTime(state.currentTime);
        if (durEl) durEl.textContent = formatTime(dur);
      }
      syncLyricsHighlight(false);
      syncMediaSessionPosition(cur, dur);
    }

    function parseLrcLines(lrcText) {
      if (!lrcText || typeof lrcText !== 'string') return [];
      const rows = lrcText.split(/\r?\n/);
      const out = [];
      const timeTagRe = /\[(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?\]/g;
      for (let i = 0; i < rows.length; i++) {
        const line = rows[i];
        const times = [];
        let m;
        timeTagRe.lastIndex = 0;
        while ((m = timeTagRe.exec(line)) !== null) {
          const min = parseInt(m[1], 10) || 0;
          const sec = parseInt(m[2], 10) || 0;
          const fracStr = m[3] || '0';
          const frac = fracStr.length === 3 ? parseInt(fracStr, 10) / 1000 : parseInt(fracStr, 10) / 100;
          times.push(min * 60 + sec + frac);
        }
        if (!times.length) continue;
        const text = line.replace(/\[(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?\]/g, '').trim();
        if (!text) continue;
        for (let j = 0; j < times.length; j++) {
          out.push({ time: times[j], text: text });
        }
      }
      out.sort(function (a, b) { return a.time - b.time; });
      return out;
    }

    function fetchTrackLyrics(track) {
      if (!track || !track.id || track.isEmpty || state.ambientOnly) return;
      if (Object.prototype.hasOwnProperty.call(lyricsCache, track.id)) return;
      if (lyricsLoadingId === track.id) return;
      lyricsLoadingId = track.id;

      const params = typeof window.location !== 'undefined' ? new URLSearchParams(window.location.search || '') : null;
      const tok = params ? params.get('token') : '';
      const dur = getTrackDuration(track);
      let url = '/api/study/lyrics?title=' + encodeURIComponent(track.title || '') +
        '&artist=' + encodeURIComponent(track.artist || '') +
        '&duration=' + encodeURIComponent(String(dur || 0));
      if (track.sourceUrl) url += '&sourceUrl=' + encodeURIComponent(track.sourceUrl);
      if (tok) url += '&token=' + encodeURIComponent(tok);

      fetch(url, { credentials: 'same-origin' })
        .then(function (r) { return r.json().catch(function () { return {}; }); })
        .then(function (data) {
          const synced = data && data.syncedLyrics ? parseLrcLines(data.syncedLyrics) : [];
          const plain = data && data.plainLyrics ? String(data.plainLyrics).trim() : '';
          lyricsCache[track.id] = {
            found: Boolean(synced.length || plain),
            synced: synced,
            plain: plain
          };
        })
        .catch(function () {
          lyricsCache[track.id] = { found: false, synced: [], plain: '' };
        })
        .finally(function () {
          if (lyricsLoadingId === track.id) lyricsLoadingId = '';
          lastActiveLyricIdx = -1;
          render();
        });
    }

    function syncLyricsHighlight(forceScroll) {
      const hasPip = Boolean(pipRootEl && pipWindow && !pipWindow.closed);
      if (state.viewState === 'pill' && !hasPip) return;
      const track = getCurrentTrack();
      const entry = track && lyricsCache[track.id];
      if (!entry || !entry.synced || !entry.synced.length) return;

      const curSec = Number(state.currentTime) || 0;
      const lines = entry.synced;
      let activeIdx = -1;
      for (let i = 0; i < lines.length; i++) {
        if (lines[i].time <= curSec + 0.15) {
          activeIdx = i;
        } else {
          break;
        }
      }
      if (!forceScroll && activeIdx === lastActiveLyricIdx) return;
      lastActiveLyricIdx = activeIdx;

      const roots = getActivePlayerRoots();
      for (let r = 0; r < roots.length; r++) {
        if (roots[r] === rootEl && state.viewState === 'pill') continue;
        const bodyEl = roots[r].querySelector('.xy-sp-lyrics-body[data-synced="1"]');
        if (!bodyEl) continue;
        const nodes = bodyEl.querySelectorAll('.xy-sp-lyric-line');
        let activeNode = null;
        for (let i = 0; i < nodes.length; i++) {
          const isAct = i === activeIdx;
          nodes[i].classList.toggle('is-active', isAct);
          if (isAct) activeNode = nodes[i];
        }
        if (activeNode && (forceScroll || Date.now() > lyricsUserScrollUntil)) {
          const targetTop = Math.max(0, activeNode.offsetTop - (bodyEl.clientHeight * 0.42) + (activeNode.offsetHeight * 0.5));
          if (typeof bodyEl.scrollTo === 'function') {
            bodyEl.scrollTo({ top: targetTop, behavior: forceScroll ? 'auto' : 'smooth' });
          } else {
            bodyEl.scrollTop = targetTop;
          }
        }
      }
    }

    function elDoc(doc, tag, attrs, children) {
      const targetDoc = doc || document;
      const node = targetDoc.createElement(tag);
      if (attrs) {
        Object.keys(attrs).forEach(function (key) {
          const val = attrs[key];
          if (key === 'className') node.className = val;
          else if (key === 'textContent') node.textContent = val;
          else if (key === 'onclick') node.onclick = val;
          else if (key === 'oninput') node.oninput = val;
          else if (key === 'onchange') node.onchange = val;
          else if (key === 'onsubmit') node.onsubmit = val;
          else if (key === 'hidden') node.hidden = Boolean(val);
          else if (key === 'disabled') node.disabled = Boolean(val);
          else if (val !== null && val !== undefined) node.setAttribute(key, String(val));
        });
      }
      if (Array.isArray(children)) {
        for (let i = 0; i < children.length; i++) {
          if (children[i]) node.appendChild(children[i]);
        }
      }
      return node;
    }

    function el(tag, attrs, children) {
      return elDoc(document, tag, attrs, children);
    }

    function svgIconDoc(doc, markup, size) {
      const s = size || 18;
      const span = elDoc(doc, 'span', { className: 'xy-sp-ico', 'aria-hidden': 'true' });
      span.innerHTML =
        '<svg viewBox="0 0 24 24" width="' + s + '" height="' + s + '" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">' +
        markup +
        '</svg>';
      return span;
    }

    function svgIcon(markup, size) {
      return svgIconDoc(document, markup, size);
    }

    function repeatIconMarkup(mode) {
      if (mode === 'one') {
        return (
          '<path d="M17 2l4 4-4 4"/>' +
          '<path d="M3 11V9a4 4 0 0 1 4-4h14"/>' +
          '<path d="M7 22l-4-4 4-4"/>' +
          '<path d="M21 13v2a4 4 0 0 1-4 4H3"/>' +
          '<path d="M11 10h1v4" stroke-width="2.2"/>'
        );
      }
      if (mode === 'off') {
        return (
          '<path d="M17 2l4 4-4 4"/>' +
          '<path d="M3 11V9a4 4 0 0 1 4-4h14"/>' +
          '<path d="M7 22l-4-4 4-4"/>' +
          '<path d="M21 13v2a4 4 0 0 1-4 4H3"/>' +
          '<line x1="3" y1="3" x2="21" y2="21" stroke-width="2.3"/>'
        );
      }
      return (
        '<path d="M17 2l4 4-4 4"/>' +
        '<path d="M3 11V9a4 4 0 0 1 4-4h14"/>' +
        '<path d="M7 22l-4-4 4-4"/>' +
        '<path d="M21 13v2a4 4 0 0 1-4 4H3"/>'
      );
    }

    const ICONS = {
      volOn: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="currentColor" stroke="none"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
      volOff: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="currentColor" stroke="none"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/>',
      shuffle: '<polyline points="16 3 21 3 21 8"/><line x1="4" y1="20" x2="21" y2="3"/><polyline points="21 16 21 21 16 21"/><line x1="15" y1="15" x2="21" y2="21"/><line x1="4" y1="4" x2="9" y2="9"/>',
      prev: '<polygon points="19 20 9 12 19 4 19 20" fill="currentColor" stroke="none"/><rect x="5" y="4" width="2.5" height="16" rx="1" fill="currentColor" stroke="none"/>',
      next: '<polygon points="5 4 15 12 5 20 5 4" fill="currentColor" stroke="none"/><rect x="16.5" y="4" width="2.5" height="16" rx="1" fill="currentColor" stroke="none"/>',
      play: '<polygon points="7 4 20 12 7 20 7 4" fill="currentColor" stroke="none"/>',
      pause: '<rect x="6" y="4" width="4.2" height="16" rx="1.2" fill="currentColor" stroke="none"/><rect x="13.8" y="4" width="4.2" height="16" rx="1.2" fill="currentColor" stroke="none"/>',
      plus: '<line x1="12" y1="5" x2="12" y2="19" stroke-width="2.4"/><line x1="5" y1="12" x2="19" y2="12" stroke-width="2.4"/>',
      pip: '<rect x="3" y="4" width="18" height="15" rx="2.5"/><rect x="11" y="10" width="7.5" height="6" rx="1.2" fill="currentColor" stroke="none"/>',
      link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>'
    };

    function bindMediaSession() {
      if (mediaSessionBound || typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
      mediaSessionBound = true;
      const ms = navigator.mediaSession;
      const trySet = function (action, handler) {
        try { ms.setActionHandler(action, handler); } catch (_) {}
      };
      trySet('play', function () { if (!isPlaying) startPlayback(); });
      trySet('pause', function () { if (isPlaying) pausePlayback(); });
      trySet('previoustrack', function () { stepTrack(-1, true); });
      trySet('nexttrack', function () { stepTrack(1, true); });
      trySet('seekto', function (details) {
        if (details && typeof details.seekTime === 'number') seekToTime(details.seekTime);
      });
      trySet('seekbackward', function (details) {
        seekToTime(state.currentTime - ((details && details.seekOffset) || 10));
      });
      trySet('seekforward', function (details) {
        seekToTime(state.currentTime + ((details && details.seekOffset) || 10));
      });
    }

    function syncMediaSession(track) {
      if (typeof navigator === 'undefined' || !('mediaSession' in navigator) || !track) return;
      bindMediaSession();
      const ms = navigator.mediaSession;
      const titleText = state.ambientOnly ? tr('Chỉ nghe âm thanh nền') : (track.title || 'Xyallia Music');
      const artistText = state.ambientOnly ? 'Xyallia Ambient' : (track.artist || 'Xyallia');
      const coverSrc = upgradeCoverUrl(track.cover) || '';
      const metaKey = titleText + '|' + artistText + '|' + coverSrc;
      if (metaKey !== lastMediaMetaKey && typeof window.MediaMetadata === 'function') {
        lastMediaMetaKey = metaKey;
        try {
          const artwork = coverSrc && !coverSrc.startsWith('data:image/svg+xml')
            ? [{ src: coverSrc, sizes: '256x256' }]
            : [];
          ms.metadata = new window.MediaMetadata({
            title: titleText,
            artist: artistText,
            album: track.credit || 'Xyallia Music',
            artwork: artwork
          });
        } catch (_) {}
      }
      try { ms.playbackState = isPlaying ? 'playing' : 'paused'; } catch (_) {}
    }

    function syncMediaSessionPosition(cur, dur) {
      if (typeof navigator === 'undefined' || !('mediaSession' in navigator)) return;
      const ms = navigator.mediaSession;
      if (typeof ms.setPositionState !== 'function') return;
      const now = Date.now();
      if (now - lastMediaPosSync < 950) return;
      lastMediaPosSync = now;
      const safeDur = Math.max(1, Number(dur) || 180);
      try {
        ms.setPositionState({
          duration: safeDur,
          playbackRate: 1,
          position: clamp(Number(cur) || 0, 0, safeDur)
        });
      } catch (_) {}
    }

    function buildExpandedPanel(targetDoc, opts) {
      const isPip = Boolean(opts && opts.isPip);
      const track = opts.track;
      const dur = opts.dur;
      const coverSrc = opts.coverSrc;
      const sourceLabel = opts.sourceLabel;
      const n = function (tag, attrs, children) { return elDoc(targetDoc, tag, attrs, children); };
      const ico = function (markup, size) { return svgIconDoc(targetDoc, markup, size); };

      const muteWarningPill = (state.muted || state.volume <= 0.005)
        ? n('button', {
            type: 'button',
            className: 'xy-sp-mute-pill',
            title: tr('Bấm để bật lại âm thanh'),
            textContent: '🔇 ' + tr('Đang tắt tiếng'),
            onclick: function () {
              state.muted = false;
              if (state.volume <= 0.005) state.volume = 0.75;
              syncMasterGain();
              saveState();
              render();
            }
          })
        : null;

      const addBtn = n('button', {
        type: 'button',
        className: 'xy-sp-btn xy-di-add-inline' + (addPanelOpen ? ' is-active' : ''),
        'aria-label': tr(addPanelOpen ? 'Đóng khung thêm nhạc' : 'Dán link nhạc hoặc tìm bài hát'),
        title: tr('Dán link Spotify, SoundCloud, YouTube, MP3'),
        onclick: function () {
          addPanelOpen = !addPanelOpen;
          addStatusText = '';
          addStatusError = false;
          render();
        }
      }, [ico(ICONS.plus, 13)]);

      const topBtns = [
        n('button', {
          type: 'button',
          className: 'xy-sp-btn' + (pipWindow && !pipWindow.closed ? ' is-active' : ''),
          'aria-label': tr(isPip ? 'Đóng cửa sổ nổi PiP' : 'Ghim nổi trên mọi web khác (Picture-in-Picture)'),
          title: tr(isPip ? 'Đóng cửa sổ nổi PiP' : 'Ghim nổi trên mọi web khác (PiP)'),
          onclick: toggleDocumentPip
        }, [ico(ICONS.pip, 14)])
      ];
      if (!isPip) {
        topBtns.push(
          n('button', {
            type: 'button',
            className: 'xy-sp-btn' + (state.viewState === 'drawer' ? ' is-active' : ''),
            'aria-label': tr(state.viewState === 'drawer' ? 'Thu về thẻ gọn' : 'Mở ngăn chọn bài & Mixer'),
            title: tr(state.viewState === 'drawer' ? 'Thu về thẻ gọn' : 'Mở ngăn chọn bài & Mixer'),
            textContent: state.viewState === 'drawer' ? '▾' : '☰',
            onclick: function () { setViewState(state.viewState === 'drawer' ? 'card' : 'drawer'); }
          }),
          n('button', {
            type: 'button',
            className: 'xy-sp-btn',
            'aria-label': tr('Thu gọn trình phát'),
            title: tr('Thu gọn trình phát'),
            textContent: '—',
            onclick: function () { setViewState('pill'); }
          })
        );
      }

      const diHeadRow = n('div', { className: 'xy-di-head-row' }, [
        n('div', { className: 'xy-di-track-head' }, [
          n('div', { className: 'xy-di-title-line' }, [
            n('div', { className: 'xy-sp-title', textContent: state.ambientOnly ? tr('Chỉ âm thanh môi trường') : track.title }),
            n('span', { className: 'xy-sp-source-badge', textContent: sourceLabel }),
            muteWarningPill
          ]),
          n('div', { className: 'xy-di-artist-line' }, [
            n('div', { className: 'xy-sp-artist', textContent: state.ambientOnly ? tr('Nhạc nền đang tắt riêng') : track.artist }),
            addBtn
          ])
        ]),
        n('div', { className: 'xy-sp-top-btns' }, topBtns)
      ]);

      const repeatLabels = {
        off: tr('Tự đề xuất cùng thể loại khi hết list'),
        all: tr('Lặp lại: Toàn bộ danh sách'),
        one: tr('Lặp lại: 1 bài hiện tại')
      };

      const volPctEl = n('span', {
        className: 'xy-sp-vol-pct',
        textContent: Math.round((state.muted ? 0 : state.volume) * 100) + '%'
      });
      const volSlider = n('input', {
        type: 'range',
        className: 'xy-sp-range',
        min: 0,
        max: 1,
        step: 0.02,
        value: state.muted ? 0 : state.volume,
        'aria-label': tr('Âm lượng nhạc nền'),
        oninput: function (e) {
          state.volume = clamp(Number(e.target.value), 0, 1);
          if (state.volume > 0 && state.muted) state.muted = false;
          volPctEl.textContent = Math.round(state.volume * 100) + '%';
          syncMasterGain();
          saveState();
        }
      });
      const volBar = n('div', { className: 'xy-sp-vol-bar', hidden: !volBarOpen }, [
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn',
          'aria-label': tr(state.muted ? 'Bật tiếng' : 'Tắt tiếng'),
          title: tr(state.muted ? 'Bật tiếng' : 'Tắt tiếng'),
          onclick: function () {
            state.muted = !state.muted;
            syncMasterGain();
            saveState();
            render();
          }
        }, [ico(state.muted || state.volume === 0 ? ICONS.volOff : ICONS.volOn, 15)]),
        volSlider,
        volPctEl
      ]);

      const heroControls = n('div', { className: 'xy-sp-hero-controls' }, [
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn' + (volBarOpen ? ' is-accent' : ''),
          'aria-label': tr('Điều chỉnh âm lượng'),
          title: tr('Điều chỉnh âm lượng'),
          onclick: function () {
            volBarOpen = !volBarOpen;
            render();
          }
        }, [ico(state.muted || state.volume === 0 ? ICONS.volOff : ICONS.volOn, 16)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn' + (state.shuffle ? ' is-accent' : ''),
          'aria-label': tr(state.shuffle ? 'Tắt trộn bài' : 'Bật trộn bài'),
          title: tr(state.shuffle ? 'Trộn bài: Bật' : 'Trộn bài: Tắt'),
          onclick: toggleShuffle
        }, [ico(ICONS.shuffle, 16)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn',
          'aria-label': tr('Bài trước'),
          title: tr('Bài trước'),
          onclick: function () { stepTrack(-1, isPlaying); }
        }, [ico(ICONS.prev, 17)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-play-btn',
          'aria-label': tr(isPlaying ? 'Tạm dừng' : 'Phát nhạc'),
          title: tr(isPlaying ? 'Tạm dừng' : 'Phát nhạc'),
          onclick: togglePlayback
        }, [ico(isPlaying ? ICONS.pause : ICONS.play, 18)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn',
          'aria-label': tr('Bài tiếp theo'),
          title: tr('Bài tiếp theo'),
          onclick: function () { stepTrack(1, isPlaying); }
        }, [ico(ICONS.next, 17)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn' + (state.repeatMode !== 'off' ? ' is-accent' : ''),
          'aria-label': repeatLabels[state.repeatMode] || repeatLabels.off,
          title: repeatLabels[state.repeatMode] || repeatLabels.off,
          onclick: cycleRepeatMode
        }, [ico(repeatIconMarkup(state.repeatMode), 16)]),
        n('button', {
          type: 'button',
          className: 'xy-sp-icon-btn',
          'aria-label': tr('Lấy link bài hát hiện tại'),
          title: tr('Sao chép link bài hát'),
          onclick: function () { copyCurrentTrackLink(track); }
        }, [ico(ICONS.link, 15)])
      ]);

      const viz = n('canvas', { className: 'xy-sp-viz', width: 360, height: 24, 'aria-hidden': 'true' });
      const vizStrip = n('div', { className: 'xy-sp-viz-strip' }, [viz]);

      const seekPct = dur > 0 ? clamp((clamp(state.currentTime, 0, dur) / dur) * 100, 0, 100) : 0;
      const seekFill = n('div', { className: 'xy-sp-seek-fill' });
      seekFill.style.width = seekPct.toFixed(2) + '%';
      const seekThumb = n('div', { className: 'xy-sp-seek-thumb' });
      seekThumb.style.left = seekPct.toFixed(2) + '%';
      const seekTrack = n('div', { className: 'xy-sp-seek-track' }, [seekFill, seekThumb]);

      const seekInput = n('input', {
        type: 'range',
        className: 'xy-sp-range xy-sp-seek',
        min: 0,
        max: dur,
        step: 1,
        value: clamp(state.currentTime, 0, dur),
        'aria-label': tr('Tua thời gian bài nhạc'),
        oninput: function (e) {
          seekToTime(Number(e.target.value));
        }
      });

      const seekWrap = n('div', { className: 'xy-sp-seek-wrap' }, [seekTrack, seekInput]);

      const diProgressRow = n('div', { className: 'xy-di-progress-row' }, [
        n('span', { className: 'xy-sp-time-cur', textContent: formatTime(state.currentTime) }),
        seekWrap,
        n('span', { className: 'xy-sp-time-dur', textContent: formatTime(dur) })
      ]);

      const artStage = n('div', { className: 'xy-sp-hero' }, [
        n('img', { className: 'xy-sp-hero-blur', src: coverSrc, alt: '', 'aria-hidden': 'true' }),
        n('img', { className: 'xy-sp-hero-bg', src: coverSrc, alt: track.title })
      ]);
      const artCol = n('div', { className: 'xy-di-art-col' }, [artStage]);

      if (lastLyricsTrackId !== track.id) {
        lastLyricsTrackId = track.id;
        lastActiveLyricIdx = -1;
        fetchTrackLyrics(track);
      }
      const lyrEntry = lyricsCache[track.id];
      const lyrBody = n('div', {
        className: 'xy-sp-lyrics-body',
        'data-synced': lyrEntry && lyrEntry.synced && lyrEntry.synced.length ? '1' : '0'
      });
      lyrBody.addEventListener('wheel', function () {
        lyricsUserScrollUntil = Date.now() + 3500;
      }, { passive: true });
      lyrBody.addEventListener('touchstart', function () {
        lyricsUserScrollUntil = Date.now() + 3500;
      }, { passive: true });

      if (!lyrEntry && lyricsLoadingId === track.id) {
        lyrBody.appendChild(n('div', { className: 'xy-sp-lyrics-empty', textContent: tr('Đang tìm lời bài hát…') }));
      } else if (!lyrEntry || !lyrEntry.found) {
        lyrBody.appendChild(n('div', { className: 'xy-sp-lyrics-empty', textContent: '♪ ' + tr('Nhạc không lời / Chưa có lyric đồng bộ') }));
      } else if (lyrEntry.synced && lyrEntry.synced.length) {
        for (let i = 0; i < lyrEntry.synced.length; i++) {
          const lineObj = lyrEntry.synced[i];
          lyrBody.appendChild(n('button', {
            type: 'button',
            className: 'xy-sp-lyric-line',
            textContent: lineObj.text,
            onclick: function () {
              lyricsUserScrollUntil = 0;
              seekToTime(Math.max(0, lineObj.time));
            }
          }));
        }
      } else if (lyrEntry.plain) {
        lyrBody.appendChild(n('div', { className: 'xy-sp-lyric-plain', textContent: lyrEntry.plain }));
      }
      const lyricsInline = n('div', { className: 'xy-di-lyrics-inline' }, [lyrBody]);

      const bottomDock = n('div', { className: 'xy-di-bottom-dock' }, [
        vizStrip,
        volBar,
        heroControls,
        diProgressRow
      ]);

      const rightCol = n('div', { className: 'xy-di-right-col' }, [
        diHeadRow,
        lyricsInline,
        bottomDock
      ]);

      const diExpanded = n('div', { className: 'xy-di-expanded' }, [artCol, rightCol]);
      const panelChildren = [diExpanded];
      if (linkNoticeText) {
        panelChildren.push(n('div', { className: 'xy-di-link-toast', textContent: linkNoticeText }));
      }

      if (addPanelOpen) {
        const fileInput = n('input', {
          type: 'file',
          accept: 'audio/*',
          hidden: true,
          onchange: function (e) {
            const f = e.target && e.target.files && e.target.files[0];
            if (f) addLocalAudioFile(f);
          }
        });
        const queryInput = n('input', {
          type: 'text',
          className: 'xy-sp-add-input',
          value: addInputValue,
          placeholder: tr('Dán link Spotify, SoundCloud, YouTube, MP3 hoặc sc: tên bài...'),
          'aria-label': tr('Link hoặc tên bài hát'),
          disabled: addBusy,
          oninput: function (e) {
            addInputValue = e.target.value;
          }
        });
        const addForm = n('form', {
          className: 'xy-sp-add-form',
          onsubmit: function (e) {
            e.preventDefault();
            resolveAndAddMusic(addInputValue);
          }
        }, [
          queryInput,
          n('button', {
            type: 'submit',
            className: 'xy-sp-btn is-primary',
            disabled: addBusy,
            textContent: addBusy ? '…' : tr('Phát')
          })
        ]);

        const addActions = n('div', { className: 'xy-sp-add-actions' }, [
          n('span', { className: 'xy-sp-add-hint', textContent: tr('Hỗ trợ Spotify, SoundCloud (bài/sets), YouTube, MP3') }),
          n('button', {
            type: 'button',
            className: 'xy-sp-btn',
            style: 'font-size:11.5px;padding:4px 8px',
            textContent: tr('Tải file MP3'),
            onclick: function () {
              if (typeof fileInput.click === 'function') fileInput.click();
            }
          }),
          fileInput
        ]);

        const addBoxChildren = [addForm, addActions];
        if (addStatusText) {
          addBoxChildren.push(n('div', {
            className: 'xy-sp-add-status' + (addStatusError ? ' is-error' : ''),
            textContent: addStatusText
          }));
        }
        panelChildren.push(n('div', { className: 'xy-sp-add-box' }, addBoxChildren));
      }

      if (autoplayBlocked) {
        panelChildren.push(n('div', {
          className: 'xy-sp-resume-note',
          textContent: tr('Trình duyệt tạm giữ tự phát khi chuyển trang — nhấn ▶ để tiếp tục.')
        }));
      }

      return { diHeadRow: diHeadRow, panelChildren: panelChildren };
    }

    function syncPipUi() {
      if (!pipWindow || pipWindow.closed || !pipRootEl) return;
      const doc = pipWindow.document;
      const track = getCurrentTrack();
      const dur = getTrackDuration(track);
      const coverSrc = upgradeCoverUrl(track.cover) || createSvgFallbackCover(track.fallbackColor);
      const sourceLabel = state.ambientOnly
        ? 'Ambient'
        : track.isCustom
          ? (track.license === 'Local'
              ? 'MP3'
              : (track.license === 'Spotify' ? 'Spotify' : (track.license === 'SoundCloud' ? 'SoundCloud' : 'Link')))
          : 'Synth';

      pipRootEl.setAttribute('data-state', 'card');
      pipRootEl.classList.toggle('is-playing', isPlaying);
      pipRootEl.classList.toggle('is-low-gpu', state.lowGpu || isReducedMotion());
      pipRootEl.classList.toggle('is-narrow', (pipWindow.innerWidth || 616) < 430);
      pipRootEl.classList.toggle('is-tall', (pipWindow.innerHeight || 214) >= 310);
      applyThemeColorsTo(pipRootEl, currentThemeColors);

      const built = buildExpandedPanel(doc, {
        isPip: true,
        track: track,
        dur: dur,
        coverSrc: coverSrc,
        sourceLabel: sourceLabel
      });
      const scrollWrap = elDoc(doc, 'div', { className: 'xy-sp-scroll' }, [
        elDoc(doc, 'div', { className: 'xy-sp-panel' }, built.panelChildren)
      ]);
      pipRootEl.replaceChildren(scrollWrap);
      lastActiveLyricIdx = -1;
      syncLyricsHighlight(true);
    }

    function toggleDocumentPip() {
      if (pipWindow && !pipWindow.closed) {
        try { pipWindow.close(); } catch (_) {}
        pipWindow = null;
        pipRootEl = null;
        render();
        return;
      }
      if (!window.documentPictureInPicture || typeof window.documentPictureInPicture.requestWindow !== 'function') {
        addStatusText = tr('Trình duyệt chưa hỗ trợ cửa sổ nổi PiP — hãy dùng Chrome/Edge bản mới để ghim đè lên web khác.');
        addStatusError = false;
        if (state.viewState === 'pill') state.viewState = 'card';
        render();
        return;
      }
      window.documentPictureInPicture.requestWindow({ width: 616, height: 214 })
        .then(function (win) {
          pipWindow = win;
          const doc = win.document;
          doc.title = 'Xyallia Music';
          try {
            const rootCs = getComputedStyle(document.documentElement);
            const appFont = rootCs.getPropertyValue('--app-font').trim();
            if (appFont) doc.documentElement.style.setProperty('--app-font', appFont);
            if (document.documentElement.dataset.theme) doc.documentElement.dataset.theme = document.documentElement.dataset.theme;
            if (document.documentElement.dataset.style) doc.documentElement.dataset.style = document.documentElement.dataset.style;
          } catch (_) {}

          let copiedCss = '';
          try {
            const sheets = document.styleSheets || [];
            for (let i = 0; i < sheets.length; i++) {
              const s = sheets[i];
              if (s && s.href && s.href.indexOf('study-player.css') !== -1 && s.cssRules) {
                const rules = [];
                for (let j = 0; j < s.cssRules.length; j++) {
                  rules.push(s.cssRules[j].cssText);
                }
                copiedCss = rules.join('\n');
                break;
              }
            }
          } catch (_) {}

          if (copiedCss) {
            const baseSt = doc.createElement('style');
            baseSt.textContent = copiedCss;
            doc.head.appendChild(baseSt);
          } else {
            const linkEl = doc.createElement('link');
            linkEl.rel = 'stylesheet';
            linkEl.href = new URL('/study-player.css?v=19', window.location.origin).href;
            doc.head.appendChild(linkEl);
          }

          const pipSt = doc.createElement('style');
          pipSt.textContent =
            'html,body{margin:0;width:100%;height:100%;background:#0b0d12;color:#fff;overflow:hidden;font-family:var(--app-font,\'Nunito\',system-ui,sans-serif)}' +
            'body{display:flex;align-items:stretch;justify-content:stretch}' +
            '.xy-study-player.xy-pip-player{position:static!important;transform:none!important;left:auto!important;top:auto!important;right:auto!important;bottom:auto!important;width:100%!important;height:100%!important;max-width:none!important;max-height:none!important;border-radius:0!important;border:0!important;box-shadow:none!important;display:flex!important;flex-direction:column}' +
            '.xy-study-player.xy-pip-player .xy-sp-scroll{flex:1;min-height:0;overflow-y:auto;padding:12px 14px!important;display:flex;flex-direction:column}' +
            '.xy-study-player.xy-pip-player .xy-sp-panel{margin:auto 0}' +
            '.xy-study-player.xy-pip-player .xy-di-head-row{cursor:default!important}';
          doc.head.appendChild(pipSt);

          pipRootEl = doc.createElement('aside');
          pipRootEl.className = 'xy-study-player xy-pip-player';
          pipRootEl.setAttribute('aria-label', tr('Mini Player nổi'));
          doc.body.appendChild(pipRootEl);

          win.addEventListener('resize', function () {
            if (!pipRootEl || !pipWindow || pipWindow.closed) return;
            pipRootEl.classList.toggle('is-narrow', (pipWindow.innerWidth || 616) < 430);
            pipRootEl.classList.toggle('is-tall', (pipWindow.innerHeight || 214) >= 310);
          });
          win.addEventListener('pagehide', function () {
            pipWindow = null;
            pipRootEl = null;
            render();
            scheduleVisualizer();
          });
          render();
          scheduleVisualizer();
        })
        .catch(function () {});
    }

    function render() {
      if (typeof activeInteractionCleanup === 'function') {
        activeInteractionCleanup();
      }
      rootEl.classList.remove('is-dragging', 'is-resizing');
      const track = getCurrentTrack();
      const dur = getTrackDuration(track);
      extractCoverTint(track);

      rootEl.setAttribute('data-state', state.viewState);
      rootEl.classList.toggle('is-playing', isPlaying);
      rootEl.classList.toggle('is-low-gpu', state.lowGpu || isReducedMotion());
      syncMediaSession(track);
      syncPipUi();

      const coverSrc = upgradeCoverUrl(track.cover) || createSvgFallbackCover(track.fallbackColor);

      function unsetStyleProp(elNode, prop) {
        if (!elNode || !elNode.style) return;
        if (typeof elNode.style.removeProperty === 'function') elNode.style.removeProperty(prop);
        else elNode.style[prop] = '';
      }

      function applyPlayerPosition() {
        if (state.posLeft === null || state.posTop === null) {
          unsetStyleProp(rootEl, 'left');
          unsetStyleProp(rootEl, 'top');
          unsetStyleProp(rootEl, 'right');
          unsetStyleProp(rootEl, 'bottom');
          unsetStyleProp(rootEl, 'transform');
          return;
        }
        const rect = rootEl.getBoundingClientRect();
        const w = rect.width || (state.viewState === 'pill' ? 338 : 344);
        const h = rect.height || (state.viewState === 'pill' ? 44 : 380);
        const maxLeft = Math.max(12, window.innerWidth - w - 12);
        const maxTop = Math.max(12, window.innerHeight - h - 12);
        const clampedLeft = Math.round(clamp(state.posLeft, 12, maxLeft));
        const clampedTop = Math.round(clamp(state.posTop, 12, maxTop));
        rootEl.style.left = clampedLeft + 'px';
        rootEl.style.top = clampedTop + 'px';
        rootEl.style.right = 'auto';
        rootEl.style.bottom = 'auto';
        rootEl.style.transform = 'none';
      }

      function bindMoveHandle(handleEl, isPillHandle) {
        if (!handleEl || (handleEl.dataset && handleEl.dataset.xyMoveBound === '1')) return;
        if (handleEl.dataset) handleEl.dataset.xyMoveBound = '1';
        let dragging = false;
        let moved = false;
        let startX = 0;
        let startY = 0;
        let origLeft = 0;
        let origTop = 0;
        let activePid = null;

        const detachWinListeners = function () {
          window.removeEventListener('pointerup', onWinPointerUp, true);
          window.removeEventListener('pointercancel', onWinPointerUp, true);
          window.removeEventListener('blur', onWinPointerUp);
        };

        const finishMove = function (ev) {
          if (!dragging) return;
          dragging = false;
          detachWinListeners();
          if (activeInteractionCleanup === finishMove) activeInteractionCleanup = null;
          if (activePid !== null) {
            try { handleEl.releasePointerCapture(activePid); } catch (_) {}
            activePid = null;
          }
          rootEl.classList.remove('is-dragging');
          if (moved) {
            saveState();
          } else if (state.viewState === 'pill' && ev && ev.target && typeof ev.target.closest === 'function' && ev.target.closest('.xy-di-meta')) {
            setViewState('card');
          }
        };

        function onWinPointerUp(ev) {
          finishMove(ev);
        }

        handleEl.addEventListener('pointerdown', function (ev) {
          if (ev.button !== 0 && ev.pointerType === 'mouse') return;
          if (handleEl === rootEl && state.viewState !== 'pill') return;
          if (ev.target && typeof ev.target.closest === 'function' && ev.target.closest('button, a, input, .xy-sp-rh')) return;
          if (typeof activeInteractionCleanup === 'function') activeInteractionCleanup();
          const rect = rootEl.getBoundingClientRect();
          startX = ev.clientX;
          startY = ev.clientY;
          origLeft = rect.left;
          origTop = rect.top;
          dragging = true;
          moved = false;
          activePid = ev.pointerId;
          activeInteractionCleanup = finishMove;
          window.addEventListener('pointerup', onWinPointerUp, true);
          window.addEventListener('pointercancel', onWinPointerUp, true);
          window.addEventListener('blur', onWinPointerUp);
          if (state.viewState !== 'pill') {
            rootEl.classList.add('is-dragging');
            try { handleEl.setPointerCapture(ev.pointerId); } catch (_) {}
          }
        });
        handleEl.addEventListener('pointermove', function (ev) {
          if (!dragging) return;
          if ((ev.pointerType === 'mouse' || !ev.pointerType) && typeof ev.buttons === 'number' && (ev.buttons & 1) === 0) {
            finishMove(ev);
            return;
          }
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!moved && Math.abs(dx) + Math.abs(dy) < 4) return;
          if (!moved) {
            moved = true;
            rootEl.classList.add('is-dragging');
            try { handleEl.setPointerCapture(ev.pointerId); } catch (_) {}
          }
          const rect = rootEl.getBoundingClientRect();
          const maxLeft = Math.max(12, window.innerWidth - rect.width - 12);
          const maxTop = Math.max(12, window.innerHeight - rect.height - 12);
          state.posLeft = Math.round(clamp(origLeft + dx, 12, maxLeft));
          state.posTop = Math.round(clamp(origTop + dy, 12, maxTop));
          state.islandPos = true;
          rootEl.style.left = state.posLeft + 'px';
          rootEl.style.top = state.posTop + 'px';
          rootEl.style.right = 'auto';
          rootEl.style.bottom = 'auto';
          rootEl.style.transform = 'none';
        });
        handleEl.addEventListener('pointerup', finishMove);
        handleEl.addEventListener('pointercancel', finishMove);
        handleEl.addEventListener('lostpointercapture', finishMove);
        handleEl.addEventListener('dblclick', function (ev) {
          if (handleEl === rootEl && state.viewState !== 'pill') return;
          if (ev.target && typeof ev.target.closest === 'function' && ev.target.closest('button, a, input, .xy-sp-rh')) return;
          state.posLeft = null;
          state.posTop = null;
          state.islandPos = false;
          applyPlayerPosition();
          saveState();
        });
      }

      if (state.viewState === 'pill') {
        unsetStyleProp(rootEl, '--player-w');
        unsetStyleProp(rootEl, '--player-h');
        unsetStyleProp(rootEl, '--player-hero-h');
        rootEl.classList.remove('is-narrow');
        rootEl.classList.remove('is-tall');
        const pct = dur > 0 ? clamp((clamp(state.currentTime, 0, dur) / dur) * 100, 0, 100) : 0;
        const coverImg = el('img', {
          className: 'xy-sp-pill-cover',
          src: coverSrc,
          alt: track.title
        });
        const diTitleText = state.ambientOnly ? tr('Chỉ nghe âm thanh nền') : track.title;
        const eq = el('span', { className: 'xy-eq-bars', 'aria-hidden': 'true' }, [
          el('span'), el('span'), el('span')
        ]);
        const diFill = el('div', { className: 'xy-di-progress-fill' });
        diFill.style.width = pct.toFixed(2) + '%';
        const diMeta = el('div', {
          className: 'xy-di-meta',
          title: track.title + ' — ' + track.artist + ' (' + tr('Bấm để mở rộng · Kéo để di chuyển · Nháy đúp về giữa') + ')'
        }, [
          el('div', { className: 'xy-di-title-row' }, [
            el('span', { className: 'xy-di-title', textContent: diTitleText }),
            eq
          ]),
          el('div', { className: 'xy-di-progress' }, [diFill])
        ]);
        const playBtn = el('button', {
          type: 'button',
          className: 'xy-sp-btn is-primary',
          'aria-label': tr(isPlaying ? 'Tạm dừng' : 'Phát nhạc'),
          title: autoplayBlocked ? tr('Nhấn để tiếp tục phát') : track.title + ' — ' + track.artist,
          textContent: isPlaying ? '❚❚' : '▶',
          onclick: togglePlayback
        });
        const pipBtn = el('button', {
          type: 'button',
          className: 'xy-sp-btn' + (pipWindow && !pipWindow.closed ? ' is-active' : ''),
          'aria-label': tr('Ghim nổi trên mọi web khác (Picture-in-Picture)'),
          title: tr('Ghim nổi trên mọi web khác (PiP)'),
          onclick: toggleDocumentPip
        }, [svgIcon(ICONS.pip, 14)]);
        const expandBtn = el('button', {
          type: 'button',
          className: 'xy-sp-btn',
          'aria-label': tr('Mở rộng Dynamic Island'),
          title: tr('Mở rộng Dynamic Island'),
          textContent: '▾',
          onclick: function () { setViewState('card'); }
        });
        const actions = el('div', { className: 'xy-sp-pill-actions' }, [playBtn, pipBtn, expandBtn]);
        rootEl.replaceChildren(coverImg, diMeta, actions);
        bindMoveHandle(rootEl, true);
        applyPlayerPosition();
        scheduleVisualizer();
        return;
      }

      // Expanded views (Card & Drawer): Spotify-inspired layout + Jockie (+) resolver
      const sourceLabel = state.ambientOnly
        ? 'Ambient'
        : track.isCustom
          ? (track.license === 'Local'
              ? 'MP3'
              : (track.license === 'Spotify' ? 'Spotify' : (track.license === 'SoundCloud' ? 'SoundCloud' : 'Link')))
          : 'Synth';

      const builtMain = buildExpandedPanel(document, {
        isPip: false,
        track: track,
        dur: dur,
        coverSrc: coverSrc,
        sourceLabel: sourceLabel
      });
      const diHeadRow = builtMain.diHeadRow;
      const panelChildren = builtMain.panelChildren;

      if (state.viewState === 'drawer') {
        const visibleTracks = getTracks();
        const trackList = el('div', { className: 'xy-sp-track-list' }, visibleTracks.length
          ? visibleTracks.map(function (t) {
              const isCurrent = t.id === track.id;
              const itemChildren = [
                el('img', { src: upgradeCoverUrl(t.cover) || createSvgFallbackCover(t.fallbackColor), alt: '' }),
                el('div', { className: 'xy-sp-track-info' }, [
                  el('div', { className: 'xy-sp-track-name', textContent: t.title }),
                  el('div', { className: 'xy-sp-track-sub', textContent: t.artist + ' · ' + formatTime(t.duration) })
                ])
              ];
              if (t.isCustom) {
                itemChildren.push(el('span', {
                  className: 'xy-sp-track-del',
                  role: 'button',
                  title: tr('Xóa bài này'),
                  textContent: '✕',
                  onclick: function (ev) {
                    if (ev && typeof ev.stopPropagation === 'function') ev.stopPropagation();
                    removeCustomTrack(t.id);
                  }
                }));
              }
              return el('button', {
                type: 'button',
                className: 'xy-sp-btn xy-sp-track-item' + (isCurrent ? ' is-active' : ''),
                onclick: function () {
                  if (state.ambientOnly) state.ambientOnly = false;
                  selectTrack(t.id, true);
                }
              }, itemChildren);
            })
          : [el('div', { className: 'xy-sp-empty-tracks', textContent: tr('Danh sách trống — bấm + ở trên để dán link SoundCloud, Spotify, YouTube hoặc tải file MP3.') })]);

        const queueTitleChildren = [el('span', { textContent: tr('Danh sách phát') })];
        if (visibleTracks.length) {
          queueTitleChildren.push(el('button', {
            type: 'button',
            className: 'xy-sp-btn xy-sp-queue-clear',
            title: tr('Xóa toàn bộ danh sách phát'),
            'aria-label': tr('Xóa toàn bộ danh sách phát'),
            textContent: '✕',
            onclick: clearCustomTracks
          }));
        }

        panelChildren.push(el('div', { className: 'xy-sp-section' }, [
          el('div', { className: 'xy-sp-section-title' }, queueTitleChildren),
          trackList
        ]));

        const currentScene = getScenes()[0] || {
          artist: 'MrBones03',
          sourceUrl: 'https://pixabay.com/videos/live-wallpaper-cozy-cabin-rainy-day-270983/'
        };
        const sceneCreditRow = el('div', { className: 'xy-sp-scene-credit' }, [
          el('span', { className: 'xy-sp-scene-author', textContent: tr('Tác giả') + ': ' + (currentScene.artist || 'MrBones03') }),
          el('span', { className: 'xy-sp-scene-dot', textContent: '·' }),
          el('a', {
            className: 'xy-sp-scene-link',
            href: currentScene.sourceUrl || 'https://pixabay.com/videos/live-wallpaper-cozy-cabin-rainy-day-270983/',
            target: '_blank',
            rel: 'noopener noreferrer',
            textContent: 'link'
          })
        ]);

        panelChildren.push(el('div', { className: 'xy-sp-section' }, [
          el('div', { className: 'xy-sp-section-title' }, [el('span', { textContent: tr('Không gian Study With Me') })]),
          sceneCreditRow
        ]));

        // Section 3: Scrollable Ambient Soundscape List (Thumb + Bold Title + Speaker + Slider + Heart)
        const allAmbients = getAmbients();
        const pinnedSet = new Set(Array.isArray(state.pinnedAmbients) ? state.pinnedAmbients : DEFAULT_PINNED_AMBIENTS);
        function togglePinAmbient(id) {
          const list = Array.isArray(state.pinnedAmbients) ? state.pinnedAmbients.slice() : DEFAULT_PINNED_AMBIENTS.slice();
          const idx = list.indexOf(id);
          if (idx === -1) {
            list.push(id);
          } else {
            list.splice(idx, 1);
          }
          state.pinnedAmbients = list;
          saveState();
          render();
        }
        function makeSpeakerIcon(isOn) {
          const paths = isOn
            ? '<path d="M11 5L6 9H2v6h4l5 4V5z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/>'
            : '<path d="M11 5L6 9H2v6h4l5 4V5z" fill="currentColor"/><path d="M22 9l-6 6M16 9l6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/>';
          const span = document.createElement('span');
          span.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">' + paths + '</svg>';
          return span.firstChild;
        }
        const sortedAmbients = allAmbients.slice().sort(function (a, b) {
          const aPin = pinnedSet.has(a.id) ? 0 : 1;
          const bPin = pinnedSet.has(b.id) ? 0 : 1;
          return aPin - bPin;
        });
        const ambientRows = sortedAmbients.map(function (amb) {
          const val = clamp(Number(state.ambients[amb.id]) || 0, 0, 1);
          const isOn = val > 0.005;
          const isPinned = pinnedSet.has(amb.id);
          const rowEl = el('div', { className: 'xy-sp-ambient-row' + (isOn ? ' is-active' : '') });
          const thumbEl = el('img', {
            className: 'xy-sp-ambient-thumb',
            src: amb.cover || createSvgFallbackCover('#1e293b'),
            alt: ''
          });
          const muteBtn = el('button', {
            type: 'button',
            className: 'xy-sp-ambient-mute' + (isOn ? ' is-on' : ''),
            title: tr(amb.title) + ' (' + Math.round(val * 100) + '%)',
            'aria-label': tr(amb.title)
          });
          muteBtn.appendChild(makeSpeakerIcon(isOn));
          const slider = el('input', {
            type: 'range',
            className: 'xy-sp-range',
            min: 0,
            max: 1,
            step: 0.05,
            value: val,
            'aria-label': tr(amb.title),
            oninput: function (e) {
              const nextV = clamp(Number(e.target.value), 0, 1);
              const nextOn = nextV > 0.005;
              state.ambients[amb.id] = nextV;
              rowEl.classList.toggle('is-active', nextOn);
              muteBtn.classList.toggle('is-on', nextOn);
              muteBtn.title = tr(amb.title) + ' (' + Math.round(nextV * 100) + '%)';
              muteBtn.replaceChildren(makeSpeakerIcon(nextOn));
              ensureAudioEngine();
              syncAmbientVolumes();
              saveState();
            }
          });
          muteBtn.onclick = function () {
            const cur = clamp(Number(state.ambients[amb.id]) || 0, 0, 1);
            const nextV = cur > 0.005 ? 0 : 0.4;
            const nextOn = nextV > 0.005;
            state.ambients[amb.id] = nextV;
            slider.value = nextV;
            rowEl.classList.toggle('is-active', nextOn);
            muteBtn.classList.toggle('is-on', nextOn);
            muteBtn.title = tr(amb.title) + ' (' + Math.round(nextV * 100) + '%)';
            muteBtn.replaceChildren(makeSpeakerIcon(nextOn));
            ensureAudioEngine();
            syncAmbientVolumes();
            saveState();
          };
          const heartBtn = el('button', {
            type: 'button',
            className: 'xy-sp-heart-btn' + (isPinned ? ' is-pinned' : ''),
            textContent: '♥',
            title: isPinned ? tr('Bỏ ghim') : tr('Ghim yêu thích'),
            'aria-label': isPinned ? tr('Bỏ ghim') : tr('Ghim yêu thích'),
            onclick: function () { togglePinAmbient(amb.id); }
          });
          rowEl.append(
            thumbEl,
            el('span', { className: 'xy-sp-ambient-label', textContent: tr(amb.title), title: tr(amb.title) }),
            muteBtn,
            slider,
            heartBtn
          );
          return rowEl;
        });

        panelChildren.push(el('div', { className: 'xy-sp-section' }, [
          el('div', { className: 'xy-sp-section-title' }, [
            el('span', { textContent: tr('Âm thanh môi trường') }),
            el('button', {
              type: 'button',
              className: 'xy-sp-btn xy-sp-ambient-toggle' + (state.ambientOnly ? ' is-active' : ''),
              textContent: state.ambientOnly ? tr('Đang tắt nhạc nền') : tr('Chỉ nghe nền'),
              onclick: toggleAmbientOnly
            })
          ]),
          el('div', { className: 'xy-sp-ambient-list' }, ambientRows)
        ]));

        panelChildren.push(el('div', {
          className: 'xy-sp-credit',
          textContent: track.license + ' · ' + track.credit
        }));
      }

      const resizeBadge = el('span', { className: 'xy-sp-resize-badge', hidden: true });
      function applyPlayerDimensions(w, h, showBadge) {
        const vwMax = Math.max(MIN_PLAYER_W, Math.min(MAX_PLAYER_W, window.innerWidth - 24));
        const vhMax = Math.max(MIN_PLAYER_H, Math.min(MAX_PLAYER_H, window.innerHeight - 28));
        const isDrawer = state.viewState === 'drawer';
        const defaultW = 588;
        const resolvedW = w > 0 ? Math.round(clamp(w, MIN_PLAYER_W, vwMax)) : Math.min(defaultW, vwMax);
        rootEl.style.setProperty('--player-w', resolvedW + 'px');
        rootEl.classList.toggle('is-narrow', resolvedW < 420);

        let resolvedH = 0;
        unsetStyleProp(rootEl, '--player-hero-h');
        if (isDrawer) {
          if (h > 0) {
            resolvedH = Math.round(clamp(h, MIN_PLAYER_H, vhMax));
            rootEl.style.setProperty('--player-h', resolvedH + 'px');
          } else {
            unsetStyleProp(rootEl, '--player-h');
            resolvedH = Math.round(Math.min(window.innerHeight * 0.78, vhMax));
          }
        } else {
          if (h > 0) {
            resolvedH = Math.round(clamp(h, MIN_PLAYER_H, vhMax));
            rootEl.style.setProperty('--player-h', resolvedH + 'px');
          } else {
            unsetStyleProp(rootEl, '--player-h');
            resolvedH = 204;
          }
        }
        rootEl.classList.toggle('is-tall', !isDrawer && resolvedH >= 310);

        if (showBadge) {
          resizeBadge.textContent = resolvedW + ' × ' + resolvedH;
          resizeBadge.hidden = false;
        }
        return { w: resolvedW, h: resolvedH };
      }

      function bindResizeHandle(handleEl, dir) {
        const hasW = dir.indexOf('w') !== -1;
        const hasE = dir.indexOf('e') !== -1;
        const hasN = dir.indexOf('n') !== -1;
        const hasS = dir.indexOf('s') !== -1;
        let dragging = false;
        let anchorLeft = 0;
        let anchorTop = 0;
        let anchorRight = 0;
        let anchorBottom = 0;
        let activePid = null;

        const detachWinListeners = function () {
          window.removeEventListener('pointerup', finishDrag, true);
          window.removeEventListener('pointercancel', finishDrag, true);
          window.removeEventListener('blur', finishDrag);
        };

        const finishDrag = function () {
          if (!dragging) return;
          dragging = false;
          detachWinListeners();
          if (activeInteractionCleanup === finishDrag) activeInteractionCleanup = null;
          if (activePid !== null) {
            try { handleEl.releasePointerCapture(activePid); } catch (_) {}
            activePid = null;
          }
          rootEl.classList.remove('is-resizing');
          resizeBadge.hidden = true;
          saveState();
        };

        handleEl.addEventListener('pointerdown', function (ev) {
          if (ev.button !== 0 && ev.pointerType === 'mouse') return;
          ev.preventDefault();
          ev.stopPropagation();
          if (typeof activeInteractionCleanup === 'function') activeInteractionCleanup();
          const rect = rootEl.getBoundingClientRect();
          anchorLeft = rect.left;
          anchorTop = rect.top;
          anchorRight = rect.right;
          anchorBottom = rect.bottom;
          if (state.posLeft === null || state.posTop === null) {
            state.posLeft = Math.round(rect.left);
            state.posTop = Math.round(rect.top);
            state.islandPos = true;
            rootEl.style.left = state.posLeft + 'px';
            rootEl.style.top = state.posTop + 'px';
            rootEl.style.right = 'auto';
            rootEl.style.bottom = 'auto';
            rootEl.style.transform = 'none';
          }
          dragging = true;
          activePid = ev.pointerId;
          activeInteractionCleanup = finishDrag;
          window.addEventListener('pointerup', finishDrag, true);
          window.addEventListener('pointercancel', finishDrag, true);
          window.addEventListener('blur', finishDrag);
          rootEl.classList.add('is-resizing');
          try { handleEl.setPointerCapture(ev.pointerId); } catch (_) {}
          applyPlayerDimensions(state.playerWidth, state.playerHeight, true);
        });
        handleEl.addEventListener('pointermove', function (ev) {
          if (!dragging) return;
          if ((ev.pointerType === 'mouse' || !ev.pointerType) && typeof ev.buttons === 'number' && (ev.buttons & 1) === 0) {
            finishDrag();
            return;
          }
          const nextW = hasW
            ? Math.round(anchorRight - ev.clientX)
            : hasE
              ? Math.round(ev.clientX - anchorLeft)
              : (state.playerWidth || Math.round(rootEl.getBoundingClientRect().width));
          const nextH = hasN
            ? Math.round(anchorBottom - ev.clientY)
            : hasS
              ? Math.round(ev.clientY - anchorTop)
              : state.playerHeight;
          const applied = applyPlayerDimensions(nextW, nextH, true);
          if (hasW || hasE) {
            state.playerWidth = applied.w;
            if (hasW && state.posLeft !== null) {
              state.posLeft = Math.round(clamp(anchorRight - applied.w, 12, window.innerWidth - applied.w - 12));
              rootEl.style.left = state.posLeft + 'px';
            }
          }
          if (hasN || hasS) {
            state.playerHeight = applied.h;
            if (hasN && state.posTop !== null) {
              const curRectH = rootEl.getBoundingClientRect().height || applied.h;
              state.posTop = Math.round(clamp(anchorBottom - curRectH, 12, window.innerHeight - curRectH - 12));
              rootEl.style.top = state.posTop + 'px';
            }
          }
        });
        handleEl.addEventListener('pointerup', finishDrag);
        handleEl.addEventListener('pointercancel', finishDrag);
        handleEl.addEventListener('lostpointercapture', finishDrag);
      }

      const resetResizeDblClick = function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        state.playerWidth = 0;
        state.playerHeight = 0;
        applyPlayerDimensions(0, 0, false);
        saveState();
      };

      const resizeDirs = ['nw', 'ne', 'sw', 'se', 'n', 's', 'w', 'e'];
      const resizeHandles = resizeDirs.map(function (dir) {
        const isCorner = dir.length === 2;
        const hEl = el('div', {
          className: 'xy-sp-rh xy-sp-rh-' + dir,
          title: isCorner ? tr('Kéo để chỉnh rộng / cao (nhấp đúp để đặt lại mặc định)') : '',
          'aria-hidden': 'true'
        });
        if (isCorner) hEl.addEventListener('dblclick', resetResizeDblClick);
        bindResizeHandle(hEl, dir);
        return hEl;
      });

      const scrollWrap = el('div', { className: 'xy-sp-scroll' }, [
        el('div', { className: 'xy-sp-panel' }, panelChildren)
      ]);

      rootEl.replaceChildren.apply(rootEl, resizeHandles.concat([resizeBadge, scrollWrap]));
      bindMoveHandle(diHeadRow, false);
      applyPlayerDimensions(state.playerWidth, state.playerHeight, false);
      applyPlayerPosition();
      scheduleVisualizer();
      syncLyricsHighlight(true);
    }

    function mount() {
      if (!rootEl.isConnected) {
        document.body.appendChild(rootEl);
      }
      render();
      if (state.wasPlaying && !isPlaying) {
        startPlayback();
      }
    }

    document.addEventListener('visibilitychange', function () {
      const hasPip = Boolean(pipRootEl && pipWindow && !pipWindow.closed);
      if (document.hidden && !hasPip) {
        stopVisualizer();
      } else if (isPlaying && (state.viewState !== 'pill' || hasPip)) {
        scheduleVisualizer();
      }
    });

    window.addEventListener('xyallia-study-scene', function (ev) {
      const nextScene = ev && ev.detail && ev.detail.sceneId;
      if (nextScene && nextScene !== state.sceneId) {
        setScene(nextScene, false);
      }
    });

    window.addEventListener('xyallia-study-lowgpu', function (ev) {
      if (ev && ev.detail && typeof ev.detail.lowGpu === 'boolean' && ev.detail.lowGpu !== state.lowGpu) {
        setLowGpu(ev.detail.lowGpu, false);
      }
    });

    window.addEventListener('xyallia-study-open', function (ev) {
      const targetState = (ev && ev.detail && ev.detail.viewState) || 'drawer';
      setViewState(targetState);
    });

    window.addEventListener('xyallia-languagechanged', function () {
      render();
    });

    window.addEventListener('resize', function () {
      if (state.viewState === 'pill') {
        if (state.posLeft !== null && state.posTop !== null) {
          const rect = rootEl.getBoundingClientRect();
          const maxLeft = Math.max(12, window.innerWidth - (rect.width || 338) - 12);
          const maxTop = Math.max(12, window.innerHeight - (rect.height || 44) - 12);
          rootEl.style.left = Math.round(clamp(state.posLeft, 12, maxLeft)) + 'px';
          rootEl.style.top = Math.round(clamp(state.posTop, 12, maxTop)) + 'px';
        }
        return;
      }
      const vwMax = Math.max(MIN_PLAYER_W, Math.min(MAX_PLAYER_W, window.innerWidth - 24));
      const vhMax = Math.max(MIN_PLAYER_H, Math.min(MAX_PLAYER_H, window.innerHeight - 28));
      const defaultW = 588;
      const resolvedW = state.playerWidth > 0 ? Math.round(clamp(state.playerWidth, MIN_PLAYER_W, vwMax)) : Math.min(defaultW, vwMax);
      rootEl.style.setProperty('--player-w', resolvedW + 'px');
      rootEl.classList.toggle('is-narrow', resolvedW < 420);
      if (state.viewState === 'drawer' && state.playerHeight > 0) {
        rootEl.style.setProperty('--player-h', Math.round(clamp(state.playerHeight, MIN_PLAYER_H, vhMax)) + 'px');
      }
      if (state.posLeft !== null && state.posTop !== null) {
        const rect = rootEl.getBoundingClientRect();
        const maxLeft = Math.max(12, window.innerWidth - (rect.width || resolvedW) - 12);
        const maxTop = Math.max(12, window.innerHeight - (rect.height || 380) - 12);
        rootEl.style.left = Math.round(clamp(state.posLeft, 12, maxLeft)) + 'px';
        rootEl.style.top = Math.round(clamp(state.posTop, 12, maxTop)) + 'px';
      }
    });

    window.addEventListener('storage', function (ev) {
      if (ev && ev.key === STORAGE_KEY) {
        const next = loadSavedState();
        const otherTabTookOver = Boolean(
          next.trackId !== state.trackId ||
          (next.wasPlaying && next.ownerTabId && next.ownerTabId !== TAB_ID)
        );
        if (otherTabTookOver && (isPlaying || hlsInstance || (htmlAudio && !htmlAudio.paused))) {
          playbackGen++;
          isPlaying = false;
          autoplayBlocked = false;
          usingHtmlAudio = false;
          destroyHls();
          stopSynthLoop();
          stopProgressLoop();
          stopVisualizer();
          if (htmlAudio) {
            try {
              htmlAudio.pause();
              htmlAudio.removeAttribute('src');
            } catch (_) {}
          }
        }
        state = next;
        syncMasterGain();
        syncAmbientVolumes();
        render();
      }
    });

    if (motionQuery && typeof motionQuery.addEventListener === 'function') {
      motionQuery.addEventListener('change', function () {
        render();
      });
    }

    window.XyalliaStudyRuntime = {
      openDrawer: function () { setViewState('drawer'); },
      setState: setViewState,
      setScene: function (id) { setScene(id, true); },
      setLowGpu: function (v) { setLowGpu(v, true); },
      getState: function () { return Object.assign({}, state); },
      getCatalog: function () { return catalog; }
    };

    fetch('/study-catalog.json', { credentials: 'same-origin' })
      .then(function (r) {
        if (!r.ok) throw new Error('Catalog HTTP ' + r.status);
        return r.json();
      })
      .then(function (data) {
        if (validateCatalog(data).valid) {
          catalog = data;
          const scenes = getScenes();
          if (!scenes.some(function (s) { return s.id === state.sceneId; })) {
            state.sceneId = scenes[0].id;
          }
          const tracks = getTracks();
          if (!tracks.some(function (t) { return t.id === state.trackId; })) {
            state.trackId = tracks[0] ? tracks[0].id : '';
          }
        }
      })
      .catch(function () {
        // Keep fallback catalog
      })
      .finally(function () {
        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', mount, { once: true });
        } else {
          mount();
        }
      });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootstrapMiniPlayer, { once: true });
  } else {
    bootstrapMiniPlayer();
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
