/* Xyallia Translate Studio v2 — 6 Writing Tones, AI Word Lookup & 6 Layout-Preserving PDF Profiles */
const $ = (id) => document.getElementById(id);

const GLOSSARY_KEY = 'xyallia-tr-glossary-v1';
const VOCAB_KEY = 'xyallia-tr-vocab-v1';
const MASTERED_KEY = 'xyallia-tr-mastered-v1';
const SAVED_CUES_KEY = 'xyallia-tr-saved-cues-v1';
const TR_PREFS_KEY = 'xyallia-tr-prefs-v1';
const TR_TAB_KEY = 'xyallia-tr-active-tab-v1';
const TR_IDB_NAME = 'xyallia-translate-session-v1';
const TR_IDB_STORE = 'state';

const TONE_LABELS = {
  neutral: 'Phổ thông / Trung tính',
  academic: 'Chuyên gia / Học thuật',
  formal: 'Trang trọng / Hành chính',
  casual: 'Đời thường / Giao tiếp',
  creative: 'Sáng tạo / Văn học',
  slang: 'Tiếng lóng / Giới trẻ',
};
const TONE_SHORT = {
  neutral: 'Phổ thông',
  academic: 'Chuyên gia',
  formal: 'Trang trọng',
  casual: 'Đời thường',
  creative: 'Sáng tạo',
  slang: 'Tiếng lóng',
};
const LANG_LABELS = {
  auto: 'Tự động',
  vi: 'Tiếng Việt',
  en: 'English',
  zh: '中文',
  ja: '日本語',
  ko: '한국어',
  fr: 'Français',
  de: 'Deutsch',
};
const SVG_SPEAKER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M18.36 5.64a9 9 0 0 1 0 12.73"/></svg>';
const SVG_MUTED = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>';
const SVG_PLAY = '<svg viewBox="0 0 24 24" fill="currentColor" width="15" height="15" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4"/></svg>';
const SVG_PAUSE = '<svg viewBox="0 0 24 24" fill="currentColor" width="15" height="15" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>';
const SVG_COPY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="5" width="11" height="14" rx="2.5"/><path d="M6 9H5.5A2.5 2.5 0 0 0 3 11.5v7A2.5 2.5 0 0 0 5.5 21H13a2 2 0 0 0 2-2v-.5"/></svg>';
const SVG_CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';

const PDF_PROFILES = [
  {
    id: 'social',
    short: 'Phổ thông / Xã hội',
    title: 'Tài liệu phổ thông & Khoa học xã hội',
    desc: 'Sách, báo cáo, hợp đồng, văn học. Không công thức toán phức tạp — ưu tiên câu văn mượt, giữ đúng mục lục & đoạn văn.',
  },
  {
    id: 'science',
    short: 'Khoa học & Kỹ thuật',
    title: 'Khoa học & Kỹ thuật nói chung (Khuyên dùng)',
    desc: 'Có công thức toán và hình minh họa cơ bản (AI, CNTT, Kinh tế, Kỹ thuật). Tự bảo toàn công thức, hình ảnh & thuật ngữ gốc.',
  },
  {
    id: 'math_graph',
    short: 'Toán & Đồ thị',
    title: 'Toán học & Đồ thị chuyên sâu',
    desc: 'Bảo toàn tuyệt đối mọi công thức toán, ký hiệu, ma trận và toàn bộ vùng đồ thị — không để chữ dịch đè lên trục số hay đường cong.',
  },
  {
    id: 'medical',
    short: 'Y khoa & Giải phẫu',
    title: 'Y khoa & Giải phẫu (Hình cơ thể / Bộ phận)',
    desc: 'Giữ nguyên hình ảnh giải phẫu cơ thể & bộ phận bên trong; dịch gọn nhãn bộ phận dạng thẻ nổi (kèm tên chuẩn Latin/Anh khi cần).',
  },
  {
    id: 'diagram',
    short: 'Sơ đồ / Mindmap',
    title: 'Sơ đồ hệ thống / Kiến trúc AI / Mindmap',
    desc: 'Bảo toàn hộp sơ đồ, mũi tên và nhánh mindmap; dịch siêu gọn chữ bên trong khung hoặc giữ nguyên tên khối kỹ thuật để không vỡ hình.',
  },
  {
    id: 'two_phase',
    short: 'Dịch 2 giai đoạn',
    title: 'Dịch 2 giai đoạn (Tài liệu bố cục phức tạp)',
    desc: 'Bước 1: AI phân tích toàn trang & lập bảng thuật ngữ nhất quán. Bước 2: Dịch trau chuốt theo văn phong. Chất lượng cao nhất (tốn gấp đôi thời gian & token).',
  },
  {
    id: 'manga_ocr',
    short: 'Truyện tranh / Ảnh OCR',
    title: 'Truyện tranh / Manga & Ảnh Scan (Vision OCR)',
    desc: 'Dùng AI Vision đọc bong bóng thoại trên ảnh JPG/PNG/WEBP, CBZ/ZIP hoặc PDF scan, xóa chữ gốc giữ viền bóng thoại và dàn chữ tiếng Việt tự nhiên.',
  },
];

const els = {
  modeTabs: $('trModeTabs'),
  panelText: $('panelText'),
  panelPdf: $('panelPdf'),
  panelVideo: $('panelVideo'),

  btnOpenTrSettings: $('btnOpenTrSettings'),
  trSettingsDialog: $('trSettingsDialog'),
  btnCloseTrSettings: $('btnCloseTrSettings'),
  btnDoneTrSettings: $('btnDoneTrSettings'),
  srcLang: $('trSrcLang'),
  dstLang: $('trDstLang'),
  btnSwapLang: $('btnSwapLang'),
  tone: $('trTone'),
  domain: $('trDomain'),
  chkKeepTerms: $('chkKeepTerms'),
  chkVidShowDst: $('chkVidShowDst'),
  glossaryInput: $('glossaryInput'),

  // Tab 1: Chat-style Translator
  chatFeed: $('trChatFeed'),
  chatEmpty: $('trChatEmpty'),
  sourceInput: $('trSourceInput'),
  charCount: $('trCharCount'),
  chkBilingualMode: $('chkBilingualMode'),
  btnClearChat: $('btnClearChat'),
  btnTranslateText: $('btnTranslateText'),
  textStatus: $('trTextStatus'),

  // Tab 2: Universal Document & Manga Vision OCR
  pdfBarWrap: $('pdfBarWrap'),
  btnPdfBarMenu: $('btnPdfBarMenu'),
  pdfBarMenu: $('pdfBarMenu'),
  pdfMenuDocActions: $('pdfMenuDocActions'),
  btnPickPdf: $('btnPickPdf'),
  btnPickPdfBig: $('btnPickPdfBig'),
  btnPickImgFolder: $('btnPickImgFolder'),
  btnPickImgFolderBig: $('btnPickImgFolderBig'),
  pdfFileInput: $('pdfFileInput'),
  imgFolderInput: $('imgFolderInput'),
  pdfFileName: $('pdfFileName'),
  pdfNavControls: $('pdfNavControls'),
  pdfActionControls: $('pdfActionControls'),
  btnPrevPage: $('btnPrevPage'),
  btnNextPage: $('btnNextPage'),
  pdfPageInput: $('pdfPageInput'),
  pdfTotalPages: $('pdfTotalPages'),
  btnPdfZoomOut: $('btnPdfZoomOut'),
  btnPdfZoomReset: $('btnPdfZoomReset'),
  btnPdfZoomIn: $('btnPdfZoomIn'),
  btnPdfProfilePick: $('btnPdfProfilePick'),
  pdfProfileBadge: $('pdfProfileBadge'),
  inlineProfileCards: $('inlineProfileCards'),
  modalProfileCards: $('modalProfileCards'),
  pdfProfileDialog: $('pdfProfileDialog'),
  btnCloseProfileDlg: $('btnCloseProfileDlg'),
  btnApplyProfileDlg: $('btnApplyProfileDlg'),
  pdfViewModeSeg: $('pdfViewModeSeg'),
  chkSyncScroll: $('chkSyncScroll'),
  btnTranslatePage: $('btnTranslatePage'),
  btnTranslatePageInline: $('btnTranslatePageInline'),
  btnBatchModal: $('btnBatchModal'),
  btnExportPagePng: $('btnExportPagePng'),
  btnExportReflowPdf: $('btnExportReflowPdf'),
  btnExportPdfHtml: $('btnExportPdfHtml'),
  btnCloseDocFile: $('btnCloseDocFile'),
  pdfBatchStrip: $('pdfBatchStrip'),
  pdfBatchText: $('pdfBatchText'),
  pdfBatchFill: $('pdfBatchFill'),
  btnStopBatch: $('btnStopBatch'),
  pdfDropzone: $('pdfDropzone'),
  pdfSplit: $('pdfSplit'),
  pdfLeftScroller: $('pdfLeftScroller'),
  pdfRightScroller: $('pdfRightScroller'),
  pdfLeftTitle: $('pdfLeftTitle'),
  pdfOrigStage: $('pdfOrigStage'),
  pdfOrigCanvas: $('pdfOrigCanvas'),
  pdfOrigLayer: $('pdfOrigLayer'),
  docOrigStage: $('docOrigStage'),
  pdfRightTitle: $('pdfRightTitle'),
  pdfStatus: $('pdfStatus'),
  pdfTransStage: $('pdfTransStage'),
  pdfTransCanvas: $('pdfTransCanvas'),
  pdfTransLayer: $('pdfTransLayer'),
  pdfUntransBanner: $('pdfUntransBanner'),
  pdfBannerText: $('pdfBannerText'),
  pdfCardsStage: $('pdfCardsStage'),
  pdfReflowStage: $('pdfReflowStage'),
  docTransStage: $('docTransStage'),

  // Right-Side Deep AI Dictionary Drawer
  dictDrawer: $('trDictDrawer'),
  wpDrawerTitle: $('wpDrawerTitle'),
  wpWord: $('wpWord'),
  wpTechTag: $('wpTechTag'),
  wpMasterBtn: $('wpMasterBtn'),
  wpSaveBtn: $('wpSaveBtn'),
  wpCloseBtn: $('wpCloseBtn'),
  wpPhoneticRow: $('wpPhoneticRow'),
  wpSpeakUk: $('wpSpeakUk'),
  wpSpeakUs: $('wpSpeakUs'),
  wpIpaUk: $('wpIpaUk'),
  wpIpaUs: $('wpIpaUs'),
  wpSentSpeakRow: $('wpSentSpeakRow'),
  wpSpeakSentence: $('wpSpeakSentence'),
  wpSentTimeBadge: $('wpSentTimeBadge'),
  wpBaseForm: $('wpBaseForm'),
  wpBody: $('wpBody'),
  wpExtOxford: $('wpExtOxford'),
  wpExtLongman: $('wpExtLongman'),
  wpExtCambridge: $('wpExtCambridge'),

  // Tab 3: Video Bilingual Learning Theater (6 Modes)
  vidBarWrap: $('vidBarWrap'),
  btnVidBarMenu: $('btnVidBarMenu'),
  vidBarMenu: $('vidBarMenu'),
  vidYtUrl: $('vidYtUrl'),
  btnLoadYt: $('btnLoadYt'),
  btnPickLocalVid: $('btnPickLocalVid'),
  btnPickLocalVidBig: $('btnPickLocalVidBig'),
  btnTrySampleYt: $('btnTrySampleYt'),
  btnPickSubFile: $('btnPickSubFile'),
  btnAiTranscribeVid: $('btnAiTranscribeVid'),
  btnTranslateSubs: $('btnTranslateSubs'),
  btnExportSrt: $('btnExportSrt'),
  vidProgressStrip: $('vidProgressStrip'),
  vidProgressText: $('vidProgressText'),
  vidProgressFill: $('vidProgressFill'),
  btnStopVidJob: $('btnStopVidJob'),
  vidSetup: $('vidSetup'),
  vidTheater: $('vidTheater'),
  vidTitle: $('vidTitle'),
  vidChannel: $('vidChannel'),
  vidStatus: $('vidStatus'),
  vidYtHost: $('vidYtHost'),
  vidLocalPlayer: $('vidLocalPlayer'),

  vpWatchView: $('vpWatchView'),
  vpWatchSrc: $('vpWatchSrc'),
  vpWatchDst: $('vpWatchDst'),

  vpShadowView: $('vpShadowView'),
  vpShadowSrc: $('vpShadowSrc'),
  vpShadowDst: $('vpShadowDst'),
  shadowMicRings: $('shadowMicRings'),
  btnShadowRecord: $('btnShadowRecord'),
  shadowPostRow: $('shadowPostRow'),
  btnShadowReplaySelf: $('btnShadowReplaySelf'),
  shadowScoreBadge: $('shadowScoreBadge'),
  shadowDiffBox: $('shadowDiffBox'),

  vpDictView: $('vpDictView'),
  dictSlots: $('dictSlots'),
  dictHiddenInput: $('dictHiddenInput'),
  vpDictDst: $('vpDictDst'),
  dictFeedback: $('dictFeedback'),

  vpClozeView: $('vpClozeView'),
  clozeSlots: $('clozeSlots'),
  clozeHiddenInput: $('clozeHiddenInput'),
  vpClozeDst: $('vpClozeDst'),
  clozeFeedback: $('clozeFeedback'),

  vpQuizView: $('vpQuizView'),
  quizMetaText: $('quizMetaText'),
  quizScorePill: $('quizScorePill'),
  quizPromptSrc: $('quizPromptSrc'),
  quizOptionsGrid: $('quizOptionsGrid'),
  quizFeedback: $('quizFeedback'),

  vpVchatView: $('vpVchatView'),
  vchatFeed: $('vchatFeed'),
  vchatInput: $('vchatInput'),
  btnVchatSend: $('btnVchatSend'),

  btnDockPrev: $('btnDockPrev'),
  btnDockPlay: $('btnDockPlay'),
  btnDockNext: $('btnDockNext'),
  btnDockLoopCue: $('btnDockLoopCue'),
  vidTimeLabel: $('vidTimeLabel'),
  btnDockAB: $('btnDockAB'),
  btnDockHint: $('btnDockHint'),
  btnDockMute: $('btnDockMute'),
  btnDockCcPop: $('btnDockCcPop'),
  vidCcPopover: $('vidCcPopover'),
  btnDockAiAnalyze: $('btnDockAiAnalyze'),

  vidModeGrid: $('vidModeGrid'),
  btnSideVocab: $('btnSideVocab'),
  btnSideAutoScroll: $('btnSideAutoScroll'),
  vidSubheadRow: $('vidSubheadRow'),
  vidSideTabs: $('vidSideTabs'),
  vidCueTotalBadge: $('vidCueTotalBadge'),
  vidSavedCueBadge: $('vidSavedCueBadge'),
  vidSubSearch: $('vidSubSearch'),
  vidCueList: $('vidCueList'),
  vidVocabPanel: $('vidVocabPanel'),
  vidVocabFilters: $('vidVocabFilters'),
  vidVocabGrid: $('vidVocabGrid'),
  vvSavedCount: $('vvSavedCount'),
  vvLearningCount: $('vvLearningCount'),
  vvAllCount: $('vvAllCount'),
  videoFileInput: $('videoFileInput'),
  subFileInput: $('subFileInput'),

  batchDialog: $('batchDialog'),
  batchFrom: $('batchFrom'),
  batchTo: $('batchTo'),
  btnCloseBatch: $('btnCloseBatch'),
  btnCancelBatch: $('btnCancelBatch'),
  btnStartBatch: $('btnStartBatch'),
};

let activeTab = 'text';
let glossaryText = '';
let savedVocab = [];
let masteredWords = new Set();
let savedCues = [];
let currentLookupEntry = null;

// Universal Document & Manga State
let docKind = ''; // 'pdf' | 'images' | 'text_pages'
let pdfjsLibPromise = null;
let pdfDoc = null;
let pdfRawBuffer = null;
let pdfName = '';
let pdfPageNum = 1;
let pdfZoom = 1.15;
let pdfViewMode = 'layout';
let pdfProfile = 'science';
let pdfPageBlocksCache = new Map();
let pdfReflowCache = new Map();
let pdfTranslationCache = new Map();
let imagePages = [];
let visionCache = new Map();
let textDocPages = [];
let textDocTransCache = new Map();
let batchAbort = false;
let isSyncingScroll = false;
let docPersistTimer = null;

