/* Xyallia Global Selection Translate & Deep AI Dictionary (Active on all pages, synced with /translate settings) */
(() => {
  if (window.__xyalliaGlobalTranslateLoaded) return;
  if (location.pathname === '/translate') return; // /translate has its own full studio & drawer
  window.__xyalliaGlobalTranslateLoaded = true;

  const PREFS_KEY = 'xyallia-tr-prefs-v1';
  const GLOSSARY_KEY = 'xyallia-tr-glossary-v1';
  const VOCAB_KEY = 'xyallia-tr-vocab-v1';
  const MASTERED_KEY = 'xyallia-tr-mastered-v1';

  const LANG_OPTS = [
    ['auto', 'Tự động'],
    ['vi', 'Tiếng Việt'],
    ['en', 'English'],
    ['zh', '中文'],
    ['ja', '日本語'],
    ['ko', '한국어'],
    ['fr', 'Français'],
    ['de', 'Deutsch'],
  ];
  const LANG_SHORT = { auto: 'AUTO', vi: 'VI', en: 'EN', zh: 'ZH', ja: 'JA', ko: 'KO', fr: 'FR', de: 'DE' };
  const TONE_LABELS = {
    neutral: 'Phổ thông / Trung tính',
    academic: 'Chuyên gia / Học thuật',
    formal: 'Trang trọng / Hành chính',
    casual: 'Đời thường / Giao tiếp',
    creative: 'Sáng tạo / Văn học',
    slang: 'Tiếng lóng / Giới trẻ',
  };

  function readPrefs() {
    try {
      const p = JSON.parse(localStorage.getItem(PREFS_KEY) || '{}');
      return {
        sourceLang: p.sourceLang || 'auto',
        targetLang: p.targetLang || 'vi',
        tone: p.tone || 'neutral',
        domain: p.domain || 'auto',
        keepTerms: typeof p.keepTerms === 'boolean' ? p.keepTerms : true,
      };
    } catch (_) {
      return { sourceLang: 'auto', targetLang: 'vi', tone: 'neutral', domain: 'auto', keepTerms: true };
    }
  }

  function writePrefs(patch) {
    const next = Object.assign(readPrefs(), patch || {});
    try { localStorage.setItem(PREFS_KEY, JSON.stringify(next)); } catch (_) {}
    return next;
  }

  function readGlossary() {
    try { return localStorage.getItem(GLOSSARY_KEY) || ''; } catch (_) { return ''; }
  }

  function readVocab() {
    try {
      const v = JSON.parse(localStorage.getItem(VOCAB_KEY) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (_) { return []; }
  }

  function writeVocab(list) {
    try { localStorage.setItem(VOCAB_KEY, JSON.stringify(list.slice(0, 500))); } catch (_) {}
  }

  function readMastered() {
    try {
      const m = JSON.parse(localStorage.getItem(MASTERED_KEY) || '[]');
      return new Set(Array.isArray(m) ? m : []);
    } catch (_) { return new Set(); }
  }

  function writeMastered(set) {
    try { localStorage.setItem(MASTERED_KEY, JSON.stringify(Array.from(set).slice(0, 1000))); } catch (_) {}
  }

  function esc(s) {
    return String(s || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function speak(text, langCode = 'en') {
    if (!text || typeof speechSynthesis === 'undefined') return;
    try {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(String(text).slice(0, 500));
      const map = {
        en: 'en-US',
        'en-GB': 'en-GB',
        'en-US': 'en-US',
        vi: 'vi-VN',
        zh: 'zh-CN',
        ja: 'ja-JP',
        ko: 'ko-KR',
        fr: 'fr-FR',
        de: 'de-DE',
      };
      u.lang = map[langCode] || 'en-US';
      speechSynthesis.speak(u);
    } catch (_) {}
  }

  function highlightWord(sentence, word) {
    const safe = esc(sentence || '');
    const clean = String(word || '').trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    if (!clean || clean.length < 2) return safe;
    const stem = clean.length >= 4 ? clean.replace(/e$/i, '') : clean;
    const re = new RegExp(`\\b(${clean}|${stem}(?:e?s|e?d|ing))\\b`, 'gi');
    return safe.replace(re, '<span class="xy-gt-hl">$1</span>');
  }

  const SVG_SPEAKER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M18.36 5.64a9 9 0 0 1 0 12.73"/></svg>';
  const SVG_COPY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="5" width="11" height="14" rx="2.5"/><path d="M6 9H5.5A2.5 2.5 0 0 0 3 11.5v7A2.5 2.5 0 0 0 5.5 21H13a2 2 0 0 0 2-2v-.5"/></svg>';
  const SVG_CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';

  // Mount DOM once
  const root = document.createElement('div');
  root.className = 'xy-gt-root';
  root.innerHTML = `
    <div class="xy-gt-pill" id="xyGtPill" hidden>
      <button type="button" class="xy-gt-pill-btn is-primary" id="xyGtBtnTranslate">
        <span>Dịch</span>
        <span class="xy-gt-lang-tag" id="xyGtPillLang">→ VI</span>
      </button>
      <button type="button" class="xy-gt-pill-btn" id="xyGtBtnDict">Định nghĩa AI</button>
    </div>

    <div class="xy-gt-card" id="xyGtCard" hidden role="dialog" aria-label="Dịch nhanh Xyallia">
      <div class="xy-gt-card-head">
        <div class="xy-gt-lang-bar">
          <select class="xy-gt-select" id="xyGtSrcSel" data-choice aria-label="Ngôn ngữ nguồn"></select>
          <button type="button" class="xy-gt-icon-btn" id="xyGtSwapBtn" title="Đổi chiều ngôn ngữ">⇄</button>
          <select class="xy-gt-select" id="xyGtDstSel" data-choice aria-label="Ngôn ngữ đích"></select>
        </div>
        <div class="xy-gt-head-acts">
          <button type="button" class="xy-gt-icon-btn" id="xyGtSpeakSrcBtn" title="Đọc đoạn bôi đen (bản gốc)">${SVG_SPEAKER}</button>
          <button type="button" class="xy-gt-icon-btn" id="xyGtCopySrcBtn" title="Sao chép đoạn gốc">${SVG_COPY}</button>
          <button type="button" class="xy-gt-icon-btn" id="xyGtCardClose" title="Đóng (Esc)">×</button>
        </div>
      </div>
      <div class="xy-gt-card-body">
        <div class="xy-gt-row">
          <div class="xy-gt-src" id="xyGtSrcText"></div>
        </div>
        <div class="xy-gt-row">
          <div class="xy-gt-dst" id="xyGtDstText">Đang dịch...</div>
          <div class="xy-gt-row-acts">
            <button type="button" class="xy-gt-icon-btn" id="xyGtSpeakDstBtn" title="Đọc lời dịch">${SVG_SPEAKER}</button>
            <button type="button" class="xy-gt-icon-btn" id="xyGtCopyDstBtn" title="Sao chép lời dịch">${SVG_COPY}</button>
          </div>
        </div>
        <div class="xy-gt-terms" id="xyGtTerms"></div>
      </div>
      <div class="xy-gt-card-foot">
        <span id="xyGtToneLabel">Văn phong: Phổ thông</span>
        <button type="button" class="xy-gt-foot-btn" id="xyGtOpenDrawer">Định nghĩa AI</button>
      </div>
    </div>

    <aside class="xy-gt-drawer" id="xyGtDrawer" hidden role="dialog" aria-label="Định nghĩa AI chuyên sâu">
      <div class="xy-gt-dd-top">
        <div style="display:inline-flex;align-items:center;gap:8px">
          <button type="button" class="xy-gt-icon-btn" id="xyGtDrawerClose" title="Đóng (Esc)">×</button>
          <strong style="font-size:14px">Định nghĩa AI</strong>
        </div>
        <div style="display:inline-flex;align-items:center;gap:6px">
          <button type="button" class="xy-gt-icon-btn" id="xyGtMasterBtn" title="Đánh dấu đã thuộc">✓</button>
          <button type="button" class="xy-gt-icon-btn" id="xyGtSaveBtn" title="Lưu vào kho từ vựng">♡</button>
        </div>
      </div>
      <div class="xy-gt-dd-scroll">
        <div class="xy-gt-dd-hero">
          <h2 id="xyGtDdWord">...</h2>
          <div class="xy-gt-dd-phonetics">
            <button type="button" class="xy-gt-ipa-btn" id="xyGtSpeakUk"><span class="xy-gt-ipa-lang">UK</span><span id="xyGtIpaUk">...</span>${SVG_SPEAKER}</button>
            <button type="button" class="xy-gt-ipa-btn" id="xyGtSpeakUs"><span class="xy-gt-ipa-lang">US</span><span id="xyGtIpaUs">...</span>${SVG_SPEAKER}</button>
          </div>
          <div id="xyGtDdBase" style="font-size:12px;color:var(--gt-muted);margin-top:5px"></div>
        </div>
        <div class="xy-gt-dd-body" id="xyGtDdBody"></div>
      </div>
      <div class="xy-gt-dd-foot">
        <span style="color:var(--gt-muted)">Bên ngoài</span>
        <div class="xy-gt-ext">
          <a id="xyGtExtOxford" href="#" target="_blank" rel="noopener noreferrer">Oxford</a>
          <a id="xyGtExtLongman" href="#" target="_blank" rel="noopener noreferrer">Longman</a>
          <a id="xyGtExtCambridge" href="#" target="_blank" rel="noopener noreferrer">Cambridge</a>
        </div>
      </div>
    </aside>
  `;
  document.body.append(root);

  const $ = (id) => root.querySelector(`#${id}`);
  const pill = $('xyGtPill');
  const pillLang = $('xyGtPillLang');
  const btnTranslate = $('xyGtBtnTranslate');
  const btnDict = $('xyGtBtnDict');
  const card = $('xyGtCard');
  const srcSel = $('xyGtSrcSel');
  const dstSel = $('xyGtDstSel');
  const swapBtn = $('xyGtSwapBtn');
  const speakSrcBtn = $('xyGtSpeakSrcBtn');
  const copySrcBtn = $('xyGtCopySrcBtn');
  const speakDstBtn = $('xyGtSpeakDstBtn');
  const copyDstBtn = $('xyGtCopyDstBtn');
  const cardClose = $('xyGtCardClose');
  const srcTextEl = $('xyGtSrcText');
  const dstTextEl = $('xyGtDstText');
  const termsEl = $('xyGtTerms');
  const toneLabelEl = $('xyGtToneLabel');
  const openDrawerBtn = $('xyGtOpenDrawer');

  const drawer = $('xyGtDrawer');
  const drawerClose = $('xyGtDrawerClose');
  const masterBtn = $('xyGtMasterBtn');
  const saveBtn = $('xyGtSaveBtn');
  const ddWord = $('xyGtDdWord');
  const ddBase = $('xyGtDdBase');
  const ipaUk = $('xyGtIpaUk');
  const ipaUs = $('xyGtIpaUs');
  const speakUkBtn = $('xyGtSpeakUk');
  const speakUsBtn = $('xyGtSpeakUs');
  const ddBody = $('xyGtDdBody');
  const extOxford = $('xyGtExtOxford');
  const extLongman = $('xyGtExtLongman');
  const extCambridge = $('xyGtExtCambridge');

  // Populate language selects
  for (const [val, lbl] of LANG_OPTS) {
    srcSel.add(new Option(lbl, val));
    if (val !== 'auto') dstSel.add(new Option(lbl, val));
  }

  let activeSelection = '';
  let activeContext = '';
  let activeDetectedSrcLang = 'en';
  let activeAnchorRect = { left: 100, top: 100, right: 180, bottom: 124 };
  let lastTranslated = '';
  let currentEntry = null;

  function syncLangUI() {
    const p = readPrefs();
    srcSel.value = p.sourceLang;
    dstSel.value = p.targetLang;
    pillLang.textContent = `→ ${LANG_SHORT[p.targetLang] || p.targetLang.toUpperCase()}`;
    toneLabelEl.textContent = `Văn phong: ${TONE_LABELS[p.tone] || p.tone}`;
    window.xyalliaEnhanceChoices?.(root);
  }
  syncLangUI();

  function positionFloating(el, rect, estW, estH) {
    const pad = 12;
    let x = rect.left + ((rect.right - rect.left) / 2) - (estW / 2);
    x = Math.max(pad, Math.min(window.innerWidth - estW - pad, x));
    let y = rect.top - estH - 10;
    if (y < pad) y = Math.min(window.innerHeight - estH - pad, rect.bottom + 10);
    el.style.left = `${Math.round(x)}px`;
    el.style.top = `${Math.round(Math.max(pad, y))}px`;
  }

  function hidePillAndCard() {
    pill.hidden = true;
    card.hidden = true;
  }

  function captureSelectionInfo(ev) {
    const ae = document.activeElement;
    // Case 1: Selection inside <textarea> or text <input>
    if (ae && (ae.tagName === 'TEXTAREA' || (ae.tagName === 'INPUT' && /^(text|search|url)$/i.test(ae.type || 'text')))) {
      const start = ae.selectionStart;
      const end = ae.selectionEnd;
      if (typeof start === 'number' && typeof end === 'number' && end > start) {
        const text = ae.value.slice(start, end).trim();
        if (text.length >= 2 && text.length <= 2000) {
          const cx = ev && typeof ev.clientX === 'number' ? ev.clientX : ae.getBoundingClientRect().left + 120;
          const cy = ev && typeof ev.clientY === 'number' ? ev.clientY : ae.getBoundingClientRect().top + 30;
          return {
            text,
            context: ae.value.slice(Math.max(0, start - 160), Math.min(ae.value.length, end + 160)).trim(),
            rect: { left: cx - 40, right: cx + 40, top: cy - 14, bottom: cy + 14 },
          };
        }
      }
      return null;
    }

    // Case 2: Standard DOM text highlight
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
    const text = String(sel.toString() || '').trim();
    if (text.length < 2 || text.length > 2000) return null;
    const anchorEl = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
    if (anchorEl && anchorEl.closest('.xy-gt-root, canvas')) return null;

    const range = sel.getRangeAt(0);
    const r = range.getBoundingClientRect();
    if (!r || (r.width === 0 && r.height === 0)) return null;
    const ctxText = anchorEl ? String(anchorEl.innerText || anchorEl.textContent || '').trim().slice(0, 480) : text;
    return { text, context: ctxText, rect: r };
  }

  async function runQuickTranslate() {
    if (!activeSelection) return;
    const p = readPrefs();
    syncLangUI();
    pill.hidden = true;
    srcTextEl.textContent = activeSelection;
    dstTextEl.textContent = 'AI đang dịch...';
    dstTextEl.style.color = 'var(--gt-muted)';
    termsEl.innerHTML = '';
    lastTranslated = '';
    positionFloating(card, activeAnchorRect, 390, 220);
    card.hidden = false;

    try {
      const res = await fetch('/api/translate/text', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: activeSelection,
          sourceLang: p.sourceLang,
          targetLang: p.targetLang,
          tone: p.tone,
          domain: p.domain,
          keepTerms: p.keepTerms,
          glossary: readGlossary(),
          bilingual: false,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || `AI tạm bận (HTTP ${res.status}).`);
      lastTranslated = String(data.translation || '').trim();
      activeDetectedSrcLang = String(data.detectedLang || (p.sourceLang === 'auto' ? 'en' : p.sourceLang)).toLowerCase();
      dstTextEl.style.color = 'var(--gt-ink)';
      dstTextEl.textContent = lastTranslated || '(Không có kết quả)';

      const terms = Array.isArray(data.preservedTerms) ? data.preservedTerms : [];
      termsEl.innerHTML = '';
      for (const t of terms) {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'xy-gt-term-chip';
        chip.textContent = t;
        chip.title = 'Bấm để tra định nghĩa AI';
        chip.onclick = () => openDeepDictionary(t, activeContext || activeSelection);
        termsEl.append(chip);
      }
    } catch (err) {
      dstTextEl.style.color = 'var(--gt-danger)';
      dstTextEl.textContent = err.message || 'Lỗi dịch.';
    }
  }

  function updateDrawerBtns() {
    if (!currentEntry) return;
    const key = (currentEntry.word || '').toLowerCase();
    const vocab = readVocab();
    const isSaved = vocab.some((v) => (v.word || '').toLowerCase() === key);
    saveBtn.textContent = isSaved ? '♥' : '♡';
    saveBtn.classList.toggle('is-active', isSaved);
    const mastered = readMastered();
    masterBtn.classList.toggle('is-active', mastered.has(key));
  }

  function renderDrawerBody(entry) {
    const head = entry.word || '';
    const parts = [];
    if (entry.contextMeaning) {
      parts.push(`<div class="xy-gt-ctx"><strong>Định nghĩa AI theo ngữ cảnh</strong><div>${esc(entry.contextMeaning)}</div></div>`);
    }
    for (const sec of entry.posSections || []) {
      const sensesHtml = (sec.senses || []).map((s, idx) => `
        <div class="xy-gt-sense">
          <div class="xy-gt-sense-title"><span style="color:var(--gt-muted);margin-right:4px">${idx + 1}.</span>${esc(s.meaning || '')}</div>
          ${s.enDef ? `<div class="xy-gt-sense-en">${esc(s.enDef)}</div>` : ''}
          ${s.exampleSrc ? `<div class="xy-gt-sense-ex"><div>${highlightWord(s.exampleSrc, head)}</div>${s.exampleDst ? `<small>${esc(s.exampleDst)}</small>` : ''}</div>` : ''}
        </div>
      `).join('');
      parts.push(`<div><div class="xy-gt-pos-head"><span class="xy-gt-pos-pill">${esc(sec.pos || '')}</span><strong>${esc(sec.posLabel || '')}</strong></div>${sensesHtml}</div>`);
    }
    if (Array.isArray(entry.wordForms) && entry.wordForms.length) {
      parts.push(`<div class="xy-gt-forms">${entry.wordForms.map((f) => `<div><span>${esc(f.label)}</span><strong>${esc(f.form)}</strong></div>`).join('')}</div>`);
    }
    if (entry.etymology) {
      parts.push(`<div><div class="xy-gt-sec-title">Từ nguyên</div><div style="font-size:13px">${esc(entry.etymology)}</div></div>`);
    }
    if (Array.isArray(entry.examples) && entry.examples.length) {
      const exHtml = entry.examples.map((ex, i) => `
        <div class="xy-gt-ex-item">
          <div class="xy-gt-ex-src" style="display:flex;align-items:flex-start;justify-content:space-between;gap:6px">
            <span>${highlightWord(ex.src, head)}</span>
            <button type="button" class="xy-gt-icon-btn" data-gt-spk="${i}" title="Nghe ví dụ" style="flex-shrink:0">${SVG_SPEAKER}</button>
          </div>
          <div class="xy-gt-ex-dst">${esc(ex.dst || '')}</div>
        </div>
      `).join('');
      parts.push(`<div><div class="xy-gt-sec-title">Ví dụ</div>${exHtml}</div>`);
    }
    const colls = Array.isArray(entry.collocations) ? entry.collocations : [];
    const syns = Array.isArray(entry.synonyms) ? entry.synonyms : [];
    const rels = Array.isArray(entry.relatedWords) ? entry.relatedWords : [];
    if (colls.length || syns.length || rels.length) {
      parts.push(`
        <div>
          <div class="xy-gt-tabs" id="xyGtRelTabs">
            <button type="button" class="xy-gt-tab is-active" data-rtab="colloc">Cụm từ<em>${colls.length}</em></button>
            <button type="button" class="xy-gt-tab" data-rtab="syn">Từ đồng nghĩa<em>${syns.length}</em></button>
            <button type="button" class="xy-gt-tab" data-rtab="rel">Từ liên quan<em>${rels.length}</em></button>
          </div>
          <div class="xy-gt-rel-list" id="xyGtRelList"></div>
        </div>
      `);
    }
    ddBody.innerHTML = parts.join('') || '<div style="color:var(--gt-muted)">Không có thêm chi tiết.</div>';

    for (const b of ddBody.querySelectorAll('[data-gt-spk]')) {
      b.onclick = () => {
        const ex = entry.examples[Number(b.dataset.gtSpk)];
        if (ex && ex.src) speak(ex.src, 'en-US');
      };
    }
    const tabsEl = ddBody.querySelector('#xyGtRelTabs');
    const listEl = ddBody.querySelector('#xyGtRelList');
    if (tabsEl && listEl) {
      const paint = (mode) => {
        const arr = mode === 'colloc'
          ? colls.map((c) => ({ t: c.phrase, m: c.meaning }))
          : mode === 'syn'
            ? syns.map((s) => ({ t: s.word, m: s.meaning }))
            : rels.map((r) => ({ t: r.word, m: r.meaning }));
        listEl.innerHTML = arr.length
          ? arr.map((it) => `<button type="button" class="xy-gt-rel-btn" data-gt-term="${esc(it.t)}"><strong>${esc(it.t)}</strong><small>${esc(it.m || '')}</small></button>`).join('')
          : '<div style="color:var(--gt-muted);padding:6px">Chưa có mục nào.</div>';
        for (const btn of listEl.querySelectorAll('[data-gt-term]')) {
          btn.onclick = () => openDeepDictionary(btn.dataset.gtTerm, '');
        }
      };
      paint('colloc');
      tabsEl.addEventListener('click', (e) => {
        const tb = e.target.closest('[data-rtab]');
        if (!tb) return;
        for (const x of tabsEl.querySelectorAll('[data-rtab]')) x.classList.toggle('is-active', x === tb);
        paint(tb.dataset.rtab);
      });
    }
  }

  async function openDeepDictionary(word, sentence) {
    const clean = String(word || '').trim().slice(0, 120);
    if (!clean) return;
    const p = readPrefs();
    pill.hidden = true;
    currentEntry = null;
    ddWord.textContent = clean;
    ddBase.textContent = '';
    ipaUk.textContent = '...';
    ipaUs.textContent = '...';
    ddBody.innerHTML = '<div style="color:var(--gt-muted)">Đang tra từ điển AI chuyên sâu...</div>';
    saveBtn.textContent = '♡';
    saveBtn.classList.remove('is-active');
    masterBtn.classList.remove('is-active');

    const slug = encodeURIComponent(clean.toLowerCase().replace(/\s+/g, '-'));
    const q = encodeURIComponent(clean.toLowerCase());
    extOxford.href = `https://www.oxfordlearnersdictionaries.com/definition/english/${slug}`;
    extLongman.href = `https://www.ldoceonline.com/dictionary/${slug}`;
    extCambridge.href = `https://dictionary.cambridge.org/dictionary/english/${slug}?q=${q}`;

    drawer.hidden = false;

    try {
      const res = await fetch('/api/translate/lookup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          word: clean,
          sentence: sentence || '',
          targetLang: p.targetLang,
          domain: p.domain,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || 'Không tra được từ này.');
      const entry = data.entry || {};
      const uk = entry.phoneticUk || entry.phonetic || '';
      const us = entry.phoneticUs || entry.phonetic || uk;
      currentEntry = {
        word: entry.word || clean,
        phonetic: uk || us,
        phoneticUk: uk,
        phoneticUs: us,
        baseForm: entry.baseForm || '',
        isTechnicalTerm: Boolean(entry.isTechnicalTerm),
        contextMeaning: entry.contextMeaning || '',
        posSections: Array.isArray(entry.posSections) ? entry.posSections : [],
        wordForms: Array.isArray(entry.wordForms) ? entry.wordForms : [],
        etymology: entry.etymology || '',
        examples: Array.isArray(entry.examples) ? entry.examples : [],
        collocations: Array.isArray(entry.collocations) ? entry.collocations : [],
        synonyms: Array.isArray(entry.synonyms) ? entry.synonyms : [],
        relatedWords: Array.isArray(entry.relatedWords) ? entry.relatedWords : [],
        savedAt: Date.now(),
      };
      ddWord.textContent = currentEntry.word;
      ddBase.textContent = currentEntry.baseForm;
      ipaUk.textContent = currentEntry.phoneticUk || '—';
      ipaUs.textContent = currentEntry.phoneticUs || '—';
      updateDrawerBtns();
      renderDrawerBody(currentEntry);
    } catch (err) {
      ddBody.innerHTML = `<div style="color:var(--gt-danger)">${esc(err.message || 'Lỗi tra từ.')}</div>`;
    }
  }

  // Event wiring
  let selTimer = null;
  function scheduleSelectionCheck(ev) {
    if (ev && ev.target && ev.target.closest && ev.target.closest('.xy-gt-root')) return;
    clearTimeout(selTimer);
    selTimer = setTimeout(() => {
      const info = captureSelectionInfo(ev);
      if (!info) {
        pill.hidden = true;
        return;
      }
      activeSelection = info.text;
      activeContext = info.context;
      activeAnchorRect = info.rect;
      syncLangUI();
      card.hidden = true;
      positionFloating(pill, info.rect, 232, 38);
      pill.hidden = false;
    }, 60);
  }

  document.addEventListener('mouseup', scheduleSelectionCheck);
  document.addEventListener('keyup', (e) => {
    if (e.key === 'Escape') {
      hidePillAndCard();
      drawer.hidden = true;
      return;
    }
    if (e.shiftKey && /^(Arrow|Home|End)/.test(e.key)) scheduleSelectionCheck(e);
  });
  document.addEventListener('pointerdown', (e) => {
    if (!e.target.closest('.xy-gt-root')) {
      hidePillAndCard();
    }
  });

  btnTranslate.onclick = (e) => { e.stopPropagation(); runQuickTranslate(); };
  btnDict.onclick = (e) => { e.stopPropagation(); openDeepDictionary(activeSelection, activeContext); };
  openDrawerBtn.onclick = () => openDeepDictionary(activeSelection, activeContext);

  srcSel.onchange = () => { writePrefs({ sourceLang: srcSel.value }); runQuickTranslate(); };
  dstSel.onchange = () => { writePrefs({ targetLang: dstSel.value }); runQuickTranslate(); };
  swapBtn.onclick = () => {
    const s = srcSel.value;
    const d = dstSel.value;
    const nextSrc = s === 'auto' ? d : d;
    const nextDst = s === 'auto' ? (d === 'vi' ? 'en' : 'vi') : s;
    writePrefs({ sourceLang: nextSrc, targetLang: nextDst });
    syncLangUI();
    runQuickTranslate();
  };
  speakSrcBtn.onclick = () => {
    if (!activeSelection) return;
    const p = readPrefs();
    const hasVi = /[\u00C0-\u024F\u1E00-\u1EFF]/.test(activeSelection);
    const guessLang = p.sourceLang !== 'auto' ? p.sourceLang : (activeDetectedSrcLang && activeDetectedSrcLang !== 'auto' ? activeDetectedSrcLang : (hasVi ? 'vi' : 'en'));
    speak(activeSelection, guessLang);
  };
  copySrcBtn.onclick = () => {
    if (!activeSelection) return;
    navigator.clipboard.writeText(activeSelection).catch(() => {});
    copySrcBtn.innerHTML = SVG_CHECK;
    setTimeout(() => { copySrcBtn.innerHTML = SVG_COPY; }, 1000);
  };
  speakDstBtn.onclick = () => { if (lastTranslated) speak(lastTranslated, readPrefs().targetLang); };
  copyDstBtn.onclick = () => {
    if (!lastTranslated) return;
    navigator.clipboard.writeText(lastTranslated).catch(() => {});
    copyDstBtn.innerHTML = SVG_CHECK;
    setTimeout(() => { copyDstBtn.innerHTML = SVG_COPY; }, 1000);
  };
  cardClose.onclick = () => { card.hidden = true; };

  drawerClose.onclick = () => { drawer.hidden = true; };
  speakUkBtn.onclick = () => { if (currentEntry) speak(currentEntry.word, 'en-GB'); };
  speakUsBtn.onclick = () => { if (currentEntry) speak(currentEntry.word, 'en-US'); };
  masterBtn.onclick = () => {
    if (!currentEntry) return;
    const set = readMastered();
    const key = currentEntry.word.toLowerCase();
    if (set.has(key)) set.delete(key); else set.add(key);
    writeMastered(set);
    updateDrawerBtns();
  };
  saveBtn.onclick = () => {
    if (!currentEntry) return;
    const list = readVocab();
    const key = currentEntry.word.toLowerCase();
    const idx = list.findIndex((x) => (x.word || '').toLowerCase() === key);
    if (idx >= 0) list.splice(idx, 1); else list.unshift(currentEntry);
    writeVocab(list);
    updateDrawerBtns();
  };

  window.addEventListener('storage', (e) => {
    if (e.key === PREFS_KEY) syncLangUI();
  });
  window.addEventListener('xyallia-tr-prefs-changed', syncLangUI);
  window.addEventListener('message', (e) => {
    if (e.origin === location.origin && e.data && e.data.type === 'xyallia-tr-prefs-sync') syncLangUI();
  });
})();