function openTrSessionDb() {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') { reject(new Error('No IndexedDB')); return; }
    const req = indexedDB.open(TR_IDB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(TR_IDB_STORE)) db.createObjectStore(TR_IDB_STORE);
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function idbSetState(key, val) {
  try {
    const db = await openTrSessionDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(TR_IDB_STORE, 'readwrite');
      tx.objectStore(TR_IDB_STORE).put(val, key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch (_) {}
}

async function idbGetState(key) {
  try {
    const db = await openTrSessionDb();
    const res = await new Promise((resolve, reject) => {
      const tx = db.transaction(TR_IDB_STORE, 'readonly');
      const req = tx.objectStore(TR_IDB_STORE).get(key);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => reject(req.error);
    });
    db.close();
    return res;
  } catch (_) {
    return null;
  }
}

async function idbDeleteState(key) {
  try {
    const db = await openTrSessionDb();
    await new Promise((resolve, reject) => {
      const tx = db.transaction(TR_IDB_STORE, 'readwrite');
      tx.objectStore(TR_IDB_STORE).delete(key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  } catch (_) {}
}

function scheduleSaveDocSession() {
  if (docPersistTimer) clearTimeout(docPersistTimer);
  docPersistTimer = setTimeout(() => { saveDocSessionNow(); }, 260);
}

async function saveDocSessionNow() {
  if (!hasLoadedDoc()) return;
  const payload = {
    docKind,
    pdfName,
    pdfPageNum,
    pdfZoom,
    pdfProfile,
    pdfViewMode,
    savedAt: Date.now(),
    visionEntries: Array.from(visionCache.entries()),
  };
  if (docKind === 'pdf' && pdfRawBuffer) {
    payload.pdfBytes = pdfRawBuffer;
    payload.pdfTransEntries = Array.from(pdfTranslationCache.entries()).map(([p, m]) => [p, Array.from(m.entries())]);
  } else if (docKind === 'images') {
    payload.imageEntries = imagePages.map((it) => ({ name: it.name, blob: it.blob }));
  } else if (docKind === 'text_pages') {
    payload.textDocPages = textDocPages;
    payload.textTransEntries = Array.from(textDocTransCache.entries()).map(([p, m]) => [p, Array.from(m.entries())]);
  } else {
    return;
  }
  await idbSetState('activeDoc', payload);
}

function saveVideoSessionNow() {
  if (vidSourceType !== 'youtube' || !vidMeta.videoId) return;
  idbSetState('activeVideo', {
    vidSourceType,
    vidMeta,
    vidDurationSec,
    vidCues,
    vidActiveIdx,
    savedAt: Date.now(),
  });
}

// Video Theater State
let vidSourceType = ''; // 'youtube' | 'local'
let vidLocalFile = null;
let vidLocalObjectUrl = '';
let vidMeta = { title: '', channel: '', videoId: '', sourceLang: 'en' };
let vidCues = [];
let vidActiveIdx = -1;
let vidLearnMode = 'watch'; // 'watch' | 'shadow' | 'dictation' | 'cloze' | 'quiz' | 'chat'
let vidSideTab = 'all';
let vidVocabOpen = false;
let vidVocabFilter = 'all';
let vidVocabSelectedWord = null;
let currentAnalyzedSentence = '';
let vidSrcMode = 'show'; // 'show' | 'blur' | 'hide'
let vidDstMode = 'show'; // 'show' | 'blur' | 'hide'
let vidAutoScroll = true;
let vidLoopCue = false;
let vidLoopA = null;
let vidLoopB = null;
let vidMuted = false;
let vidDurationSec = 0;
let vidJobAbort = false;
let ytApiReadyPromise = null;
let ytPlayer = null;
let vidSyncTimer = null;

// Dictation & Cloze & Quiz & Video Chat State
let dictRevealWords = 0;
let dictPassedCurrent = false;
let clozeBlankIndices = [];
let clozeRevealCount = 0;
let clozePassedCurrent = false;
let quizCorrect = 0;
let quizTotal = 0;
let quizAnsweredCurrent = false;
let vchatHistory = [];

// Shadowing Voice-Reactive Mic State
let shadowRecognition = null;
let shadowRecorder = null;
let shadowAudioUrl = '';
let shadowIsRecording = false;
let shadowMeterCtx = null;
let shadowMeterRaf = null;

function updatePrefSummaryPill() {
  if (!els.btnOpenTrSettings) return;
  const sLbl = LANG_LABELS[els.srcLang.value] || els.srcLang.value;
  const dLbl = LANG_LABELS[els.dstLang.value] || els.dstLang.value;
  const tLbl = TONE_SHORT[els.tone.value] || 'Phổ thông';
  els.btnOpenTrSettings.title = `Cài đặt Dịch thuật (${sLbl} → ${dLbl} · ${tLbl})`;
}

function persistTranslatePrefs() {
  try {
    const prefs = {
      sourceLang: els.srcLang.value || 'auto',
      targetLang: els.dstLang.value || 'vi',
      tone: els.tone.value || 'neutral',
      domain: els.domain.value || 'auto',
      keepTerms: Boolean(els.chkKeepTerms.checked),
      vidShowDst: els.chkVidShowDst ? Boolean(els.chkVidShowDst.checked) : true,
    };
    localStorage.setItem(TR_PREFS_KEY, JSON.stringify(prefs));
  } catch (_) {}
  updatePrefSummaryPill();
}

function applySavedTranslatePrefs() {
  try { glossaryText = localStorage.getItem(GLOSSARY_KEY) || ''; } catch (_) { glossaryText = ''; }
  if (els.glossaryInput) els.glossaryInput.value = glossaryText;
  try {
    const prefs = JSON.parse(localStorage.getItem(TR_PREFS_KEY) || '{}');
    if (prefs && typeof prefs === 'object') {
      if (prefs.sourceLang && els.srcLang.querySelector(`option[value="${CSS.escape(prefs.sourceLang)}"]`)) {
        els.srcLang.value = prefs.sourceLang;
      }
      if (prefs.targetLang && els.dstLang.querySelector(`option[value="${CSS.escape(prefs.targetLang)}"]`)) {
        els.dstLang.value = prefs.targetLang;
      }
      if (prefs.tone && els.tone.querySelector(`option[value="${CSS.escape(prefs.tone)}"]`)) {
        els.tone.value = prefs.tone;
      }
      if (prefs.domain && els.domain.querySelector(`option[value="${CSS.escape(prefs.domain)}"]`)) {
        els.domain.value = prefs.domain;
      }
      if (typeof prefs.keepTerms === 'boolean') {
        els.chkKeepTerms.checked = prefs.keepTerms;
      }
      if (typeof prefs.vidShowDst === 'boolean' && els.chkVidShowDst) {
        els.chkVidShowDst.checked = prefs.vidShowDst;
        vidDstMode = prefs.vidShowDst ? 'show' : 'hide';
        syncCcPopoverUi();
      }
    }
  } catch (_) {}
  updatePrefSummaryPill();
  if (typeof window.xyalliaEnhanceChoices === 'function') window.xyalliaEnhanceChoices(document.body);
}

function loadLocalPrefs() {
  try {
    const raw = JSON.parse(localStorage.getItem(VOCAB_KEY) || '[]');
    savedVocab = Array.isArray(raw) ? raw : [];
  } catch (_) { savedVocab = []; }
  try {
    const rawM = JSON.parse(localStorage.getItem(MASTERED_KEY) || '[]');
    masteredWords = new Set(Array.isArray(rawM) ? rawM : []);
  } catch (_) { masteredWords = new Set(); }
  try {
    const rawC = JSON.parse(localStorage.getItem(SAVED_CUES_KEY) || '[]');
    savedCues = Array.isArray(rawC) ? rawC : [];
  } catch (_) { savedCues = []; }
  if (els.vidSavedCueBadge) els.vidSavedCueBadge.textContent = String(savedCues.length);
  applySavedTranslatePrefs();
}

function persistMastered() {
  try { localStorage.setItem(MASTERED_KEY, JSON.stringify(Array.from(masteredWords).slice(0, 1000))); } catch (_) {}
}

function persistSavedCues() {
  try { localStorage.setItem(SAVED_CUES_KEY, JSON.stringify(savedCues.slice(0, 400))); } catch (_) {}
  if (els.vidSavedCueBadge) els.vidSavedCueBadge.textContent = String(savedCues.length);
}

function persistVocab() {
  try { localStorage.setItem(VOCAB_KEY, JSON.stringify(savedVocab.slice(0, 500))); } catch (_) {}
}

function speakText(text, langCode = 'en') {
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

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function renderClickableWords(container, sentence) {
  container.innerHTML = '';
  const tokens = String(sentence || '').split(/(\s+)/);
  for (const tok of tokens) {
    if (!tok.trim()) {
      container.append(document.createTextNode(tok));
      continue;
    }
    const span = document.createElement('span');
    span.className = 'tr-word-tok';
    span.textContent = tok;
    span.onclick = (e) => {
      e.stopPropagation();
      const cleaned = tok.replace(/^[^a-zA-Z0-9\u00C0-\u024F\u1E00-\u1EFF]+|[^a-zA-Z0-9\u00C0-\u024F\u1E00-\u1EFF-]+$/g, '');
      if (cleaned.length >= 2) openWordLookup(cleaned, sentence, e.clientX, e.clientY);
    };
    container.append(span);
  }
}

/* =========================================================
 * PDF PROFILE CARDS (6 Clear Plain-Vietnamese Modes)
 * ========================================================= */
function renderProfileCardList(container) {
  container.innerHTML = '';
  for (const prof of PDF_PROFILES) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tr-profile-card' + (prof.id === pdfProfile ? ' is-active' : '');
    btn.dataset.pid = prof.id;
    btn.innerHTML = `
      <span class="tr-profile-radio" aria-hidden="true"></span>
      <span class="tr-profile-info">
        <strong>${escapeHtml(prof.title)}</strong>
        <small>${escapeHtml(prof.desc)}</small>
      </span>
    `;
    btn.onclick = () => selectPdfProfile(prof.id);
    container.append(btn);
  }
}

function selectPdfProfile(profileId) {
  pdfProfile = profileId;
  const found = PDF_PROFILES.find((p) => p.id === profileId) || PDF_PROFILES[1];
  els.pdfProfileBadge.textContent = `Kiểu dịch: ${found.short} ▾`;
  for (const root of [els.inlineProfileCards, els.modalProfileCards]) {
    for (const card of root.querySelectorAll('[data-pid]')) {
      card.classList.toggle('is-active', card.dataset.pid === profileId);
    }
  }
  // Auto-align domain hint gently when user picks Medical or Math
  if (profileId === 'medical' && els.domain.value === 'auto') {
    els.domain.value = 'medical';
    if (typeof window.xyalliaEnhanceChoices === 'function') window.xyalliaEnhanceChoices(document.body);
  } else if (profileId === 'math_graph' && els.domain.value === 'auto') {
    els.domain.value = 'math_science';
    if (typeof window.xyalliaEnhanceChoices === 'function') window.xyalliaEnhanceChoices(document.body);
  }
}

/* =========================================================
 * TAB 1: CHAT-STYLE CONVERSATIONAL TRANSLATOR
 * ========================================================= */
function makeSvgIconBtn(svgHtml, title, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'tr-svg-btn';
  b.innerHTML = svgHtml;
  b.title = title;
  b.onclick = onClick;
  return b;
}

function flashCopyBtn(btn) {
  btn.innerHTML = SVG_CHECK;
  setTimeout(() => { btn.innerHTML = SVG_COPY; }, 1000);
}

function guessLangFromText(text, fallback = 'en') {
  if (/[\u00C0-\u024F\u1E00-\u1EFF]/.test(text || '')) return 'vi';
  return fallback === 'auto' ? 'en' : fallback;
}

async function translateTextNow() {
  const text = els.sourceInput.value.trim();
  if (!text) return;

  if (els.chatEmpty) els.chatEmpty.hidden = true;
  els.sourceInput.value = '';
  els.sourceInput.style.height = 'auto';
  els.charCount.textContent = '0 ký tự';
  els.btnTranslateText.disabled = true;
  els.textStatus.textContent = 'Đang dịch...';

  const turn = document.createElement('div');
  turn.className = 'tr-chat-turn';

  // User Bubble (Right)
  const uRow = document.createElement('div');
  uRow.className = 'tr-msg-row is-user';
  const uBub = document.createElement('div');
  uBub.className = 'tr-bubble';
  const uTxt = document.createElement('div');
  uTxt.className = 'tr-bubble-text';
  renderClickableWords(uTxt, text);
  const uFoot = document.createElement('div');
  uFoot.className = 'tr-bubble-foot';
  const uActs = document.createElement('div');
  uActs.className = 'tr-bubble-acts';
  let detectedSrc = els.srcLang.value;
  uActs.append(
    makeSvgIconBtn(SVG_SPEAKER, 'Đọc văn bản gốc', () => speakText(text, guessLangFromText(text, detectedSrc))),
    makeSvgIconBtn(SVG_COPY, 'Sao chép văn bản gốc', (e) => {
      navigator.clipboard.writeText(text).catch(() => {});
      flashCopyBtn(e.currentTarget);
    }),
  );
  uFoot.append(document.createElement('span'), uActs);
  uBub.append(uTxt, uFoot);
  uRow.append(uBub);

  // AI Translation Bubble (Left)
  const aRow = document.createElement('div');
  aRow.className = 'tr-msg-row is-ai';
  const aBub = document.createElement('div');
  aBub.className = 'tr-bubble';
  const aTxt = document.createElement('div');
  aTxt.className = 'tr-bubble-text tr-muted';
  aTxt.textContent = 'AI đang dịch...';
  aBub.append(aTxt);
  aRow.append(aBub);

  turn.append(uRow, aRow);
  els.chatFeed.append(turn);
  els.chatFeed.scrollTop = els.chatFeed.scrollHeight;

  const targetLang = els.dstLang.value;
  const toneVal = els.tone.value;
  const showPairs = els.chkBilingualMode.checked;

  try {
    const res = await fetch('/api/translate/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        sourceLang: els.srcLang.value,
        targetLang,
        tone: toneVal,
        domain: els.domain.value,
        keepTerms: els.chkKeepTerms.checked,
        glossary: glossaryText,
        bilingual: showPairs,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) {
      throw new Error(data.error || `AI tạm thời quá tải (HTTP ${res.status}). Hãy thử lại sau vài giây.`);
    }

    const translated = String(data.translation || '').trim();
    if (data.detectedLang) detectedSrc = String(data.detectedLang).toLowerCase();

    aTxt.className = 'tr-bubble-text';
    aTxt.textContent = translated;

    const terms = Array.isArray(data.preservedTerms) ? data.preservedTerms : [];
    if (terms.length) {
      const tw = document.createElement('div');
      tw.className = 'tr-terms-wrap';
      for (const term of terms) {
        const chip = document.createElement('button');
        chip.type = 'button';
        chip.className = 'tr-term-chip';
        chip.textContent = term;
        chip.title = 'Thuật ngữ giữ nguyên · Bấm để tra Định nghĩa AI';
        chip.onclick = () => openWordLookup(term, text.slice(0, 500));
        tw.append(chip);
      }
      aBub.append(tw);
    }

    const pairs = Array.isArray(data.pairs) ? data.pairs : [];
    if (showPairs && pairs.length > 1) {
      const pw = document.createElement('div');
      pw.className = 'tr-bubble-pairs';
      for (const p of pairs) {
        const prow = document.createElement('div');
        prow.className = 'tr-bubble-pair-row';
        const pSrc = document.createElement('div');
        pSrc.className = 'tr-bubble-pair-src';
        renderClickableWords(pSrc, p.src || '');
        const pDst = document.createElement('div');
        pDst.className = 'tr-bubble-pair-dst';
        pDst.textContent = p.dst || '';
        prow.append(pSrc, pDst);
        pw.append(prow);
      }
      aBub.append(pw);
    }

    const aFoot = document.createElement('div');
    aFoot.className = 'tr-bubble-foot';
    const meta = document.createElement('span');
    meta.className = 'tr-muted';
    meta.style.fontSize = '11.5px';
    meta.textContent = `${(detectedSrc || 'AUTO').toUpperCase()} → ${targetLang.toUpperCase()} · ${TONE_SHORT[toneVal] || toneVal}`;
    const aActs = document.createElement('div');
    aActs.className = 'tr-bubble-acts';
    aActs.append(
      makeSvgIconBtn(SVG_SPEAKER, 'Đọc lời dịch', () => speakText(translated, targetLang)),
      makeSvgIconBtn(SVG_COPY, 'Sao chép lời dịch', (e) => {
        navigator.clipboard.writeText(translated).catch(() => {});
        flashCopyBtn(e.currentTarget);
      }),
    );
    aFoot.append(meta, aActs);
    aBub.append(aFoot);
    els.textStatus.textContent = '';
  } catch (err) {
    aTxt.className = 'tr-bubble-text';
    aTxt.style.color = 'var(--tr-danger)';
    aTxt.textContent = err.message || 'Không thể kết nối AI.';
    els.textStatus.textContent = 'Lỗi dịch';
  } finally {
    els.btnTranslateText.disabled = false;
    els.chatFeed.scrollTop = els.chatFeed.scrollHeight;
  }
}

/* =========================================================
 * TRANCY-STYLE RIGHT-SIDE DEEP AI DICTIONARY DRAWER
 * ========================================================= */
function updateDrawerHeaderButtons() {
  if (!currentLookupEntry) return;
  const key = (currentLookupEntry.word || '').toLowerCase();
  const exists = savedVocab.some((v) => (v.word || '').toLowerCase() === key);
  els.wpSaveBtn.textContent = exists ? '♥' : '♡';
  els.wpSaveBtn.classList.toggle('is-active', exists);
  els.wpSaveBtn.title = exists ? 'Bỏ lưu từ này' : 'Lưu vào kho từ vựng';

  const mastered = masteredWords.has(key);
  els.wpMasterBtn.classList.toggle('is-active', mastered);
  els.wpMasterBtn.title = mastered ? 'Đã thuộc từ này (bấm để bỏ đánh dấu)' : 'Đánh dấu đã thuộc';
}

function highlightWordInSentence(sentence, targetWord) {
  const safeSentence = escapeHtml(sentence || '');
  const clean = String(targetWord || '').trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  if (!clean || clean.length < 2) return safeSentence;
  // Match target word and common inflections (s, es, ed, ing)
  const stem = clean.length >= 4 ? clean.replace(/e$/i, '') : clean;
  const re = new RegExp(`\\b(${clean}|${stem}(?:e?s|e?d|ing))\\b`, 'gi');
  return safeSentence.replace(re, '<span class="tr-dd-hl">$1</span>');
}

function renderDictionaryDrawerBody(entry) {
  const parts = [];
  const head = entry.word || '';

  // 1. Contextual AI Definition Highlight Card
  if (entry.contextMeaning) {
    parts.push(`
      <div class="tr-dd-ctx-card">
        <strong>Định nghĩa AI theo ngữ cảnh</strong>
        <div>${escapeHtml(entry.contextMeaning)}</div>
      </div>
    `);
  }

  // 2. Part-of-Speech Sections with Numbered Meanings + English Def + Bilingual Examples
  for (const sec of entry.posSections || []) {
    const sensesHtml = (sec.senses || []).map((s, idx) => `
      <div class="tr-dd-sense">
        <div class="tr-dd-sense-title"><span class="tr-dd-sense-num">${idx + 1}.</span>${escapeHtml(s.meaning || '')}</div>
        ${s.enDef ? `<div class="tr-dd-sense-en">${escapeHtml(s.enDef)}</div>` : ''}
        ${s.exampleSrc ? `
          <div class="tr-dd-sense-ex">
            <div>${highlightWordInSentence(s.exampleSrc, head)}</div>
            ${s.exampleDst ? `<small>${escapeHtml(s.exampleDst)}</small>` : ''}
          </div>
        ` : ''}
      </div>
    `).join('');
    parts.push(`
      <div class="tr-dd-pos-block">
        <div class="tr-dd-pos-head">
          <span class="tr-pos-pill">${escapeHtml(sec.pos || '')}</span>
          <span class="tr-dd-pos-lbl">${escapeHtml(sec.posLabel || '')}</span>
        </div>
        ${sensesHtml}
      </div>
    `);
  }

  // 3. Word Forms / Inflections Card
  if (Array.isArray(entry.wordForms) && entry.wordForms.length) {
    const items = entry.wordForms
      .map((f) => `<div class="tr-dd-form-item"><span>${escapeHtml(f.label)}</span><strong>${escapeHtml(f.form)}</strong></div>`)
      .join('');
    parts.push(`<div class="tr-dd-forms-card">${items}</div>`);
  }

  // 4. Etymology (Từ nguyên)
  if (entry.etymology) {
    parts.push(`
      <div>
        <div class="tr-dd-sec-title">Từ nguyên</div>
        <div class="tr-dd-etym">${escapeHtml(entry.etymology)}</div>
      </div>
    `);
  }

  // 5. Examples with per-sentence crisp SVG audio speakers
  if (Array.isArray(entry.examples) && entry.examples.length) {
    const exItems = entry.examples.map((ex, i) => `
      <div class="tr-dd-ex-item">
        <div class="tr-dd-ex-src" style="display:flex;align-items:flex-start;justify-content:space-between;gap:6px">
          <span>${highlightWordInSentence(ex.src, head)}</span>
          <button type="button" class="tr-svg-btn" data-spk-idx="${i}" title="Nghe câu ví dụ" style="flex-shrink:0">${SVG_SPEAKER}</button>
        </div>
        <div class="tr-dd-ex-dst">${escapeHtml(ex.dst || '')}</div>
      </div>
    `).join('');
    parts.push(`
      <div>
        <div class="tr-dd-sec-title">Ví dụ</div>
        <div class="tr-dd-ex-list">${exItems}</div>
      </div>
    `);
  }

  // 6. Bottom 3 Interactive Tabs: Cụm từ | Từ đồng nghĩa | Từ liên quan
  const colls = Array.isArray(entry.collocations) ? entry.collocations : [];
  const syns = Array.isArray(entry.synonyms) ? entry.synonyms : [];
  const rels = Array.isArray(entry.relatedWords) ? entry.relatedWords : [];
  if (colls.length || syns.length || rels.length) {
    parts.push(`
      <div>
        <div class="tr-dd-tabs" id="ddRelTabs">
          <button type="button" class="tr-dd-tab is-active" data-rtab="colloc">Cụm từ <em>${colls.length}</em></button>
          <button type="button" class="tr-dd-tab" data-rtab="syn">Từ đồng nghĩa <em>${syns.length}</em></button>
          <button type="button" class="tr-dd-tab" data-rtab="rel">Từ liên quan <em>${rels.length}</em></button>
        </div>
        <div class="tr-dd-tab-list" id="ddRelList"></div>
      </div>
    `);
  }

  els.wpBody.innerHTML = parts.join('') || '<div class="tr-muted">Không có thêm chi tiết.</div>';

  // Bind example audio buttons
  for (const btn of els.wpBody.querySelectorAll('[data-spk-idx]')) {
    btn.onclick = () => {
      const ex = entry.examples[Number(btn.dataset.spkIdx)];
      if (ex && ex.src) speakText(ex.src, 'en-US');
    };
  }

  // Bind 3 interactive bottom tabs
  const relTabs = els.wpBody.querySelector('#ddRelTabs');
  const relList = els.wpBody.querySelector('#ddRelList');
  if (relTabs && relList) {
    const renderTabContent = (tabName) => {
      const data = tabName === 'colloc'
        ? colls.map((c) => ({ term: c.phrase, meaning: c.meaning }))
        : tabName === 'syn'
          ? syns.map((s) => ({ term: s.word, meaning: s.meaning }))
          : rels.map((r) => ({ term: r.word, meaning: r.meaning }));
      relList.innerHTML = data.length
        ? data.map((it) => `
          <button type="button" class="tr-dd-rel-item" data-lookup-term="${escapeHtml(it.term)}">
            <strong>${escapeHtml(it.term)}</strong>
            <small>${escapeHtml(it.meaning || '')}</small>
          </button>
        `).join('')
        : '<div class="tr-muted" style="padding:8px 4px">Chưa có mục nào.</div>';
      for (const itemBtn of relList.querySelectorAll('[data-lookup-term]')) {
        itemBtn.onclick = () => openWordLookup(itemBtn.dataset.lookupTerm, '');
      }
    };
    renderTabContent('colloc');
    relTabs.addEventListener('click', (e) => {
      const tb = e.target.closest('[data-rtab]');
      if (!tb) return;
      for (const b of relTabs.querySelectorAll('[data-rtab]')) b.classList.toggle('is-active', b === tb);
      renderTabContent(tb.dataset.rtab);
    });
  }
}

async function openWordLookup(word, sentence) {
  const cleanWord = String(word || '').trim();
  if (!cleanWord) return;
  currentLookupEntry = null;
  currentAnalyzedSentence = '';
  if (els.wpDrawerTitle) els.wpDrawerTitle.textContent = 'Định nghĩa AI';
  els.wpWord.classList.remove('is-sentence');
  els.wpWord.textContent = cleanWord;
  els.wpTechTag.hidden = true;
  if (els.wpPhoneticRow) els.wpPhoneticRow.hidden = false;
  if (els.wpSentSpeakRow) els.wpSentSpeakRow.hidden = true;
  els.wpIpaUk.textContent = '...';
  els.wpIpaUs.textContent = '...';
  els.wpBaseForm.textContent = '';
  els.wpBody.innerHTML = '<div class="tr-muted">Đang tra từ điển AI chuyên sâu (từ loại, biến thể, từ nguyên, cụm từ)...</div>';
  els.wpSaveBtn.textContent = '♡';
  els.wpSaveBtn.classList.remove('is-active');
  els.wpMasterBtn.classList.remove('is-active');

  const enc = encodeURIComponent(cleanWord.toLowerCase());
  const slug = encodeURIComponent(cleanWord.toLowerCase().replace(/\s+/g, '-'));
  els.wpExtOxford.href = `https://www.oxfordlearnersdictionaries.com/definition/english/${slug}`;
  els.wpExtLongman.href = `https://www.ldoceonline.com/dictionary/${slug}`;
  els.wpExtCambridge.href = `https://dictionary.cambridge.org/dictionary/english/${slug}?q=${enc}`;

  els.dictDrawer.hidden = false;

  try {
    const res = await fetch('/api/translate/lookup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word: cleanWord,
        sentence: sentence || '',
        targetLang: els.dstLang.value,
        domain: els.domain.value,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) throw new Error(data.error || 'Không tra được từ này.');

    const entry = data.entry || {};
    const uk = entry.phoneticUk || entry.phonetic || '';
    const us = entry.phoneticUs || entry.phonetic || uk;
    currentLookupEntry = {
      word: entry.word || cleanWord,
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

    els.wpWord.textContent = currentLookupEntry.word;
    els.wpTechTag.hidden = !currentLookupEntry.isTechnicalTerm;
    els.wpIpaUk.textContent = currentLookupEntry.phoneticUk || '—';
    els.wpIpaUs.textContent = currentLookupEntry.phoneticUs || '—';
    els.wpBaseForm.textContent = currentLookupEntry.baseForm;
    updateDrawerHeaderButtons();
    renderDictionaryDrawerBody(currentLookupEntry);
  } catch (err) {
    els.wpBody.innerHTML = `<div style="color:var(--tr-danger)">${escapeHtml(err.message || 'Lỗi tra từ.')}</div>`;
  }
}

/* =========================================================
 * TAB 2: LAYOUT-PRESERVING SIDE-BY-SIDE PDF TRANSLATOR
 * ========================================================= */
async function loadPdfJs() {
  if (!pdfjsLibPromise) {
    pdfjsLibPromise = import('/notepad/vendor/pdf.min.mjs').then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = '/notepad/vendor/pdf.worker.min.mjs';
      return lib;
    });
  }
  return pdfjsLibPromise;
}

function isMathOrPureNumeric(text, strictMath = false, mathCharRatio = 0) {
  const t = text.trim();
  if (!t) return true;
  if (/^[\d\s.,:%\-–—/()[\]+*=<>|↦→←]+$/.test(t)) return true;
  if (mathCharRatio >= 0.55 && t.length <= 80) return true;
  const words = t.match(/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]{3,}/g) || [];
  const mathSyms = (t.match(/[∑∫√≤≥≈≠±×÷∈∀∃αβγθλσμΔ∇∂∞=^_↦→]/g) || []).length;
  if (words.length === 0) return true;
  if (mathSyms >= 3 && words.length <= 2) return true;
  if (strictMath && (mathSyms >= 1 && words.length <= 2 && t.length <= 32)) return true;
  return false;
}

function normalizeExtractedMath(text) {
  return String(text || '')
    // Fix common LaTeX CMSY \mapsto glyph extraction artifact ("7→", "7 ->", "7 -")
    .replace(/([A-Za-zℝℕℤ])\s*7\s*[→\-–>]\s*([A-Za-zℝℕℤ])/g, '$1 ↦ $2')
    .replace(/\s+\^\s*\{/g, '^{')
    .replace(/\s+_\s*\{/g, '_{')
    .replace(/\s+/g, ' ')
    .trim();
}

function formatMathSafeHtml(text) {
  let s = escapeHtml(text || '');
  s = s.replace(/\^\{([^}]{1,24})\}/g, '<sup class="tr-msup">$1</sup>');
  s = s.replace(/_\{([^}]{1,24})\}/g, '<sub class="tr-msub">$1</sub>');
  s = s.replace(/(?<![A-Za-z0-9>])([xyzfghXYθθαβγλσμ])(?=<(?:sub|sup) class="tr-m)/g, '<span class="tr-math-var">$1</span>');
  return s;
}

function blockCacheKey(text) {
  return String(text || '').replace(/\s+/g, ' ').trim().toLowerCase();
}

function lookupBlockTranslation(trMap, block) {
  if (!trMap || !block) return '';
  return trMap.get(blockCacheKey(block.text)) || trMap.get(block.id) || '';
}

/* Probe whether a narrow block sits inside a black-and-white vector flowchart box or colored artwork */
function hasSurroundingBoxBorder(ctx, b, dpr) {
  if (!ctx || b.w > 220 || b.lineCount > 3) return false;
  try {
    const pad = 12;
    const x0 = Math.max(0, Math.round((b.x - pad) * dpr));
    const y0 = Math.max(0, Math.round((b.y - pad) * dpr));
    const x1 = Math.min(ctx.canvas.width - 1, Math.round((b.x + b.w + pad) * dpr));
    const y1 = Math.min(ctx.canvas.height - 1, Math.round((b.y + b.h + pad) * dpr));
    if (x1 <= x0 + 6 || y1 <= y0 + 6) return false;

    const scanLine = (sx, sy, dx, dy, steps) => {
      let dark = 0;
      for (let i = 0; i < steps; i++) {
        const px = Math.max(0, Math.min(ctx.canvas.width - 1, Math.round(sx + dx * i)));
        const py = Math.max(0, Math.min(ctx.canvas.height - 1, Math.round(sy + dy * i)));
        const p = ctx.getImageData(px, py, 1, 1).data;
        if ((0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]) < 150) dark++;
      }
      return dark;
    };
    const midY = (y0 + y1) / 2;
    const midX = (x0 + x1) / 2;
    const leftEdge = scanLine(x0, midY, 1, 0, Math.min(18, Math.round(pad * dpr))) > 0;
    const rightEdge = scanLine(x1, midY, -1, 0, Math.min(18, Math.round(pad * dpr))) > 0;
    const topEdge = scanLine(midX, y0, 0, 1, Math.min(18, Math.round(pad * dpr))) > 0;
    const botEdge = scanLine(midX, y1, 0, -1, Math.min(18, Math.round(pad * dpr))) > 0;
    const hits = (leftEdge ? 1 : 0) + (rightEdge ? 1 : 0) + (topEdge ? 1 : 0) + (botEdge ? 1 : 0);
    return hits >= 3;
  } catch (_) {
    return false;
  }
}

function isTocOrListStart(text) {
  const t = text.trim();
  return /^((\d+(\.\d+)*)[\.\)\s]+|[•▪◦●\-–—\*]\s+|(Chapter|Section|Part|Figure|Table|Appendix)\s+\d+)/i.test(t);
}

function pdfjsLibSyncTransform(m1, m2) {
  return [
    m1[0] * m2[0] + m1[2] * m2[1],
    m1[1] * m2[0] + m1[3] * m2[1],
    m1[0] * m2[2] + m1[2] * m2[3],
    m1[1] * m2[2] + m1[3] * m2[3],
    m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
    m1[1] * m2[4] + m1[3] * m2[5] + m1[5],
  ];
}

/* Probe whether a short isolated text box sits directly inside colored artwork / diagram / graph */
function isOverGraphicalRegion(ctx, b, dpr) {
  if (!ctx || b.w > 220 || b.lineCount > 2) return false;
  try {
    const pad = 4;
    const rx = Math.max(0, Math.round((b.x - pad) * dpr));
    const ry = Math.max(0, Math.round((b.y - pad) * dpr));
    const rw = Math.max(4, Math.min(ctx.canvas.width - rx, Math.round((b.w + pad * 2) * dpr)));
    const rh = Math.max(4, Math.min(ctx.canvas.height - ry, Math.round((b.h + pad * 2) * dpr)));
    const data = ctx.getImageData(rx, ry, rw, rh).data;
    let colored = 0, total = 0;
    for (let i = 0; i < data.length; i += 24) {
      const r = data[i], g = data[i + 1], bl = data[i + 2];
      const sat = Math.max(r, g, bl) - Math.min(r, g, bl);
      const lum = 0.299 * r + 0.587 * g + 0.114 * bl;
      if (sat > 26 || (lum > 70 && lum < 232)) colored++;
      total++;
    }
    return total > 0 && (colored / total) >= 0.28;
  } catch (_) {
    return false;
  }
}

function detectFontStyleFamily(fontName, fontFamily) {
  const desc = `${fontName || ''} ${fontFamily || ''}`.toLowerCase();
  if (/cmtt|lmtt|courier|consolas|monospace|\bmono\b|inconsolata|fira\s*code|jetbrains|menlo|monaco/.test(desc)) {
    return 'mono';
  }
  if (/cmss|lmss|sans-serif|\bsans\b|arial|helvetica|inter|roboto|segoe|calibri|verdana|tahoma|lato|montserrat|avenir|futura|myriad/.test(desc)) {
    return 'sans';
  }
  if (/cmr|cmbx|cmti|cmsl|cmmi|lmr|lmbx|times|georgia|garamond|palatino|serif|cambria|bookman|charter|minion|stix|baskerville|caslon|century/.test(desc)) {
    return 'serif';
  }
  return 'sans';
}

function hasVerticalInkBarrier(ctx, x1, x2, yTop, yBot, dpr) {
  if (!ctx || x2 <= x1 + 2) return false;
  try {
    const sx0 = Math.max(0, Math.round((x1 + 1) * dpr));
    const sx1 = Math.min(ctx.canvas.width - 1, Math.round((x2 - 1) * dpr));
    const sy0 = Math.max(0, Math.round((yTop - 3) * dpr));
    const sy1 = Math.min(ctx.canvas.height - 1, Math.round((yBot + 3) * dpr));
    const rw = sx1 - sx0;
    const rh = sy1 - sy0;
    if (rw < 2 || rh < 4) return false;
    const data = ctx.getImageData(sx0, sy0, rw, rh).data;
    // Detect continuous vertical line (table rule | or box border)
    for (let cx = 0; cx < rw; cx++) {
      let darkCol = 0;
      for (let cy = 0; cy < rh; cy++) {
        const idx = (cy * rw + cx) * 4;
        const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
        if (lum < 155) darkCol++;
      }
      if (darkCol >= Math.max(6, rh * 0.62)) return true;
    }
    // Detect horizontal arrow / connector inside the gap
    if (rw >= Math.round(7 * dpr)) {
      for (let cy = 0; cy < rh; cy++) {
        let darkRun = 0;
        for (let cx = 0; cx < rw; cx++) {
          const idx = (cy * rw + cx) * 4;
          const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
          if (lum < 155) {
            darkRun++;
            if (darkRun >= Math.max(6, rw * 0.45)) return true;
          } else {
            darkRun = 0;
          }
        }
      }
    }
    return false;
  } catch (_) {
    return false;
  }
}

function hasHorizontalInkRule(ctx, xLeft, xRight, yTop, yBot, dpr) {
  if (!ctx || yBot < yTop - 2) return false;
  try {
    const sx0 = Math.max(0, Math.round(xLeft * dpr));
    const sx1 = Math.min(ctx.canvas.width - 1, Math.round(xRight * dpr));
    const sy0 = Math.max(0, Math.round((yTop - 2) * dpr));
    const sy1 = Math.min(ctx.canvas.height - 1, Math.round((yBot + 2) * dpr));
    const rw = sx1 - sx0;
    const rh = sy1 - sy0;
    if (rw < Math.round(16 * dpr) || rh < 1) return false;
    const data = ctx.getImageData(sx0, sy0, rw, rh).data;
    const needed = Math.max(Math.round(18 * dpr), Math.round(Math.min(rw, 160 * dpr) * 0.48));
    for (let cy = 0; cy < rh; cy++) {
      let run = 0;
      for (let cx = 0; cx < rw; cx++) {
        const idx = (cy * rw + cx) * 4;
        const lum = 0.299 * data[idx] + 0.587 * data[idx + 1] + 0.114 * data[idx + 2];
        if (lum < 160) {
          run++;
          if (run >= needed) return true;
        } else {
          run = 0;
        }
      }
    }
    return false;
  } catch (_) {
    return false;
  }
}

function parseRgbCss(bg) {
  const m = String(bg || '').match(/rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)/i);
  if (m) return [Number(m[1]), Number(m[2]), Number(m[3])];
  return [255, 255, 255];
}

function eraseRectPreservingRules(origCtx, transCtx, mx, my, mw, mh, bg, dpr) {
  if (!transCtx) return;
  if (!origCtx || mw <= 2 || mh <= 2) {
    transCtx.fillStyle = bg;
    transCtx.fillRect(mx, my, mw, mh);
    return;
  }
  try {
    const cw = origCtx.canvas.width;
    const ch = origCtx.canvas.height;
    const x0 = Math.max(0, Math.min(cw - 1, mx));
    const y0 = Math.max(0, Math.min(ch - 1, my));
    const w = Math.max(1, Math.min(cw - x0, mw));
    const h = Math.max(1, Math.min(ch - y0, mh));

    const pad = Math.round(6 * dpr);
    const sx0 = Math.max(0, x0 - pad);
    const sy0 = Math.max(0, y0 - pad);
    const sw = Math.min(cw - sx0, w + pad * 2);
    const sh = Math.min(ch - sy0, h + pad * 2);
    const src = origCtx.getImageData(sx0, sy0, sw, sh).data;

    const minHRun = Math.max(Math.round(36 * dpr), Math.round(w * 0.52));
    const minVRun = Math.max(Math.round(sh * 0.84), Math.round(28 * dpr));
    const keepMask = new Uint8Array(sw * sh);

    for (let cy = 0; cy < sh; cy++) {
      let runStart = -1;
      for (let cx = 0; cx <= sw; cx++) {
        let dark = false;
        if (cx < sw) {
          const i = (cy * sw + cx) * 4;
          dark = (0.299 * src[i] + 0.587 * src[i + 1] + 0.114 * src[i + 2]) < 155;
        }
        if (dark) {
          if (runStart < 0) runStart = cx;
        } else if (runStart >= 0) {
          if (cx - runStart >= minHRun) {
            for (let k = runStart; k < cx; k++) keepMask[cy * sw + k] = 1;
          }
          runStart = -1;
        }
      }
    }

    for (let cx = 0; cx < sw; cx++) {
      let runStart = -1;
      for (let cy = 0; cy <= sh; cy++) {
        let dark = false;
        if (cy < sh) {
          const i = (cy * sw + cx) * 4;
          dark = (0.299 * src[i] + 0.587 * src[i + 1] + 0.114 * src[i + 2]) < 155;
        }
        if (dark) {
          if (runStart < 0) runStart = cy;
        } else if (runStart >= 0) {
          if (cy - runStart >= minVRun) {
            for (let k = runStart; k < cy; k++) keepMask[k * sw + cx] = 1;
          }
          runStart = -1;
        }
      }
    }

    const [br, bgc, bb] = parseRgbCss(bg);
    const dstImg = transCtx.getImageData(x0, y0, w, h);
    const dst = dstImg.data;
    const ox = x0 - sx0;
    const oy = y0 - sy0;

    for (let cy = 0; cy < h; cy++) {
      for (let cx = 0; cx < w; cx++) {
        const ki = (cy + oy) * sw + (cx + ox);
        if (keepMask[ki]) continue;
        const di = (cy * w + cx) * 4;
        dst[di] = br;
        dst[di + 1] = bgc;
        dst[di + 2] = bb;
        dst[di + 3] = 255;
      }
    }
    transCtx.putImageData(dstImg, x0, y0);
  } catch (_) {
    transCtx.fillStyle = bg;
    transCtx.fillRect(mx, my, mw, mh);
  }
}

async function extractPageBlocks(pdfPage, viewport, targetPageNum, origCtx = null, dpr = 1) {
  const tc = await pdfPage.getTextContent();
  const styles = tc.styles || {};
  const rawItems = [];

  for (const it of tc.items || []) {
    const str = String(it.str || '');
    if (!str.trim()) continue;
    const tx = pdfjsLibSyncTransform(viewport.transform, it.transform);
    const fontSize = Math.max(6, Math.hypot(tx[2], tx[3]) || Math.hypot(tx[0], tx[1]) || 12);
    const rawFontSize = fontSize / (viewport.scale || 1);
    const x = tx[4];
    const baselineY = tx[5];
    const h = Math.max(fontSize * 1.12, (it.height || 0) * viewport.scale);
    const y = baselineY - fontSize * 0.88;
    const w = Math.max(3, (it.width || 0) * viewport.scale);
    const fontMeta = styles[it.fontName] || {};
    const fontFamily = String(fontMeta.fontFamily || it.fontName || '').toLowerCase();
    const fontDesc = String(it.fontName || '') + ' ' + fontFamily;
    const isBold = /bold|black|heavy|semibold|demi|medi/i.test(fontDesc);
    const isItalic = /italic|oblique/i.test(fontDesc);
    const isMathFont = /(cmmi|cmsy|cmex|msbm|msam|eufm|eurm|math|symbol|mt2)/i.test(fontDesc);
    const hasExplicitSans = /cmss|lmss|arial|helvetica|inter|roboto|segoe|calibri|verdana|tahoma|lato|montserrat|avenir|futura|myriad/i.test(fontDesc);
    const fontStyleFamily = detectFontStyleFamily(it.fontName, fontMeta.fontFamily);
    rawItems.push({ str, x, y, w, h, baselineY, fontSize, rawFontSize, isBold, isItalic, isMathFont, hasExplicitSans, fontStyleFamily, hasEOL: !!it.hasEOL });
  }

  if (!rawItems.length) return [];

  const pageHasMathOrSerif = rawItems.some((it) => it.isMathFont || it.fontStyleFamily === 'serif' || /[ℝℕℤ∑∫√≤≥≈≠±∈∀∃αβγθλσμΔ∇∂∞↦]/.test(it.str));
  const pageHasExplicitSans = rawItems.filter((it) => it.hasExplicitSans).length > rawItems.length * 0.35;
  const pageDefaultFamily = (pageHasMathOrSerif || (!pageHasExplicitSans && (pdfProfile === 'science' || pdfProfile === 'math_graph' || pdfProfile === 'social')))
    ? 'serif'
    : 'sans';

  rawItems.sort((a, b) => (Math.round(a.baselineY / 6) - Math.round(b.baselineY / 6)) || (b.fontSize - a.fontSize) || (a.x - b.x));
  const lines = [];
  for (const it of rawItems) {
    let targetLine = null;
    for (let i = lines.length - 1; i >= Math.max(0, lines.length - 16); i--) {
      const ln = lines[i];
      const maxFs = Math.max(ln.fontSize, it.fontSize);
      const minFs = Math.min(ln.fontSize, it.fontSize);
      const vOverlap = Math.min(ln.y + ln.h, it.y + it.h) - Math.max(ln.y, it.y);
      const minH = Math.min(ln.h, it.h);
      const isTinyScript = it.fontSize < ln.fontSize * 0.88 && it.str.trim().length <= 10;
      const dy = it.baselineY - ln.baselineY;
      const sameBaseline = Math.abs(dy) <= maxFs * 0.52 || vOverlap >= minH * 0.45
        || (isTinyScript && Math.abs(dy) <= ln.fontSize * 0.94);
      if (sameBaseline) {
        const gapRight = it.x - (ln.x + ln.w);
        const gapLeft = ln.x - (it.x + it.w);
        const horizGap = Math.max(gapRight, gapLeft);
        const maxGap = isTinyScript ? Math.max(10, ln.fontSize * 1.05) : Math.max(11, maxFs * 1.18);
        if (horizGap < maxGap) {
          if (!isTinyScript && horizGap >= 3) {
            const gx1 = gapRight >= gapLeft ? (ln.x + ln.w) : (it.x + it.w);
            const gx2 = gapRight >= gapLeft ? it.x : ln.x;
            const gy1 = Math.min(ln.y, it.y);
            const gy2 = Math.max(ln.y + ln.h, it.y + it.h);
            if (hasVerticalInkBarrier(origCtx, gx1, gx2, gy1, gy2, dpr)) continue;
          }
          targetLine = ln;
          if (isTinyScript && dy < -minFs * 0.18) it.script = 'sup';
          else if (isTinyScript && dy > minFs * 0.18) it.script = 'sub';
          break;
        }
      }
    }
    if (!targetLine) {
      lines.push({
        items: [it],
        x: it.x, y: it.y, w: it.w, h: it.h,
        baselineY: it.baselineY,
        fontSize: it.fontSize,
        rawFontSize: it.rawFontSize,
        isBold: it.isBold,
        isItalic: it.isItalic,
        fontStyleFamily: it.fontStyleFamily === 'mono' ? 'mono' : pageDefaultFamily,
      });
    } else {
      targetLine.items.push(it);
      const x1 = Math.min(targetLine.x, it.x);
      const x2 = Math.max(targetLine.x + targetLine.w, it.x + it.w);
      const y1 = Math.min(targetLine.y, it.y);
      const y2 = Math.max(targetLine.y + targetLine.h, it.y + it.h);
      targetLine.x = x1; targetLine.y = y1; targetLine.w = x2 - x1; targetLine.h = y2 - y1;
      targetLine.isBold = targetLine.isBold || it.isBold;
      targetLine.isItalic = targetLine.isItalic && it.isItalic;
    }
  }

  const scriptOrder = (it) => (it.script === 'sup' ? 2 : (it.script === 'sub' ? 1 : 0));
  for (const ln of lines) {
    ln.items.sort((a, b) => (Math.abs(a.x - b.x) <= 3.2 ? (scriptOrder(a) - scriptOrder(b)) : (a.x - b.x)));
    let txt = '';
    let fsWeightSum = 0, rawFsWeightSum = 0, charWeight = 0, mathChars = 0, totalChars = 0;
    const famWeights = { serif: 0, sans: 0, mono: 0 };
    let i = 0;
    while (i < ln.items.length) {
      const cur = ln.items[i];
      if (i > 0 && !cur.script) {
        const prev = ln.items[i - 1];
        const gap = cur.x - (prev.x + prev.w);
        if (gap > Math.min(cur.fontSize, prev.fontSize) * 0.14 && !txt.endsWith(' ') && !cur.str.startsWith(' ')) txt += ' ';
      }
      if (cur.script === 'sup' || cur.script === 'sub') {
        const kind = cur.script;
        let run = cur.str.trim();
        let j = i + 1;
        while (j < ln.items.length && ln.items[j].script === kind && (ln.items[j].x - (ln.items[j - 1].x + ln.items[j - 1].w)) < cur.fontSize * 0.95) {
          run += ln.items[j].str.trim();
          j++;
        }
        txt += kind === 'sup' ? `^{${run}}` : `_{${run}}`;
        mathChars += run.length;
        totalChars += run.length;
        i = j;
        continue;
      }
      txt += cur.str;
      const cw = Math.max(1, cur.str.trim().length);
      if (cur.isMathFont) mathChars += cw;
      totalChars += cw;
      fsWeightSum += cur.fontSize * cw;
      rawFsWeightSum += cur.rawFontSize * cw;
      const effFam = cur.fontStyleFamily === 'mono' ? 'mono' : (cur.hasExplicitSans ? 'sans' : pageDefaultFamily);
      famWeights[effFam] = (famWeights[effFam] || 0) + cw;
      charWeight += cw;
      i++;
    }
    ln.text = normalizeExtractedMath(txt);
    ln.mathCharRatio = totalChars > 0 ? (mathChars / totalChars) : 0;
    ln.fontStyleFamily = famWeights.mono > Math.max(famWeights.serif, famWeights.sans)
      ? 'mono'
      : (famWeights.serif >= famWeights.sans ? 'serif' : 'sans');
    if (charWeight > 0) {
      ln.fontSize = fsWeightSum / charWeight;
      ln.rawFontSize = rawFsWeightSum / charWeight;
    }
  }

  const midX = viewport.width / 2;
  const leftLines = lines.filter((l) => l.x + l.w <= midX + 24);
  const rightLines = lines.filter((l) => l.x >= midX - 24);
  const isTwoCol = leftLines.length >= 6 && rightLines.length >= 6 && (leftLines.length + rightLines.length >= lines.length * 0.72);
  let ordered = lines;
  if (isTwoCol) {
    const fullSpan = lines.filter((l) => !(l.x + l.w <= midX + 24) && !(l.x >= midX - 24));
    const topSpan = fullSpan.filter((l) => l.y < viewport.height * 0.35).sort((a, b) => a.y - b.y);
    const botSpan = fullSpan.filter((l) => l.y >= viewport.height * 0.35).sort((a, b) => a.y - b.y);
    leftLines.sort((a, b) => a.y - b.y);
    rightLines.sort((a, b) => a.y - b.y);
    ordered = [...topSpan, ...leftLines, ...rightLines, ...botSpan];
  } else {
    ordered.sort((a, b) => (a.y - b.y) || (a.x - b.x));
  }

  const tocCount = ordered.filter((l) => isTocOrListStart(l.text)).length;
  const isTocPage = tocCount >= 5 && tocCount >= ordered.length * 0.4;
  const strictMath = pdfProfile === 'math_graph';

  // Estimate page's true body left margin (prevents normal flush-left paragraphs from ever being misclassified as centered!)
  const wideBodyLefts = ordered
    .filter((l) => l.w >= viewport.width * 0.44 && l.y >= viewport.height * 0.06 && l.y <= viewport.height * 0.925)
    .map((l) => l.x)
    .sort((a, b) => a - b);
  const bodyLeftMargin = wideBodyLefts.length
    ? wideBodyLefts[Math.floor(wideBodyLefts.length * 0.18)]
    : viewport.width * 0.12;

  // Compute median rawFontSize on page so heading detection is independent of pdfZoom
  const rawSizes = ordered
    .filter((l) => l.text.length >= 16 && l.y >= viewport.height * 0.06 && l.y <= viewport.height * 0.925)
    .map((l) => l.rawFontSize)
    .sort((a, b) => a - b);
  const medianRawFs = rawSizes.length ? rawSizes[Math.floor(rawSizes.length / 2)] : 11;

  const blocks = [];
  for (const ln of ordered) {
    if (!ln.text) continue;
    const prev = blocks[blocks.length - 1];
    const verticalGap = prev ? (ln.y - (prev.y + prev.h)) : Infinity;
    const maxFs = prev ? Math.max(prev.fontSize, ln.fontSize) : ln.fontSize;
    const sameSize = prev ? Math.abs(prev.fontSize - ln.fontSize) <= Math.max(2.2, maxFs * 0.24) : false;

    const prevCx = prev ? (prev.x + prev.w / 2) : 0;
    const lnCx = ln.x + ln.w / 2;
    // STRICT true-centered detection: BOTH lines must be NARROW (<58% page width) AND indented well inside bodyLeftMargin!
    const isCenteredPair = Boolean(
      prev
      && !isTwoCol
      && prev.w < viewport.width * 0.58
      && ln.w < viewport.width * 0.58
      && prev.x > bodyLeftMargin + 22
      && ln.x > bodyLeftMargin + 22
      && (viewport.width - (prev.x + prev.w)) > viewport.width * 0.16
      && (viewport.width - (ln.x + ln.w)) > viewport.width * 0.16
      && Math.abs(prevCx - lnCx) <= Math.max(22, ln.fontSize * 2.0)
      && Math.abs(lnCx - midX) <= viewport.width * 0.08
    );
    const sameCol = prev ? (Math.abs(prev.x - ln.x) <= Math.max(36, ln.fontSize * 3.2) || isCenteredPair) : false;
    const isLowerCont = /^[a-z\u00e0-\u1ef9(,;)\]]/.test(ln.text);
    const prevEndsHard = prev ? (!isLowerCont && /[.!?:]$/.test(prev.text) && prev.lastLineW < prev.maxW * 0.72) : false;
    const startsNewItem = isTocOrListStart(ln.text);
    const isFooterOrHeader = ln.y < viewport.height * 0.06 || ln.y > viewport.height * 0.925;
    const maxAllowedGap = isCenteredPair
      ? ln.fontSize * 0.92
      : (isLowerCont ? ln.fontSize * 1.15 : ln.fontSize * 0.84);
    const blockedByHorizRule = prev && verticalGap > -2 && verticalGap <= maxAllowedGap + 6
      ? hasHorizontalInkRule(origCtx, Math.min(prev.x, ln.x), Math.max(prev.x + prev.w, ln.x + ln.w), prev.y + prev.h - 1, ln.y + 1, dpr)
      : false;

    const canMerge = prev
      && !isTocPage
      && !isFooterOrHeader
      && !prev.isFooterOrHeader
      && !startsNewItem
      && !prevEndsHard
      && !blockedByHorizRule
      && sameSize
      && sameCol
      && verticalGap >= -ln.fontSize * 0.45
      && verticalGap <= maxAllowedGap;

    if (canMerge) {
      const joiner = prev.text.endsWith('-') ? '' : ' ';
      prev.text = (prev.text.endsWith('-') ? prev.text.slice(0, -1) : prev.text) + joiner + ln.text;
      const x1 = Math.min(prev.x, ln.x);
      const x2 = Math.max(prev.x + prev.w, ln.x + ln.w);
      const y1 = Math.min(prev.y, ln.y);
      const y2 = Math.max(prev.y + prev.h, ln.y + ln.h);
      prev.x = x1; prev.y = y1; prev.w = x2 - x1; prev.h = y2 - y1;
      prev.lastLineW = ln.w; prev.maxW = Math.max(prev.maxW, ln.w);
      prev.lineCount += 1;
      prev.lineRects.push({ x: ln.x, y: ln.y, w: ln.w, h: ln.h });
      prev.fontSize = Math.max(prev.fontSize, ln.fontSize);
      prev.rawFontSize = Math.max(prev.rawFontSize, ln.rawFontSize);
      prev.isItalic = prev.isItalic && ln.isItalic;
      // Only mark centered if it truly stayed narrow & centered (NEVER full-width!)
      prev.centered = isCenteredPair && prev.w < viewport.width * 0.58;
    } else {
      const isHeadingSize = ln.rawFontSize >= Math.max(13.2, medianRawFs * 1.18);
      const kind = isTocPage && startsNewItem
        ? 'toc'
        : (!isFooterOrHeader && (isHeadingSize || (ln.isBold && ln.text.length < 90)))
          ? 'heading'
          : (startsNewItem ? 'list' : 'paragraph');
      const isCenteredSingle = !isFooterOrHeader
        && !isTwoCol
        && !startsNewItem
        && ln.w < viewport.width * 0.56
        && ln.x > bodyLeftMargin + 28
        && ln.x > viewport.width * 0.18
        && (viewport.width - (ln.x + ln.w)) > viewport.width * 0.18
        && Math.abs(lnCx - midX) <= viewport.width * 0.06;
      blocks.push({
        id: `p${targetPageNum}_b${blocks.length}`,
        x: ln.x, y: ln.y, w: ln.w, h: ln.h,
        fontSize: ln.fontSize,
        rawFontSize: ln.rawFontSize,
        isBold: ln.isBold,
        isItalic: ln.isItalic,
        fontStyleFamily: ln.fontStyleFamily || 'sans',
        centered: isCenteredSingle,
        isTwoCol,
        kind,
        text: ln.text,
        skipTranslate: isMathOrPureNumeric(ln.text, strictMath, ln.mathCharRatio),
        lastLineW: ln.w,
        maxW: ln.w,
        lineCount: 1,
        isFooterOrHeader,
        lineRects: [{ x: ln.x, y: ln.y, w: ln.w, h: ln.h }],
      });
    }
  }

  // Post-merge 2D Collision Resolver: guarantee ZERO overlapping blocks can ever stomp each other!
  let mergedAny = true;
  let mergeGuard = 0;
  while (mergedAny && mergeGuard < 16) {
    mergedAny = false;
    mergeGuard++;
    for (let i = 0; i < blocks.length; i++) {
      const a = blocks[i];
      if (!a || a.skipTranslate) continue;
      for (let j = i + 1; j < blocks.length; j++) {
        const b = blocks[j];
        if (!b || b.skipTranslate || a.isFooterOrHeader !== b.isFooterOrHeader) continue;
        const ovX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const ovY = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        if (ovX > 4 && ovY > -1) {
          const first = (a.y + 3 < b.y || (Math.abs(a.y - b.y) <= 3 && a.x <= b.x)) ? a : b;
          const second = first === a ? b : a;
          const joiner = first.text.endsWith('-') ? '' : ' ';
          a.text = (first.text.endsWith('-') ? first.text.slice(0, -1) : first.text) + joiner + second.text;
          const x1 = Math.min(a.x, b.x);
          const y1 = Math.min(a.y, b.y);
          const x2 = Math.max(a.x + a.w, b.x + b.w);
          const y2 = Math.max(a.y + a.h, b.y + b.h);
          a.x = x1; a.y = y1; a.w = x2 - x1; a.h = y2 - y1;
          a.fontSize = Math.max(a.fontSize, b.fontSize);
          a.rawFontSize = Math.max(a.rawFontSize, b.rawFontSize);
          a.lineCount += b.lineCount;
          a.lineRects.push(...b.lineRects);
          a.centered = a.centered || b.centered;
          blocks.splice(j, 1);
          mergedAny = true;
          break;
        }
      }
      if (mergedAny) break;
    }
  }

  // Re-index deterministic IDs after collision resolution
  for (let i = 0; i < blocks.length; i++) {
    blocks[i].id = `p${targetPageNum}_b${i}`;
  }

  // Profile-aware figure / graph / anatomy / flowchart box protection!
  for (const b of blocks) {
    if (b.skipTranslate) continue;
    const overArt = isOverGraphicalRegion(origCtx, b, dpr);
    const insideVectorBox = !b.isFooterOrHeader && b.w < viewport.width * 0.36 && hasSurroundingBoxBorder(origCtx, b, dpr);
    if (pdfProfile === 'math_graph' && (overArt || insideVectorBox) && b.w < 140 && b.text.length <= 28) {
      b.skipTranslate = true; // Never paint over math plot labels / graph ticks!
    } else if (pdfProfile === 'medical' && overArt && b.w < 210 && b.lineCount <= 2) {
      b.kind = 'anatomy_label';
    } else if (insideVectorBox || (pdfProfile === 'diagram' && overArt && b.w < 220 && b.lineCount <= 3)) {
      b.kind = 'diagram_label';
      b.boxed = true;
      b.centered = false;
    } else if (!b.isFooterOrHeader && !isTwoCol && b.w < viewport.width * 0.28 && b.x > bodyLeftMargin + 36 && b.lineCount <= 3 && !b.centered) {
      // Narrow isolated caption next to arrows/figures (e.g. "(living area of house)", "predicted y") -> stay tightly bounded!
      b.boxed = true;
    }
  }

  for (let i = 0; i < blocks.length; i++) {
    const b = blocks[i];
    let nextTop = viewport.height - 12;
    let nextRightX = 0;
    for (let j = 0; j < blocks.length; j++) {
      if (i === j) continue;
      const n = blocks[j];
      // Vertical neighbor below
      const horizOverlap = Math.min(b.x + b.w + 24, n.x + n.w) - Math.max(b.x, n.x);
      if (horizOverlap > 8 && n.y > b.y + 4) {
        nextTop = Math.min(nextTop, n.y - 2);
      }
      // Horizontal neighbor on the same vertical band to the right
      const vertOverlap = Math.min(b.y + b.h, n.y + n.h) - Math.max(b.y, n.y);
      if (vertOverlap > 2 && n.x > b.x + b.w - 4) {
        nextRightX = nextRightX ? Math.min(nextRightX, n.x) : n.x;
      }
    }
    b.maxHeight = Math.max(b.h + 4, nextTop - b.y);
    b.nextRightX = nextRightX;
  }

  return blocks;
}

function sampleLocalBgColor(ctx, x, y, w, h, dpr) {
  try {
    // Sample multiple edge points around the text box and pick the brightest paper-like pixel
    const pts = [
      [x - 3, y - 2],
      [x + w + 3, y - 2],
      [x - 3, y + h + 2],
      [x + w + 3, y + h + 2],
      [x + w / 2, y - 3],
    ];
    let best = null;
    for (const [px, py] of pts) {
      const sx = Math.max(0, Math.min(ctx.canvas.width - 1, Math.round(px * dpr)));
      const sy = Math.max(0, Math.min(ctx.canvas.height - 1, Math.round(py * dpr)));
      const p = ctx.getImageData(sx, sy, 1, 1).data;
      const lum = 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2];
      if (!best || lum > best.lum) best = { r: p[0], g: p[1], b: p[2], lum };
    }
    if (!best || best.lum < 140) return { bg: '#ffffff', fg: '#151822' };
    if (best.lum > 246) return { bg: '#ffffff', fg: '#151822' };
    return { bg: `rgb(${best.r},${best.g},${best.b})`, fg: '#151822' };
  } catch (_) {
    return { bg: '#ffffff', fg: '#151822' };
  }
}

function sampleInkTint(ctx, x, y, w, h, dpr) {
  try {
    const rx = Math.max(0, Math.round(x * dpr));
    const ry = Math.max(0, Math.round(y * dpr));
    const rw = Math.max(2, Math.min(ctx.canvas.width - rx, Math.round(Math.min(w, 140) * dpr)));
    const rh = Math.max(2, Math.min(ctx.canvas.height - ry, Math.round(Math.min(h, 28) * dpr)));
    const data = ctx.getImageData(rx, ry, rw, rh).data;
    const darkPixels = [];
    for (let i = 0; i < data.length; i += 8) {
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const lum = 0.299 * r + 0.587 * g + 0.114 * b;
      if (lum < 180) darkPixels.push({ r, g, b, lum });
    }
    if (darkPixels.length >= 3) {
      // Average ONLY the darkest 20% core ink pixels (eliminates pale gray anti-aliased fringe washout!)
      darkPixels.sort((a, b) => a.lum - b.lum);
      const take = Math.max(3, Math.ceil(darkPixels.length * 0.20));
      let rSum = 0, gSum = 0, bSum = 0, lumSum = 0;
      for (let i = 0; i < take; i++) {
        rSum += darkPixels[i].r;
        gSum += darkPixels[i].g;
        bSum += darkPixels[i].b;
        lumSum += darkPixels[i].lum;
      }
      const rAvg = Math.round(rSum / take);
      const gAvg = Math.round(gSum / take);
      const bAvg = Math.round(bSum / take);
      const lumAvg = lumSum / take;
      const satAvg = Math.max(rAvg, gAvg, bAvg) - Math.min(rAvg, gAvg, bAvg);
      if (satAvg < 28) {
        return lumAvg < 120 ? '#151822' : '#525c6e';
      }
      return `rgb(${rAvg},${gAvg},${bAvg})`;
    }
  } catch (_) {}
  return '#151822';
}

function hasLoadedDoc() {
  return (docKind === 'pdf' && Boolean(pdfDoc))
    || (docKind === 'images' && imagePages.length > 0)
    || (docKind === 'text_pages' && textDocPages.length > 0);
}

function getTotalDocPages() {
  if (docKind === 'pdf' && pdfDoc) return pdfDoc.numPages;
  if (docKind === 'images') return imagePages.length;
  if (docKind === 'text_pages') return textDocPages.length;
  return 0;
}

function clearLoadedDocState() {
  for (const item of imagePages) {
    if (item && item.url) {
      try { URL.revokeObjectURL(item.url); } catch (_) {}
    }
  }
  docKind = '';
  pdfDoc = null;
  pdfRawBuffer = null;
  imagePages = [];
  visionCache.clear();
  textDocPages = [];
  textDocTransCache.clear();
  pdfPageBlocksCache.clear();
  pdfReflowCache.clear();
  pdfTranslationCache.clear();
  pdfPageNum = 1;
  if (els.btnExportPagePng) els.btnExportPagePng.hidden = true;
}

function closeCurrentDocument() {
  clearLoadedDocState();
  idbDeleteState('activeDoc');
  els.pdfFileName.textContent = 'Chưa chọn tệp';
  els.pdfDropzone.hidden = false;
  els.pdfSplit.hidden = true;
  els.pdfNavControls.hidden = true;
  els.pdfActionControls.hidden = true;
  if (els.pdfMenuDocActions) els.pdfMenuDocActions.hidden = true;
  if (els.pdfBarWrap) els.pdfBarWrap.classList.remove('is-collapsed', 'is-revealed');
}

function showDocWorkspace(title, totalPages) {
  pdfName = title || 'document';
  pdfPageNum = 1;
  els.pdfFileName.textContent = pdfName;
  els.pdfTotalPages.textContent = String(totalPages);
  els.pdfPageInput.max = String(totalPages);
  els.pdfPageInput.value = '1';
  els.batchFrom.max = String(totalPages);
  els.batchTo.max = String(totalPages);
  els.batchFrom.value = '1';
  els.batchTo.value = String(Math.min(5, totalPages));

  els.pdfDropzone.hidden = true;
  els.pdfSplit.hidden = false;
  els.pdfNavControls.hidden = false;
  els.pdfActionControls.hidden = false;
  if (els.pdfMenuDocActions) els.pdfMenuDocActions.hidden = false;
}

function guessImageMime(filename) {
  const low = String(filename || '').toLowerCase();
  if (low.endsWith('.png')) return 'image/png';
  if (low.endsWith('.webp')) return 'image/webp';
  if (low.endsWith('.gif')) return 'image/gif';
  if (low.endsWith('.bmp')) return 'image/bmp';
  return 'image/jpeg';
}

async function extractImagesFromZip(file) {
  const buf = await file.arrayBuffer();
  const bytes = new Uint8Array(buf);
  const view = new DataView(buf);

  let eocd = -1;
  const minPos = Math.max(0, bytes.length - 65557);
  for (let i = bytes.length - 22; i >= minPos; i--) {
    if (view.getUint32(i, true) === 0x06054b50) {
      eocd = i;
      break;
    }
  }
  if (eocd < 0) throw new Error('Tệp CBZ/ZIP không hợp lệ hoặc bị hỏng.');

  const totalEntries = view.getUint16(eocd + 10, true);
  let pos = view.getUint32(eocd + 16, true);
  const decoder = new TextDecoder('utf-8', { fatal: false });
  const imgRe = /\.(jpe?g|png|webp|bmp|gif)$/i;
  const out = [];

  for (let i = 0; i < totalEntries && pos + 46 <= bytes.length; i++) {
    if (view.getUint32(pos, true) !== 0x02014b50) break;
    const method = view.getUint16(pos + 10, true);
    const compSize = view.getUint32(pos + 20, true);
    const nameLen = view.getUint16(pos + 28, true);
    const extraLen = view.getUint16(pos + 30, true);
    const commentLen = view.getUint16(pos + 32, true);
    const lhOffset = view.getUint32(pos + 42, true);
    const name = decoder.decode(bytes.subarray(pos + 46, pos + 46 + nameLen));
    pos += 46 + nameLen + extraLen + commentLen;

    if (!name || name.endsWith('/') || name.startsWith('__MACOSX/') || name.split('/').pop().startsWith('.')) continue;
    if (!imgRe.test(name)) continue;
    if (lhOffset + 30 > bytes.length || view.getUint32(lhOffset, true) !== 0x04034b50) continue;

    const lhNameLen = view.getUint16(lhOffset + 26, true);
    const lhExtraLen = view.getUint16(lhOffset + 28, true);
    const dataStart = lhOffset + 30 + lhNameLen + lhExtraLen;
    if (dataStart + compSize > bytes.length) continue;

    const compSlice = bytes.subarray(dataStart, dataStart + compSize);
    let rawBytes;
    if (method === 0) {
      rawBytes = compSlice;
    } else if (method === 8) {
      if (typeof DecompressionStream === 'undefined') {
        throw new Error('Trình duyệt không hỗ trợ giải nén ZIP trực tiếp. Hãy giải nén ra thư mục ảnh rồi chọn thư mục.');
      }
      const stream = new Blob([compSlice]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      rawBytes = new Uint8Array(await new Response(stream).arrayBuffer());
    } else {
      continue;
    }

    out.push({
      name,
      blob: new Blob([rawBytes], { type: guessImageMime(name) }),
    });
  }

  out.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
  if (!out.length) throw new Error('Không tìm thấy trang ảnh (JPG/PNG/WEBP) nào bên trong tệp CBZ/ZIP này.');
  return out;
}

async function openUniversalFiles(fileList) {
  const files = Array.from(fileList || []).filter(Boolean);
  if (!files.length) return;

  const imgRe = /\.(jpe?g|png|webp|bmp|gif)$/i;
  const imgFiles = files.filter((f) => {
    const rel = String(f.webkitRelativePath || f.name || '');
    return imgRe.test(rel) && !rel.includes('__MACOSX/') && !f.name.startsWith('.');
  });

  if (imgFiles.length > 0) {
    imgFiles.sort((a, b) => {
      const ka = a.webkitRelativePath || a.name;
      const kb = b.webkitRelativePath || b.name;
      return ka.localeCompare(kb, undefined, { numeric: true, sensitivity: 'base' });
    });
    const relRoot = imgFiles[0].webkitRelativePath ? imgFiles[0].webkitRelativePath.split('/')[0] : '';
    const title = relRoot || (imgFiles.length === 1 ? imgFiles[0].name : `${imgFiles.length} trang ảnh truyện`);
    await openImagePages(imgFiles.map((f) => ({ name: f.name, blob: f })), title);
    return;
  }

  const file = files[0];
  const low = String(file.name || '').toLowerCase();

  if (low.endsWith('.cbz') || low.endsWith('.zip')) {
    els.pdfStatus.textContent = 'Đang giải nén truyện CBZ/ZIP ngay trên máy...';
    const extracted = await extractImagesFromZip(file);
    await openImagePages(extracted, file.name);
    return;
  }

  if (low.endsWith('.pdf')) {
    await openPdfFile(file);
    return;
  }

  els.pdfStatus.textContent = `Đang đọc tệp ${file.name}...`;
  const form = new FormData();
  form.append('file', file, file.name);
  const res = await fetch('/api/translate/parse-document', { method: 'POST', body: form });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `Không mở được tệp ${file.name} (HTTP ${res.status}).`);
  }
  await openTextDocPages(data);
}

async function openImagePages(entries, title) {
  clearLoadedDocState();
  docKind = 'images';
  imagePages = entries.map((e) => ({
    name: e.name.split('/').pop() || e.name,
    blob: e.blob,
    url: URL.createObjectURL(e.blob),
    width: 0,
    height: 0,
  }));
  selectPdfProfile('manga_ocr');
  showDocWorkspace(title, imagePages.length);
  await renderCurrentDocumentPage();
  scheduleSaveDocSession();
}

async function openTextDocPages(parsedData) {
  clearLoadedDocState();
  docKind = 'text_pages';
  if (pdfProfile === 'manga_ocr') selectPdfProfile('science');
  textDocPages = Array.isArray(parsedData.pages) ? parsedData.pages : [];
  showDocWorkspace(parsedData.title || 'Tài liệu', textDocPages.length);
  await renderCurrentDocumentPage();
  scheduleSaveDocSession();
}

async function openPdfFile(file) {
  clearLoadedDocState();
  if (pdfProfile === 'manga_ocr') selectPdfProfile('science');
  els.pdfStatus.textContent = 'Đang mở PDF...';
  const lib = await loadPdfJs();
  const buf = await file.arrayBuffer();
  pdfRawBuffer = buf.slice(0);
  pdfDoc = await lib.getDocument({ data: new Uint8Array(buf) }).promise;
  docKind = 'pdf';
  showDocWorkspace(file.name || 'document.pdf', pdfDoc.numPages);
  await renderCurrentDocumentPage();
  scheduleSaveDocSession();
}

async function renderCurrentDocumentPage() {
  if (!hasLoadedDoc()) return;
  const total = getTotalDocPages();
  els.pdfPageInput.value = String(pdfPageNum);
  els.btnPrevPage.disabled = pdfPageNum <= 1;
  els.btnNextPage.disabled = pdfPageNum >= total;
  els.btnPdfZoomReset.textContent = `${Math.round(pdfZoom * 100)}%`;

  if (docKind === 'pdf') {
    await renderCurrentPdfPage();
  } else if (docKind === 'images') {
    await renderCurrentImagePage();
  } else if (docKind === 'text_pages') {
    renderCurrentTextDocPage();
  }
  scheduleSaveDocSession();
}

async function renderCurrentPdfPage() {
  if (!pdfDoc) return;
  els.docOrigStage.hidden = true;
  els.docTransStage.hidden = true;
  if (els.pdfReflowStage) els.pdfReflowStage.hidden = true;
  els.pdfOrigStage.hidden = false;
  els.pdfLeftTitle.textContent = 'Trang PDF gốc';

  const page = await pdfDoc.getPage(pdfPageNum);
  const dpr = Math.min(window.devicePixelRatio || 1, 1.8);
  const viewport = page.getViewport({ scale: pdfZoom });
  const renderVp = page.getViewport({ scale: pdfZoom * dpr });

  for (const [stage, canvas] of [[els.pdfOrigStage, els.pdfOrigCanvas], [els.pdfTransStage, els.pdfTransCanvas]]) {
    stage.style.width = `${Math.round(viewport.width)}px`;
    stage.style.height = `${Math.round(viewport.height)}px`;
    canvas.width = Math.round(renderVp.width);
    canvas.height = Math.round(renderVp.height);
    canvas.style.width = `${Math.round(viewport.width)}px`;
    canvas.style.height = `${Math.round(viewport.height)}px`;
  }

  const origCtx = els.pdfOrigCanvas.getContext('2d', { willReadFrequently: true });
  origCtx.fillStyle = '#ffffff';
  origCtx.fillRect(0, 0, els.pdfOrigCanvas.width, els.pdfOrigCanvas.height);
  await page.render({ canvasContext: origCtx, viewport: renderVp }).promise;

  const transCtx = els.pdfTransCanvas.getContext('2d');
  transCtx.drawImage(els.pdfOrigCanvas, 0, 0);

  const blocks = await extractPageBlocks(page, viewport, pdfPageNum, origCtx, dpr);
  pdfPageBlocksCache.set(pdfPageNum, { width: viewport.width, height: viewport.height, dpr, blocks });

  const translatable = blocks.filter((b) => !b.skipTranslate);
  const useVision = pdfProfile === 'manga_ocr' || translatable.length === 0 || visionCache.has(pdfPageNum);
  if (useVision && (pdfProfile === 'manga_ocr' || translatable.length === 0)) {
    renderVisionTranslatedSide(visionCache.get(pdfPageNum) || null, origCtx, dpr, viewport.width, viewport.height);
    return;
  }

  if (els.btnExportPagePng) els.btnExportPagePng.hidden = true;
  renderOriginalBlockHotspots(blocks);
  renderTranslatedSide(blocks, origCtx, dpr);
}

function loadImageElement(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('Không thể hiển thị ảnh trang này.'));
    img.src = url;
  });
}

async function renderCurrentImagePage() {
  const entry = imagePages[pdfPageNum - 1];
  if (!entry) return;
  els.docOrigStage.hidden = true;
  els.docTransStage.hidden = true;
  if (els.pdfReflowStage) els.pdfReflowStage.hidden = true;
  els.pdfOrigStage.hidden = false;
  els.pdfLeftTitle.textContent = `Ảnh gốc · ${entry.name}`;

  const img = await loadImageElement(entry.url);
  entry.width = img.naturalWidth;
  entry.height = img.naturalHeight;

  const scrollerW = Math.max(460, (els.pdfLeftScroller.clientWidth || 640) - 36);
  const fitW = Math.min(img.naturalWidth, scrollerW);
  const stageW = Math.max(280, Math.round(fitW * (pdfZoom / 1.15)));
  const stageH = Math.max(220, Math.round(stageW * (img.naturalHeight / Math.max(1, img.naturalWidth))));
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  for (const [stage, canvas] of [[els.pdfOrigStage, els.pdfOrigCanvas], [els.pdfTransStage, els.pdfTransCanvas]]) {
    stage.style.width = `${stageW}px`;
    stage.style.height = `${stageH}px`;
    canvas.width = Math.round(stageW * dpr);
    canvas.height = Math.round(stageH * dpr);
    canvas.style.width = `${stageW}px`;
    canvas.style.height = `${stageH}px`;
  }

  const origCtx = els.pdfOrigCanvas.getContext('2d', { willReadFrequently: true });
  origCtx.fillStyle = '#ffffff';
  origCtx.fillRect(0, 0, els.pdfOrigCanvas.width, els.pdfOrigCanvas.height);
  origCtx.drawImage(img, 0, 0, els.pdfOrigCanvas.width, els.pdfOrigCanvas.height);

  const transCtx = els.pdfTransCanvas.getContext('2d');
  transCtx.drawImage(els.pdfOrigCanvas, 0, 0);

  renderVisionTranslatedSide(visionCache.get(pdfPageNum) || null, origCtx, dpr, stageW, stageH);
}

function sampleBubbleInteriorColor(ctx, bx, by, bw, bh, dpr, bgHint) {
  if (bgHint === 'dark') return { bg: '#14161c', isDark: true };
  if (bgHint === 'white') return { bg: '#ffffff', isDark: false };
  try {
    const cx = bx + bw * 0.5;
    const cy = by + bh * 0.5;
    const pts = [
      [bx + bw * 0.14, by + bh * 0.14],
      [bx + bw * 0.86, by + bh * 0.14],
      [bx + bw * 0.14, by + bh * 0.86],
      [bx + bw * 0.86, by + bh * 0.86],
      [cx, by + bh * 0.12],
      [cx, by + bh * 0.88],
    ];
    let best = null;
    for (const [px, py] of pts) {
      const sx = Math.max(0, Math.min(ctx.canvas.width - 1, Math.round(px * dpr)));
      const sy = Math.max(0, Math.min(ctx.canvas.height - 1, Math.round(py * dpr)));
      const p = ctx.getImageData(sx, sy, 1, 1).data;
      const lum = 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2];
      if (!best || lum > best.lum) best = { r: p[0], g: p[1], b: p[2], lum };
    }
    if (!best) return { bg: '#ffffff', isDark: false };
    if (best.lum < 85) return { bg: `rgb(${best.r},${best.g},${best.b})`, isDark: true };
    if (best.lum > 240) return { bg: '#ffffff', isDark: false };
    return { bg: `rgb(${best.r},${best.g},${best.b})`, isDark: false };
  } catch (_) {
    return { bg: '#ffffff', isDark: false };
  }
}

function drawRoundedPath(ctx, x, y, w, h, r) {
  const rad = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

function floodCleanSpeechBubble(origCtx, transCtx, bx, by, bw, bh, dpr, bg) {
  if (!origCtx || !transCtx) return null;
  try {
    const cw = origCtx.canvas.width;
    const ch = origCtx.canvas.height;
    const padX = Math.max(18, Math.round(bw * 0.65));
    const padY = Math.max(18, Math.round(bh * 0.65));
    const wx0 = Math.max(0, Math.floor((bx - padX) * dpr));
    const wy0 = Math.max(0, Math.floor((by - padY) * dpr));
    const wx1 = Math.min(cw - 1, Math.ceil((bx + bw + padX) * dpr));
    const wy1 = Math.min(ch - 1, Math.ceil((by + bh + padY) * dpr));
    const ww = wx1 - wx0 + 1;
    const wh = wy1 - wy0 + 1;
    if (ww < 16 || wh < 16 || ww * wh > 900000) return null;

    const src = origCtx.getImageData(wx0, wy0, ww, wh).data;
    const isBright = (idx) => {
      const i = idx * 4;
      return (0.299 * src[i] + 0.587 * src[i + 1] + 0.114 * src[i + 2]) >= 190;
    };

    const rx0 = Math.max(1, Math.round(bx * dpr) - wx0);
    const ry0 = Math.max(1, Math.round(by * dpr) - wy0);
    const rx1 = Math.min(ww - 2, Math.round((bx + bw) * dpr) - wx0);
    const ry1 = Math.min(wh - 2, Math.round((by + bh) * dpr) - wy0);

    const visited = new Uint8Array(ww * wh);
    const queue = new Int32Array(ww * wh);
    let qHead = 0, qTail = 0;

    const seedStepX = Math.max(2, Math.round((rx1 - rx0) / 8));
    const seedStepY = Math.max(2, Math.round((ry1 - ry0) / 8));
    for (let y = ry0; y <= ry1; y += seedStepY) {
      for (let x = rx0; x <= rx1; x += seedStepX) {
        const idx = y * ww + x;
        if (!visited[idx] && isBright(idx)) {
          visited[idx] = 1;
          queue[qTail++] = idx;
        }
      }
    }
    if (qTail === 0) return null;

    let edgeHits = 0;
    const perim = Math.max(1, 2 * (ww + wh));
    while (qHead < qTail) {
      const cur = queue[qHead++];
      const cx = cur % ww;
      const cy = (cur - cx) / ww;
      if (cx === 0 || cx === ww - 1 || cy === 0 || cy === wh - 1) {
        edgeHits++;
        if (edgeHits > perim * 0.12) return null;
        continue;
      }
      const n1 = cur - 1, n2 = cur + 1, n3 = cur - ww, n4 = cur + ww;
      if (!visited[n1] && isBright(n1)) { visited[n1] = 1; queue[qTail++] = n1; }
      if (!visited[n2] && isBright(n2)) { visited[n2] = 1; queue[qTail++] = n2; }
      if (!visited[n3] && isBright(n3)) { visited[n3] = 1; queue[qTail++] = n3; }
      if (!visited[n4] && isBright(n4)) { visited[n4] = 1; queue[qTail++] = n4; }
    }

    const rowMin = new Int32Array(wh).fill(-1);
    const rowMax = new Int32Array(wh).fill(-1);
    let topY = wh, botY = -1;
    for (let y = 1; y < wh - 1; y++) {
      let mn = -1, mx = -1;
      const rowOff = y * ww;
      for (let x = 1; x < ww - 1; x++) {
        if (visited[rowOff + x]) {
          if (mn < 0) mn = x;
          mx = x;
        }
      }
      if (mn >= 0 && mx - mn >= 6) {
        rowMin[y] = mn;
        rowMax[y] = mx;
        if (y < topY) topY = y;
        if (y > botY) botY = y;
      }
    }
    if (botY - topY < Math.round(bh * dpr * 0.5)) return null;

    const [br, bgc, bb] = parseRgbCss(bg);
    const dstImg = transCtx.getImageData(wx0, wy0, ww, wh);
    const dst = dstImg.data;
    const marginPx = Math.max(1, Math.round(1.2 * dpr));
    for (let y = topY + marginPx; y <= botY - marginPx; y++) {
      if (rowMin[y] < 0) continue;
      const xStart = rowMin[y] + marginPx;
      const xEnd = rowMax[y] - marginPx;
      if (xEnd <= xStart) continue;
      for (let x = xStart; x <= xEnd; x++) {
        const di = (y * ww + x) * 4;
        dst[di] = br;
        dst[di + 1] = bgc;
        dst[di + 2] = bb;
        dst[di + 3] = 255;
      }
    }
    transCtx.putImageData(dstImg, wx0, wy0);

    const innerTop = Math.round(topY + (botY - topY) * 0.16);
    const innerBot = Math.round(botY - (botY - topY) * 0.16);
    let sumLeft = 0, sumRight = 0, cnt = 0;
    for (let y = innerTop; y <= innerBot; y++) {
      if (rowMin[y] >= 0) {
        sumLeft += rowMin[y];
        sumRight += rowMax[y];
        cnt++;
      }
    }
    if (!cnt) return null;
    const avgLeft = sumLeft / cnt;
    const avgRight = sumRight / cnt;
    const padInner = Math.max(3, 4 * dpr);
    const outX = (wx0 + avgLeft + padInner) / dpr;
    const outW = Math.max(24, (avgRight - avgLeft - padInner * 2) / dpr);
    const outY = (wy0 + innerTop) / dpr;
    const outH = Math.max(20, (innerBot - innerTop) / dpr);
    return { x: outX, y: outY, w: outW, h: outH };
  } catch (_) {
    return null;
  }
}

function renderVisionTranslatedSide(bubbles, origCtx, dpr, stageW, stageH) {
  const hasVision = Array.isArray(bubbles);
  const bubbleList = hasVision ? bubbles : [];
  const isLayout = pdfViewMode === 'layout';

  els.pdfTransStage.hidden = !isLayout;
  els.pdfCardsStage.hidden = isLayout;
  if (els.pdfReflowStage) els.pdfReflowStage.hidden = true;
  els.pdfRightTitle.textContent = isLayout
    ? 'Bản dịch Vision OCR (Đè lên bóng thoại gốc)'
    : 'Bản dịch Vision OCR (Đối chiếu 2 cột)';

  if (!hasVision) {
    els.pdfStatus.textContent = `Chưa quét Vision OCR trang ${pdfPageNum}`;
    els.pdfBannerText.textContent = 'Nhấn nút bên dưới để AI Vision nhận diện bong bóng thoại / chữ scan, xóa chữ gốc giữ viền và dịch sang tiếng Việt.';
    els.pdfUntransBanner.hidden = false;
  } else if (bubbleList.length === 0) {
    els.pdfStatus.textContent = `Trang ${pdfPageNum}: Không có thoại / chữ (giữ nguyên hình gốc)`;
    els.pdfUntransBanner.hidden = true;
  } else {
    els.pdfStatus.textContent = `Đã dịch Vision OCR trang ${pdfPageNum} (${bubbleList.length} khung thoại)`;
    els.pdfUntransBanner.hidden = true;
  }

  if (els.btnExportPagePng) {
    els.btnExportPagePng.hidden = !(hasVision && bubbleList.length > 0);
  }

  const transCtx = els.pdfTransCanvas.getContext('2d');
  if (transCtx && els.pdfOrigCanvas.width > 0 && els.pdfOrigCanvas.height > 0) {
    transCtx.drawImage(els.pdfOrigCanvas, 0, 0);
  }

  els.pdfOrigLayer.innerHTML = '';
  els.pdfTransLayer.innerHTML = '';

  if (hasVision && bubbleList.length > 0) {
    for (const b of bubbleList) {
      const [y1, x1, y2, x2] = b.box;
      const bx = (x1 / 1000) * stageW;
      const by = (y1 / 1000) * stageH;
      const bw = Math.max(24, ((x2 - x1) / 1000) * stageW);
      const bh = Math.max(18, ((y2 - y1) / 1000) * stageH);

      const hDiv = document.createElement('div');
      hDiv.className = 'tr-orig-blk';
      hDiv.dataset.blkid = b.id;
      hDiv.style.left = `${bx}px`;
      hDiv.style.top = `${by}px`;
      hDiv.style.width = `${bw}px`;
      hDiv.style.height = `${bh}px`;
      hDiv.title = `Gốc: ${b.src || b.dst} · Nhấn đúp tra Định nghĩa AI`;
      hDiv.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
      hDiv.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
      hDiv.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        const ref = b.src || b.dst || '';
        const firstWord = (ref.match(/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]{2,}/) || [ref.slice(0, 30)])[0];
        if (firstWord) openWordLookup(firstWord, ref);
      });
      els.pdfOrigLayer.append(hDiv);

      if (!isLayout) continue;

      const { bg, isDark } = sampleBubbleInteriorColor(origCtx, bx, by, bw, bh, dpr, b.bgHint);
      const isBubble = b.kind === 'bubble';
      const isBox = b.kind === 'box';

      let floodedRect = null;
      if (transCtx && isBubble && !isDark) {
        floodedRect = floodCleanSpeechBubble(origCtx, transCtx, bx, by, bw, bh, dpr, bg);
      }
      if (transCtx && !floodedRect) {
        transCtx.save();
        transCtx.fillStyle = bg;
        const padX = isBubble ? Math.min(8, Math.max(4, bw * 0.08)) : 2;
        const padY = isBubble ? Math.min(7, Math.max(3, bh * 0.07)) : 2;
        const mx = Math.max(0, (bx - padX) * dpr);
        const my = Math.max(0, (by - padY) * dpr);
        const mw = Math.min(els.pdfTransCanvas.width - mx, Math.max(10, (bw + padX * 2) * dpr));
        const mh = Math.min(els.pdfTransCanvas.height - my, Math.max(10, (bh + padY * 2) * dpr));
        const radius = isBubble ? Math.min(mw, mh) * 0.14 : 4 * dpr;
        drawRoundedPath(transCtx, mx, my, mw, mh, radius);
        transCtx.fill();
        transCtx.restore();
      }

      const box = document.createElement('div');
      box.className = 'tr-trans-blk'
        + (isBubble ? ' is-manga-bubble' : (isBox ? ' is-manga-box' : ''))
        + (isDark ? ' is-manga-dark' : '');
      box.dataset.blkid = b.id;
      const boxPadX = isBubble ? Math.min(5, Math.max(2, bw * 0.05)) : 0;
      const boxPadY = isBubble ? Math.min(4, Math.max(2, bh * 0.05)) : 0;
      const effX = floodedRect ? floodedRect.x : Math.max(2, bx - boxPadX);
      const effY = floodedRect ? floodedRect.y : Math.max(2, by - boxPadY);
      const effW = floodedRect ? floodedRect.w : Math.min(stageW - effX - 2, bw + boxPadX * 2);
      const effH = floodedRect ? floodedRect.h : Math.min(stageH - effY - 2, bh + boxPadY * 2);
      box.style.left = `${effX.toFixed(1)}px`;
      box.style.top = `${effY.toFixed(1)}px`;
      box.style.width = `${effW.toFixed(1)}px`;
      box.style.height = `${effH.toFixed(1)}px`;
      box.style.background = 'transparent';
      box.style.color = isDark ? '#f8fafc' : '#111318';
      if (!isBubble && !isBox) {
        box.style.display = 'block';
        box.style.padding = '2px 4px';
        box.style.lineHeight = '1.24';
      }
      box.innerHTML = formatMathSafeHtml(b.dst || b.src);
      box.title = `Gốc: ${b.src || ''}`;
      box.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
      box.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
      els.pdfTransLayer.append(box);

      const textLen = Math.max(6, String(b.dst || '').length);
      let fs = isBubble
        ? Math.min(21, Math.max(11, Math.sqrt((effW * effH) / (textLen * 1.48))))
        : Math.min(18, Math.max(10, Math.sqrt((effW * effH) / (textLen * 1.85))));
      const minFs = 8.6;
      box.style.fontSize = `${fs.toFixed(2)}px`;
      let guard = 0;
      while ((box.scrollHeight > effH + 2 || box.scrollWidth > effW + 2) && fs > minFs && guard < 24) {
        fs = Math.max(minFs, fs - 0.5);
        box.style.fontSize = `${fs.toFixed(2)}px`;
        guard++;
      }
    }
  }

  els.pdfCardsStage.innerHTML = '';
  if (isReflow) {
    const entry = pdfPageBlocksCache.get(pdfPageNum) || { width: 700, height: 960, dpr, blocks };
    renderReflowView(pdfPageNum, entry, origCtx, dpr, trMap, hasTrans);
    return;
  }
  if (pdfViewMode === 'cards') {
    if (!hasVision) {
      els.pdfCardsStage.innerHTML = `<div class="tr-pdf-card-item"><div class="tr-muted">Trang ${pdfPageNum} chưa quét Vision OCR. Nhấn <strong>Dịch trang này</strong> trên thanh công cụ.</div></div>`;
      return;
    }
    if (!bubbleList.length) {
      els.pdfCardsStage.innerHTML = `<div class="tr-pdf-card-item"><div class="tr-muted">Trang ${pdfPageNum} không phát hiện bong bóng thoại hay văn bản.</div></div>`;
      return;
    }
    for (const b of bubbleList) {
      const card = document.createElement('div');
      card.className = 'tr-pdf-card-item';
      card.dataset.blkid = b.id;
      const srcEl = document.createElement('div');
      srcEl.className = 'tr-pdf-card-src';
      renderClickableWords(srcEl, b.src || '');
      const dstEl = document.createElement('div');
      dstEl.className = 'tr-pdf-card-dst';
      dstEl.textContent = b.dst || '';
      card.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
      card.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
      card.append(srcEl, dstEl);
      els.pdfCardsStage.append(card);
    }
  }
}

function renderCurrentTextDocPage() {
  const pageData = textDocPages[pdfPageNum - 1];
  if (!pageData) return;

  els.pdfOrigStage.hidden = true;
  els.pdfTransStage.hidden = true;
  els.pdfCardsStage.hidden = true;
  if (els.pdfReflowStage) els.pdfReflowStage.hidden = true;
  els.docOrigStage.hidden = false;
  els.docTransStage.hidden = false;
  if (els.btnExportPagePng) els.btnExportPagePng.hidden = true;

  els.pdfLeftTitle.textContent = `Bản gốc · ${pageData.title || `Trang ${pdfPageNum}`}`;
  els.pdfRightTitle.textContent = `Bản dịch · ${pageData.title || `Trang ${pdfPageNum}`}`;

  const fontScale = Math.max(0.82, Math.min(1.5, pdfZoom / 1.15));
  els.docOrigStage.style.fontSize = `${(14.5 * fontScale).toFixed(1)}px`;
  els.docTransStage.style.fontSize = `${(14.5 * fontScale).toFixed(1)}px`;

  els.docOrigStage.innerHTML = '';
  if (pageData.title) {
    const h = document.createElement('h2');
    h.className = 'tr-doc-chapter-title';
    h.textContent = pageData.title;
    els.docOrigStage.append(h);
  }
  for (const b of pageData.blocks || []) {
    const div = document.createElement('div');
    div.className = 'tr-doc-blk'
      + (b.kind === 'heading' ? ' is-heading' : '')
      + (b.kind === 'list' ? ' is-list' : '');
    div.dataset.blkid = b.id;
    renderClickableWords(div, b.text);
    div.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
    div.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
    els.docOrigStage.append(div);
  }

  const trMap = textDocTransCache.get(pdfPageNum);
  const hasTrans = Boolean(trMap && trMap.size > 0);
  els.pdfStatus.textContent = hasTrans
    ? `Đã dịch trang ${pdfPageNum}`
    : `Chưa dịch trang ${pdfPageNum} (${(pageData.blocks || []).length} đoạn)`;

  els.docTransStage.innerHTML = '';
  if (!hasTrans) {
    const box = document.createElement('div');
    box.className = 'tr-untranslated-banner';
    box.style.position = 'static';
    box.style.margin = '24px auto';
    box.style.maxWidth = '420px';
    box.innerHTML = `<p>Trang ${pdfPageNum} chưa được dịch. Nhấn nút bên dưới để AI dịch giữ nguyên cấu trúc chương, tiêu đề và công thức.</p>`;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tr-btn is-primary';
    btn.textContent = 'Dịch trang này ngay';
    btn.onclick = handleTranslateCurrentPage;
    box.append(btn);
    els.docTransStage.append(box);
    return;
  }

  if (pageData.title) {
    const h = document.createElement('h2');
    h.className = 'tr-doc-chapter-title';
    h.textContent = pageData.title;
    els.docTransStage.append(h);
  }
  for (const b of pageData.blocks || []) {
    const div = document.createElement('div');
    div.className = 'tr-doc-blk'
      + (b.kind === 'heading' ? ' is-heading' : '')
      + (b.kind === 'list' ? ' is-list' : '');
    div.dataset.blkid = b.id;
    div.innerHTML = formatMathSafeHtml(trMap.get(b.id) || b.text);
    div.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
    div.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
    els.docTransStage.append(div);
  }
}

async function capturePageAsJpegBase64(targetPageNum) {
  const maxEdge = 1380;
  const off = document.createElement('canvas');
  if (docKind === 'images') {
    const entry = imagePages[targetPageNum - 1];
    if (!entry) throw new Error('Không tìm thấy trang ảnh.');
    const img = await loadImageElement(entry.url);
    const scale = Math.min(1, maxEdge / Math.max(img.naturalWidth, img.naturalHeight, 1));
    off.width = Math.max(1, Math.round(img.naturalWidth * scale));
    off.height = Math.max(1, Math.round(img.naturalHeight * scale));
    const ctx = off.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, off.width, off.height);
    ctx.drawImage(img, 0, 0, off.width, off.height);
  } else if (docKind === 'pdf' && pdfDoc) {
    const page = await pdfDoc.getPage(targetPageNum);
    const baseVp = page.getViewport({ scale: 1 });
    const scale = Math.min(2.2, maxEdge / Math.max(baseVp.width, baseVp.height, 1));
    const vp = page.getViewport({ scale });
    off.width = Math.max(1, Math.round(vp.width));
    off.height = Math.max(1, Math.round(vp.height));
    const ctx = off.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, off.width, off.height);
    await page.render({ canvasContext: ctx, viewport: vp }).promise;
  } else {
    throw new Error('Trang hiện tại không phải trang ảnh để quét Vision OCR.');
  }
  const dataUrl = off.toDataURL('image/jpeg', 0.86);
  return dataUrl.replace(/^data:image\/jpeg;base64,/, '');
}

async function translateVisionPage(targetPageNum, forceRetranslate = false) {
  if (!forceRetranslate && visionCache.has(targetPageNum)) return { skipped: false };
  const imageBase64 = await capturePageAsJpegBase64(targetPageNum);
  const isMangaMode = docKind === 'images' || pdfProfile === 'manga_ocr';
  const res = await fetch('/api/translate/vision-ocr', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      imageBase64,
      mimeType: 'image/jpeg',
      sourceLang: els.srcLang.value,
      targetLang: els.dstLang.value,
      tone: els.tone.value,
      domain: isMangaMode && els.domain.value === 'auto' ? 'literature' : els.domain.value,
      keepTerms: els.chkKeepTerms.checked,
      glossary: glossaryText,
      docMode: isMangaMode ? 'manga' : 'scan',
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `AI Vision tạm bận ở trang ${targetPageNum} (HTTP ${res.status}). Hãy thử lại.`);
  }
  const bubbles = Array.isArray(data.bubbles) ? data.bubbles : [];
  visionCache.set(targetPageNum, bubbles);
  scheduleSaveDocSession();
  return { skipped: bubbles.length === 0 };
}

function wrapCanvasTextLines(ctx, text, maxW) {
  const words = String(text || '').split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const lines = [];
  let cur = words[0];
  for (let i = 1; i < words.length; i++) {
    const test = `${cur} ${words[i]}`;
    if (ctx.measureText(test).width <= maxW) {
      cur = test;
    } else {
      lines.push(cur);
      cur = words[i];
    }
  }
  lines.push(cur);
  return lines;
}

function exportTranslatedPagePng() {
  const canvas = els.pdfTransCanvas;
  if (!canvas || canvas.width <= 0 || canvas.height <= 0) return;

  const out = document.createElement('canvas');
  out.width = canvas.width;
  out.height = canvas.height;
  const ctx = out.getContext('2d');
  ctx.drawImage(canvas, 0, 0);

  const stageW = els.pdfTransStage.clientWidth || canvas.width;
  const scale = canvas.width / Math.max(1, stageW);
  const overlays = els.pdfTransLayer.querySelectorAll('.tr-trans-blk');

  for (const el of overlays) {
    const cs = window.getComputedStyle(el);
    const x = parseFloat(el.style.left || '0') * scale;
    const y = parseFloat(el.style.top || '0') * scale;
    const w = parseFloat(el.style.width || '0') * scale;
    const h = parseFloat(el.style.height || '0') * scale;
    const fs = (parseFloat(cs.fontSize || '12') || 12) * scale;
    const isCentered = el.classList.contains('is-manga-bubble') || el.classList.contains('is-manga-box') || el.classList.contains('is-centered');
    const weight = cs.fontWeight || '700';

    ctx.save();
    ctx.font = `${weight} ${fs.toFixed(1)}px "Be Vietnam Pro", system-ui, sans-serif`;
    ctx.fillStyle = cs.color || '#111318';
    ctx.textBaseline = 'middle';
    ctx.textAlign = isCentered ? 'center' : 'left';

    const padX = 5 * scale;
    const lines = wrapCanvasTextLines(ctx, el.innerText || el.textContent || '', Math.max(20, w - padX * 2));
    const lineH = fs * 1.18;
    const totalH = lines.length * lineH;
    let startY = isCentered ? (y + (h - totalH) / 2 + lineH / 2) : (y + lineH / 2 + 2 * scale);
    const drawX = isCentered ? (x + w / 2) : (x + padX);

    for (const ln of lines) {
      ctx.fillText(ln, drawX, startY, Math.max(20, w - padX * 2));
      startY += lineH;
    }
    ctx.restore();
  }

  out.toBlob((blob) => {
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${pdfName.replace(/\.[^.]+$/, '')}_trang_${pdfPageNum}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }, 'image/png');
}

function highlightBlockPair(blockId, active) {
  for (const el of document.querySelectorAll(`[data-blkid="${CSS.escape(blockId)}"]`)) {
    el.classList.toggle('is-hover', active);
  }
}

function renderOriginalBlockHotspots(blocks) {
  els.pdfOrigLayer.innerHTML = '';
  for (const b of blocks) {
    if (b.skipTranslate) continue;
    const div = document.createElement('div');
    div.className = 'tr-orig-blk';
    div.dataset.blkid = b.id;
    div.style.left = `${b.x - 1}px`;
    div.style.top = `${b.y - 1}px`;
    div.style.width = `${b.w + 2}px`;
    div.style.height = `${b.h + 2}px`;
    div.title = 'Nhấn đúp để tra từ điển AI · Rê chuột để đối chiếu bản dịch';

    div.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
    div.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
    div.addEventListener('dblclick', (e) => {
      e.stopPropagation();
      const firstMeaningful = (b.text.match(/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]{3,}/) || [b.text.slice(0, 40)])[0];
      openWordLookup(firstMeaningful, b.text, e.clientX, e.clientY);
    });
    els.pdfOrigLayer.append(div);
  }
}

function isStandaloneMathBlock(b) {
  if (!b || !b.skipTranslate) return false;
  const t = String(b.text || '').trim();
  if (!t || t.length < 2) return false;
  if (/^\d{1,4}$/.test(t) || /^(page|trang)\s*\d+$/i.test(t)) return false;
  return /[=∑∫√≤≥≈≠±×÷∈∀∃αβγθλσμΔ∇∂∞↦→^{}_]/.test(t);
}

function extractVisualRegionsForReflow(origCtx, dpr, viewport, blocks) {
  if (!origCtx || !origCtx.canvas || origCtx.canvas.width <= 0 || origCtx.canvas.height <= 0) return [];
  const W = Math.max(1, Math.round(viewport.width));
  const H = Math.max(1, Math.round(viewport.height));
  const cw = origCtx.canvas.width;
  const ch = origCtx.canvas.height;
  const step = 3;
  const cols = Math.ceil(W / step);
  const rows = Math.ceil(H / step);
  let imgData;
  try {
    imgData = origCtx.getImageData(0, 0, cw, ch).data;
  } catch (_) {
    return [];
  }

  const grid = new Uint8Array(cols * rows);
  for (let r = 0; r < rows; r++) {
    const py = Math.min(ch - 1, Math.floor((r * step + step * 0.5) * dpr));
    const py2 = Math.min(ch - 1, Math.floor((r * step + step * 0.8) * dpr));
    for (let c = 0; c < cols; c++) {
      const px = Math.min(cw - 1, Math.floor((c * step + step * 0.5) * dpr));
      const px2 = Math.min(cw - 1, Math.floor((c * step + step * 0.8) * dpr));
      let hasInk = false;
      for (const [sx, sy] of [[px, py], [px2, py], [px, py2]]) {
        const idx = (sy * cw + sx) * 4;
        if (imgData[idx] < 244 || imgData[idx + 1] < 244 || imgData[idx + 2] < 244) {
          hasInk = true;
          break;
        }
      }
      if (hasInk) grid[r * cols + c] = 1;
    }
  }

  const proseCount = blocks.filter((b) => !b.skipTranslate && !b.isFooterOrHeader).length;
  if (proseCount > 0) {
    const topBandRow = Math.floor((H * 0.052) / step);
    const botBandRow = Math.ceil((H * 0.935) / step);
    for (let r = 0; r < topBandRow; r++) grid.fill(0, r * cols, (r + 1) * cols);
    for (let r = Math.max(0, botBandRow); r < rows; r++) grid.fill(0, r * cols, (r + 1) * cols);
  }

  const clearRect = (rx, ry, rw, rh) => {
    const c0 = Math.max(0, Math.floor((rx - 2) / step));
    const c1 = Math.min(cols - 1, Math.ceil((rx + rw + 2) / step));
    const r0 = Math.max(0, Math.floor((ry - 2) / step));
    const r1 = Math.min(rows - 1, Math.ceil((ry + rh + 2) / step));
    for (let rr = r0; rr <= r1; rr++) {
      for (let cc = c0; cc <= c1; cc++) grid[rr * cols + cc] = 0;
    }
  };
  const markRect = (rx, ry, rw, rh) => {
    const c0 = Math.max(0, Math.floor(rx / step));
    const c1 = Math.min(cols - 1, Math.ceil((rx + rw) / step));
    const r0 = Math.max(0, Math.floor(ry / step));
    const r1 = Math.min(rows - 1, Math.ceil((ry + rh) / step));
    for (let rr = r0; rr <= r1; rr++) {
      for (let cc = c0; cc <= c1; cc++) grid[rr * cols + cc] = 1;
    }
  };

  for (const b of blocks) {
    if (b.isFooterOrHeader) {
      clearRect(b.x, b.y, b.w, b.h);
      continue;
    }
    const isEmbeddedFigureLabel = b.boxed || b.kind === 'diagram_label' || b.kind === 'anatomy_label';
    if (!b.skipTranslate && !isEmbeddedFigureLabel) {
      const rects = Array.isArray(b.lineRects) && b.lineRects.length ? b.lineRects : [b];
      for (const lr of rects) clearRect(lr.x, lr.y, lr.w, lr.h);
    }
  }
  for (const b of blocks) {
    if (!b.isFooterOrHeader && isStandaloneMathBlock(b)) {
      markRect(b.x, b.y, b.w, b.h);
    }
  }

  const visited = new Uint8Array(cols * rows);
  const gapX = 5;
  const gapY = 4;
  const rawBoxes = [];
  const queue = [];

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const startIdx = r * cols + c;
      if (!grid[startIdx] || visited[startIdx]) continue;
      visited[startIdx] = 1;
      queue.length = 0;
      queue.push(r, c);
      let minC = c, maxC = c, minR = r, maxR = r, cellCount = 0;
      let head = 0;
      while (head < queue.length) {
        const cr = queue[head++];
        const cc = queue[head++];
        cellCount++;
        if (cc < minC) minC = cc;
        if (cc > maxC) maxC = cc;
        if (cr < minR) minR = cr;
        if (cr > maxR) maxR = cr;
        const nr0 = Math.max(0, cr - gapY), nr1 = Math.min(rows - 1, cr + gapY);
        const nc0 = Math.max(0, cc - gapX), nc1 = Math.min(cols - 1, cc + gapX);
        for (let nr = nr0; nr <= nr1; nr++) {
          for (let nc = nc0; nc <= nc1; nc++) {
            const ni = nr * cols + nc;
            if (grid[ni] && !visited[ni]) {
              visited[ni] = 1;
              queue.push(nr, nc);
            }
          }
        }
      }

      const bx = Math.max(0, minC * step - 5);
      const by = Math.max(0, minR * step - 5);
      const bw = Math.min(W - bx, (maxC - minC + 1) * step + 10);
      const bh = Math.min(H - by, (maxR - minR + 1) * step + 10);

      const mathHits = blocks.filter((b) =>
        isStandaloneMathBlock(b)
        && b.x + b.w >= bx - 4 && b.x <= bx + bw + 4
        && b.y + b.h >= by - 4 && b.y <= by + bh + 4
      );
      if (cellCount < 8 && !mathHits.length) continue;
      if ((bw < 18 || bh < 14) && !mathHits.length) continue;
      if (bh < 9 && bw > 40 && !mathHits.length) continue;

      rawBoxes.push({ x: bx, y: by, w: bw, h: bh, isEquation: mathHits.length > 0 && bh <= 86 && cellCount < 280 });
    }
  }

  // Merge overlapping visual boxes (handles slight border splits cleanly)
  let changed = true;
  while (changed) {
    changed = false;
    for (let i = 0; i < rawBoxes.length; i++) {
      for (let j = i + 1; j < rawBoxes.length; j++) {
        const a = rawBoxes[i], b = rawBoxes[j];
        const ovX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const ovY = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        if (ovX > -8 && ovY > -6) {
          const x1 = Math.min(a.x, b.x), y1 = Math.min(a.y, b.y);
          const x2 = Math.max(a.x + a.w, b.x + b.w), y2 = Math.max(a.y + a.h, b.y + b.h);
          a.x = x1; a.y = y1; a.w = x2 - x1; a.h = y2 - y1;
          a.isEquation = a.isEquation && b.isEquation && a.h <= 88;
          rawBoxes.splice(j, 1);
          changed = true;
          break;
        }
      }
      if (changed) break;
    }
  }

  const cropCanvas = document.createElement('canvas');
  const cropCtx = cropCanvas.getContext('2d');
  const midX = W / 2;
  const isTwoColPage = blocks.some((b) => b.isTwoCol);
  const out = [];

  for (let idx = 0; idx < rawBoxes.length; idx++) {
    const r = rawBoxes[idx];
    const sx = Math.max(0, Math.floor(r.x * dpr));
    const sy = Math.max(0, Math.floor(r.y * dpr));
    const sw = Math.max(4, Math.min(cw - sx, Math.ceil(r.w * dpr)));
    const sh = Math.max(4, Math.min(ch - sy, Math.ceil(r.h * dpr)));
    if (sw < 16 || sh < 12) continue;
    cropCanvas.width = sw;
    cropCanvas.height = sh;
    cropCtx.clearRect(0, 0, sw, sh);
    cropCtx.drawImage(origCtx.canvas, sx, sy, sw, sh, 0, 0, sw, sh);
    let dataUrl = '';
    try {
      dataUrl = cropCanvas.toDataURL('image/png');
    } catch (_) {
      continue;
    }
    let colRank = 0;
    if (isTwoColPage) {
      if (r.x + r.w <= midX + 24) colRank = 1;
      else if (r.x >= midX - 24) colRank = 2;
      else colRank = r.y < H * 0.35 ? 0 : 3;
    }
    out.push({
      id: `fig_${idx}`,
      kind: 'figure',
      x: r.x,
      y: r.y,
      w: r.w,
      h: r.h,
      colRank,
      isEquation: Boolean(r.isEquation),
      dataUrl,
    });
  }
  return out;
}

function buildPageFlowSequence(entry, regions, trMap) {
  const blocks = entry?.blocks || [];
  const W = entry?.width || 700;
  const H = entry?.height || 960;
  const midX = W / 2;
  const isTwoColPage = blocks.some((b) => b.isTwoCol);
  const items = [];

  for (const r of regions || []) {
    items.push({ ...r, sortY: r.y, sortX: r.x });
  }

  for (const b of blocks) {
    if (b.skipTranslate || b.isFooterOrHeader) continue;
    const maybeInternal = b.boxed || b.kind === 'diagram_label' || b.kind === 'anatomy_label'
      || (b.lineCount <= 2 && b.w < W * 0.36);
    if (maybeInternal && regions && regions.length) {
      const bArea = Math.max(1, b.w * b.h);
      const insideFig = regions.some((r) => {
        const ovX = Math.max(0, Math.min(b.x + b.w, r.x + r.w) - Math.max(b.x, r.x));
        const ovY = Math.max(0, Math.min(b.y + b.h, r.y + r.h) - Math.max(b.y, r.y));
        return (ovX * ovY) / bArea >= 0.45;
      });
      if (insideFig) continue;
    }
    const text = (trMap && trMap.size) ? (lookupBlockTranslation(trMap, b) || b.text) : b.text;
    let colRank = 0;
    if (isTwoColPage) {
      if (b.x + b.w <= midX + 24) colRank = 1;
      else if (b.x >= midX - 24) colRank = 2;
      else colRank = b.y < H * 0.35 ? 0 : 3;
    }
    items.push({
      id: b.id,
      kind: b.kind || 'paragraph',
      text,
      origText: b.text,
      fontStyleFamily: b.fontStyleFamily || 'sans',
      rawFontSize: b.rawFontSize || 11.5,
      isBold: Boolean(b.isBold),
      isItalic: Boolean(b.isItalic),
      centered: Boolean(b.centered),
      colRank,
      sortY: b.y,
      sortX: b.x,
    });
  }

  items.sort((a, b) => (a.colRank - b.colRank) || (a.sortY - b.sortY) || (a.sortX - b.sortX));
  return items;
}

function createReflowDomElement(item, enableInteractive = true) {
  if (item.kind === 'figure') {
    const fig = document.createElement('figure');
    fig.className = 'tr-reflow-figure' + (item.isEquation ? ' is-equation' : '');
    const img = document.createElement('img');
    img.src = item.dataUrl;
    img.alt = item.isEquation ? 'Công thức toán học gốc' : 'Hình minh họa giữ nguyên từ tài liệu gốc';
    if (item.w > 0 && item.isEquation) {
      img.style.maxWidth = `${Math.max(140, Math.round(item.w * 1.08))}px`;
    }
    fig.append(img);
    if (!item.isEquation) {
      const cap = document.createElement('figcaption');
      cap.className = 'tr-reflow-fig-tag';
      cap.textContent = 'Hình / Sơ đồ gốc (giữ nguyên không đè chữ)';
      fig.append(cap);
    }
    return fig;
  }

  const tag = item.kind === 'heading' ? 'h3' : 'p';
  const el = document.createElement(tag);
  el.className = 'tr-reflow-blk'
    + (item.fontStyleFamily === 'serif' ? ' is-serif' : (item.fontStyleFamily === 'mono' ? ' is-mono' : ' is-sans'))
    + (item.kind === 'heading' ? ' is-heading' : '')
    + (item.kind === 'list' ? ' is-list' : '')
    + (item.kind === 'toc' ? ' is-toc' : '')
    + (item.centered ? ' is-centered' : '');
  el.dataset.blkid = item.id;
  const fsPx = item.kind === 'heading'
    ? Math.max(15.5, Math.min(24, (item.rawFontSize || 13) * 1.18))
    : Math.max(13.2, Math.min(18, (item.rawFontSize || 11.2) * 1.22));
  el.style.fontSize = `${fsPx.toFixed(1)}px`;
  if (item.isBold) el.style.fontWeight = '700';
  if (item.isItalic) el.style.fontStyle = 'italic';
  el.innerHTML = formatMathSafeHtml(item.text);
  if (enableInteractive && item.origText) {
    el.title = `Gốc: ${item.origText}`;
    el.addEventListener('mouseenter', () => highlightBlockPair(item.id, true));
    el.addEventListener('mouseleave', () => highlightBlockPair(item.id, false));
    el.addEventListener('dblclick', (e) => {
      e.stopPropagation();
      const word = (item.origText.match(/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]{3,}/) || [item.origText.slice(0, 40)])[0];
      openWordLookup(word, item.origText, e.clientX, e.clientY);
    });
  }
  return el;
}

function estimateReflowItemHeight(item) {
  if (item.kind === 'figure') {
    return Math.min(540, Math.max(52, (item.h || 120) * 0.95 + 26));
  }
  const len = String(item.text || '').length;
  const lines = Math.max(1, Math.ceil(len / 74));
  const lineH = item.kind === 'heading' ? 28 : 23;
  return lines * lineH + (item.kind === 'heading' ? 18 : 10);
}

function renderReflowView(pageNum, entry, origCtx, dpr, trMap, hasTrans) {
  if (!els.pdfReflowStage) return;
  els.pdfReflowStage.innerHTML = '';

  let regions = pdfReflowCache.get(pageNum);
  if (!regions && origCtx) {
    regions = extractVisualRegionsForReflow(origCtx, dpr, { width: entry.width, height: entry.height }, entry.blocks);
    pdfReflowCache.set(pageNum, regions);
  }
  regions = regions || [];

  const flowItems = buildPageFlowSequence(entry, regions, trMap);
  if (!hasTrans && flowItems.some((it) => it.kind !== 'figure')) {
    const promptBox = document.createElement('div');
    promptBox.className = 'tr-reflow-sheet';
    promptBox.innerHTML = `<div class="tr-reflow-sheet-head"><span>Trang gốc ${pageNum} · Chưa dịch</span><span>Chế độ Tài liệu Reflow</span></div>
      <p style="margin:6px 0 12px;color:#334155">Nhấn nút bên dưới để AI dịch trang ${pageNum}, sau đó toàn bộ nội dung sẽ tự chảy thành trang đọc chuẩn (giữ nguyên ảnh &amp; công thức, tự tách thêm trang nếu bản dịch dài hơn).</p>`;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tr-btn is-primary';
    btn.style.alignSelf = 'flex-start';
    btn.textContent = 'Dịch trang này ngay';
    btn.onclick = handleTranslateCurrentPage;
    promptBox.append(btn);
    els.pdfReflowStage.append(promptBox);
    return;
  }

  // Paginate dynamically: longer translations naturally spill onto additional A4 sheets (never overlaps or shrinks!)
  const maxBodyPx = 760;
  const sheets = [[]];
  let curH = 0;
  for (let i = 0; i < flowItems.length; i++) {
    const it = flowItems[i];
    const hEst = estimateReflowItemHeight(it);
    const nextH = (i + 1 < flowItems.length && it.kind === 'heading') ? estimateReflowItemHeight(flowItems[i + 1]) : 0;
    const needBreak = sheets[sheets.length - 1].length > 0 && (curH + hEst + nextH > maxBodyPx);
    if (needBreak) {
      sheets.push([]);
      curH = 0;
    }
    sheets[sheets.length - 1].push(it);
    curH += hEst;
  }

  const banner = document.createElement('div');
  banner.className = 'tr-reflow-banner';
  const infoSpan = document.createElement('span');
  infoSpan.innerHTML = `<strong>Tài liệu Reflow</strong> · Trang gốc <strong>${pageNum}</strong> giãn thành <strong>${sheets.length} tờ đọc</strong> · Giữ nguyên ${regions.length} hình/công thức, 0% đè chữ.`;
  const expBtn = document.createElement('button');
  expBtn.type = 'button';
  expBtn.className = 'tr-btn is-primary';
  expBtn.textContent = 'Xuất PDF Reflow (In / Lưu)';
  expBtn.onclick = exportReflowPdfDocument;
  banner.append(infoSpan, expBtn);
  els.pdfReflowStage.append(banner);

  sheets.forEach((sheetItems, sIdx) => {
    const sheet = document.createElement('article');
    sheet.className = 'tr-reflow-sheet';
    const head = document.createElement('div');
    head.className = 'tr-reflow-sheet-head';
    head.innerHTML = `<span>${escapeHtml(pdfName || 'Tài liệu')}</span><span>Trang gốc ${pageNum}${sheets.length > 1 ? ` · Tờ ${sIdx + 1}/${sheets.length}` : ''}</span>`;
    sheet.append(head);
    for (const it of sheetItems) {
      sheet.append(createReflowDomElement(it, true));
    }
    els.pdfReflowStage.append(sheet);
  });
}

function renderTranslatedSide(blocks, origCtx, dpr) {
  const translatable = blocks.filter((b) => !b.skipTranslate);
  const trMap = pdfTranslationCache.get(pdfPageNum);
  const hasTrans = Boolean(trMap && trMap.size > 0);
  const isImageOnlyPage = translatable.length === 0;

  if (isImageOnlyPage) {
    els.pdfStatus.textContent = `Trang ${pdfPageNum}: Trang ảnh / bìa (giữ nguyên hình gốc)`;
    els.pdfUntransBanner.hidden = true;
  } else {
    els.pdfStatus.textContent = hasTrans ? `Đã dịch trang ${pdfPageNum}` : `Chưa dịch trang ${pdfPageNum} (${translatable.length} đoạn)`;
    els.pdfUntransBanner.hidden = hasTrans;
  }

  const isLayout = pdfViewMode === 'layout';
  const isReflow = pdfViewMode === 'reflow';
  els.pdfTransStage.hidden = !isLayout;
  els.pdfCardsStage.hidden = pdfViewMode !== 'cards';
  if (els.pdfReflowStage) els.pdfReflowStage.hidden = !isReflow;
  els.pdfRightTitle.textContent = isLayout
    ? 'Bản dịch (Đè lên trang PDF gốc)'
    : (isReflow ? 'Bản dịch (Tài liệu Reflow · Tự giãn trang)' : 'Bản dịch (Đọc 2 cột chữ)');

  // Always start from a spotless copy of the rendered original PDF canvas
  const transCtx = els.pdfTransCanvas.getContext('2d');
  if (transCtx && els.pdfOrigCanvas.width > 0 && els.pdfOrigCanvas.height > 0) {
    transCtx.drawImage(els.pdfOrigCanvas, 0, 0);
  }

  els.pdfTransLayer.innerHTML = '';
  if (hasTrans && isLayout) {
    const stageW = els.pdfTransStage.clientWidth || 700;
    const midX = stageW / 2;
    const isTwoCol = blocks.some((b) => b.isTwoCol);

    // 1) Page-wide column geometry & uniform body font size (median of body blocks)
    const bodyBlocks = blocks.filter(
      (b) => !b.skipTranslate && !b.isFooterOrHeader && !b.centered && (b.kind === 'paragraph' || b.kind === 'list')
    );
    const bodyFsList = bodyBlocks.map((b) => b.fontSize).sort((a, b) => a - b);
    const bodyFontSize = bodyFsList.length
      ? bodyFsList[Math.floor(bodyFsList.length / 2)]
      : 12;
    const uniformBodyFs = Math.max(9.6, bodyFontSize * 0.90);

    const calcRightEdge = (list, fallback) => {
      if (!list.length) return fallback;
      const rights = list.map((b) => b.x + b.w).sort((a, b) => a - b);
      const p90 = rights[Math.min(rights.length - 1, Math.floor(rights.length * 0.88))];
      return Math.max(p90, fallback * 0.82);
    };
    const singleColRight = Math.min(stageW - 22, calcRightEdge(bodyBlocks, stageW - 42));
    const leftColRight = Math.min(midX - 8, calcRightEdge(bodyBlocks.filter((b) => b.x + b.w <= midX + 24), midX - 12));
    const rightColRight = Math.min(stageW - 18, calcRightEdge(bodyBlocks.filter((b) => b.x >= midX - 24), stageW - 24));

    const bgCache = new Map();
    for (const b of blocks) {
      if (b.skipTranslate) continue;
      const translated = lookupBlockTranslation(trMap, b);
      if (!translated) continue;
      const { bg } = sampleLocalBgColor(origCtx, b.x, b.y, b.w, b.h, dpr);
      bgCache.set(b.id, bg);
      if (transCtx && b.kind !== 'anatomy_label') {
        const rects = Array.isArray(b.lineRects) && b.lineRects.length ? b.lineRects : [b];
        const padX = b.boxed ? 0.5 : 2.2;
        const padY = b.boxed ? 0.5 : 1.8;
        for (const r of rects) {
          const mx = Math.max(0, Math.floor((r.x - padX) * dpr));
          const my = Math.max(0, Math.floor((r.y - padY) * dpr));
          const mw = Math.ceil((r.w + padX * 2) * dpr);
          const mh = Math.ceil((r.h + padY * 2) * dpr);
          eraseRectPreservingRules(origCtx, transCtx, mx, my, mw, mh, bg, dpr);
        }
      }
    }

    const renderedBodyItems = [];
    for (const b of blocks) {
      if (b.skipTranslate) continue;
      const translated = lookupBlockTranslation(trMap, b);
      if (!translated) continue;

      const bg = bgCache.get(b.id) || '#ffffff';
      const firstLine = (Array.isArray(b.lineRects) && b.lineRects[0]) ? b.lineRects[0] : b;
      const fg = sampleInkTint(origCtx, firstLine.x, firstLine.y, firstLine.w, firstLine.h, dpr);
      const isTableCell = Boolean(b.nextRightX && (b.nextRightX - (b.x + b.w)) < 48 && b.w < stageW * 0.42 && !b.isTwoCol && b.kind !== 'toc');
      const isTight = b.boxed || isTableCell;
      const isBody = !b.isFooterOrHeader && !b.centered && !isTight && (b.kind === 'paragraph' || b.kind === 'list');

      const box = document.createElement('div');
      box.className = 'tr-trans-blk'
        + (b.fontStyleFamily === 'serif' ? ' is-serif' : (b.fontStyleFamily === 'mono' ? ' is-mono' : ''))
        + (b.kind === 'toc' ? ' is-toc' : '')
        + (b.kind === 'heading' ? ' is-heading' : '')
        + ((b.centered || isTableCell) ? ' is-centered' : '')
        + (b.kind === 'anatomy_label' ? ' is-anatomy' : '')
        + (b.kind === 'diagram_label' ? ' is-diagram' : '');
      box.dataset.blkid = b.id;

      let leftPx = Math.max(2, b.x - 1);
      let availW = b.w + 8;

      if (b.kind === 'diagram_label' || b.kind === 'anatomy_label' || isTight) {
        const maxRight = b.nextRightX ? (b.nextRightX - 5) : (stageW - 10);
        const padW = b.kind === 'diagram_label' ? 6 : (isTableCell ? 4 : 10);
        availW = Math.min(maxRight - leftPx, Math.max(b.w + padW, 38));
        if (b.kind === 'diagram_label') {
          const origCx = b.x + b.w / 2;
          leftPx = Math.max(4, origCx - availW / 2);
        }
      } else if (b.kind === 'toc') {
        const maxRight = b.nextRightX ? (b.nextRightX - 10) : (stageW - 16);
        availW = Math.max(40, maxRight - b.x);
      } else if (b.centered) {
        const origCx = b.x + b.w / 2;
        availW = Math.min(stageW - 44, Math.max(b.w * 1.42, Math.min(stageW * 0.68, b.w + 130)));
        leftPx = Math.max(22, Math.min(stageW - availW - 22, origCx - availW / 2));
      } else if (b.isFooterOrHeader) {
        const rightBound = b.nextRightX ? (b.nextRightX - 8) : (stageW - 14);
        availW = Math.max(24, Math.min(rightBound - leftPx, Math.max(b.w * 1.38, b.w + 32)));
      } else {
        // Flush-left paragraphs, lists, and headings extend cleanly to the column's actual right margin!
        let colRight = singleColRight;
        if (isTwoCol) {
          colRight = (b.x + b.w <= midX + 24) ? leftColRight : rightColRight;
        }
        if (b.nextRightX && b.nextRightX > leftPx + 24) {
          colRight = Math.min(colRight, b.nextRightX - 8);
        }
        const gentleExtra = (!isTwoCol && !b.nextRightX) ? Math.min(12, Math.max(0, stageW - colRight - 18)) : 0;
        availW = Math.max(b.w + 6, (colRight + gentleExtra) - leftPx);
        availW = Math.min(stageW - leftPx - 12, availW);
      }

      box.style.left = `${leftPx.toFixed(1)}px`;
      box.style.top = `${Math.max(2, b.y - 1).toFixed(1)}px`;
      box.style.width = `${Math.max(24, availW).toFixed(1)}px`;
      box.style.minHeight = `${Math.max(12, b.h + 2).toFixed(1)}px`;
      const allowedH = isTight
        ? Math.max(b.h + 4, Math.min(b.maxHeight, b.h + 10))
        : Math.max(b.h + 4, b.maxHeight);
      box.style.maxHeight = `${allowedH.toFixed(1)}px`;

      if (b.kind !== 'anatomy_label') box.style.background = 'transparent';

      box.style.color = fg;
      if (b.isItalic) box.style.fontStyle = 'italic';
      box.innerHTML = formatMathSafeHtml(translated);
      box.title = `Gốc: ${b.text}`;

      box.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
      box.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
      els.pdfTransLayer.append(box);

      let fs = isBody
        ? uniformBodyFs
        : (b.kind === 'heading'
          ? Math.max(10.5, b.fontSize * 0.91)
          : (isTight
            ? Math.max(7.4, b.fontSize * 0.88)
            : (b.kind === 'toc' ? Math.max(8.5, b.fontSize * 0.90) : Math.max(8.2, b.fontSize * 0.91))));
      const softMinFs = isBody
        ? Math.max(8.6, uniformBodyFs * 0.86)
        : (isTight ? 6.6 : Math.max(7.4, b.fontSize * 0.70));

      let lh = isBody ? 1.26 : (isTight ? 1.14 : (b.kind === 'heading' ? 1.20 : 1.24));
      box.style.lineHeight = String(lh);
      box.style.fontSize = `${fs.toFixed(2)}px`;

      if (box.scrollHeight > allowedH + 1.5 && lh > 1.14) {
        lh = 1.15;
        box.style.lineHeight = String(lh);
      }

      let guard = 0;
      while ((box.scrollHeight > allowedH + 1.5 || ((b.kind === 'toc' || isTight) && box.scrollWidth > box.clientWidth + 2)) && fs > softMinFs && guard < 14) {
        fs = Math.max(softMinFs, fs - 0.35);
        box.style.fontSize = `${fs.toFixed(2)}px`;
        guard++;
      }

      const hardMinFs = isTight ? 6.2 : 7.2;
      if (box.scrollHeight > allowedH + 2 && fs > hardMinFs) {
        box.style.lineHeight = '1.12';
        let rescue = 0;
        while (box.scrollHeight > allowedH + 1.5 && fs > hardMinFs && rescue < 12) {
          fs = Math.max(hardMinFs, fs - 0.35);
          box.style.fontSize = `${fs.toFixed(2)}px`;
          rescue++;
        }
      }

      if (isBody) renderedBodyItems.push({ box, fs, allowedH });
    }

    // 4) Pass 3 — Harmonize body font size across page so adjacent paragraphs never look uneven
    if (renderedBodyItems.length >= 2) {
      const shrunk = renderedBodyItems.filter((it) => it.fs < uniformBodyFs - 0.2);
      if (shrunk.length >= 2 || shrunk.length >= renderedBodyItems.length * 0.35) {
        const sortedFs = renderedBodyItems.map((it) => it.fs).sort((a, b) => a - b);
        const targetFs = Math.max(uniformBodyFs * 0.89, sortedFs[Math.floor(sortedFs.length * 0.35)]);
        for (const it of renderedBodyItems) {
          if (it.fs > targetFs + 0.15) {
            it.box.style.fontSize = `${targetFs.toFixed(2)}px`;
          }
        }
      }
    }
  }

  els.pdfCardsStage.innerHTML = '';
  if (isReflow) {
    const entry = pdfPageBlocksCache.get(pdfPageNum) || { width: 700, height: 960, dpr, blocks };
    renderReflowView(pdfPageNum, entry, origCtx, dpr, trMap, hasTrans);
    return;
  }
  if (pdfViewMode === 'cards') {
    if (isImageOnlyPage) {
      els.pdfCardsStage.innerHTML = `<div class="tr-pdf-card-item"><div class="tr-muted">Trang ${pdfPageNum} là trang ảnh/bìa không có khối chữ gốc để trích xuất.</div></div>`;
      return;
    }
    if (!hasTrans) {
      els.pdfCardsStage.innerHTML = `<div class="tr-pdf-card-item"><div class="tr-muted">Trang ${pdfPageNum} chưa được dịch. Nhấn <strong>Dịch trang này</strong> trên thanh công cụ.</div></div>`;
      return;
    }
    for (const b of blocks) {
      if (b.skipTranslate) continue;
      const translated = lookupBlockTranslation(trMap, b) || b.text;
      const card = document.createElement('div');
      card.className = 'tr-pdf-card-item';
      card.dataset.blkid = b.id;

      const srcEl = document.createElement('div');
      srcEl.className = 'tr-pdf-card-src';
      renderClickableWords(srcEl, b.text);

      const dstEl = document.createElement('div');
      dstEl.className = 'tr-pdf-card-dst';
      dstEl.textContent = translated;

      card.addEventListener('mouseenter', () => highlightBlockPair(b.id, true));
      card.addEventListener('mouseleave', () => highlightBlockPair(b.id, false));
      card.append(srcEl, dstEl);
      els.pdfCardsStage.append(card);
    }
  }
}

async function translateSingleTextDocPage(targetPageNum, forceRetranslate = false) {
  const pageData = textDocPages[targetPageNum - 1];
  if (!pageData) return { skipped: true };
  if (!forceRetranslate && textDocTransCache.has(targetPageNum)) return { skipped: false };

  const blocks = Array.isArray(pageData.blocks) ? pageData.blocks : [];
  if (!blocks.length) {
    textDocTransCache.set(targetPageNum, new Map());
    return { skipped: true };
  }

  let prevContext = '';
  const prevPage = textDocPages[targetPageNum - 2];
  if (prevPage && Array.isArray(prevPage.blocks) && prevPage.blocks.length) {
    prevContext = prevPage.blocks.slice(-2).map((b) => b.text).join(' ').slice(-320);
  }

  const res = await fetch('/api/translate/pdf-blocks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pageNum: targetPageNum,
      docTitle: pdfName,
      sourceLang: els.srcLang.value,
      targetLang: els.dstLang.value,
      tone: els.tone.value,
      domain: els.domain.value,
      pdfProfile: pdfProfile === 'manga_ocr' ? 'social' : pdfProfile,
      keepTerms: els.chkKeepTerms.checked,
      glossary: glossaryText,
      prevContext,
      blocks: blocks.map((b) => ({ id: b.id, kind: b.kind || 'paragraph', text: b.text })),
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `AI tạm bận ở trang ${targetPageNum} (HTTP ${res.status}). Hãy nhấn thử lại.`);
  }
  const map = new Map();
  for (const item of data.translations || []) {
    if (item && item.id) map.set(String(item.id), String(item.text || ''));
  }
  textDocTransCache.set(targetPageNum, map);
  scheduleSaveDocSession();
  return { skipped: false };
}

async function translateSingleDocumentPage(targetPageNum, forceRetranslate = false) {
  if (docKind === 'images') {
    return translateVisionPage(targetPageNum, forceRetranslate);
  }
  if (docKind === 'text_pages') {
    return translateSingleTextDocPage(targetPageNum, forceRetranslate);
  }
  if (docKind !== 'pdf' || !pdfDoc) return { skipped: true };

  if (pdfProfile === 'manga_ocr') {
    return translateVisionPage(targetPageNum, forceRetranslate);
  }

  let entry = pdfPageBlocksCache.get(targetPageNum);
  if (!entry) {
    const page = await pdfDoc.getPage(targetPageNum);
    const vp = page.getViewport({ scale: pdfZoom });
    const blocks = await extractPageBlocks(page, vp, targetPageNum, null, 1);
    entry = { width: vp.width, height: vp.height, dpr: 1, blocks };
    pdfPageBlocksCache.set(targetPageNum, entry);
  }

  const translatable = entry.blocks.filter((b) => !b.skipTranslate);
  if (!translatable.length) {
    return translateVisionPage(targetPageNum, forceRetranslate);
  }

  if (!forceRetranslate && pdfTranslationCache.has(targetPageNum)) return { skipped: false };

  let prevContext = '';
  const prevEntry = pdfPageBlocksCache.get(targetPageNum - 1);
  if (prevEntry && prevEntry.blocks.length) {
    prevContext = prevEntry.blocks.slice(-2).map((b) => b.text).join(' ').slice(-320);
  }

  const res = await fetch('/api/translate/pdf-blocks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pageNum: targetPageNum,
      docTitle: pdfName,
      sourceLang: els.srcLang.value,
      targetLang: els.dstLang.value,
      tone: els.tone.value,
      domain: els.domain.value,
      pdfProfile,
      reflowMode: pdfViewMode === 'reflow',
      keepTerms: els.chkKeepTerms.checked,
      glossary: glossaryText,
      prevContext,
      blocks: translatable.map((b) => ({ id: b.id, kind: b.kind, text: b.text })),
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.ok) {
    throw new Error(data.error || `AI tạm bận ở trang ${targetPageNum} (HTTP ${res.status}). Hãy nhấn thử lại.`);
  }

  const idToText = new Map(translatable.map((b) => [b.id, b.text]));
  const map = new Map();
  for (const item of data.translations || []) {
    if (item && item.id) {
      const id = String(item.id);
      const val = String(item.text || '');
      map.set(id, val);
      const origTxt = idToText.get(id);
      if (origTxt) map.set(blockCacheKey(origTxt), val);
    }
  }
  pdfTranslationCache.set(targetPageNum, map);
  scheduleSaveDocSession();
  return { skipped: false };
}

async function handleTranslateCurrentPage() {
  if (!hasLoadedDoc()) return;
  els.btnTranslatePage.disabled = true;
  els.btnTranslatePageInline.disabled = true;
  const isVision = docKind === 'images' || (docKind === 'pdf' && pdfProfile === 'manga_ocr');
  els.pdfStatus.textContent = isVision
    ? `AI Vision đang quét bong bóng thoại & dịch trang ${pdfPageNum}...`
    : (pdfProfile === 'two_phase'
      ? `Đang dịch 2 giai đoạn trang ${pdfPageNum}...`
      : `AI đang dịch trang ${pdfPageNum}...`);
  try {
    await translateSingleDocumentPage(pdfPageNum, true);
    await renderCurrentDocumentPage();
  } catch (err) {
    els.pdfStatus.textContent = err.message || 'Lỗi dịch trang.';
    els.pdfBannerText.textContent = err.message || 'Không thể dịch trang này. Hãy thử lại sau vài giây.';
  } finally {
    els.btnTranslatePage.disabled = false;
    els.btnTranslatePageInline.disabled = false;
  }
}

async function runBatchTranslation(fromP, toP) {
  if (!hasLoadedDoc()) return;
  const maxP = getTotalDocPages();
  const start = Math.max(1, Math.min(maxP, Number(fromP) || 1));
  const end = Math.max(start, Math.min(maxP, Number(toP) || start));
  const total = end - start + 1;
  batchAbort = false;
  els.pdfBatchStrip.hidden = false;
  els.pdfBatchFill.style.width = '0%';

  for (let p = start; p <= end; p++) {
    if (batchAbort) break;
    const doneCount = p - start;
    els.pdfBatchText.textContent = `Đang dịch trang ${p}/${end} (${doneCount}/${total})...`;
    els.pdfBatchFill.style.width = `${Math.round((doneCount / total) * 100)}%`;
    try {
      const res = await translateSingleDocumentPage(p, false);
      if (!res.skipped && p !== pdfPageNum && doneCount === 0) {
        pdfPageNum = p;
        await renderCurrentDocumentPage();
      } else if (p === pdfPageNum) {
        await renderCurrentDocumentPage();
      }
    } catch (err) {
      els.pdfBatchText.textContent = `Dừng tại trang ${p}: ${err.message || 'Lỗi AI'}`;
      return;
    }
  }

  els.pdfBatchFill.style.width = '100%';
  els.pdfBatchText.textContent = batchAbort ? 'Đã dừng dịch hàng loạt.' : `Hoàn tất dịch trang ${start}–${end}!`;
  setTimeout(() => { if (!batchAbort) els.pdfBatchStrip.hidden = true; }, 2600);
}

async function exportReflowPdfDocument() {
  if (!hasLoadedDoc()) {
    alert('Hãy mở và dịch ít nhất 1 trang trước khi xuất PDF Reflow.');
    return;
  }
  let bodySectionsHtml = '';
  if (docKind === 'text_pages') {
    const pages = Array.from(textDocTransCache.keys()).sort((a, b) => a - b);
    if (!pages.length) {
      alert('Hãy dịch ít nhất 1 trang tài liệu trước khi xuất.');
      return;
    }
    bodySectionsHtml = pages.map((p) => {
      const pageData = textDocPages[p - 1];
      const map = textDocTransCache.get(p);
      if (!pageData || !map) return '';
      const heading = pageData.title ? `<h2 class="rf-chapter">${escapeHtml(pageData.title)}</h2>` : '';
      const inner = (pageData.blocks || []).map((b) => {
        const cls = b.kind === 'heading' ? 'rf-blk is-heading' : (b.kind === 'list' ? 'rf-blk is-list' : 'rf-blk');
        return `<p class="${cls}">${formatMathSafeHtml(map.get(b.id) || b.text)}</p>`;
      }).join('');
      return `${heading}${inner}`;
    }).join('<hr class="rf-sep">');
  } else if (docKind === 'pdf' && pdfDoc) {
    const pages = Array.from(pdfTranslationCache.keys()).sort((a, b) => a - b);
    if (!pages.length) {
      alert('Hãy dịch ít nhất 1 trang PDF trước khi xuất PDF Reflow.');
      return;
    }
    const prevStatus = els.pdfStatus.textContent;
    els.pdfStatus.textContent = `Đang đóng gói PDF Reflow (${pages.length} trang gốc)...`;
    const parts = [];
    const offCanvas = document.createElement('canvas');
    const offCtx = offCanvas.getContext('2d', { willReadFrequently: true });
    for (const p of pages) {
      const trMap = pdfTranslationCache.get(p);
      if (!trMap || !trMap.size) continue;
      let entry = pdfPageBlocksCache.get(p);
      let regions = pdfReflowCache.get(p);
      if (!regions || !entry || !entry.dpr || entry.dpr < 1) {
        const page = await pdfDoc.getPage(p);
        const vp = page.getViewport({ scale: 1.25 });
        const dpr = 1.5;
        const rvp = page.getViewport({ scale: 1.25 * dpr });
        offCanvas.width = Math.round(rvp.width);
        offCanvas.height = Math.round(rvp.height);
        offCtx.fillStyle = '#ffffff';
        offCtx.fillRect(0, 0, offCanvas.width, offCanvas.height);
        await page.render({ canvasContext: offCtx, viewport: rvp }).promise;
        const blocks = await extractPageBlocks(page, vp, p, offCtx, dpr);
        entry = { width: vp.width, height: vp.height, dpr, blocks };
        pdfPageBlocksCache.set(p, entry);
        regions = extractVisualRegionsForReflow(offCtx, dpr, vp, blocks);
        pdfReflowCache.set(p, regions);
      }
      const flowItems = buildPageFlowSequence(entry, regions, trMap);
      const wrap = document.createElement('div');
      for (const it of flowItems) {
        wrap.append(createReflowDomElement(it, false));
      }
      parts.push(`<section class="rf-src-sec" data-orig-page="${p}"><div class="rf-src-tag">Nguồn: Trang gốc ${p}</div>${wrap.innerHTML}</section>`);
    }
    els.pdfStatus.textContent = prevStatus;
    bodySectionsHtml = parts.join('\n');
  } else {
    exportBilingualPdfHtml();
    return;
  }

  const docTitle = escapeHtml((pdfName || 'tai_lieu').replace(/\.[^.]+$/i, ''));
  const html = `<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>${docTitle} — Bản dịch Reflow</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@400;600&family=STIX+Two+Text:ital,wght@0,400;0,700;1,400&display=swap">
<style>
  @page { size: A4; margin: 16mm 18mm 18mm; }
  * { box-sizing: border-box; }
  body { margin: 0; background: #e2e8f0; color: #111827; font: 14px/1.66 'Inter', system-ui, -apple-system, sans-serif; }
  .rf-toolbar { position: sticky; top: 0; z-index: 20; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 20px; background: #0f172a; color: #f8fafc; font-size: 13px; box-shadow: 0 2px 10px rgba(0,0,0,.22); }
  .rf-toolbar-acts { display: flex; gap: 8px; }
  .rf-btn { border: 0; border-radius: 8px; padding: 7px 14px; font-weight: 700; cursor: pointer; font-size: 13px; }
  .rf-btn.primary { background: #38bdf8; color: #0f172a; }
  .rf-btn.ghost { background: rgba(255,255,255,.14); color: #f8fafc; }
  .rf-paper { max-width: 794px; margin: 20px auto; background: #fff; padding: 38px 48px; border-radius: 8px; box-shadow: 0 12px 36px rgba(15,23,42,.18); }
  .rf-doc-title { margin: 0 0 18px; font-size: 20px; padding-bottom: 10px; border-bottom: 1.5px solid #e2e8f0; color: #0f172a; }
  .rf-src-sec { margin-bottom: 18px; }
  .rf-src-tag { font-size: 10.5px; font-weight: 700; color: #94a3b8; text-transform: uppercase; letter-spacing: .05em; margin: 10px 0 6px; border-top: 1px dashed #e2e8f0; padding-top: 6px; }
  .tr-reflow-blk, .rf-blk { margin: 0 0 8px; line-height: 1.65; color: #111827; overflow-wrap: anywhere; }
  .is-serif { font-family: 'STIX Two Text', 'Noto Serif', Georgia, 'Times New Roman', serif; }
  .is-sans { font-family: 'Inter', 'Noto Sans', system-ui, sans-serif; }
  .is-mono { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 12.5px !important; background: #f8fafc; border: 1px solid #e2e8f0; padding: 6px 10px; border-radius: 6px; }
  .is-heading { font-weight: 700; line-height: 1.32; margin-top: 14px; break-after: avoid; page-break-after: avoid; }
  .is-centered { text-align: center; }
  .is-list, .is-toc { padding-left: 16px; }
  .tr-reflow-figure { margin: 12px auto; padding: 8px; border: 1px solid #e2e8f0; border-radius: 8px; text-align: center; break-inside: avoid; page-break-inside: avoid; max-width: 100%; }
  .tr-reflow-figure.is-equation { border-color: transparent; background: #f8fafc; }
  .tr-reflow-figure img { max-width: 100%; max-height: 225mm; height: auto; display: block; margin: 0 auto; }
  .tr-reflow-fig-tag { margin-top: 4px; font-size: 10.5px; color: #64748b; }
  .tr-math-var { font-family: 'STIX Two Text', Georgia, serif; font-style: italic; }
  .tr-msup { font-size: .74em; vertical-align: super; line-height: 0; }
  .tr-msub { font-size: .74em; vertical-align: sub; line-height: 0; }
  @media print {
    body { background: #fff; }
    .rf-toolbar { display: none !important; }
    .rf-paper { max-width: none; margin: 0; padding: 0; box-shadow: none; border-radius: 0; }
  }
</style></head><body>
<div class="rf-toolbar">
  <span><strong>Xyallia Translate · PDF Reflow</strong> — Bấm <em>In / Lưu PDF</em> rồi chọn máy in <em>Save as PDF</em></span>
  <div class="rf-toolbar-acts">
    <button class="rf-btn primary" onclick="window.print()">In / Lưu thành PDF</button>
    <button class="rf-btn ghost" id="dlHtmlBtn">Tải .HTML</button>
  </div>
</div>
<main class="rf-paper">
  <h1 class="rf-doc-title">${docTitle}</h1>
  ${bodySectionsHtml}
</main>
<script>
document.getElementById('dlHtmlBtn').onclick=function(){
  const b=new Blob([document.documentElement.outerHTML],{type:'text/html;charset=utf-8'});
  const u=URL.createObjectURL(b); const a=document.createElement('a');
  a.href=u; a.download=${JSON.stringify((pdfName || 'tai_lieu').replace(/\.[^.]+$/i, '') + '_reflow.html')}; a.click();
  setTimeout(()=>URL.revokeObjectURL(u),1500);
};
</script></body></html>`;

  const w = window.open('', '_blank');
  if (w && w.document) {
    w.document.open();
    w.document.write(html);
    w.document.close();
  } else {
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(pdfName || 'tai_lieu').replace(/\.[^.]+$/i, '')}_reflow.html`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }
}

function exportBilingualPdfHtml() {
  if (!hasLoadedDoc()) {
    alert('Hãy mở và dịch ít nhất 1 trang trước khi xuất.');
    return;
  }
  let sections = '';
  if (docKind === 'images' || (docKind === 'pdf' && visionCache.size && !pdfTranslationCache.size)) {
    const pages = Array.from(visionCache.keys()).sort((a, b) => a - b);
    if (!pages.length) {
      alert('Hãy dịch ít nhất 1 trang truyện / ảnh trước khi xuất.');
      return;
    }
    sections = pages.map((p) => {
      const bubbles = visionCache.get(p) || [];
      const rows = bubbles
        .map((b) => `<div class="pair"><div class="src">${escapeHtml(b.src || '')}</div><div class="dst">${escapeHtml(b.dst || '')}</div></div>`)
        .join('');
      return rows ? `<section class="pg"><h2>Trang ${p}</h2>${rows}</section>` : '';
    }).join('');
  } else if (docKind === 'text_pages') {
    const pages = Array.from(textDocTransCache.keys()).sort((a, b) => a - b);
    if (!pages.length) {
      alert('Hãy dịch ít nhất 1 trang tài liệu trước khi xuất.');
      return;
    }
    sections = pages.map((p) => {
      const pageData = textDocPages[p - 1];
      const map = textDocTransCache.get(p);
      if (!pageData || !map) return '';
      const rows = (pageData.blocks || [])
        .map((b) => `<div class="pair"><div class="src">${escapeHtml(b.text)}</div><div class="dst">${escapeHtml(map.get(b.id) || b.text)}</div></div>`)
        .join('');
      return rows ? `<section class="pg"><h2>${escapeHtml(pageData.title || `Trang ${p}`)}</h2>${rows}</section>` : '';
    }).join('');
  } else {
    if (!pdfTranslationCache.size) {
      alert('Hãy dịch ít nhất 1 trang PDF trước khi xuất.');
      return;
    }
    const pages = Array.from(pdfTranslationCache.keys()).sort((a, b) => a - b);
    sections = pages.map((p) => {
      const entry = pdfPageBlocksCache.get(p);
      const map = pdfTranslationCache.get(p);
      if (!entry || !map) return '';
      const rows = entry.blocks
        .filter((b) => !b.skipTranslate)
        .map((b) => `<div class="pair"><div class="src">${escapeHtml(b.text)}</div><div class="dst">${escapeHtml(lookupBlockTranslation(map, b) || b.text)}</div></div>`)
        .join('');
      return rows ? `<section class="pg"><h2>Trang ${p}</h2>${rows}</section>` : '';
    }).join('');
  }

  const html = `<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>${escapeHtml(pdfName)} — Bản dịch song ngữ</title>
<style>body{font:15px/1.65 system-ui,sans-serif;max-width:1100px;margin:24px auto;padding:0 18px;color:#151822;background:#fbf9f4}
h1{font-size:22px;margin-bottom:18px}h2{font-size:15px;color:#475569;border-bottom:1px dashed #cbd5e1;padding-bottom:6px;margin-top:26px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding:10px 0;border-bottom:1px solid #ece7dc}.src{color:#475569}.dst{color:#0f172a;font-weight:500}
@media print{body{background:#fff}.pg{page-break-after:always}}</style></head>
<body><h1>${escapeHtml(pdfName)} · Bản dịch song ngữ (Xyallia Translate)</h1>${sections}</body></html>`;

  const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${pdfName.replace(/\.[^.]+$/i, '')}_song_ngu.html`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

/* =========================================================
 * TAB 3: VIDEO BILINGUAL LEARNING THEATER
 * (YouTube JSON Transcript + Local Video ObjectURL + 6 Modes)
 * ========================================================= */
function formatCueTime(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}:${String(rem).padStart(2, '0')}`;
}

function formatSrtTimestamp(sec) {
  const msTotal = Math.max(0, Math.round((Number(sec) || 0) * 1000));
  const h = Math.floor(msTotal / 3600000);
  const m = Math.floor((msTotal % 3600000) / 60000);
  const s = Math.floor((msTotal % 60000) / 1000);
  const ms = msTotal % 1000;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${String(ms).padStart(3, '0')}`;
}

function parseSrtOrVtt(rawText) {
  const text = String(rawText || '').replace(/^\uFEFF/, '');
  const blocks = text.split(/\r?\n\r?\n+/);
  const tsRe = /(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})/;
  const toSec = (h, m, s, ms) => (Number(h || 0) * 3600) + (Number(m) * 60) + Number(s) + (Number(ms) / 1000);
  const out = [];
  for (const blk of blocks) {
    const lines = blk.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
    let tsIdx = -1, m = null;
    for (let i = 0; i < lines.length; i++) {
      const hit = lines[i].match(tsRe);
      if (hit) { tsIdx = i; m = hit; break; }
    }
    if (!m) continue;
    const start = Math.round(toSec(m[1], m[2], m[3], m[4]) * 100) / 100;
    const end = Math.round(Math.max(start + 0.5, toSec(m[5], m[6], m[7], m[8])) * 100) / 100;
    const body = lines.slice(tsIdx + 1).join(' ').replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
    if (!body) continue;
    out.push({ id: `s${out.length}`, start, end, src: body, dst: '' });
  }
  return out;
}

function loadYouTubeIframeApi() {
  if (window.YT && window.YT.Player) return Promise.resolve(window.YT);
  if (ytApiReadyPromise) return ytApiReadyPromise;
  ytApiReadyPromise = new Promise((resolve, reject) => {
    const prev = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      if (typeof prev === 'function') prev();
      resolve(window.YT);
    };
    const tag = document.createElement('script');
    tag.src = 'https://www.youtube.com/iframe_api';
    tag.async = true;
    tag.onerror = () => reject(new Error('Không tải được YouTube Player API.'));
    document.head.appendChild(tag);
  });
  return ytApiReadyPromise;
}

function getVidCurrentTime() {
  if (vidSourceType === 'local' && !els.vidLocalPlayer.hidden) {
    return els.vidLocalPlayer.currentTime || 0;
  }
  if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.getCurrentTime === 'function') {
    try { return ytPlayer.getCurrentTime() || 0; } catch (_) { return 0; }
  }
  return 0;
}

function isVidPlaying() {
  if (vidSourceType === 'local') return !els.vidLocalPlayer.paused;
  if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.getPlayerState === 'function') {
    try { return ytPlayer.getPlayerState() === 1; } catch (_) { return false; }
  }
  return false;
}

function seekVid(sec, shouldPlay = true) {
  const t = Math.max(0, Number(sec) || 0);
  if (vidSourceType === 'local') {
    els.vidLocalPlayer.currentTime = t;
    if (shouldPlay) els.vidLocalPlayer.play().catch(() => {});
  } else if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.seekTo === 'function') {
    ytPlayer.seekTo(t, true);
    if (shouldPlay && typeof ytPlayer.playVideo === 'function') ytPlayer.playVideo();
  }
}

function pauseVid() {
  if (vidSourceType === 'local') els.vidLocalPlayer.pause();
  else if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.pauseVideo === 'function') ytPlayer.pauseVideo();
}

function playVid() {
  if (vidSourceType === 'local') els.vidLocalPlayer.play().catch(() => {});
  else if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.playVideo === 'function') ytPlayer.playVideo();
}

function getVidDuration() {
  if (vidSourceType === 'local' && !els.vidLocalPlayer.hidden) {
    return Number.isFinite(els.vidLocalPlayer.duration) ? els.vidLocalPlayer.duration : vidDurationSec;
  }
  if (vidSourceType === 'youtube' && ytPlayer && typeof ytPlayer.getDuration === 'function') {
    try { return ytPlayer.getDuration() || vidDurationSec; } catch (_) { return vidDurationSec; }
  }
  return vidDurationSec;
}

function formatClock(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, '0')}:${String(rem).padStart(2, '0')}`;
}

function toggleVidMute() {
  vidMuted = !vidMuted;
  if (vidSourceType === 'local') {
    els.vidLocalPlayer.muted = vidMuted;
  } else if (vidSourceType === 'youtube' && ytPlayer) {
    try {
      if (vidMuted && typeof ytPlayer.mute === 'function') ytPlayer.mute();
      else if (!vidMuted && typeof ytPlayer.unMute === 'function') ytPlayer.unMute();
    } catch (_) {}
  }
  els.btnDockMute.innerHTML = vidMuted ? SVG_MUTED : SVG_SPEAKER;
  els.btnDockMute.classList.toggle('is-on', vidMuted);
}

function applySubVis(el, mode, hasContent = true) {
  if (!el) return;
  el.hidden = (mode === 'hide') || !hasContent;
  el.classList.toggle('is-blurred', mode === 'blur');
}

function syncCcPopoverUi() {
  for (const grp of els.vidCcPopover.querySelectorAll('[data-cc-group]')) {
    const curVal = grp.dataset.ccGroup === 'src' ? vidSrcMode : vidDstMode;
    for (const btn of grp.querySelectorAll('[data-cc-mode]')) {
      btn.classList.toggle('is-active', btn.dataset.ccMode === curVal);
    }
  }
  if (els.chkVidShowDst) els.chkVidShowDst.checked = vidDstMode !== 'hide';
  els.btnDockCcPop.classList.toggle('is-on', vidSrcMode !== 'hide' || vidDstMode !== 'hide');
}

function formatAnalysisMarkdown(raw) {
  const inlineFmt = (line) => escapeHtml(line)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g, '$1<em>$2</em>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');

  const lines = String(raw || '').split(/\r?\n/);
  const out = [];
  let inList = false;
  const closeList = () => { if (inList) { out.push('</ul>'); inList = false; } };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) { closeList(); continue; }
    if (/^>\s?/.test(line)) {
      closeList();
      out.push(`<blockquote>${inlineFmt(line.replace(/^>\s?/, ''))}</blockquote>`);
    } else if (/^#{1,4}\s+/.test(line)) {
      closeList();
      out.push(`<h4>${inlineFmt(line.replace(/^#{1,4}\s+/, ''))}</h4>`);
    } else if (/^\*\*\d+[\.\)]\s+/.test(line) || /^\d+[\.\)]\s+\*\*/.test(line)) {
      closeList();
      out.push(`<h4>${inlineFmt(line)}</h4>`);
    } else if (/^[-*•]\s+/.test(line)) {
      if (!inList) { out.push('<ul>'); inList = true; }
      out.push(`<li>${inlineFmt(line.replace(/^[-*•]\s+/, ''))}</li>`);
    } else {
      closeList();
      out.push(`<p>${inlineFmt(line)}</p>`);
    }
  }
  closeList();
  return `<div class="tr-ai-md">${out.join('')}</div>`;
}

async function analyzeCurrentVideoSentence() {
  const cue = vidCues[vidActiveIdx];
  if (!cue) { alert('Hãy chọn một câu phụ đề để AI phân tích.'); return; }
  pauseVid();
  currentLookupEntry = null;
  currentAnalyzedSentence = cue.src || '';

  if (els.wpDrawerTitle) els.wpDrawerTitle.textContent = 'AI Phân tích câu';
  els.wpWord.classList.add('is-sentence');
  els.wpWord.textContent = cue.src || 'Câu thoại';
  els.wpTechTag.hidden = true;
  if (els.wpPhoneticRow) els.wpPhoneticRow.hidden = true;
  if (els.wpSentSpeakRow) els.wpSentSpeakRow.hidden = false;
  if (els.wpSentTimeBadge) els.wpSentTimeBadge.textContent = formatCueTime(cue.start);
  els.wpBaseForm.textContent = cue.dst || '';
  els.wpBody.innerHTML = '<div class="tr-muted">AI đang phân tích cấu trúc ngữ pháp, cụm từ & sắc thái của câu này...</div>';
  els.dictDrawer.hidden = false;

  const startEx = Math.max(0, vidActiveIdx - 2);
  const excerpt = vidCues.slice(startEx, startEx + 6).map((c) => `[${formatCueTime(c.start)}] ${c.src}`).join('\n');
  const prompt = (
    `Hãy phân tích chi tiết câu sau theo 4 mục ngắn gọn, rõ ràng:\n`
    + `1) Nghĩa tự nhiên theo ngữ cảnh video.\n`
    + `2) Cấu trúc ngữ pháp nổi bật trong câu.\n`
    + `3) 2-4 từ vựng / cụm từ đắt giá (kèm nghĩa ngắn).\n`
    + `4) 1 câu ví dụ áp dụng tương tự.\n`
    + `Câu cần phân tích: "${cue.src}"`
  );

  try {
    const res = await fetch('/api/translate/video-chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: prompt,
        title: vidMeta.title,
        currentCue: `${cue.src} (${cue.dst || ''})`,
        transcriptExcerpt: excerpt,
        targetLang: els.dstLang.value,
        history: [],
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) throw new Error(data.error || 'Không phân tích được câu này.');
    els.wpBody.innerHTML = formatAnalysisMarkdown(data.reply || '');
  } catch (err) {
    els.wpBody.innerHTML = `<div style="color:var(--tr-danger)">${escapeHtml(err.message || 'Lỗi phân tích câu.')}</div>`;
  }
}

function startVidSyncLoop() {
  if (vidSyncTimer) clearInterval(vidSyncTimer);
  let lastPlaying = null;
  vidSyncTimer = setInterval(() => {
    if (activeTab !== 'video' || !vidSourceType) return;
    const playing = isVidPlaying();
    if (playing !== lastPlaying) {
      lastPlaying = playing;
      els.btnDockPlay.innerHTML = playing ? SVG_PAUSE : SVG_PLAY;
    }

    const now = getVidCurrentTime();
    const dur = getVidDuration();
    if (els.vidTimeLabel) {
      els.vidTimeLabel.textContent = `${formatClock(now)} / ${formatClock(dur)}`;
    }
    if (!vidCues.length) return;

    // A-B segment loop
    if (vidLoopA !== null && vidLoopB !== null && playing && now >= vidLoopB) {
      seekVid(vidLoopA, true);
      return;
    }

    // Single-cue loop OR auto-pause at cue end during interactive practice modes
    const cur = vidCues[vidActiveIdx];
    if (cur && playing && now >= cur.end + 0.08) {
      if (vidLoopCue) {
        seekVid(cur.start, true);
        return;
      }
      if (vidLearnMode === 'dictation' || vidLearnMode === 'shadow' || vidLearnMode === 'cloze' || vidLearnMode === 'quiz') {
        pauseVid();
        return;
      }
    }

    // Sync active cue index to current timestamp
    let found = -1;
    for (let i = 0; i < vidCues.length; i++) {
      if (now >= vidCues[i].start - 0.12 && now <= vidCues[i].end + 0.15) {
        found = i;
        break;
      }
    }
    if (found === -1) {
      // Nearest previous cue
      for (let i = vidCues.length - 1; i >= 0; i--) {
        if (now >= vidCues[i].start) { found = i; break; }
      }
    }
    if (found >= 0 && found !== vidActiveIdx) {
      setActiveVideoCue(found, false);
    }
  }, 160);
}

function setActiveVideoCue(idx, seekToStart = false) {
  if (!vidCues.length) {
    vidActiveIdx = -1;
    return;
  }
  const clamped = Math.max(0, Math.min(vidCues.length - 1, idx));
  const changed = clamped !== vidActiveIdx;
  vidActiveIdx = clamped;
  const cue = vidCues[clamped];

  if (seekToStart) seekVid(cue.start, true);

  if (changed) {
    dictRevealWords = 0;
    dictPassedCurrent = false;
    els.dictHiddenInput.value = '';
    els.dictFeedback.textContent = '';

    clozeRevealCount = 0;
    clozePassedCurrent = false;
    els.clozeHiddenInput.value = '';
    els.clozeFeedback.textContent = '';
    clozeBlankIndices = buildClozeBlankIndices(cue.src);

    quizAnsweredCurrent = false;
    els.quizFeedback.textContent = '';

    // Keep Replay & Score hidden until AFTER user finishes speaking this cue!
    els.shadowPostRow.hidden = true;
    els.shadowDiffBox.textContent = 'Nhấn micro tròn và đọc theo câu mẫu.';
  }

  renderCurrentPracticeCue(cue);

  // Highlight active row in sidebar
  for (const row of els.vidCueList.querySelectorAll('.tr-cue-item')) {
    const isAct = row.dataset.cid === cue.id;
    row.classList.toggle('is-active', isAct);
    if (isAct && vidAutoScroll && vidSideTab === 'all') {
      row.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
  }
}

function renderCurrentPracticeCue(cue) {
  if (!cue) return;
  const dstText = cue.dst || '(Chưa dịch câu này — nhấn Dịch phụ đề AI)';

  // Mode 1: Phụ đề (Watch & Listen) — supports Hiện / Mờ / Ẩn for both Gốc & Dịch!
  renderClickableWords(els.vpWatchSrc, cue.src);
  applySubVis(els.vpWatchSrc, vidSrcMode, true);
  els.vpWatchDst.textContent = dstText;
  applySubVis(els.vpWatchDst, vidDstMode, true);

  // Mode 2: Shadowing
  renderClickableWords(els.vpShadowSrc, cue.src);
  applySubVis(els.vpShadowSrc, vidSrcMode, true);
  els.vpShadowDst.textContent = dstText;
  applySubVis(els.vpShadowDst, vidDstMode, true);

  // Mode 3: Chính tả (Direct Inline Typing on Purple Underlines)
  els.vpDictDst.textContent = dstText;
  applySubVis(els.vpDictDst, vidDstMode, true);
  renderDictationSlots(cue.src, els.dictHiddenInput.value);

  // Mode 4: Điền từ (Inline Cloze Blanks)
  els.vpClozeDst.textContent = dstText;
  applySubVis(els.vpClozeDst, vidDstMode, true);
  renderClozeSlots(cue.src, els.clozeHiddenInput.value);

  // Mode 5: Quiz
  if (vidLearnMode === 'quiz') renderVideoQuiz(cue);
}

function normalizeCmpWord(w) {
  return String(w || '').toLowerCase().replace(/[^a-z0-9\u00C0-\u024F\u1E00-\u1EFF']/g, '');
}

function renderDictationSlots(targetSentence, rawTyped) {
  const words = String(targetSentence || '').trim().split(/\s+/).filter(Boolean);
  const trailingSpace = /\s$/.test(rawTyped || '');
  const typedWords = String(rawTyped || '').trim() ? String(rawTyped || '').trim().split(/\s+/) : [];
  const activeWordIdx = Math.min(words.length - 1, trailingSpace ? typedWords.length : Math.max(0, typedWords.length - 1));
  const isFocused = document.activeElement === els.dictHiddenInput;
  els.dictSlots.classList.toggle('is-focused', isFocused);
  els.dictSlots.innerHTML = '';

  words.forEach((rawW, idx) => {
    const slot = document.createElement('span');
    slot.className = 'tr-dict-slot';
    const normTarget = normalizeCmpWord(rawW);
    const typed = typedWords[idx];
    const normTyped = normalizeCmpWord(typed || '');
    const isCurrentSlot = idx === (trailingSpace ? typedWords.length : (typedWords.length === 0 ? 0 : activeWordIdx));

    if (idx < dictRevealWords) {
      slot.textContent = rawW;
      slot.classList.add('is-ok');
    } else if (typed !== undefined && typed.length > 0) {
      slot.textContent = typed;
      if (isCurrentSlot && !dictPassedCurrent) {
        slot.classList.add('is-active');
        if (isFocused) slot.insertAdjacentHTML('beforeend', '<span class="tr-caret"></span>');
      } else if (normTyped === normTarget) {
        slot.classList.add('is-ok');
      } else {
        slot.classList.add('is-err');
      }
    } else {
      const blanks = '_'.repeat(Math.max(3, Math.min(11, normTarget.length || 4)));
      if (isCurrentSlot) {
        slot.classList.add('is-active');
        slot.innerHTML = `${escapeHtml(rawW[0] || '_')}${isFocused ? '<span class="tr-caret"></span>' : ''}${blanks.slice(1)}`;
      } else {
        slot.textContent = blanks;
      }
    }
    els.dictSlots.append(slot);
  });
}

function checkDictationAnswer() {
  const cue = vidCues[vidActiveIdx];
  if (!cue) return;
  if (dictPassedCurrent) {
    setActiveVideoCue(vidActiveIdx + 1, true);
    els.dictHiddenInput.focus();
    return;
  }
  const targetWords = cue.src.trim().split(/\s+/).map(normalizeCmpWord).filter(Boolean);
  const typedWords = els.dictHiddenInput.value.trim().split(/\s+/).map(normalizeCmpWord).filter(Boolean);
  let matched = 0;
  for (let i = 0; i < targetWords.length; i++) {
    if (typedWords[i] && typedWords[i] === targetWords[i]) matched++;
  }
  const pct = targetWords.length ? Math.round((matched / targetWords.length) * 100) : 100;
  dictPassedCurrent = true;
  renderDictationSlots(cue.src, els.dictHiddenInput.value);
  if (pct >= 88) {
    els.dictFeedback.style.color = '#22c55e';
    els.dictFeedback.textContent = `Chuẩn ${pct}%! Đáp án: "${cue.src}" · Nhấn Enter lần nữa để qua câu tiếp theo.`;
  } else {
    els.dictFeedback.style.color = 'var(--tr-danger)';
    els.dictFeedback.textContent = `Đúng ${pct}% · Đáp án chuẩn: "${cue.src}" · Gõ tiếp hoặc nhấn Enter kiểm tra lại.`;
    dictPassedCurrent = false;
  }
}

/* Mode 4: Inline Cloze (Điền từ) */
function buildClozeBlankIndices(sentence) {
  const words = String(sentence || '').trim().split(/\s+/).filter(Boolean);
  const candidates = [];
  words.forEach((w, idx) => {
    if (normalizeCmpWord(w).length >= 4) candidates.push(idx);
  });
  if (!candidates.length && words.length) return [words.length - 1];
  const want = Math.min(3, Math.max(1, Math.round(words.length / 5)));
  const step = Math.max(1, Math.floor(candidates.length / want));
  const picked = [];
  for (let i = 0; i < candidates.length && picked.length < want; i += step) picked.push(candidates[i]);
  return picked;
}

function renderClozeSlots(sentence, rawTyped) {
  const words = String(sentence || '').trim().split(/\s+/).filter(Boolean);
  const blanksSet = new Set(clozeBlankIndices);
  const trailingSpace = /\s$/.test(rawTyped || '');
  const typedArr = String(rawTyped || '').trim() ? String(rawTyped || '').trim().split(/\s+/) : [];
  const activeBlankPos = Math.min(Math.max(0, clozeBlankIndices.length - 1), trailingSpace ? typedArr.length : Math.max(0, typedArr.length - 1));
  const isFocused = document.activeElement === els.clozeHiddenInput;
  els.clozeSlots.classList.toggle('is-focused', isFocused);
  els.clozeSlots.innerHTML = '';

  let blankOrder = 0;
  words.forEach((rawW, idx) => {
    const slot = document.createElement('span');
    if (!blanksSet.has(idx)) {
      slot.className = 'tr-dict-slot is-static';
      slot.textContent = rawW;
      els.clozeSlots.append(slot);
      return;
    }
    const bPos = blankOrder++;
    slot.className = 'tr-dict-slot';
    const normTarget = normalizeCmpWord(rawW);
    const typed = typedArr[bPos];
    const normTyped = normalizeCmpWord(typed || '');
    const isCur = bPos === (trailingSpace ? typedArr.length : (typedArr.length === 0 ? 0 : activeBlankPos));

    if (bPos < clozeRevealCount) {
      slot.textContent = rawW;
      slot.classList.add('is-ok');
    } else if (typed !== undefined && typed.length > 0) {
      slot.textContent = typed;
      if (isCur && !clozePassedCurrent) {
        slot.classList.add('is-active');
        if (isFocused) slot.insertAdjacentHTML('beforeend', '<span class="tr-caret"></span>');
      } else if (normTyped === normTarget) {
        slot.classList.add('is-ok');
      } else {
        slot.classList.add('is-err');
      }
    } else {
      const dashes = '_'.repeat(Math.max(3, Math.min(11, normTarget.length || 4)));
      if (isCur) {
        slot.classList.add('is-active');
        slot.innerHTML = `${escapeHtml(rawW[0] || '_')}${isFocused ? '<span class="tr-caret"></span>' : ''}${dashes.slice(1)}`;
      } else {
        slot.textContent = dashes;
      }
    }
    els.clozeSlots.append(slot);
  });
}

function checkClozeAnswer() {
  const cue = vidCues[vidActiveIdx];
  if (!cue) return;
  if (clozePassedCurrent) {
    setActiveVideoCue(vidActiveIdx + 1, true);
    els.clozeHiddenInput.focus();
    return;
  }
  const words = cue.src.trim().split(/\s+/).filter(Boolean);
  const typedArr = els.clozeHiddenInput.value.trim().split(/\s+/).map(normalizeCmpWord).filter(Boolean);
  let hits = 0;
  clozeBlankIndices.forEach((wordIdx, bPos) => {
    if (typedArr[bPos] && typedArr[bPos] === normalizeCmpWord(words[wordIdx])) hits++;
  });
  const pct = clozeBlankIndices.length ? Math.round((hits / clozeBlankIndices.length) * 100) : 100;
  clozePassedCurrent = true;
  renderClozeSlots(cue.src, els.clozeHiddenInput.value);
  if (pct >= 85) {
    els.clozeFeedback.style.color = '#22c55e';
    els.clozeFeedback.textContent = `Chuẩn ${pct}%! Nhấn Enter lần nữa để qua câu tiếp theo.`;
  } else {
    const ans = clozeBlankIndices.map((i) => words[i]).join(' / ');
    els.clozeFeedback.style.color = 'var(--tr-danger)';
    els.clozeFeedback.textContent = `Đúng ${pct}% · Các từ cần điền: ${ans}`;
    clozePassedCurrent = false;
  }
}

/* Mode 5: Video Multiple-Choice Quiz */
function renderVideoQuiz(cue) {
  if (!cue) return;
  els.quizScorePill.textContent = `Điểm: ${quizCorrect}/${quizTotal}`;
  renderClickableWords(els.quizPromptSrc, cue.src);
  els.quizOptionsGrid.innerHTML = '';

  const correctDst = cue.dst || cue.src;
  const pool = vidCues.filter((c) => c.id !== cue.id && (c.dst || c.src) && (c.dst || c.src) !== correctDst);
  const distractors = [];
  const used = new Set([correctDst]);
  for (let tries = 0; tries < 40 && distractors.length < 3 && pool.length; tries++) {
    const pick = pool[Math.floor(Math.random() * pool.length)];
    const val = pick.dst || pick.src;
    if (!used.has(val)) { used.add(val); distractors.push(val); }
  }
  const options = [correctDst, ...distractors].sort(() => Math.random() - 0.5);
  for (const optText of options) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tr-quiz-opt';
    btn.textContent = optText;
    btn.onclick = () => {
      if (quizAnsweredCurrent) return;
      quizAnsweredCurrent = true;
      quizTotal++;
      const ok = optText === correctDst;
      if (ok) quizCorrect++;
      btn.classList.add(ok ? 'is-correct' : 'is-wrong');
      if (!ok) {
        for (const other of els.quizOptionsGrid.querySelectorAll('.tr-quiz-opt')) {
          if (other.textContent === correctDst) other.classList.add('is-correct');
        }
      }
      els.quizScorePill.textContent = `Điểm: ${quizCorrect}/${quizTotal}`;
      els.quizFeedback.style.color = ok ? '#22c55e' : 'var(--tr-danger)';
      els.quizFeedback.textContent = ok ? 'Chính xác! Đang chuyển câu tiếp theo...' : `Đáp án đúng: "${correctDst}"`;
      setTimeout(() => {
        if (vidLearnMode === 'quiz' && vidActiveIdx + 1 < vidCues.length) {
          setActiveVideoCue(vidActiveIdx + 1, true);
        }
      }, ok ? 1050 : 1850);
    };
    els.quizOptionsGrid.append(btn);
  }
}

/* Mode 6: Contextual Video AI Tutor Chat */
async function sendVideoChat() {
  const msg = els.vchatInput.value.trim();
  if (!msg) return;
  els.vchatInput.value = '';
  els.btnVchatSend.disabled = true;

  const uDiv = document.createElement('div');
  uDiv.className = 'tr-vchat-msg is-user';
  uDiv.textContent = msg;
  const aDiv = document.createElement('div');
  aDiv.className = 'tr-vchat-msg is-ai tr-muted';
  aDiv.textContent = 'AI đang suy nghĩ...';
  els.vchatFeed.append(uDiv, aDiv);
  els.vchatFeed.scrollTop = els.vchatFeed.scrollHeight;

  const cur = vidCues[vidActiveIdx];
  const startEx = Math.max(0, vidActiveIdx - 4);
  const excerpt = vidCues.slice(startEx, startEx + 12).map((c) => `[${formatCueTime(c.start)}] ${c.src}`).join('\n');

  try {
    const res = await fetch('/api/translate/video-chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: msg,
        title: vidMeta.title,
        currentCue: cur ? `${cur.src} (${cur.dst || ''})` : '',
        transcriptExcerpt: excerpt,
        targetLang: els.dstLang.value,
        history: vchatHistory.slice(-8),
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) throw new Error(data.error || 'Lỗi AI.');
    aDiv.className = 'tr-vchat-msg is-ai';
    aDiv.textContent = data.reply || '';
    vchatHistory.push({ role: 'user', text: msg }, { role: 'assistant', text: data.reply || '' });
  } catch (err) {
    aDiv.className = 'tr-vchat-msg is-ai';
    aDiv.style.color = 'var(--tr-danger)';
    aDiv.textContent = err.message || 'Không kết nối được AI.';
  } finally {
    els.btnVchatSend.disabled = false;
    els.vchatFeed.scrollTop = els.vchatFeed.scrollHeight;
  }
}

function setVidLearnMode(mode) {
  vidLearnMode = mode;
  els.vpWatchView.hidden = mode !== 'watch';
  els.vpShadowView.hidden = mode !== 'shadow';
  els.vpDictView.hidden = mode !== 'dictation';
  els.vpClozeView.hidden = mode !== 'cloze';
  els.vpQuizView.hidden = mode !== 'quiz';
  els.vpVchatView.hidden = mode !== 'chat';
  els.btnDockHint.hidden = !(mode === 'dictation' || mode === 'cloze');
  for (const btn of els.vidModeGrid.querySelectorAll('[data-vlearn]')) {
    btn.classList.toggle('is-active', btn.dataset.vlearn === mode);
  }
  if (vidCues[vidActiveIdx]) renderCurrentPracticeCue(vidCues[vidActiveIdx]);
  if (mode === 'dictation') setTimeout(() => els.dictHiddenInput.focus(), 40);
  if (mode === 'cloze') setTimeout(() => els.clozeHiddenInput.focus(), 40);
  if (mode === 'chat') setTimeout(() => els.vchatInput.focus(), 40);
}

function renderVideoCueList() {
  const q = (els.vidSubSearch.value || '').trim().toLowerCase();
  const list = vidSideTab === 'saved' ? savedCues : vidCues;
  const filtered = list.filter((c) => !q || (c.src || '').toLowerCase().includes(q) || (c.dst || '').toLowerCase().includes(q));

  els.vidCueTotalBadge.textContent = String(vidCues.length);
  els.vidSavedCueBadge.textContent = String(savedCues.length);
  els.vidCueList.innerHTML = '';

  if (!filtered.length) {
    els.vidCueList.innerHTML = vidSideTab === 'saved'
      ? '<p class="tr-muted" style="padding:10px">Chưa có câu phụ đề nào được lưu. Nhấn biểu tượng ♡ ở bất kỳ câu nào để lưu lại.</p>'
      : '<p class="tr-muted" style="padding:10px">Chưa có phụ đề. Hãy dán link YouTube, nạp file .SRT/.VTT hoặc nhấn <strong>AI nghe tạo phụ đề</strong>.</p>';
    return;
  }

  const activeId = vidCues[vidActiveIdx]?.id;
  for (const cue of filtered) {
    const item = document.createElement('div');
    item.className = 'tr-cue-item' + (cue.id === activeId ? ' is-active' : '');
    item.dataset.cid = cue.id;

    const top = document.createElement('div');
    top.className = 'tr-cue-top';
    const timeBadge = document.createElement('span');
    timeBadge.className = 'tr-cue-time';
    timeBadge.textContent = formatCueTime(cue.start);

    const acts = document.createElement('div');
    acts.className = 'tr-cue-acts';
    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'tr-svg-btn';
    copyBtn.style.cssText = 'width:24px;height:24px';
    copyBtn.innerHTML = SVG_COPY;
    copyBtn.title = 'Sao chép câu song ngữ';
    copyBtn.onclick = (e) => {
      e.stopPropagation();
      navigator.clipboard.writeText(`${cue.src}\n${cue.dst || ''}`).catch(() => {});
      flashCopyBtn(copyBtn);
    };

    const isSaved = savedCues.some((s) => s.src === cue.src);
    const saveBtn = document.createElement('button');
    saveBtn.type = 'button';
    saveBtn.textContent = isSaved ? '♥' : '♡';
    saveBtn.className = isSaved ? 'is-saved' : '';
    saveBtn.title = isSaved ? 'Bỏ lưu câu' : 'Lưu câu này';
    saveBtn.onclick = (e) => {
      e.stopPropagation();
      const idx = savedCues.findIndex((s) => s.src === cue.src);
      if (idx >= 0) savedCues.splice(idx, 1);
      else savedCues.unshift({ id: `sv_${Date.now()}`, start: cue.start, end: cue.end, src: cue.src, dst: cue.dst || '', title: vidMeta.title });
      persistSavedCues();
      renderVideoCueList();
    };
    acts.append(copyBtn, saveBtn);
    top.append(timeBadge, acts);

    const srcEl = document.createElement('div');
    srcEl.className = 'tr-cue-src';
    renderClickableWords(srcEl, cue.src);
    applySubVis(srcEl, vidSrcMode, true);

    const dstEl = document.createElement('div');
    dstEl.className = 'tr-cue-dst';
    dstEl.textContent = cue.dst || '';
    applySubVis(dstEl, vidDstMode, Boolean(cue.dst));

    item.append(top, srcEl, dstEl);
    item.onclick = () => {
      const idx = vidCues.findIndex((c) => c.id === cue.id);
      if (idx >= 0) setActiveVideoCue(idx, true);
      else seekVid(cue.start, true);
    };
    els.vidCueList.append(item);
  }
  if (vidVocabOpen) renderVideoVocabPanel();
}

function collectVideoVocabWords() {
  const map = new Map();
  for (let i = 0; i < vidCues.length; i++) {
    const cue = vidCues[i];
    const tokens = String(cue.src || '').match(/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]+(?:'[A-Za-z]+)?/g) || [];
    const seenInCue = new Set();
    for (const raw of tokens) {
      const w = raw.toLowerCase();
      if (w.length < 2) continue;
      let entry = map.get(w);
      if (!entry) {
        entry = { word: w, count: 0, cues: [] };
        map.set(w, entry);
      }
      entry.count += 1;
      if (!seenInCue.has(w)) {
        seenInCue.add(w);
        entry.cues.push({ cue, idx: i });
      }
    }
  }
  return Array.from(map.values()).sort((a, b) => (b.count - a.count) || a.word.localeCompare(b.word));
}

function renderVideoVocabOccurrences(entry) {
  els.vidVocabGrid.innerHTML = '';

  const head = document.createElement('div');
  head.className = 'tr-voc-occ-head';

  const left = document.createElement('div');
  left.className = 'tr-voc-occ-left';
  const backBtn = document.createElement('button');
  backBtn.type = 'button';
  backBtn.className = 'tr-mini-btn';
  backBtn.textContent = '×';
  backBtn.title = 'Quay lại danh sách từ vựng';
  backBtn.onclick = () => {
    vidVocabSelectedWord = null;
    renderVideoVocabPanel();
  };
  const title = document.createElement('span');
  title.className = 'tr-voc-occ-title';
  title.textContent = `${entry.word} × ${entry.count}`;
  left.append(backBtn, title);

  const dictBtn = document.createElement('button');
  dictBtn.type = 'button';
  dictBtn.className = 'tr-mini-btn is-active';
  dictBtn.textContent = 'Định nghĩa AI';
  dictBtn.onclick = () => openWordLookup(entry.word, entry.cues[0]?.cue?.src || '');
  head.append(left, dictBtn);

  const list = document.createElement('div');
  list.className = 'tr-voc-occ-list';

  for (const { cue, idx } of entry.cues) {
    const card = document.createElement('div');
    card.className = 'tr-voc-occ-card';

    const srcEl = document.createElement('div');
    srcEl.className = 'tr-voc-occ-src';
    srcEl.innerHTML = highlightWordInSentence(cue.src, entry.word);

    const dstEl = document.createElement('div');
    dstEl.className = 'tr-voc-occ-dst';
    dstEl.textContent = cue.dst || '';
    dstEl.hidden = !cue.dst || vidDstMode === 'hide';

    const foot = document.createElement('div');
    foot.className = 'tr-voc-occ-foot';
    const ts = document.createElement('span');
    ts.className = 'tr-cue-time';
    ts.textContent = formatCueTime(cue.start);

    const acts = document.createElement('div');
    acts.className = 'tr-cue-acts';
    const copyBtn = document.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'tr-svg-btn';
    copyBtn.style.cssText = 'width:24px;height:24px';
    copyBtn.innerHTML = SVG_COPY;
    copyBtn.title = 'Sao chép câu song ngữ';
    copyBtn.onclick = (e) => {
      e.stopPropagation();
      navigator.clipboard.writeText(`${cue.src}\n${cue.dst || ''}`).catch(() => {});
      flashCopyBtn(copyBtn);
    };
    const isSaved = savedCues.some((s) => s.src === cue.src);
    const saveBtn = document.createElement('button');
    saveBtn.type = 'button';
    saveBtn.textContent = isSaved ? '♥' : '♡';
    saveBtn.className = isSaved ? 'is-saved' : '';
    saveBtn.title = isSaved ? 'Bỏ lưu câu' : 'Lưu câu này';
    saveBtn.onclick = (e) => {
      e.stopPropagation();
      const sIdx = savedCues.findIndex((s) => s.src === cue.src);
      if (sIdx >= 0) savedCues.splice(sIdx, 1);
      else savedCues.unshift({ id: `sv_${Date.now()}`, start: cue.start, end: cue.end, src: cue.src, dst: cue.dst || '', title: vidMeta.title });
      persistSavedCues();
      renderVideoVocabOccurrences(entry);
    };
    acts.append(copyBtn, saveBtn);
    foot.append(ts, acts);

    card.append(srcEl, dstEl, foot);
    card.onclick = () => setActiveVideoCue(idx, true);
    list.append(card);
  }

  els.vidVocabGrid.append(head, list);
}

function renderVideoVocabPanel() {
  if (!els.vidVocabGrid) return;
  const allWords = collectVideoVocabWords();
  const savedSet = new Set(savedVocab.map((v) => String(v.word || '').toLowerCase()));
  const q = (els.vidSubSearch.value || '').trim().toLowerCase();

  const savedList = allWords.filter((it) => savedSet.has(it.word));
  const learningList = savedList.filter((it) => !masteredWords.has(it.word));

  if (els.vvSavedCount) els.vvSavedCount.textContent = String(savedList.length);
  if (els.vvLearningCount) els.vvLearningCount.textContent = String(learningList.length);
  if (els.vvAllCount) els.vvAllCount.textContent = String(allWords.length);

  for (const pill of els.vidVocabFilters.querySelectorAll('[data-vfilter]')) {
    pill.classList.toggle('is-active', pill.dataset.vfilter === vidVocabFilter);
  }

  if (vidVocabSelectedWord) {
    const found = allWords.find((it) => it.word === vidVocabSelectedWord);
    if (found) {
      renderVideoVocabOccurrences(found);
      return;
    }
    vidVocabSelectedWord = null;
  }

  const base = vidVocabFilter === 'saved' ? savedList : (vidVocabFilter === 'learning' ? learningList : allWords);
  const filtered = q ? base.filter((it) => it.word.includes(q)) : base;

  els.vidVocabGrid.innerHTML = '';
  if (!filtered.length) {
    const lbl = vidVocabFilter === 'saved' ? 'Đã lưu' : (vidVocabFilter === 'learning' ? 'Đang học' : 'nào');
    els.vidVocabGrid.innerHTML = `
      <div class="tr-vocab-empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
        <div>${vidCues.length ? `Phụ đề không có từ ${lbl}` : 'Chưa có phụ đề video để trích xuất từ vựng'}</div>
      </div>`;
    return;
  }

  const frag = document.createDocumentFragment();
  for (const it of filtered.slice(0, 600)) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'tr-vocab-chip' + (savedSet.has(it.word) ? ' is-saved' : '');
    chip.innerHTML = `<span>${escapeHtml(it.word)}</span><small>${it.count}</small>`;
    chip.title = `Xuất hiện ${it.count} lần · Bấm để xem các câu chứa từ này`;
    chip.onclick = () => {
      vidVocabSelectedWord = it.word;
      renderVideoVocabOccurrences(it);
    };
    frag.append(chip);
  }
  els.vidVocabGrid.append(frag);
}

function toggleVideoVocabPanel(nextOpen) {
  vidVocabOpen = typeof nextOpen === 'boolean' ? nextOpen : !vidVocabOpen;
  if (!vidVocabOpen) vidVocabSelectedWord = null;
  if (els.btnSideVocab) els.btnSideVocab.classList.toggle('is-active', vidVocabOpen);
  if (els.vidSubheadRow) els.vidSubheadRow.hidden = vidVocabOpen;
  if (els.vidCueList) els.vidCueList.hidden = vidVocabOpen;
  if (els.vidVocabPanel) els.vidVocabPanel.hidden = !vidVocabOpen;
  if (els.vidSubSearch) els.vidSubSearch.placeholder = vidVocabOpen ? 'Tìm từ vựng trong video...' : 'Tìm trong lời thoại...';
  if (vidVocabOpen) renderVideoVocabPanel();
}

async function translateVideoSubtitlesBatch() {
  if (!vidCues.length) return;
  const untranslated = vidCues.filter((c) => !c.dst);
  if (!untranslated.length) {
    els.vidStatus.textContent = 'Toàn bộ phụ đề đã được dịch.';
    return;
  }

  vidJobAbort = false;
  els.btnTranslateSubs.disabled = true;
  els.vidProgressStrip.hidden = false;
  const chunkSize = 35;
  let done = 0;

  for (let i = 0; i < untranslated.length; i += chunkSize) {
    if (vidJobAbort) break;
    const chunk = untranslated.slice(i, i + chunkSize);
    els.vidProgressText.textContent = `AI đang dịch phụ đề song ngữ (${done}/${untranslated.length} câu)...`;
    els.vidProgressFill.style.width = `${Math.round((done / untranslated.length) * 100)}%`;

    try {
      const res = await fetch('/api/translate/video-subtitles', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cues: chunk.map((c) => ({ id: c.id, src: c.src })),
          sourceLang: vidMeta.sourceLang || els.srcLang.value,
          targetLang: els.dstLang.value,
          tone: els.tone.value === 'academic' ? 'neutral' : els.tone.value,
          domain: els.domain.value,
          keepTerms: els.chkKeepTerms.checked,
          glossary: glossaryText,
          title: vidMeta.title,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || `Lỗi AI (HTTP ${res.status})`);
      const trMap = new Map((data.translations || []).map((t) => [String(t.id), String(t.dst || '')]));
      for (const c of chunk) {
        if (trMap.has(c.id)) c.dst = trMap.get(c.id);
      }
      done += chunk.length;
      renderVideoCueList();
      if (vidActiveIdx >= 0 && vidCues[vidActiveIdx]) renderCurrentPracticeCue(vidCues[vidActiveIdx]);
    } catch (err) {
      els.vidProgressText.textContent = `Dừng dịch phụ đề: ${err.message}`;
      els.btnTranslateSubs.disabled = false;
      return;
    }
  }

  els.vidProgressFill.style.width = '100%';
  els.vidProgressText.textContent = vidJobAbort ? 'Đã dừng dịch phụ đề.' : `Đã dịch xong ${done} câu phụ đề song ngữ!`;
  els.vidStatus.textContent = `Đã dịch ${vidCues.filter((c) => c.dst).length}/${vidCues.length} câu`;
  els.btnTranslateSubs.disabled = false;
  saveVideoSessionNow();
  setTimeout(() => { if (!vidJobAbort) els.vidProgressStrip.hidden = true; }, 2400);
}

async function loadYoutubeVideo(rawUrl) {
  const url = String(rawUrl || els.vidYtUrl.value || '').trim();
  if (!url) { alert('Hãy dán link YouTube trước.'); return; }

  els.btnLoadYt.disabled = true;
  els.vidProgressStrip.hidden = false;
  els.vidProgressText.textContent = 'Đang kết nối YouTube và lấy file phụ đề JSON...';
  els.vidProgressFill.style.width = '30%';

  try {
    const res = await fetch('/api/translate/youtube-transcript', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, preferredLang: els.srcLang.value }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok && !data.videoId) throw new Error(data.error || 'Không lấy được video YouTube.');

    vidSourceType = 'youtube';
    vidLocalFile = null;
    if (vidLocalObjectUrl) { URL.revokeObjectURL(vidLocalObjectUrl); vidLocalObjectUrl = ''; }
    els.vidLocalPlayer.pause();
    els.vidLocalPlayer.hidden = true;
    els.vidYtHost.hidden = false;

    vidDurationSec = Number(data.duration || 0);
    vidMeta = {
      videoId: data.videoId,
      title: data.title || `YouTube (${data.videoId})`,
      channel: data.channel || '',
      sourceLang: data.sourceLang || 'en',
    };
    els.vidTitle.textContent = vidMeta.title;
    els.vidChannel.textContent = vidMeta.channel ? `${vidMeta.channel} · YouTube` : 'YouTube';
    els.vidSetup.hidden = true;
    els.vidTheater.hidden = false;
    els.btnAiTranscribeVid.hidden = true;

    // Mount YouTube IFrame Player
    const YT = await loadYouTubeIframeApi();
    if (ytPlayer && typeof ytPlayer.loadVideoById === 'function') {
      ytPlayer.loadVideoById(vidMeta.videoId);
    } else {
      els.vidYtHost.innerHTML = '<div id="vidYtPlayerNode"></div>';
      ytPlayer = new YT.Player('vidYtPlayerNode', {
        videoId: vidMeta.videoId,
        width: '100%',
        height: '100%',
        playerVars: { rel: 0, modestbranding: 1, playsinline: 1 },
      });
    }

    vidCues = (data.cues || []).map((c, idx) => ({
      id: c.id || `yt_${idx}`,
      start: Number(c.start || 0),
      end: Number(c.end || 0),
      src: String(c.src || ''),
      dst: '',
    }));
    vidActiveIdx = -1;
    els.btnTranslateSubs.hidden = !vidCues.length;
    els.btnExportSrt.hidden = !vidCues.length;
    renderVideoCueList();
    if (vidCues.length) setActiveVideoCue(0, false);
    startVidSyncLoop();
    saveVideoSessionNow();

    if (data.warning) {
      els.vidStatus.textContent = data.warning;
      els.vidProgressStrip.hidden = true;
    } else if (vidCues.length) {
      els.vidStatus.textContent = `Đã lấy ${vidCues.length} câu phụ đề (${data.isAutoCaption ? 'Auto-CC' : 'CC chuẩn'})`;
      await translateVideoSubtitlesBatch();
    } else {
      els.vidProgressStrip.hidden = true;
    }
  } catch (err) {
    els.vidProgressStrip.hidden = true;
    alert(err.message || 'Lỗi tải video YouTube.');
  } finally {
    els.btnLoadYt.disabled = false;
  }
}

function openLocalVideoFile(file) {
  if (!file) return;
  vidSourceType = 'local';
  vidLocalFile = file;
  if (ytPlayer && typeof ytPlayer.pauseVideo === 'function') {
    try { ytPlayer.pauseVideo(); } catch (_) {}
  }
  els.vidYtHost.hidden = true;
  if (vidLocalObjectUrl) URL.revokeObjectURL(vidLocalObjectUrl);
  vidLocalObjectUrl = URL.createObjectURL(file);
  els.vidLocalPlayer.src = vidLocalObjectUrl;
  els.vidLocalPlayer.hidden = false;
  vidDurationSec = 0;

  vidMeta = { videoId: '', title: file.name, channel: 'Video trên máy (0 MB tải lên server)', sourceLang: els.srcLang.value };
  els.vidTitle.textContent = vidMeta.title;
  els.vidChannel.textContent = vidMeta.channel;
  els.vidStatus.textContent = 'Sẵn sàng · Nạp file .SRT/.VTT hoặc nhấn "AI nghe tạo phụ đề"';
  vidCues = [];
  vidActiveIdx = -1;

  els.vidSetup.hidden = true;
  els.vidTheater.hidden = false;
  els.btnAiTranscribeVid.hidden = false;
  els.btnTranslateSubs.hidden = true;
  els.btnExportSrt.hidden = true;
  renderVideoCueList();
  startVidSyncLoop();
}

function encodeMonoWavBase64(float32Samples, sampleRate) {
  const numSamples = float32Samples.length;
  const buf = new ArrayBuffer(44 + numSamples * 2);
  const view = new DataView(buf);
  const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + numSamples * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, numSamples * 2, true);
  let offset = 44;
  for (let i = 0; i < numSamples; i++) {
    const s = Math.max(-1, Math.min(1, float32Samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    offset += 2;
  }
  const bytes = new Uint8Array(buf);
  let bin = '';
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) {
    bin += String.fromCharCode(...bytes.subarray(i, i + step));
  }
  return btoa(bin);
}

async function transcribeLocalVideoWithAI() {
  if (!vidLocalFile) { alert('Hãy mở một video/audio từ máy trước.'); return; }
  vidJobAbort = false;
  els.btnAiTranscribeVid.disabled = true;
  els.vidProgressStrip.hidden = false;
  els.vidProgressText.textContent = 'Đang tách âm thanh nhẹ trên trình duyệt (không upload video)...';
  els.vidProgressFill.style.width = '8%';

  try {
    const arrBuf = await vidLocalFile.arrayBuffer();
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    const decoded = await ctx.decodeAudioData(arrBuf.slice(0));
    await ctx.close();

    // Downsample to 12kHz mono (super lightweight ~1.4MB/min)
    const targetRate = 12000;
    const totalDur = decoded.duration;
    const maxProcessSec = Math.min(totalDur, 60 * 15); // safety cap 15 mins per run
    const offline = new OfflineAudioContext(1, Math.ceil(maxProcessSec * targetRate), targetRate);
    const srcNode = offline.createBufferSource();
    srcNode.buffer = decoded;
    srcNode.connect(offline.destination);
    srcNode.start(0);
    const monoBuf = await offline.startRendering();
    const monoData = monoBuf.getChannelData(0);

    const chunkSec = 60;
    const totalChunks = Math.max(1, Math.ceil(maxProcessSec / chunkSec));
    vidCues = [];

    for (let cIdx = 0; cIdx < totalChunks; cIdx++) {
      if (vidJobAbort) break;
      const startSec = cIdx * chunkSec;
      const sliceDur = Math.min(chunkSec, maxProcessSec - startSec);
      const startSample = Math.floor(startSec * targetRate);
      const endSample = Math.min(monoData.length, Math.floor((startSec + sliceDur) * targetRate));
      const sliceSamples = monoData.subarray(startSample, endSample);

      els.vidProgressText.textContent = `AI đang nghe & tạo phụ đề song ngữ đoạn ${cIdx + 1}/${totalChunks} (${formatCueTime(startSec)}–${formatCueTime(startSec + sliceDur)})...`;
      els.vidProgressFill.style.width = `${Math.round(((cIdx + 0.3) / totalChunks) * 100)}%`;

      const b64 = encodeMonoWavBase64(sliceSamples, targetRate);
      const res = await fetch('/api/translate/video-transcribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          audioBase64: b64,
          mimeType: 'audio/wav',
          offsetSec: startSec,
          durationSec: sliceDur,
          sourceLang: els.srcLang.value,
          targetLang: els.dstLang.value,
          tone: els.tone.value,
          domain: els.domain.value,
          keepTerms: els.chkKeepTerms.checked,
          glossary: glossaryText,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.ok) throw new Error(data.error || `AI lỗi phiên âm ở đoạn ${cIdx + 1}`);

      for (const cue of data.cues || []) {
        vidCues.push({
          id: `ai_${vidCues.length}`,
          start: Number(cue.start || 0),
          end: Number(cue.end || 0),
          src: String(cue.src || ''),
          dst: String(cue.dst || ''),
        });
      }
      els.btnExportSrt.hidden = !vidCues.length;
      renderVideoCueList();
      if (vidActiveIdx < 0 && vidCues.length) setActiveVideoCue(0, false);
    }

    els.vidProgressFill.style.width = '100%';
    els.vidProgressText.textContent = vidJobAbort
      ? `Đã dừng · Đã tạo ${vidCues.length} câu phụ đề.`
      : `Hoàn tất! AI đã tạo ${vidCues.length} câu phụ đề song ngữ.`;
    els.vidStatus.textContent = `AI đã phiên âm ${vidCues.length} câu`;
    setTimeout(() => { if (!vidJobAbort) els.vidProgressStrip.hidden = true; }, 2600);
  } catch (err) {
    els.vidProgressText.textContent = `Không thể tự tách âm thanh: ${err.message}. Hãy nạp file .SRT/.VTT hoặc dùng video MP4/WebM chuẩn.`;
  } finally {
    els.btnAiTranscribeVid.disabled = false;
  }
}

function stopShadowVoiceMeter() {
  if (shadowMeterRaf) { cancelAnimationFrame(shadowMeterRaf); shadowMeterRaf = null; }
  if (shadowMeterCtx) { try { shadowMeterCtx.close(); } catch (_) {} shadowMeterCtx = null; }
  if (els.shadowMicRings) {
    els.shadowMicRings.classList.remove('is-recording');
    els.shadowMicRings.style.setProperty('--mic-amp', '0');
  }
}

function startShadowVoiceMeter(stream) {
  stopShadowVoiceMeter();
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    shadowMeterCtx = new AudioCtx();
    const src = shadowMeterCtx.createMediaStreamSource(stream);
    const analyser = shadowMeterCtx.createAnalyser();
    analyser.fftSize = 256;
    src.connect(analyser);
    const buf = new Uint8Array(analyser.frequencyBinCount);
    els.shadowMicRings.classList.add('is-recording');
    let smoothAmp = 0;
    const tick = () => {
      if (!shadowIsRecording) { stopShadowVoiceMeter(); return; }
      analyser.getByteTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) {
        const v = (buf[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / buf.length);
      const targetAmp = Math.min(1, Math.max(0.06, rms * 5.2));
      smoothAmp = smoothAmp * 0.65 + targetAmp * 0.35;
      els.shadowMicRings.style.setProperty('--mic-amp', smoothAmp.toFixed(3));
      shadowMeterRaf = requestAnimationFrame(tick);
    };
    tick();
  } catch (_) {
    els.shadowMicRings.classList.add('is-recording');
    els.shadowMicRings.style.setProperty('--mic-amp', '0.35');
  }
}

function toggleShadowRecording() {
  const cue = vidCues[vidActiveIdx];
  if (!cue) { alert('Hãy chọn một câu phụ đề trước.'); return; }

  if (shadowIsRecording) {
    shadowIsRecording = false;
    stopShadowVoiceMeter();
    try { if (shadowRecognition) shadowRecognition.stop(); } catch (_) {}
    try { if (shadowRecorder && shadowRecorder.state !== 'inactive') shadowRecorder.stop(); } catch (_) {}
    return;
  }

  pauseVid();
  shadowIsRecording = true;
  // Hide replay & score while speaking — only show AFTER user finishes!
  els.shadowPostRow.hidden = true;
  els.btnShadowReplaySelf.hidden = true;
  els.shadowScoreBadge.hidden = true;
  els.shadowMicRings.classList.add('is-recording');
  els.shadowDiffBox.textContent = 'Đang nghe... Hãy đọc to câu trên (vòng sóng sẽ đập theo giọng bạn).';

  // Capture mic stream for BOTH voice-reactive pulsing rings AND post-speech self-replay
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    navigator.mediaDevices.getUserMedia({ audio: true }).then((stream) => {
      if (!shadowIsRecording) { stream.getTracks().forEach((t) => t.stop()); return; }
      startShadowVoiceMeter(stream);
      const chunks = [];
      shadowRecorder = new MediaRecorder(stream);
      shadowRecorder.ondataavailable = (ev) => { if (ev.data.size > 0) chunks.push(ev.data); };
      shadowRecorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        if (chunks.length) {
          if (shadowAudioUrl) URL.revokeObjectURL(shadowAudioUrl);
          shadowAudioUrl = URL.createObjectURL(new Blob(chunks, { type: 'audio/webm' }));
          els.btnShadowReplaySelf.hidden = false;
          els.shadowPostRow.hidden = false;
        }
      };
      shadowRecorder.start();
    }).catch(() => {});
  }

  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    els.shadowDiffBox.textContent = 'Trình duyệt này chưa hỗ trợ chấm điểm giọng nói trực tiếp (hãy dùng Chrome/Edge), nhấn lại micro khi đọc xong để nghe lại giọng mình.';
    return;
  }

  shadowRecognition = new SpeechRec();
  const langMap = { en: 'en-US', vi: 'vi-VN', zh: 'zh-CN', ja: 'ja-JP', ko: 'ko-KR', fr: 'fr-FR', de: 'de-DE' };
  const sLang = (vidMeta.sourceLang || 'en').split('-')[0];
  shadowRecognition.lang = langMap[sLang] || 'en-US';
  shadowRecognition.interimResults = true;
  shadowRecognition.continuous = false;

  let finalTranscript = '';
  shadowRecognition.onresult = (ev) => {
    let txt = '';
    for (let i = 0; i < ev.results.length; i++) txt += ev.results[i][0].transcript + ' ';
    finalTranscript = txt.trim();
    els.shadowDiffBox.textContent = `Đang nghe: "${finalTranscript}"`;
  };
  shadowRecognition.onend = () => {
    shadowIsRecording = false;
    stopShadowVoiceMeter();
    try { if (shadowRecorder && shadowRecorder.state !== 'inactive') shadowRecorder.stop(); } catch (_) {}
    if (!finalTranscript) {
      els.shadowDiffBox.textContent = 'Chưa nghe rõ giọng bạn. Hãy nhấn micro đọc lại nhé.';
      return;
    }
    const spokenSet = new Set(finalTranscript.split(/\s+/).map(normalizeCmpWord).filter(Boolean));
    const targetWords = cue.src.trim().split(/\s+/).filter(Boolean);
    let hits = 0;
    const htmlWords = targetWords.map((w) => {
      const norm = normalizeCmpWord(w);
      if (!norm || spokenSet.has(norm)) { hits++; return `<span class="tr-w-ok">${escapeHtml(w)}</span>`; }
      return `<span class="tr-w-miss">${escapeHtml(w)}</span>`;
    });
    const score = targetWords.length ? Math.round((hits / targetWords.length) * 100) : 100;
    els.shadowScoreBadge.textContent = `${score}%`;
    els.shadowScoreBadge.hidden = false;
    els.shadowPostRow.hidden = false;
    els.shadowDiffBox.innerHTML = `${htmlWords.join(' ')}<div class="tr-muted" style="font-size:12px;margin-top:4px">Nhận diện: "${escapeHtml(finalTranscript)}"</div>`;
  };
  shadowRecognition.onerror = () => {
    shadowIsRecording = false;
    stopShadowVoiceMeter();
    try { if (shadowRecorder && shadowRecorder.state !== 'inactive') shadowRecorder.stop(); } catch (_) {}
  };
  shadowRecognition.start();
}

function exportBilingualSrt() {
  if (!vidCues.length) return;
  const blocks = vidCues.map((c, idx) => {
    const lines = [String(idx + 1), `${formatSrtTimestamp(c.start)} --> ${formatSrtTimestamp(c.end)}`, c.src];
    if (c.dst) lines.push(c.dst);
    return lines.join('\n');
  });
  const blob = new Blob(['\uFEFF' + blocks.join('\n\n')], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${(vidMeta.title || 'video').replace(/[^\w\u00C0-\u1EFF-]+/g, '_').slice(0, 60)}_song_ngu.srt`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

/* =========================================================
 * BIND EVENTS & BOOT
 * ========================================================= */
function switchTab(tab, persist = true) {
  activeTab = tab;
  if (persist) {
    try { localStorage.setItem(TR_TAB_KEY, tab); } catch (_) {}
  }
  for (const btn of els.modeTabs.querySelectorAll('[data-tab]')) {
    const active = btn.dataset.tab === tab;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-selected', String(active));
  }

  els.panelText.hidden = tab !== 'text';
  els.panelPdf.hidden = tab !== 'pdf';
  els.panelVideo.hidden = tab !== 'video';

  if (tab !== 'video') {
    pauseVid();
    stopShadowVoiceMeter();
  }
}

function closeBarMenus() {
  if (els.pdfBarMenu) els.pdfBarMenu.hidden = true;
  if (els.btnPdfBarMenu) els.btnPdfBarMenu.setAttribute('aria-expanded', 'false');
  if (els.pdfBarWrap) els.pdfBarWrap.classList.remove('is-menu-open');
  if (els.vidBarMenu) els.vidBarMenu.hidden = true;
  if (els.btnVidBarMenu) els.btnVidBarMenu.setAttribute('aria-expanded', 'false');
  if (els.vidBarWrap) els.vidBarWrap.classList.remove('is-menu-open');
}

function bindBarHamburger(btn, menu, wrap) {
  if (!btn || !menu) return;
  btn.onclick = (e) => {
    e.stopPropagation();
    const willOpen = menu.hidden;
    closeBarMenus();
    menu.hidden = !willOpen;
    btn.setAttribute('aria-expanded', String(willOpen));
    if (wrap) wrap.classList.toggle('is-menu-open', willOpen);
  };
  menu.addEventListener('click', (e) => {
    if (e.target.closest('button')) closeBarMenus();
  });
}

function setupAutoHideToolbar(panelEl, wrapEl, workspaceEl, canCollapse) {
  if (!panelEl || !wrapEl || !workspaceEl) return;
  let hideTimer = null;
  const reveal = () => {
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
    wrapEl.classList.add('is-revealed');
  };
  const scheduleUnreveal = () => {
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(() => { wrapEl.classList.remove('is-revealed'); }, 220);
  };
  workspaceEl.addEventListener('pointerdown', () => {
    if (canCollapse()) {
      wrapEl.classList.add('is-collapsed');
      wrapEl.classList.remove('is-revealed');
    }
  });
  panelEl.addEventListener('mousemove', (e) => {
    if (!wrapEl.classList.contains('is-collapsed')) return;
    const rect = panelEl.getBoundingClientRect();
    if (e.clientY - rect.top <= 34) reveal();
  }, { passive: true });
  wrapEl.addEventListener('mouseenter', reveal);
  wrapEl.addEventListener('mouseleave', scheduleUnreveal);
}

function openTranslateSettings() {
  els.glossaryInput.value = glossaryText;
  if (els.chkVidShowDst) els.chkVidShowDst.checked = vidDstMode !== 'hide';
  els.trSettingsDialog.showModal();
  if (typeof window.xyalliaEnhanceChoices === 'function') window.xyalliaEnhanceChoices(els.trSettingsDialog);
}

function bindUI() {
  els.modeTabs.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-tab]');
    if (btn) switchTab(btn.dataset.tab);
  });

  setupAutoHideToolbar(els.panelPdf, els.pdfBarWrap, els.pdfSplit, () => hasLoadedDoc());
  setupAutoHideToolbar(els.panelVideo, els.vidBarWrap, els.vidTheater, () => Boolean(vidSourceType));
  bindBarHamburger(els.btnPdfBarMenu, els.pdfBarMenu, els.pdfBarWrap);
  bindBarHamburger(els.btnVidBarMenu, els.vidBarMenu, els.vidBarWrap);

  els.btnOpenTrSettings.onclick = openTranslateSettings;
  els.btnCloseTrSettings.onclick = () => els.trSettingsDialog.close();
  els.btnDoneTrSettings.onclick = () => els.trSettingsDialog.close();

  els.tone.addEventListener('change', persistTranslatePrefs);
  els.srcLang.addEventListener('change', persistTranslatePrefs);
  els.dstLang.addEventListener('change', persistTranslatePrefs);
  els.domain.addEventListener('change', persistTranslatePrefs);
  els.chkKeepTerms.addEventListener('change', persistTranslatePrefs);
  if (els.chkVidShowDst) {
    els.chkVidShowDst.addEventListener('change', () => {
      vidDstMode = els.chkVidShowDst.checked ? 'show' : 'hide';
      syncCcPopoverUi();
      persistTranslatePrefs();
      if (vidCues[vidActiveIdx]) renderCurrentPracticeCue(vidCues[vidActiveIdx]);
      renderVideoCueList();
    });
  }
  els.glossaryInput.addEventListener('input', () => {
    glossaryText = els.glossaryInput.value.trim();
    try { localStorage.setItem(GLOSSARY_KEY, glossaryText); } catch (_) {}
  });
  els.btnSwapLang.onclick = () => {
    const s = els.srcLang.value;
    const d = els.dstLang.value;
    if (s === 'auto') {
      els.srcLang.value = d;
      els.dstLang.value = d === 'vi' ? 'en' : 'vi';
    } else {
      els.srcLang.value = d;
      els.dstLang.value = s;
    }
    persistTranslatePrefs();
    if (typeof window.xyalliaEnhanceChoices === 'function') window.xyalliaEnhanceChoices(document.body);
  };

  window.addEventListener('storage', (e) => {
    if (e.key === TR_PREFS_KEY || e.key === GLOSSARY_KEY) applySavedTranslatePrefs();
    if (e.key === VOCAB_KEY || e.key === MASTERED_KEY) loadLocalPrefs();
  });
  window.addEventListener('xyallia-tr-prefs-changed', applySavedTranslatePrefs);
  window.addEventListener('message', (e) => {
    if (e.origin === location.origin && e.data && e.data.type === 'xyallia-tr-prefs-sync') applySavedTranslatePrefs();
  });

  // Tab 1: Chat-Style Translator Composer
  els.sourceInput.addEventListener('input', () => {
    els.charCount.textContent = `${els.sourceInput.value.length} ký tự`;
    els.sourceInput.style.height = 'auto';
    els.sourceInput.style.height = `${Math.min(170, els.sourceInput.scrollHeight)}px`;
  });
  els.sourceInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      translateTextNow();
    }
  });
  els.btnTranslateText.onclick = translateTextNow;
  els.btnClearChat.onclick = () => {
    for (const turn of els.chatFeed.querySelectorAll('.tr-chat-turn')) turn.remove();
    if (els.chatEmpty) els.chatEmpty.hidden = false;
    els.textStatus.textContent = '';
  };

  // Right-Side Deep AI Dictionary Drawer
  els.wpCloseBtn.onclick = () => { els.dictDrawer.hidden = true; };
  els.wpSpeakUk.onclick = () => { if (currentLookupEntry) speakText(currentLookupEntry.word, 'en-GB'); };
  els.wpSpeakUs.onclick = () => { if (currentLookupEntry) speakText(currentLookupEntry.word, 'en-US'); };
  if (els.wpSpeakSentence) {
    els.wpSpeakSentence.onclick = () => {
      if (currentAnalyzedSentence) speakText(currentAnalyzedSentence, vidMeta.sourceLang || 'en');
    };
  }
  els.wpMasterBtn.onclick = () => {
    if (!currentLookupEntry) return;
    const key = currentLookupEntry.word.toLowerCase();
    if (masteredWords.has(key)) masteredWords.delete(key);
    else masteredWords.add(key);
    persistMastered();
    updateDrawerHeaderButtons();
    if (vidVocabOpen) renderVideoVocabPanel();
  };
  els.wpSaveBtn.onclick = () => {
    if (!currentLookupEntry) return;
    const key = currentLookupEntry.word.toLowerCase();
    const idx = savedVocab.findIndex((x) => (x.word || '').toLowerCase() === key);
    if (idx >= 0) savedVocab.splice(idx, 1);
    else savedVocab.unshift(currentLookupEntry);
    persistVocab();
    updateDrawerHeaderButtons();
    if (vidVocabOpen) renderVideoVocabPanel();
  };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (!els.dictDrawer.hidden) els.dictDrawer.hidden = true;
      if (!els.vidCcPopover.hidden) els.vidCcPopover.hidden = true;
      closeBarMenus();
    }
  });
  document.addEventListener('pointerdown', (e) => {
    if (!els.vidCcPopover.hidden && !e.target.closest('.tr-cc-pop-wrap')) {
      els.vidCcPopover.hidden = true;
    }
    if (!e.target.closest('.tr-hamb-wrap')) {
      closeBarMenus();
    }
  });

  // Tab 3: Video Bilingual Learning Theater
  els.btnLoadYt.onclick = () => loadYoutubeVideo(els.vidYtUrl.value);
  els.vidYtUrl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); loadYoutubeVideo(els.vidYtUrl.value); }
  });
  els.btnTrySampleYt.onclick = () => {
    els.vidYtUrl.value = 'https://www.youtube.com/watch?v=arj7oStGLkU';
    loadYoutubeVideo(els.vidYtUrl.value);
  };
  els.btnPickLocalVid.onclick = () => els.videoFileInput.click();
  els.btnPickLocalVidBig.onclick = () => els.videoFileInput.click();
  els.videoFileInput.onchange = () => {
    const file = els.videoFileInput.files?.[0];
    els.videoFileInput.value = '';
    if (file) openLocalVideoFile(file);
  };
  els.btnPickSubFile.onclick = () => els.subFileInput.click();
  els.subFileInput.onchange = async () => {
    const file = els.subFileInput.files?.[0];
    els.subFileInput.value = '';
    if (!file) return;
    const raw = await file.text();
    const parsed = parseSrtOrVtt(raw);
    if (!parsed.length) { alert('File phụ đề không đúng định dạng .SRT hoặc .VTT.'); return; }
    vidCues = parsed;
    vidActiveIdx = -1;
    els.btnTranslateSubs.hidden = false;
    els.btnExportSrt.hidden = false;
    els.vidStatus.textContent = `Đã nạp ${vidCues.length} câu từ ${file.name}`;
    renderVideoCueList();
    setActiveVideoCue(0, false);
    await translateVideoSubtitlesBatch();
  };
  els.btnAiTranscribeVid.onclick = transcribeLocalVideoWithAI;
  els.btnTranslateSubs.onclick = translateVideoSubtitlesBatch;
  els.btnExportSrt.onclick = exportBilingualSrt;
  els.btnStopVidJob.onclick = () => { vidJobAbort = true; };

  // Trancy-Style Clean Video Dock
  els.btnDockPlay.onclick = () => { if (isVidPlaying()) pauseVid(); else playVid(); };
  els.btnDockPrev.onclick = () => setActiveVideoCue(vidActiveIdx - 1, true);
  els.btnDockNext.onclick = () => setActiveVideoCue(vidActiveIdx + 1, true);
  els.btnDockLoopCue.onclick = () => {
    vidLoopCue = !vidLoopCue;
    els.btnDockLoopCue.classList.toggle('is-on', vidLoopCue);
  };
  els.btnDockAB.onclick = () => {
    const now = getVidCurrentTime();
    if (vidLoopA === null) {
      vidLoopA = now;
      vidLoopB = null;
      els.btnDockAB.textContent = 'A→?';
      els.btnDockAB.classList.add('is-on');
    } else if (vidLoopB === null) {
      vidLoopB = Math.max(vidLoopA + 0.8, now);
      els.btnDockAB.textContent = 'A–B';
      seekVid(vidLoopA, true);
    } else {
      vidLoopA = null;
      vidLoopB = null;
      els.btnDockAB.textContent = 'AB';
      els.btnDockAB.classList.remove('is-on');
    }
  };
  els.btnDockMute.onclick = toggleVidMute;
  els.btnDockCcPop.onclick = (e) => {
    e.stopPropagation();
    els.vidCcPopover.hidden = !els.vidCcPopover.hidden;
  };
  els.vidCcPopover.addEventListener('click', (e) => {
    const opt = e.target.closest('[data-cc-mode]');
    if (!opt) return;
    const grp = opt.closest('[data-cc-group]');
    if (!grp) return;
    if (grp.dataset.ccGroup === 'src') vidSrcMode = opt.dataset.ccMode;
    else vidDstMode = opt.dataset.ccMode;
    syncCcPopoverUi();
    if (vidCues[vidActiveIdx]) renderCurrentPracticeCue(vidCues[vidActiveIdx]);
    renderVideoCueList();
  });
  els.btnDockAiAnalyze.onclick = analyzeCurrentVideoSentence;
  if (els.btnSideVocab) {
    els.btnSideVocab.onclick = () => toggleVideoVocabPanel();
  }
  if (els.vidVocabFilters) {
    els.vidVocabFilters.addEventListener('click', (e) => {
      const pill = e.target.closest('[data-vfilter]');
      if (!pill) return;
      vidVocabFilter = pill.dataset.vfilter;
      vidVocabSelectedWord = null;
      renderVideoVocabPanel();
    });
  }
  els.btnSideAutoScroll.onclick = () => {
    vidAutoScroll = !vidAutoScroll;
    els.btnSideAutoScroll.classList.toggle('is-active', vidAutoScroll);
  };
  els.btnDockHint.onclick = () => {
    const cue = vidCues[vidActiveIdx];
    if (!cue) return;
    if (vidLearnMode === 'dictation') {
      dictRevealWords += 1;
      renderDictationSlots(cue.src, els.dictHiddenInput.value);
      els.dictHiddenInput.focus();
    } else if (vidLearnMode === 'cloze') {
      clozeRevealCount += 1;
      renderClozeSlots(cue.src, els.clozeHiddenInput.value);
      els.clozeHiddenInput.focus();
    }
  };

  // Right Sidebar 2x3 Mode Grid
  els.vidModeGrid.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-vlearn]');
    if (btn) setVidLearnMode(btn.dataset.vlearn);
  });

  // Shadowing Controls
  els.btnShadowRecord.onclick = toggleShadowRecording;
  els.btnShadowReplaySelf.onclick = () => {
    if (shadowAudioUrl) new Audio(shadowAudioUrl).play().catch(() => {});
  };

  // Direct Inline Dictation Typing (NO Input Box!)
  els.dictSlots.addEventListener('click', () => els.dictHiddenInput.focus());
  els.dictSlots.addEventListener('focus', () => els.dictHiddenInput.focus());
  els.dictHiddenInput.addEventListener('focus', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderDictationSlots(cue.src, els.dictHiddenInput.value);
  });
  els.dictHiddenInput.addEventListener('blur', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderDictationSlots(cue.src, els.dictHiddenInput.value);
  });
  els.dictHiddenInput.addEventListener('input', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderDictationSlots(cue.src, els.dictHiddenInput.value);
  });
  els.dictHiddenInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); checkDictationAnswer(); }
    else if (e.key === 'Tab') {
      e.preventDefault();
      const cue = vidCues[vidActiveIdx];
      if (cue) seekVid(cue.start, true);
    }
  });

  // Direct Inline Cloze (Điền từ) Typing
  els.clozeSlots.addEventListener('click', () => els.clozeHiddenInput.focus());
  els.clozeSlots.addEventListener('focus', () => els.clozeHiddenInput.focus());
  els.clozeHiddenInput.addEventListener('focus', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderClozeSlots(cue.src, els.clozeHiddenInput.value);
  });
  els.clozeHiddenInput.addEventListener('blur', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderClozeSlots(cue.src, els.clozeHiddenInput.value);
  });
  els.clozeHiddenInput.addEventListener('input', () => {
    const cue = vidCues[vidActiveIdx];
    if (cue) renderClozeSlots(cue.src, els.clozeHiddenInput.value);
  });
  els.clozeHiddenInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); checkClozeAnswer(); }
    else if (e.key === 'Tab') {
      e.preventDefault();
      const cue = vidCues[vidActiveIdx];
      if (cue) seekVid(cue.start, true);
    }
  });

  // Auto-focus hidden inline input if user starts typing letters directly in Dictation/Cloze
  document.addEventListener('keydown', (e) => {
    if (activeTab !== 'video' || !vidCues.length) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = (document.activeElement?.tagName || '').toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (e.key.length === 1 && !e.repeat) {
      if (vidLearnMode === 'dictation') els.dictHiddenInput.focus();
      else if (vidLearnMode === 'cloze') els.clozeHiddenInput.focus();
    }
  });

  // Video AI Tutor Chat
  els.btnVchatSend.onclick = sendVideoChat;
  els.vchatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); sendVideoChat(); }
  });

  // Video Sidebar Tabs & Search
  els.vidSideTabs.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-vstab]');
    if (!btn) return;
    vidSideTab = btn.dataset.vstab;
    for (const b of els.vidSideTabs.querySelectorAll('[data-vstab]')) b.classList.toggle('is-active', b === btn);
    renderVideoCueList();
  });
  els.vidSubSearch.addEventListener('input', () => {
    if (vidVocabOpen) renderVideoVocabPanel();
    else renderVideoCueList();
  });

  // Document Profile Picker Dialog
  els.btnPdfProfilePick.onclick = () => els.pdfProfileDialog.showModal();
  els.btnCloseProfileDlg.onclick = () => els.pdfProfileDialog.close();
  els.btnApplyProfileDlg.onclick = () => {
    els.pdfProfileDialog.close();
    if (hasLoadedDoc()) {
      pdfPageBlocksCache.clear();
      pdfReflowCache.clear();
      renderCurrentDocumentPage();
    }
  };

  // Universal File / Image / Folder Picker & Drag-and-Drop
  els.btnPickPdf.onclick = () => els.pdfFileInput.click();
  els.btnPickPdfBig.onclick = () => els.pdfFileInput.click();
  if (els.btnPickImgFolder) els.btnPickImgFolder.onclick = () => els.imgFolderInput.click();
  if (els.btnPickImgFolderBig) els.btnPickImgFolderBig.onclick = () => els.imgFolderInput.click();
  els.pdfFileInput.onchange = async () => {
    const files = Array.from(els.pdfFileInput.files || []);
    els.pdfFileInput.value = '';
    if (files.length) await openUniversalFiles(files).catch((e) => alert(e.message || 'Không đọc được tệp.'));
  };
  if (els.imgFolderInput) {
    els.imgFolderInput.onchange = async () => {
      const files = Array.from(els.imgFolderInput.files || []);
      els.imgFolderInput.value = '';
      if (files.length) await openUniversalFiles(files).catch((e) => alert(e.message || 'Không đọc được thư mục ảnh.'));
    };
  }
  els.pdfDropzone.addEventListener('dragover', (e) => { e.preventDefault(); els.pdfDropzone.classList.add('is-dragover'); });
  els.pdfDropzone.addEventListener('dragleave', () => els.pdfDropzone.classList.remove('is-dragover'));
  els.pdfDropzone.addEventListener('drop', async (e) => {
    e.preventDefault();
    els.pdfDropzone.classList.remove('is-dragover');
    const files = Array.from(e.dataTransfer?.files || []);
    if (files.length) await openUniversalFiles(files).catch((err) => alert(err.message || 'Không đọc được tệp.'));
  });

  // Document Navigation & Zoom
  els.btnPrevPage.onclick = () => { if (hasLoadedDoc() && pdfPageNum > 1) { pdfPageNum--; renderCurrentDocumentPage(); } };
  els.btnNextPage.onclick = () => { if (hasLoadedDoc() && pdfPageNum < getTotalDocPages()) { pdfPageNum++; renderCurrentDocumentPage(); } };
  els.pdfPageInput.onchange = () => {
    if (!hasLoadedDoc()) return;
    pdfPageNum = Math.max(1, Math.min(getTotalDocPages(), parseInt(els.pdfPageInput.value, 10) || 1));
    renderCurrentDocumentPage();
  };
  const setPdfZoom = (z) => {
    if (!hasLoadedDoc()) return;
    pdfZoom = Math.max(0.55, Math.min(2.4, Math.round(z * 100) / 100));
    renderCurrentDocumentPage();
  };
  els.btnPdfZoomOut.onclick = () => setPdfZoom(pdfZoom - 0.15);
  els.btnPdfZoomIn.onclick = () => setPdfZoom(pdfZoom + 0.15);
  els.btnPdfZoomReset.onclick = () => setPdfZoom(1.15);

  window.addEventListener('keydown', (e) => {
    if (activeTab !== 'pdf' || !hasLoadedDoc() || !(e.ctrlKey || e.metaKey) || e.altKey) return;
    const k = e.key, c = e.code;
    if (k === '+' || k === '=' || c === 'Equal' || c === 'NumpadAdd') { e.preventDefault(); setPdfZoom(pdfZoom + 0.15); }
    else if (k === '-' || k === '_' || c === 'Minus' || c === 'NumpadSubtract') { e.preventDefault(); setPdfZoom(pdfZoom - 0.15); }
    else if (k === '0' || c === 'Digit0' || c === 'Numpad0') { e.preventDefault(); setPdfZoom(1.15); }
  }, true);

  els.pdfViewModeSeg.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-vmode]');
    if (!btn) return;
    pdfViewMode = btn.dataset.vmode;
    for (const b of els.pdfViewModeSeg.querySelectorAll('[data-vmode]')) b.classList.toggle('is-active', b === btn);
    if (hasLoadedDoc()) renderCurrentDocumentPage();
  });

  const syncPairScroll = (src, dst) => {
    if (!els.chkSyncScroll.checked || isSyncingScroll) return;
    isSyncingScroll = true;
    const maxSrcY = Math.max(1, src.scrollHeight - src.clientHeight);
    const maxDstY = Math.max(1, dst.scrollHeight - dst.clientHeight);
    dst.scrollTop = (src.scrollTop / maxSrcY) * maxDstY;
    dst.scrollLeft = src.scrollLeft;
    requestAnimationFrame(() => { isSyncingScroll = false; });
  };
  els.pdfLeftScroller.addEventListener('scroll', () => syncPairScroll(els.pdfLeftScroller, els.pdfRightScroller), { passive: true });
  els.pdfRightScroller.addEventListener('scroll', () => syncPairScroll(els.pdfRightScroller, els.pdfLeftScroller), { passive: true });

  els.btnTranslatePage.onclick = handleTranslateCurrentPage;
  els.btnTranslatePageInline.onclick = handleTranslateCurrentPage;

  els.btnBatchModal.onclick = () => {
    if (!hasLoadedDoc()) return;
    const total = getTotalDocPages();
    els.batchFrom.max = String(total);
    els.batchTo.max = String(total);
    els.batchFrom.value = String(pdfPageNum);
    els.batchTo.value = String(Math.min(total, pdfPageNum + 4));
    els.batchDialog.showModal();
  };
  els.btnCloseBatch.onclick = () => els.batchDialog.close();
  els.btnCancelBatch.onclick = () => els.batchDialog.close();
  els.btnStartBatch.onclick = () => {
    els.batchDialog.close();
    runBatchTranslation(els.batchFrom.value, els.batchTo.value);
  };
  els.btnStopBatch.onclick = () => { batchAbort = true; };
  if (els.btnExportPagePng) els.btnExportPagePng.onclick = exportTranslatedPagePng;
  if (els.btnExportReflowPdf) els.btnExportReflowPdf.onclick = exportReflowPdfDocument;
  els.btnExportPdfHtml.onclick = exportBilingualPdfHtml;
  if (els.btnCloseDocFile) els.btnCloseDocFile.onclick = closeCurrentDocument;
  window.addEventListener('pagehide', () => {
    saveDocSessionNow();
    saveVideoSessionNow();
  });
}

async function restoreTranslateSession() {
  try {
    const savedTab = localStorage.getItem(TR_TAB_KEY);
    if (savedTab === 'text' || savedTab === 'pdf' || savedTab === 'video') {
      switchTab(savedTab, false);
    }
  } catch (_) {}

  const savedDoc = await idbGetState('activeDoc');
  if (savedDoc && savedDoc.docKind) {
    try {
      pdfZoom = Number(savedDoc.pdfZoom) || 1.15;
      pdfViewMode = ['layout', 'reflow', 'cards'].includes(savedDoc.pdfViewMode) ? savedDoc.pdfViewMode : 'layout';
      for (const b of els.pdfViewModeSeg.querySelectorAll('[data-vmode]')) {
        b.classList.toggle('is-active', b.dataset.vmode === pdfViewMode);
      }
      if (savedDoc.pdfProfile) selectPdfProfile(savedDoc.pdfProfile);

      if (savedDoc.docKind === 'pdf' && savedDoc.pdfBytes) {
        const lib = await loadPdfJs();
        const bytesCopy = savedDoc.pdfBytes instanceof ArrayBuffer
          ? savedDoc.pdfBytes.slice(0)
          : new Uint8Array(savedDoc.pdfBytes).buffer;
        pdfRawBuffer = bytesCopy.slice(0);
        pdfDoc = await lib.getDocument({ data: new Uint8Array(bytesCopy) }).promise;
        docKind = 'pdf';
        visionCache = new Map(Array.isArray(savedDoc.visionEntries) ? savedDoc.visionEntries : []);
        pdfTranslationCache = new Map(
          (Array.isArray(savedDoc.pdfTransEntries) ? savedDoc.pdfTransEntries : []).map(([p, entries]) => [Number(p), new Map(entries)])
        );
        showDocWorkspace(savedDoc.pdfName || 'document.pdf', pdfDoc.numPages);
        pdfPageNum = Math.max(1, Math.min(pdfDoc.numPages, Number(savedDoc.pdfPageNum) || 1));
        await renderCurrentDocumentPage();
      } else if (savedDoc.docKind === 'images' && Array.isArray(savedDoc.imageEntries) && savedDoc.imageEntries.length) {
        docKind = 'images';
        imagePages = savedDoc.imageEntries.map((e) => ({
          name: e.name,
          blob: e.blob,
          url: URL.createObjectURL(e.blob),
          width: 0,
          height: 0,
        }));
        visionCache = new Map(Array.isArray(savedDoc.visionEntries) ? savedDoc.visionEntries : []);
        showDocWorkspace(savedDoc.pdfName || 'Truyện tranh', imagePages.length);
        pdfPageNum = Math.max(1, Math.min(imagePages.length, Number(savedDoc.pdfPageNum) || 1));
        await renderCurrentDocumentPage();
      } else if (savedDoc.docKind === 'text_pages' && Array.isArray(savedDoc.textDocPages) && savedDoc.textDocPages.length) {
        docKind = 'text_pages';
        textDocPages = savedDoc.textDocPages;
        textDocTransCache = new Map(
          (Array.isArray(savedDoc.textTransEntries) ? savedDoc.textTransEntries : []).map(([p, entries]) => [Number(p), new Map(entries)])
        );
        showDocWorkspace(savedDoc.pdfName || 'Tài liệu', textDocPages.length);
        pdfPageNum = Math.max(1, Math.min(textDocPages.length, Number(savedDoc.pdfPageNum) || 1));
        await renderCurrentDocumentPage();
      }
    } catch (_) {}
  }

  const savedVid = await idbGetState('activeVideo');
  if (savedVid && savedVid.vidSourceType === 'youtube' && savedVid.vidMeta && savedVid.vidMeta.videoId) {
    try {
      vidSourceType = 'youtube';
      vidMeta = savedVid.vidMeta;
      vidDurationSec = Number(savedVid.vidDurationSec || 0);
      vidCues = Array.isArray(savedVid.vidCues) ? savedVid.vidCues : [];
      vidActiveIdx = -1;
      els.vidYtUrl.value = `https://www.youtube.com/watch?v=${vidMeta.videoId}`;
      els.vidTitle.textContent = vidMeta.title || `YouTube (${vidMeta.videoId})`;
      els.vidChannel.textContent = vidMeta.channel ? `${vidMeta.channel} · YouTube` : 'YouTube';
      els.vidLocalPlayer.hidden = true;
      els.vidYtHost.hidden = false;
      els.vidSetup.hidden = true;
      els.vidTheater.hidden = false;
      els.btnAiTranscribeVid.hidden = true;
      els.btnTranslateSubs.hidden = !vidCues.length;
      els.btnExportSrt.hidden = !vidCues.length;
      els.vidStatus.textContent = `Đã khôi phục ${vidCues.length} câu phụ đề`;
      renderVideoCueList();
      if (vidCues.length) {
        const restoreIdx = Math.max(0, Math.min(vidCues.length - 1, Number(savedVid.vidActiveIdx) || 0));
        setActiveVideoCue(restoreIdx, false);
      }
      const YT = await loadYouTubeIframeApi();
      els.vidYtHost.innerHTML = '<div id="vidYtPlayerNode"></div>';
      ytPlayer = new YT.Player('vidYtPlayerNode', {
        videoId: vidMeta.videoId,
        width: '100%',
        height: '100%',
        playerVars: { rel: 0, modestbranding: 1, playsinline: 1 },
      });
      startVidSyncLoop();
    } catch (_) {}
  }
}

loadLocalPrefs();
renderProfileCardList(els.inlineProfileCards);
renderProfileCardList(els.modalProfileCards);
selectPdfProfile('science');
updatePrefSummaryPill();
bindUI();
restoreTranslateSession();
