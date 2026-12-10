/* Standalone Notepad v3 Controller — Modern Goodnotes Floating Pill Studio + Realistic Ink Physics */
import {
  PAGE_WIDTH,
  PAGE_HEIGHT,
  createFolder,
  createNotebook,
  createPage,
  hydratePage,
  PageHistory,
} from './engine/model.js';
import {
  listNotebooks,
  saveNotebook,
  deleteNotebook,
  listFolders,
  saveFolder,
  deleteFolder,
} from './engine/storage.js';
import { exportXynote, importXynote } from './engine/package.js';
import { PAPER_TONES } from './engine/templates.js';
import { NotepadCanvas, drawStrokeOnCtx } from './engine/canvas.js';

const $ = (id) => document.getElementById(id);

// Per-instrument quick presets (independent size slots, color palettes & slider ranges!)
const INSTRUMENT_PRESETS = {
  pen: {
    label: 'Pen Settings',
    sizes: [1.8, 3.2, 5.8],
    colors: ['#111827', '#2563eb', '#dc2626', '#f8fafc'],
    minSize: 0.8,
    maxSize: 14,
  },
  pencil: {
    label: 'Pencil Settings',
    sizes: [2.2, 4.0, 7.2],
    colors: ['#27272a', '#6b7280', '#9ca3af', '#1d4ed8'],
    minSize: 1.0,
    maxSize: 14,
  },
  highlighter: {
    label: 'Highlighter Settings',
    sizes: [8, 12, 18],
    colors: ['#fde047', '#4ade80', '#f472b6', '#38bdf8'],
    minSize: 4,
    maxSize: 24,
  },
  tape: {
    label: 'Tape Settings',
    sizes: [5, 8, 13],
    colors: ['#ef4444', '#475569', '#f59e0b', '#2563eb'],
    minSize: 3,
    maxSize: 20,
  },
};

const PEN_NIB_SVGS = {
  fountain: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l6 8-4.5 9h-3L6 11l6-8z"/><circle cx="12" cy="11.5" r="1.4" fill="currentColor"/><line x1="12" y1="3" x2="12" y2="10"/></svg>',
  ball: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3l4 4-11 11-5 1 1-5L17 3z"/><line x1="13" y1="7" x2="17" y2="11"/></svg>',
  brush: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18.5 3.5a2.1 2.1 0 0 1 2 3L12 15l-3-3 9.5-8.5z"/><path d="M9 12c-2.5 1-3 3.5-4.5 5 2 1 5.5.8 7-1.5"/></svg>',
};

const DASH_ORDER = ['solid', 'dashed', 'dotted'];
const DASH_LABELS = { solid: '—', dashed: '- -', dotted: '···' };

const FOLDER_COLORS = [
  // Row 1: Deep tones
  '#991b1b', '#9a3412', '#92400e', '#166534', '#2563eb', '#6d28d9', '#9d174d', '#52525b', '#27272a',
  // Row 2: Vivid tones
  '#fb7185', '#fb923c', '#facc15', '#4ade80', '#38bdf8', '#c084fc', '#f472b6', '#a8a29e', '#f8fafc',
  // Row 3: Pastel tones (8 + custom rainbow wheel makes 9!)
  '#fecaca', '#fed7aa', '#fef08a', '#bbf7d0', '#bae6fd', '#e9d5ff', '#fbcfe8', '#e7e5e4',
];

const FOLDER_ICONS = {
  none: { label: 'Trống', svg: '' },
  book: { label: 'Sách', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>' },
  star: { label: 'Sao', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15 9 22 9.5 16.5 14 18.2 21 12 17.3 5.8 21 7.5 14 2 9.5 9 9 12 2"/></svg>' },
  code: { label: 'Code', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>' },
  math: { label: 'Toán', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 4H6l6 8-6 8h12"/></svg>' },
  flask: { label: 'Khoa học', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 3h6"/><path d="M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/></svg>' },
  globe: { label: 'Ngoại ngữ', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z"/></svg>' },
  music: { label: 'Nhạc', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>' },
  briefcase: { label: 'Công việc', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>' },
  heart: { label: 'Yêu thích', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/></svg>' },
  calendar: { label: 'Lịch', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="17" rx="2"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>' },
  bulb: { label: 'Ý tưởng', svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/></svg>' },
};

const els = {
  sidebar: $('sidebar'),
  btnToggleShelf: $('btnToggleShelf'),
  notebookTitle: $('notebookTitle'),
  btnUndo: $('btnUndo'),
  btnRedo: $('btnRedo'),
  toolGroup: $('toolGroup'),

  floatingDock: $('floatingDock'),
  dockPen: $('dockPen'),
  dockEraser: $('dockEraser'),
  dockShape: $('dockShape'),
  dockSticky: $('dockSticky'),
  dockLasso: $('dockLasso'),
  dockSimple: $('dockSimple'),
  simpleHint: $('simpleHint'),

  inkModeGroup: $('inkModeGroup'),
  penMainIcon: $('penMainIcon'),
  btnDrawShape: $('btnDrawShape'),
  inkSizeGroup: $('inkSizeGroup'),
  btnPenDashCycle: $('btnPenDashCycle'),
  penDashVisual: $('penDashVisual'),
  inkColorGroup: $('inkColorGroup'),
  btnCustomColor: $('btnCustomColor'),

  penPopover: $('penPopover'),
  penPreviewCanvas: $('penPreviewCanvas'),
  penNibGroup: $('penNibGroup'),
  rngTipSharpness: $('rngTipSharpness'),
  valTipSharpness: $('valTipSharpness'),
  rngPressureSens: $('rngPressureSens'),
  valPressureSens: $('valPressureSens'),
  rngStabilization: $('rngStabilization'),
  valStabilization: $('valStabilization'),
  rngPenSize: $('rngPenSize'),
  rngPenOpacity: $('rngPenOpacity'),
  valPenSizeOpacity: $('valPenSizeOpacity'),
  chkHoldToShape: $('chkHoldToShape'),

  instPopover: $('instPopover'),
  instPopTitle: $('instPopTitle'),
  instPopMeta: $('instPopMeta'),
  instPreviewCanvas: $('instPreviewCanvas'),
  rngInstSize: $('rngInstSize'),
  valInstSize: $('valInstSize'),
  rngInstOpacity: $('rngInstOpacity'),
  valInstOpacity: $('valInstOpacity'),

  eraserModeGroup: $('eraserModeGroup'),
  eraserSizeGroup: $('eraserSizeGroup'),
  btnClearPage: $('btnClearPage'),

  shapeTypeGroup: $('shapeTypeGroup'),
  shapeColorGroup: $('shapeColorGroup'),
  btnStrokeSettings: $('btnStrokeSettings'),
  strokePopover: $('strokePopover'),
  shapeDashGroup: $('shapeDashGroup'),
  shapeThicknessRange: $('shapeThicknessRange'),
  strokeWidthVal: $('strokeWidthVal'),
  valShapeWidth: $('valShapeWidth'),
  chkShapeRounded: $('chkShapeRounded'),
  arrowStartGroup: $('arrowStartGroup'),
  arrowEndGroup: $('arrowEndGroup'),

  stickyColorGroup: $('stickyColorGroup'),

  lassoModeGroup: $('lassoModeGroup'),
  btnLassoFilter: $('btnLassoFilter'),
  lassoPopover: $('lassoPopover'),
  lassoFilterList: $('lassoFilterList'),

  contextMenu: $('contextMenu'),
  ctxPaste: $('ctxPaste'),
  ctxLock: $('ctxLock'),
  ctxEdit: $('ctxEdit'),
  selPill: $('selPill'),
  btnOpenCtxMenu: $('btnOpenCtxMenu'),

  selectTemplate: $('selectTemplate'),
  selectTone: $('selectTone'),
  btnStylusOnly: $('btnStylusOnly'),
  btnInsertImage: $('btnInsertImage'),
  imageFileInput: $('imageFileInput'),
  btnImportPdf: $('btnImportPdf'),
  btnNpFileMenu: $('btnNpFileMenu'),
  npFileMenu: $('npFileMenu'),
  pdfFileInput: $('pdfFileInput'),
  btnExportXynote: $('btnExportXynote'),
  btnImportXynote: $('btnImportXynote'),
  xynoteFileInput: $('xynoteFileInput'),
  btnExportPng: $('btnExportPng'),
  btnZoomOut: $('btnZoomOut'),
  btnZoomReset: $('btnZoomReset'),
  btnZoomIn: $('btnZoomIn'),
  saveStatus: $('saveStatus'),

  notebookList: $('notebookList'),
  rootDropZone: $('rootDropZone'),
  btnNewMenu: $('btnNewMenu'),
  newDocMenu: $('newDocMenu'),
  pagesSection: $('pagesSection'),
  bottomHotzone: $('bottomHotzone'),
  btnCenterBoard: $('btnCenterBoard'),
  zoomDiv: $('zoomDiv'),
  textDocShell: $('textDocShell'),
  textDocToolbar: $('textDocToolbar'),
  textDocEditor: $('textDocEditor'),
  btnRtImage: $('btnRtImage'),
  rtImageFileInput: $('rtImageFileInput'),
  btnExportMd: $('btnExportMd'),
  folderModal: $('folderModal'),
  folderModalTitle: $('folderModalTitle'),
  folderPreview: $('folderPreview'),
  folderPreviewIcon: $('folderPreviewIcon'),
  folderNameInput: $('folderNameInput'),
  folderModalTabs: $('folderModalTabs'),
  folderColorPanel: $('folderColorPanel'),
  folderColorGrid: $('folderColorGrid'),
  folderIconPanel: $('folderIconPanel'),
  folderIconGrid: $('folderIconGrid'),
  btnCancelFolder: $('btnCancelFolder'),
  btnSaveFolder: $('btnSaveFolder'),
  pageList: $('pageList'),
  pageCountLabel: $('pageCountLabel'),
  btnAddPage: $('btnAddPage'),
  btnDupPage: $('btnDupPage'),
  viewport: $('canvasViewport'),
  stageHolder: $('stageHolder'),
  stage: $('stage'),
  staticCanvas: $('staticCanvas'),
  mediaLayer: $('mediaLayer'),
  activeCanvas: $('activeCanvas'),
  overlay: $('overlay'),
};

const DOC_TYPE_META = {
  notebook: {
    label: 'Notebook',
    svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="3" width="14" height="18" rx="2"/><line x1="9" y1="3" x2="9" y2="21"/></svg>',
  },
  textdoc: {
    label: 'Văn bản',
    svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3h9l4 4v14H6z"/><line x1="9" y1="11" x2="16" y2="11"/><line x1="9" y1="15" x2="16" y2="15"/></svg>',
  },
  whiteboard: {
    label: 'Bảng trắng',
    svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1" fill="currentColor"/><circle cx="15" cy="10" r="1" fill="currentColor"/><circle cx="9" cy="14" r="1" fill="currentColor"/><circle cx="15" cy="14" r="1" fill="currentColor"/></svg>',
  },
  quicknote: {
    label: 'Ghi chú nhanh',
    svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>',
  },
};

const history = new PageHistory(60);
let notebooks = [];
let folders = [];
let activeNotebook = null;
let activePageId = null;
let saveTimer = null;
let previousToolBeforeSpace = null;
let pdfjsLibPromise = null;
let dockCollapsed = false;
let draggingNotebookId = null;
let pendingNewDocFromImage = false;
let folderDraft = { id: null, color: '#38bdf8', icon: 'none' };

const canvasEngine = new NotepadCanvas({
  stageEl: els.stage,
  staticCanvas: els.staticCanvas,
  mediaLayer: els.mediaLayer,
  activeCanvas: els.activeCanvas,
  overlayEl: els.overlay,
  history,
  onChange: () => {
    syncUndoRedo();
    renderPageList();
    scheduleSave();
  },
  onSelectionChange: (sel) => syncSelectionPill(sel),
  onRequestTextEdit: (item) => openInlineTextEditor(item),
  onRequestStickyEdit: (item) => openInlineStickyEditor(item),
  onContextAction: (cx, cy) => openContextMenu(cx, cy),
});

function currentPage() {
  return activeNotebook && activePageId ? activeNotebook.pages[activePageId] : null;
}

function setStatus(msg) {
  els.saveStatus.textContent = msg;
}

function scheduleSave() {
  if (!activeNotebook) return;
  setStatus('Đang lưu...');
  if (saveTimer) clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    try {
      await saveNotebook(activeNotebook);
      setStatus('Đã lưu cục bộ');
      renderNotebookList();
    } catch (_) {
      setStatus('Lỗi lưu cục bộ');
    }
  }, 320);
}

function syncUndoRedo() {
  const page = currentPage();
  els.btnUndo.disabled = !page || !history.canUndo(page.id);
  els.btnRedo.disabled = !page || !history.canRedo(page.id);
}

function closeAllPopovers() {
  els.penPopover.hidden = true;
  els.instPopover.hidden = true;
  els.strokePopover.hidden = true;
  els.lassoPopover.hidden = true;
  els.contextMenu.hidden = true;
  els.newDocMenu.hidden = true;
  if (els.npFileMenu) els.npFileMenu.hidden = true;
  if (els.btnNpFileMenu) els.btnNpFileMenu.setAttribute('aria-expanded', 'false');
}

function positionPopoverUnder(pop, anchorEl) {
  const r = anchorEl.getBoundingClientRect();
  const popW = 298;
  const left = Math.max(12, Math.min(window.innerWidth - popW - 12, r.left - 16));
  const top = Math.min(window.innerHeight - 380, r.bottom + 10);
  pop.style.left = `${left}px`;
  pop.style.top = `${top}px`;
}

/* Live Realistic Stroke Preview inside Pen & Instrument Popovers */
function buildPreviewSamplePoints(w, h, mode) {
  const pts = [];
  const count = 42;
  for (let i = 0; i <= count; i++) {
    const t = i / count;
    const x = 22 + t * (w - 44);
    const y = mode === 'tape'
      ? h * 0.5 + Math.sin(t * Math.PI * 1.4) * 4
      : h * 0.5 + Math.sin(t * Math.PI * 2.15) * (h * 0.27);
    const pressure = 0.25 + 0.72 * Math.sin(t * Math.PI);
    pts.push([x, y, pressure, i * 16]);
  }
  return pts;
}

function renderPenPreview() {
  const c = els.penPreviewCanvas;
  const ctx = c.getContext('2d');
  const cfg = canvasEngine.instrumentCfg.pen;
  ctx.clearRect(0, 0, c.width, c.height);
  // Subtle light paper backing when ink is very dark so preview is always clearly visible
  const isDarkInk = /^#(0|1|2|3)/i.test(cfg.color || '#111827');
  ctx.fillStyle = isDarkInk ? '#f4f6fa' : '#14161b';
  ctx.fillRect(0, 0, c.width, c.height);

  drawStrokeOnCtx(ctx, {
    id: 'preview-pen',
    tool: 'pen',
    penStyle: cfg.penStyle,
    dash: cfg.dash,
    color: cfg.color,
    size: cfg.size,
    opacity: cfg.opacity,
    tipSharpness: cfg.tipSharpness,
    pressureSens: cfg.pressureSens,
    points: buildPreviewSamplePoints(c.width, c.height, 'pen'),
  });
}

function renderInstrumentPreview(mode) {
  const c = els.instPreviewCanvas;
  const ctx = c.getContext('2d');
  const cfg = canvasEngine.instrumentCfg[mode];
  if (!cfg) return;
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.fillStyle = '#f4f6fa';
  ctx.fillRect(0, 0, c.width, c.height);

  // Subtle baseline text under highlighter / tape preview so transparency/coverage is obvious
  if (mode === 'highlighter' || mode === 'tape') {
    ctx.save();
    ctx.fillStyle = '#334155';
    ctx.font = '600 14px system-ui, sans-serif';
    ctx.fillText('Ghi chú mẫu · Study Preview', 42, 34);
    ctx.restore();
  }

  drawStrokeOnCtx(ctx, {
    tool: mode,
    dash: 'solid',
    color: cfg.color,
    size: cfg.size,
    opacity: cfg.opacity,
    points: buildPreviewSamplePoints(c.width, c.height, mode),
  });
}

function syncPenPopoverUI() {
  const cfg = canvasEngine.instrumentCfg.pen;
  els.penMainIcon.innerHTML = PEN_NIB_SVGS[cfg.penStyle] || PEN_NIB_SVGS.fountain;
  for (const card of els.penNibGroup.querySelectorAll('[data-penstyle]')) {
    card.classList.toggle('is-active', card.dataset.penstyle === cfg.penStyle);
  }
  els.rngTipSharpness.value = String(cfg.tipSharpness);
  els.valTipSharpness.textContent = `${cfg.tipSharpness}%`;
  els.rngPressureSens.value = String(cfg.pressureSens);
  els.valPressureSens.textContent = `${cfg.pressureSens}%`;
  els.rngStabilization.value = String(cfg.stabilization);
  els.valStabilization.textContent = `${cfg.stabilization}%`;
  els.rngPenSize.value = String(cfg.size);
  els.rngPenOpacity.value = String(Math.round((cfg.opacity ?? 1) * 100));
  els.valPenSizeOpacity.textContent = `${cfg.size.toFixed(1)} px · ${Math.round((cfg.opacity ?? 1) * 100)}%`;
  els.chkHoldToShape.checked = !!canvasEngine.holdToShape;
  renderPenPreview();
}

function syncInstPopoverUI(mode) {
  const preset = INSTRUMENT_PRESETS[mode];
  const cfg = canvasEngine.instrumentCfg[mode];
  if (!preset || !cfg) return;
  const pct = Math.round((cfg.opacity ?? 1) * 100);
  els.instPopTitle.textContent = preset.label;
  els.instPopMeta.textContent = `${cfg.size.toFixed(1)} px · ${pct}%`;
  els.rngInstSize.min = String(preset.minSize);
  els.rngInstSize.max = String(preset.maxSize);
  els.rngInstSize.value = String(cfg.size);
  els.valInstSize.textContent = `${cfg.size.toFixed(1)} px`;
  els.rngInstOpacity.value = String(pct);
  els.valInstOpacity.textContent = `${pct}%`;
  renderInstrumentPreview(mode);
}

/* Render per-instrument quick size & color slots in the floating Pen Dock */
function syncPenDockUI() {
  const mode = canvasEngine.inkMode;
  const cfg = canvasEngine.getActiveInkCfg();
  const preset = INSTRUMENT_PRESETS[mode] || INSTRUMENT_PRESETS.pen;

  for (const btn of els.inkModeGroup.querySelectorAll('[data-ink]')) {
    btn.classList.toggle('is-active', btn.dataset.ink === mode);
  }

  els.btnDrawShape.setAttribute('aria-pressed', String(!!canvasEngine.drawShapeMode));
  els.btnPenDashCycle.hidden = mode !== 'pen';
  els.penDashVisual.textContent = DASH_LABELS[cfg.dash || 'solid'] || '—';

  // Rebuild 3 quick thickness slots tailored for the active instrument
  els.inkSizeGroup.innerHTML = '';
  preset.sizes.forEach((sz, idx) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'np-pill-slot' + (Math.abs(cfg.size - sz) < 0.45 ? ' is-active' : '');
    b.dataset.inksize = String(sz);
    b.title = `Cỡ ngòi ${sz} px`;
    const bar = document.createElement('span');
    bar.className = 'np-size-bar';
    bar.style.height = `${[2, 4, 7][idx]}px`;
    if (mode === 'pencil') bar.style.opacity = '0.72';
    else if (mode === 'highlighter') bar.style.opacity = '0.58';
    b.append(bar);
    els.inkSizeGroup.append(b);
  });

  // Rebuild quick color dots tailored for the active instrument
  els.inkColorGroup.innerHTML = '';
  preset.colors.forEach((col) => {
    const dot = document.createElement('button');
    dot.type = 'button';
    dot.className = 'np-color-dot' + (cfg.color.toLowerCase() === col.toLowerCase() ? ' is-active' : '');
    dot.dataset.inkcolor = col;
    dot.style.background = col;
    dot.title = col;
    els.inkColorGroup.append(dot);
  });

  if (els.btnCustomColor) els.btnCustomColor.style.color = cfg.color;
  if (!els.penPopover.hidden && mode === 'pen') syncPenPopoverUI();
  if (!els.instPopover.hidden && mode !== 'pen') syncInstPopoverUI(mode);
}

function selectInkMode(mode, anchorBtn, togglePopoverIfAlreadyActive = false) {
  const wasSame = canvasEngine.inkMode === mode;
  canvasEngine.inkMode = mode;
  syncPenDockUI();

  if (togglePopoverIfAlreadyActive && wasSame) {
    if (mode === 'pen') {
      const opening = els.penPopover.hidden;
      closeAllPopovers();
      if (opening) {
        syncPenPopoverUI();
        positionPopoverUnder(els.penPopover, anchorBtn);
        els.penPopover.hidden = false;
      }
    } else {
      const opening = els.instPopover.hidden;
      closeAllPopovers();
      if (opening) {
        syncInstPopoverUI(mode);
        positionPopoverUnder(els.instPopover, anchorBtn);
        els.instPopover.hidden = false;
      }
    }
  } else {
    closeAllPopovers();
  }
}

function toggleDrawShapeMode(forceVal) {
  canvasEngine.drawShapeMode = typeof forceVal === 'boolean' ? forceVal : !canvasEngine.drawShapeMode;
  if (canvasEngine.drawShapeMode && canvasEngine.tool !== 'pen') selectTool('pen');
  syncPenDockUI();
  setStatus(canvasEngine.drawShapeMode ? 'Draw Shape: BẬT' : 'Draw Shape: TẮT');
}

function syncSelectionPill(sel) {
  if (!sel || !sel.bbox) {
    els.selPill.hidden = true;
    els.contextMenu.hidden = true;
    return;
  }
  const [x1, y1, x2, y2] = sel.bbox;
  const cx = (x1 + x2) / 2;
  const top = y1 > 54 ? y1 - 44 : Math.min(canvasEngine.pageHeight - 44, y2 + 12);
  els.selPill.hidden = false;
  els.selPill.style.left = `${Math.max(12, Math.min(canvasEngine.pageWidth - 240, cx - 105))}px`;
  els.selPill.style.top = `${top}px`;
}

function openContextMenu(clientX, clientY) {
  if (!canvasEngine.selection) return;
  closeAllPopovers();
  els.ctxPaste.disabled = !canvasEngine.clipboard || !canvasEngine.clipboard.length;
  els.ctxLock.textContent = canvasEngine.isSelectionLocked() ? 'Unlock' : 'Lock';
  const editable =
    (canvasEngine.selection.textIds.size + canvasEngine.selection.stickyIds.size) === 1 &&
    (canvasEngine.selection.strokeIds.size + canvasEngine.selection.shapeIds.size + canvasEngine.selection.imageIds.size) === 0;
  els.ctxEdit.hidden = !editable;
  els.contextMenu.hidden = false;
  const menuW = 190, menuH = 310;
  const x = Math.max(12, Math.min(window.innerWidth - menuW, clientX));
  const y = Math.max(12, Math.min(window.innerHeight - menuH, clientY));
  els.contextMenu.style.left = `${x}px`;
  els.contextMenu.style.top = `${y}px`;
}

function runSelectionAction(action) {
  els.contextMenu.hidden = true;
  if (action === 'cut') canvasEngine.cutSelection();
  else if (action === 'copy') { canvasEngine.copySelection(); setStatus('Đã sao chép'); }
  else if (action === 'duplicate') canvasEngine.duplicateSelection();
  else if (action === 'paste') canvasEngine.pasteClipboard();
  else if (action === 'front') canvasEngine.bringSelectionToFront();
  else if (action === 'back') canvasEngine.sendSelectionToBack();
  else if (action === 'lock') canvasEngine.toggleLockSelection();
  else if (action === 'edit') canvasEngine.editSelectedItem();
  else if (action === 'delete') canvasEngine.deleteSelection();
}

function applyZoom(z) {
  const actual = canvasEngine.setZoom(z);
  els.stageHolder.style.width = `${Math.round(canvasEngine.pageWidth * actual)}px`;
  els.stageHolder.style.height = `${Math.round(canvasEngine.pageHeight * actual)}px`;
  els.btnZoomReset.textContent = `${Math.round(actual * 100)}%`;
}

function centerWhiteboard() {
  const sw = els.viewport.scrollWidth;
  const sh = els.viewport.scrollHeight;
  els.viewport.scrollLeft = Math.max(0, Math.round((sw - els.viewport.clientWidth) / 2));
  els.viewport.scrollTop = Math.max(0, Math.round((sh - els.viewport.clientHeight) / 2));
}

function fitViewportZoom() {
  const availW = Math.max(320, els.viewport.clientWidth - 72);
  if (activeNotebook && activeNotebook.docType === 'whiteboard') {
    const ideal = Math.min(0.85, Math.max(0.45, availW / 1600));
    applyZoom(ideal);
    requestAnimationFrame(centerWhiteboard);
    return;
  }
  const ideal = Math.min(1.0, Math.max(0.5, availW / canvasEngine.pageWidth));
  applyZoom(ideal);
}

function updateTextDocWordCount() {
  const txt = (els.textDocEditor.innerText || '').trim();
  const words = txt ? txt.split(/\s+/).length : 0;
  setStatus(`${words} từ · Đã lưu`);
}

function htmlToMarkdown(rootEl) {
  const lines = [];
  const walk = (node) => {
    if (node.nodeType === 3) return node.textContent;
    if (node.nodeType !== 1) return '';
    const tag = node.tagName.toLowerCase();
    if (tag === 'br') return '\n';
    if (tag === 'img') return `\n![image](${node.getAttribute('src') || ''})\n`;
    if (node.classList && node.classList.contains('np-rt-check')) {
      const cb = node.querySelector('input[type="checkbox"]');
      const txt = (node.innerText || '').trim();
      return `- [${cb && cb.checked ? 'x' : ' '}] ${txt}\n`;
    }
    const inner = Array.from(node.childNodes).map(walk).join('');
    if (tag === 'h1') return `# ${inner.trim()}\n\n`;
    if (tag === 'h2') return `## ${inner.trim()}\n\n`;
    if (tag === 'h3') return `### ${inner.trim()}\n\n`;
    if (tag === 'strong' || tag === 'b') return `**${inner}**`;
    if (tag === 'em' || tag === 'i') return `*${inner}*`;
    if (tag === 's' || tag === 'strike' || tag === 'del') return `~~${inner}~~`;
    if (tag === 'blockquote') return `> ${inner.trim().replace(/\n/g, '\n> ')}\n\n`;
    if (tag === 'li') return `- ${inner.trim()}\n`;
    if (tag === 'ul' || tag === 'ol') return `${inner}\n`;
    if (tag === 'p' || tag === 'div') return inner.trim() ? `${inner.trim()}\n\n` : '';
    return inner;
  };
  lines.push(walk(rootEl));
  return lines.join('').replace(/\n{3,}/g, '\n\n').trim() + '\n';
}

function syncDockVisibility() {
  const isTextDoc = activeNotebook && activeNotebook.docType === 'textdoc';
  els.floatingDock.hidden = isTextDoc || dockCollapsed;
  for (const btn of els.toolGroup.querySelectorAll('[data-tool]')) {
    const isAct = btn.dataset.tool === canvasEngine.tool;
    btn.classList.toggle('is-active', isAct);
    btn.classList.toggle('is-dock-hidden', isAct && dockCollapsed);
  }
}

function selectTool(tool, allowToggleCollapse = false) {
  closeAllPopovers();
  if (allowToggleCollapse && tool === canvasEngine.tool) {
    dockCollapsed = !dockCollapsed;
    syncDockVisibility();
    return;
  }
  dockCollapsed = false;
  canvasEngine.setTool(tool);
  els.dockPen.hidden = tool !== 'pen';
  els.dockEraser.hidden = tool !== 'eraser';
  els.dockShape.hidden = tool !== 'shape';
  els.dockSticky.hidden = tool !== 'sticky';
  els.dockLasso.hidden = tool !== 'lasso';
  els.dockSimple.hidden = tool !== 'text' && tool !== 'hand';
  if (tool === 'text') els.simpleHint.textContent = 'Bấm vào trang để gõ chữ · Ctrl+Enter để lưu · Nhấn đúp bằng Chọn để sửa';
  else if (tool === 'hand') els.simpleHint.textContent = 'Kéo chuột để di chuyển trang · Ctrl + Cuộn để phóng to / thu nhỏ';
  if (tool === 'pen') syncPenDockUI();
  syncDockVisibility();
}

function openInlineTextEditor(item) {
  closeAllPopovers();
  els.overlay.innerHTML = '';
  const ta = document.createElement('textarea');
  ta.className = 'np-text-editor';
  ta.value = item.text || '';
  ta.style.left = `${item.x}px`;
  ta.style.top = `${item.y}px`;
  ta.style.color = item.color || (currentPage()?.paperTone === 'dark' ? '#e5e7eb' : '#1e293b');
  ta.placeholder = 'Nhập ghi chú...';
  els.overlay.append(ta);

  let committed = false;
  const commit = () => {
    if (committed) return;
    committed = true;
    ta.remove();
    canvasEngine.upsertTextItem({ ...item, text: ta.value });
  };
  ta.addEventListener('blur', commit);
  ta.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); commit(); }
    else if (e.key === 'Escape') { committed = true; ta.remove(); }
  });
  setTimeout(() => ta.focus(), 10);
}

function openInlineStickyEditor(item) {
  closeAllPopovers();
  els.overlay.innerHTML = '';
  const ta = document.createElement('textarea');
  ta.className = 'np-sticky-editor';
  ta.value = item.text || '';
  ta.style.left = `${item.x}px`;
  ta.style.top = `${item.y}px`;
  ta.style.width = `${item.w || 220}px`;
  ta.style.height = `${item.h || 220}px`;
  ta.style.background = item.bg || '#bfdbfe';
  ta.placeholder = 'Viết nội dung Note nhỏ...';
  els.overlay.append(ta);

  let committed = false;
  const commit = () => {
    if (committed) return;
    committed = true;
    ta.remove();
    canvasEngine.upsertStickyItem({ ...item, text: ta.value });
  };
  ta.addEventListener('blur', commit);
  ta.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); commit(); }
    else if (e.key === 'Escape') { committed = true; ta.remove(); }
  });
  setTimeout(() => ta.focus(), 10);
}

/* Offline PDF.js Loader & Importer */
async function loadPdfJs() {
  if (!pdfjsLibPromise) {
    pdfjsLibPromise = import('/notepad/vendor/pdf.min.mjs').then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = '/notepad/vendor/pdf.worker.min.mjs';
      return lib;
    });
  }
  return pdfjsLibPromise;
}

async function importPdfFile(file) {
  setStatus('Đang đọc PDF...');
  const pdfjsLib = await loadPdfJs();
  const buf = await file.arrayBuffer();
  const pdf = await pdfjsLib.getDocument({ data: new Uint8Array(buf) }).promise;
  const totalPages = Math.min(pdf.numPages, 60);

  const title = file.name.replace(/\.pdf$/i, '').slice(0, 80) || 'Tài liệu PDF';
  const nb = createNotebook(title, 'blank', 'white');
  nb.pageOrder = [];
  nb.pages = {};

  for (let i = 1; i <= totalPages; i++) {
    setStatus(`Đang nhập PDF ${i}/${totalPages}...`);
    const pdfPage = await pdf.getPage(i);
    const baseVp = pdfPage.getViewport({ scale: 1 });
    const renderScale = Math.min(2.0, (PAGE_WIDTH * 1.5) / baseVp.width);
    const vp = pdfPage.getViewport({ scale: renderScale });

    const tmp = document.createElement('canvas');
    tmp.width = Math.round(vp.width);
    tmp.height = Math.round(vp.height);
    const tctx = tmp.getContext('2d');
    tctx.fillStyle = '#ffffff';
    tctx.fillRect(0, 0, tmp.width, tmp.height);
    await pdfPage.render({ canvasContext: tctx, viewport: vp }).promise;

    const bgUrl = tmp.toDataURL('image/jpeg', 0.88);
    const page = createPage({ template: 'blank', paperTone: 'white', pdfBg: bgUrl });
    nb.pages[page.id] = page;
    nb.pageOrder.push(page.id);
  }

  notebooks.unshift(nb);
  await saveNotebook(nb);
  openNotebook(nb);
  setStatus(`Đã nhập ${totalPages} trang PDF`);
}

async function moveNotebookToFolder(notebookId, targetFolderId) {
  const nb = notebooks.find((x) => x.id === notebookId);
  if (!nb) return;
  const nextFid = targetFolderId || null;
  if ((nb.folderId || null) === nextFid) return;
  nb.folderId = nextFid;
  await saveNotebook(nb).catch(() => {});
  if (nextFid) {
    const fld = folders.find((f) => f.id === nextFid);
    if (fld && fld.collapsed) {
      fld.collapsed = false;
      await saveFolder(fld).catch(() => {});
    }
    setStatus(`Đã chuyển vào "${fld ? fld.name : 'thư mục'}"`);
  } else {
    setStatus('Đã đưa ra ngoài thư mục');
  }
  renderNotebookList();
}

function createNotebookRowEl(nb) {
  const row = document.createElement('div');
  row.className = 'np-nb-item' + (activeNotebook && nb.id === activeNotebook.id ? ' is-active' : '');
  row.draggable = true;
  row.dataset.nbid = nb.id;
  row.title = 'Kéo thả vào thư mục để sắp xếp';

  row.addEventListener('dragstart', (e) => {
    draggingNotebookId = nb.id;
    row.classList.add('is-dragging');
    if (e.dataTransfer) {
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', nb.id);
    }
    if (nb.folderId) els.rootDropZone.hidden = false;
  });

  row.addEventListener('dragend', () => {
    draggingNotebookId = null;
    row.classList.remove('is-dragging');
    els.rootDropZone.hidden = true;
    els.rootDropZone.classList.remove('is-drop-target');
    for (const el of els.notebookList.querySelectorAll('.is-drop-target')) el.classList.remove('is-drop-target');
  });

  const docType = nb.docType || 'notebook';
  const typeMeta = DOC_TYPE_META[docType] || DOC_TYPE_META.notebook;

  const main = document.createElement('div');
  main.className = 'np-nb-main';
  const typeBadge = document.createElement('span');
  typeBadge.className = `np-nb-type-icon is-${docType}`;
  typeBadge.title = typeMeta.label;
  typeBadge.innerHTML = typeMeta.svg;

  const meta = document.createElement('div');
  meta.className = 'np-nb-meta';
  const name = document.createElement('div');
  name.className = 'np-nb-name';
  name.textContent = nb.title || 'Không tên';
  const sub = document.createElement('div');
  sub.className = 'np-nb-sub';
  sub.textContent = docType === 'textdoc'
    ? 'Văn bản Rich-Text'
    : (docType === 'whiteboard' ? 'Bảng trắng' : `${(nb.pageOrder || []).length} trang`);
  meta.append(name, sub);
  main.append(typeBadge, meta);

  const del = document.createElement('button');
  del.type = 'button';
  del.className = 'np-mini-del';
  del.title = 'Xóa tài liệu';
  del.textContent = '×';
  del.onclick = async (e) => {
    e.stopPropagation();
    if (notebooks.length <= 1) { alert('Cần giữ lại ít nhất 1 sổ tay.'); return; }
    if (!confirm(`Xóa "${nb.title}" khỏi trình duyệt này?`)) return;
    await deleteNotebook(nb.id);
    notebooks = notebooks.filter((x) => x.id !== nb.id);
    if (activeNotebook && activeNotebook.id === nb.id) openNotebook(notebooks[0]);
    else renderNotebookList();
  };

  row.onclick = () => openNotebook(nb);
  row.append(main, del);
  return row;
}

function renderNotebookList() {
  els.notebookList.innerHTML = '';
  const folderIds = new Set(folders.map((f) => f.id));

  // 1. Folders with nested drag-and-drop notebooks
  for (const fld of folders) {
    const group = document.createElement('div');
    group.className = 'np-folder-group';

    const childrenNbs = notebooks.filter((nb) => nb.folderId === fld.id);
    const card = document.createElement('div');
    card.className = 'np-folder-card';
    card.dataset.folderid = fld.id;

    const left = document.createElement('div');
    left.className = 'np-folder-left';
    const caret = document.createElement('span');
    caret.className = 'np-folder-caret';
    caret.textContent = fld.collapsed ? '▸' : '▾';

    const iconWrap = document.createElement('span');
    iconWrap.className = 'np-folder-mini-wrap';
    iconWrap.style.setProperty('--fld-color', fld.color || '#38bdf8');
    iconWrap.innerHTML = `
      <svg class="np-folder-mini-svg" viewBox="0 0 120 96" aria-hidden="true">
        <path class="np-fld-back" d="M10 20a10 10 0 0 1 10-10h24a10 10 0 0 1 7.6 3.5l5.4 6.5H100a10 10 0 0 1 10 10v48a10 10 0 0 1-10 10H20a10 10 0 0 1-10-10V20z"/>
        <path class="np-fld-front" d="M10 34a10 10 0 0 1 10-10h80a10 10 0 0 1 10 10v44a10 10 0 0 1-10 10H20a10 10 0 0 1-10-10V34z"/>
      </svg>
      ${fld.icon && FOLDER_ICONS[fld.icon]?.svg ? `<span class="np-folder-mini-badge">${FOLDER_ICONS[fld.icon].svg}</span>` : ''}
    `;

    const fname = document.createElement('span');
    fname.className = 'np-folder-name';
    fname.textContent = fld.name || 'Thư mục';

    const count = document.createElement('span');
    count.className = 'np-folder-count';
    count.textContent = String(childrenNbs.length);

    left.append(caret, iconWrap, fname, count);

    const actions = document.createElement('div');
    actions.className = 'np-folder-actions';

    const editBtn = document.createElement('button');
    editBtn.type = 'button';
    editBtn.className = 'np-mini-del';
    editBtn.title = 'Đổi tên / màu / icon thư mục';
    editBtn.innerHTML = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 3l4 4L7 21H3v-4L17 3z"/></svg>';
    editBtn.onclick = (e) => { e.stopPropagation(); openFolderModal(fld); };

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'np-mini-del';
    delBtn.title = 'Xóa thư mục (sổ bên trong sẽ được giữ lại ở ngoài)';
    delBtn.textContent = '×';
    delBtn.onclick = async (e) => {
      e.stopPropagation();
      if (!confirm(`Xóa thư mục "${fld.name}"? Các sổ bên trong vẫn được giữ lại.`)) return;
      for (const child of childrenNbs) {
        child.folderId = null;
        await saveNotebook(child).catch(() => {});
      }
      await deleteFolder(fld.id).catch(() => {});
      folders = folders.filter((x) => x.id !== fld.id);
      renderNotebookList();
    };

    actions.append(editBtn, delBtn);
    card.append(left, actions);

    card.onclick = async () => {
      fld.collapsed = !fld.collapsed;
      await saveFolder(fld).catch(() => {});
      renderNotebookList();
    };

    // Drag-and-drop dropzone on folder card
    card.addEventListener('dragover', (e) => {
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
      card.classList.add('is-drop-target');
    });
    card.addEventListener('dragleave', () => card.classList.remove('is-drop-target'));
    card.addEventListener('drop', async (e) => {
      e.preventDefault();
      card.classList.remove('is-drop-target');
      const nbId = draggingNotebookId || (e.dataTransfer && e.dataTransfer.getData('text/plain'));
      if (nbId) await moveNotebookToFolder(nbId, fld.id);
    });

    const childList = document.createElement('div');
    childList.className = 'np-folder-children';
    childList.hidden = !!fld.collapsed;
    if (childrenNbs.length) {
      for (const nb of childrenNbs) childList.append(createNotebookRowEl(nb));
    } else {
      const empty = document.createElement('div');
      empty.className = 'np-folder-empty';
      empty.textContent = 'Kéo thả sổ tay vào đây...';
      childList.append(empty);
    }

    group.append(card, childList);
    els.notebookList.append(group);
  }

  // 2. Root-level notebooks (not inside any folder)
  const rootNbs = notebooks.filter((nb) => !nb.folderId || !folderIds.has(nb.folderId));
  for (const nb of rootNbs) els.notebookList.append(createNotebookRowEl(nb));
}

/* Goodnotes-style New / Edit Folder Modal */
function syncFolderModalPreview() {
  els.folderPreview.style.setProperty('--fld-color', folderDraft.color || '#38bdf8');
  const iconDef = FOLDER_ICONS[folderDraft.icon];
  els.folderPreviewIcon.innerHTML = iconDef && iconDef.svg ? iconDef.svg : '';
  for (const sw of els.folderColorGrid.querySelectorAll('[data-fcolor]')) {
    sw.classList.toggle('is-active', sw.dataset.fcolor.toLowerCase() === (folderDraft.color || '').toLowerCase());
  }
  for (const ib of els.folderIconGrid.querySelectorAll('[data-ficon]')) {
    ib.classList.toggle('is-active', ib.dataset.ficon === folderDraft.icon);
  }
}

function buildFolderModalPickers() {
  els.folderColorGrid.innerHTML = '';
  for (const col of FOLDER_COLORS) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'np-fld-swatch';
    b.dataset.fcolor = col;
    b.style.background = col;
    b.title = col;
    b.onclick = () => { folderDraft.color = col; syncFolderModalPreview(); };
    els.folderColorGrid.append(b);
  }
  const rainbow = document.createElement('button');
  rainbow.type = 'button';
  rainbow.className = 'np-fld-rainbow';
  rainbow.title = 'Chọn màu tùy ý';
  rainbow.onclick = (e) => {
    e.stopPropagation();
    openThemedColorPicker(rainbow, folderDraft.color || '#38bdf8', (hex) => {
      folderDraft.color = hex;
      syncFolderModalPreview();
    });
  };
  els.folderColorGrid.append(rainbow);

  els.folderIconGrid.innerHTML = '';
  for (const [key, def] of Object.entries(FOLDER_ICONS)) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'np-fld-icon-btn';
    b.dataset.ficon = key;
    b.title = def.label;
    b.innerHTML = def.svg || '<span>—</span>';
    b.onclick = () => { folderDraft.icon = key; syncFolderModalPreview(); };
    els.folderIconGrid.append(b);
  }
}

function openFolderModal(existingFolder = null) {
  closeAllPopovers();
  if (existingFolder) {
    folderDraft = { id: existingFolder.id, color: existingFolder.color || '#38bdf8', icon: existingFolder.icon || 'none' };
    els.folderModalTitle.textContent = 'Edit folder';
    els.folderNameInput.value = existingFolder.name || '';
  } else {
    folderDraft = { id: null, color: '#38bdf8', icon: 'none' };
    els.folderModalTitle.textContent = 'New folder';
    els.folderNameInput.value = '';
  }
  for (const tab of els.folderModalTabs.querySelectorAll('[data-ftab]')) {
    tab.classList.toggle('is-active', tab.dataset.ftab === 'color');
  }
  els.folderColorPanel.hidden = false;
  els.folderIconPanel.hidden = true;
  syncFolderModalPreview();
  els.folderModal.hidden = false;
  setTimeout(() => els.folderNameInput.focus(), 20);
}

function closeFolderModal() {
  els.folderModal.hidden = true;
}

async function submitFolderModal() {
  const name = els.folderNameInput.value.trim() || 'Untitled';
  if (folderDraft.id) {
    const fld = folders.find((f) => f.id === folderDraft.id);
    if (fld) {
      fld.name = name;
      fld.color = folderDraft.color;
      fld.icon = folderDraft.icon;
      await saveFolder(fld).catch(() => {});
    }
  } else {
    const created = createFolder(name, folderDraft.color, folderDraft.icon);
    folders.push(created);
    await saveFolder(created).catch(() => {});
  }
  closeFolderModal();
  renderNotebookList();
}

function renderPageList() {
  if (!activeNotebook) return;
  const order = activeNotebook.pageOrder || [];
  els.pageCountLabel.textContent = String(order.length);
  els.pageList.innerHTML = '';

  order.forEach((pid, idx) => {
    const page = hydratePage(activeNotebook.pages[pid]);
    if (!page) return;
    const tone = PAPER_TONES[page.paperTone] || PAPER_TONES.cream;
    const card = document.createElement('div');
    card.className = 'np-page-card' + (pid === activePageId ? ' is-active' : '');

    const prev = document.createElement('div');
    prev.className = 'np-page-preview';
    prev.style.background = page.pdfBg ? `url(${page.pdfBg}) center/cover no-repeat` : tone.bg;
    prev.style.color = tone.text;
    const count = page.strokes.length + page.shapes.length + page.stickies.length + page.texts.length + page.images.length;
    if (!page.pdfBg) prev.textContent = count ? `${count} mục` : 'Trống';

    const foot = document.createElement('div');
    foot.className = 'np-page-foot';
    const num = document.createElement('span');
    num.textContent = `Trang ${idx + 1}`;
    const del = document.createElement('button');
    del.type = 'button';
    del.className = 'np-mini-del';
    del.title = 'Xóa trang này';
    del.textContent = '×';
    del.onclick = (e) => {
      e.stopPropagation();
      if (order.length <= 1) { alert('Sổ cần có ít nhất 1 trang.'); return; }
      activeNotebook.pageOrder = order.filter((id) => id !== pid);
      delete activeNotebook.pages[pid];
      if (activePageId === pid) openPage(activeNotebook.pageOrder[Math.max(0, idx - 1)]);
      else renderPageList();
      scheduleSave();
    };

    foot.append(num, del);
    card.append(prev, foot);
    card.onclick = () => openPage(pid);
    els.pageList.append(card);
  });
}

function openThemedColorPicker(anchorBtn, initialHex, onPick) {
  if (typeof window.xyalliaOpenColorPicker === 'function') {
    window.xyalliaOpenColorPicker(anchorBtn, initialHex || '#111827', (hex) => {
      if (hex) onPick(hex);
    });
    return;
  }
  const fallback = document.createElement('input');
  fallback.type = 'color';
  fallback.value = (initialHex && initialHex.length === 7) ? initialHex : '#111827';
  fallback.style.position = 'fixed';
  fallback.style.opacity = '0';
  fallback.style.pointerEvents = 'none';
  document.body.append(fallback);
  fallback.addEventListener('input', () => onPick(fallback.value));
  fallback.addEventListener('change', () => fallback.remove());
  fallback.click();
}

function refreshBottomSelectChoices() {
  if (typeof window.xyalliaEnhanceChoices === 'function') {
    window.xyalliaEnhanceChoices(els.bottomHotzone);
  }
}

function openPage(pageId) {
  if (!activeNotebook || !activeNotebook.pages[pageId]) return;
  activePageId = pageId;
  const page = hydratePage(activeNotebook.pages[pageId]);
  els.selectTemplate.value = page.template || 'lined';
  els.selectTone.value = page.paperTone || 'cream';
  refreshBottomSelectChoices();
  canvasEngine.setPage(page);
  syncUndoRedo();
  renderPageList();
}

function openNotebook(nb) {
  activeNotebook = nb;
  const docType = nb.docType || 'notebook';
  const isTextDoc = docType === 'textdoc';
  const isBoard = docType === 'whiteboard';

  els.notebookTitle.value = nb.title || 'Sổ tay mới';
  renderNotebookList();

  // Switch workspace cleanly between Canvas (Notebook / Whiteboard / Quick Note) & Rich-Text Document
  els.textDocShell.hidden = !isTextDoc;
  els.viewport.hidden = isTextDoc;
  els.toolGroup.style.visibility = isTextDoc ? 'hidden' : 'visible';
  els.pagesSection.hidden = isTextDoc;
  els.selectTemplate.hidden = isTextDoc;
  const tplTrigger = els.selectTemplate.nextElementSibling;
  if (tplTrigger && tplTrigger.classList && tplTrigger.classList.contains('xy-choice-trigger')) {
    tplTrigger.hidden = isTextDoc;
  }
  els.btnCenterBoard.hidden = !isBoard;
  els.btnZoomOut.hidden = isTextDoc;
  els.btnZoomReset.hidden = isTextDoc;
  els.btnZoomIn.hidden = isTextDoc;
  els.zoomDiv.hidden = isTextDoc;
  els.btnExportPng.hidden = isTextDoc;
  els.btnStylusOnly.hidden = isTextDoc;

  if (isTextDoc) {
    els.floatingDock.hidden = true;
    const tone = nb.defaultPaperTone || 'cream';
    els.selectTone.value = tone;
    refreshBottomSelectChoices();
    els.textDocEditor.dataset.tone = tone;
    els.textDocEditor.innerHTML = nb.contentHtml || '<h1>Ghi chú mới</h1><p></p>';
    updateTextDocWordCount();
    return;
  }

  const firstId = (nb.pageOrder && nb.pageOrder[0]) || Object.keys(nb.pages || {})[0];
  openPage(firstId);
  syncDockVisibility();
  fitViewportZoom();
}

async function createAndOpenDocument(kind) {
  closeAllPopovers();
  if (kind === 'folder') { openFolderModal(null); return; }
  if (kind === 'pdf') { els.pdfFileInput.click(); return; }
  if (kind === 'image') {
    pendingNewDocFromImage = true;
    els.imageFileInput.click();
    return;
  }
  let nb;
  if (kind === 'textdoc') {
    nb = createNotebook(`Văn bản ${notebooks.length + 1}`, 'blank', els.selectTone.value || 'cream', null, 'textdoc');
  } else if (kind === 'whiteboard') {
    nb = createNotebook(`Whiteboard ${notebooks.length + 1}`, 'dot', 'white', null, 'whiteboard');
  } else if (kind === 'quicknote') {
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    nb = createNotebook(`Quick Note · ${hhmm}`, 'dot', 'cream', null, 'quicknote');
  } else {
    nb = createNotebook(`Sổ tay ${notebooks.length + 1}`, els.selectTemplate.value || 'lined', els.selectTone.value || 'cream', null, 'notebook');
  }
  notebooks.unshift(nb);
  await saveNotebook(nb);
  openNotebook(nb);
  if (kind === 'quicknote' || kind === 'whiteboard' || kind === 'notebook') {
    selectTool('pen');
  }
}

function bindUI() {
  els.btnToggleShelf.onclick = () => {
    const collapsed = els.sidebar.classList.toggle('is-collapsed');
    document.body.classList.toggle('np-shelf-collapsed', collapsed);
  };
  if (els.btnNpFileMenu && els.npFileMenu) {
    els.btnNpFileMenu.onclick = (e) => {
      e.stopPropagation();
      const willOpen = els.npFileMenu.hidden;
      closeAllPopovers();
      if (willOpen) {
        const r = els.btnNpFileMenu.getBoundingClientRect();
        const menuW = 210;
        els.npFileMenu.style.left = `${Math.max(12, Math.min(window.innerWidth - menuW - 12, r.right - menuW))}px`;
        els.npFileMenu.style.top = `${r.bottom + 8}px`;
        els.npFileMenu.hidden = false;
        els.btnNpFileMenu.setAttribute('aria-expanded', 'true');
      }
    };
    els.npFileMenu.addEventListener('click', (e) => {
      if (e.target.closest('button')) closeAllPopovers();
    });
  }

  els.notebookTitle.addEventListener('input', () => {
    if (!activeNotebook) return;
    activeNotebook.title = els.notebookTitle.value.trim() || 'Sổ tay mới';
    scheduleSave();
  });

  els.btnUndo.onclick = () => {
    const page = currentPage();
    if (page && history.undo(page)) {
      canvasEngine.setPage(page);
      syncUndoRedo();
      renderPageList();
      scheduleSave();
    }
  };

  els.btnRedo.onclick = () => {
    const page = currentPage();
    if (page && history.redo(page)) {
      canvasEngine.setPage(page);
      syncUndoRedo();
      renderPageList();
      scheduleSave();
    }
  };

  els.toolGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-tool]');
    if (btn) selectTool(btn.dataset.tool, true);
  });

  // Goodnotes +New Document Menu & Folder Modal & Root Dropzone
  els.btnNewMenu.onclick = (e) => {
    e.stopPropagation();
    const opening = els.newDocMenu.hidden;
    closeAllPopovers();
    if (opening) {
      const r = els.btnNewMenu.getBoundingClientRect();
      els.newDocMenu.style.left = `${Math.max(12, Math.min(window.innerWidth - 260, r.left))}px`;
      els.newDocMenu.style.top = `${r.bottom + 8}px`;
      els.newDocMenu.hidden = false;
    }
  };
  els.newDocMenu.addEventListener('click', (e) => {
    e.stopPropagation();
    const btn = e.target.closest('[data-new]');
    if (btn) createAndOpenDocument(btn.dataset.new);
  });

  // Auto-hide bottom-right pill proximity reveal for mouse & stylus/pen
  // Keep revealed while a custom Xyallia choice popover is open!
  els.bottomHotzone.addEventListener('pointerenter', () => els.bottomHotzone.classList.add('is-revealed'));
  els.bottomHotzone.addEventListener('pointerleave', () => {
    const choiceOpen = Boolean(document.querySelector('.xy-choice-popover:popover-open'));
    if (!choiceOpen && !els.bottomHotzone.contains(document.activeElement)) {
      els.bottomHotzone.classList.remove('is-revealed');
    }
  });
  els.btnCenterBoard.onclick = centerWhiteboard;

  // Rich-Text Document Editor & Formatting Toolbar
  els.textDocEditor.addEventListener('input', () => {
    if (!activeNotebook || activeNotebook.docType !== 'textdoc') return;
    activeNotebook.contentHtml = els.textDocEditor.innerHTML;
    updateTextDocWordCount();
    scheduleSave();
  });

  els.textDocEditor.addEventListener('change', (e) => {
    const cb = e.target.closest('input[type="checkbox"]');
    if (!cb || !activeNotebook || activeNotebook.docType !== 'textdoc') return;
    if (cb.checked) cb.setAttribute('checked', 'checked');
    else cb.removeAttribute('checked');
    const row = cb.closest('.np-rt-check');
    if (row) row.classList.toggle('is-done', cb.checked);
    activeNotebook.contentHtml = els.textDocEditor.innerHTML;
    scheduleSave();
  });

  els.textDocToolbar.addEventListener('click', (e) => {
    const rtBtn = e.target.closest('[data-rt]');
    if (rtBtn) {
      e.preventDefault();
      els.textDocEditor.focus();
      const cmd = rtBtn.dataset.rt;
      if (cmd === 'h1' || cmd === 'h2' || cmd === 'p' || cmd === 'blockquote') {
        document.execCommand('formatBlock', false, cmd);
      } else if (cmd === 'checklist') {
        document.execCommand('insertHTML', false, '<div class="np-rt-check"><input type="checkbox"><span>Mục việc cần làm</span></div><p><br></p>');
      } else {
        document.execCommand(cmd, false, null);
      }
      if (activeNotebook && activeNotebook.docType === 'textdoc') {
        activeNotebook.contentHtml = els.textDocEditor.innerHTML;
        scheduleSave();
      }
      return;
    }
    const hlBtn = e.target.closest('[data-rthl]');
    if (hlBtn) {
      e.preventDefault();
      els.textDocEditor.focus();
      document.execCommand('hiliteColor', false, hlBtn.dataset.rthl);
      if (activeNotebook && activeNotebook.docType === 'textdoc') {
        activeNotebook.contentHtml = els.textDocEditor.innerHTML;
        scheduleSave();
      }
    }
  });

  els.btnRtImage.onclick = () => els.rtImageFileInput.click();
  els.rtImageFileInput.onchange = () => {
    const file = els.rtImageFileInput.files && els.rtImageFileInput.files[0];
    els.rtImageFileInput.value = '';
    if (!file || !activeNotebook || activeNotebook.docType !== 'textdoc') return;
    const reader = new FileReader();
    reader.onload = () => {
      els.textDocEditor.focus();
      document.execCommand('insertHTML', false, `<p><img src="${reader.result}" alt="image"></p><p><br></p>`);
      activeNotebook.contentHtml = els.textDocEditor.innerHTML;
      scheduleSave();
    };
    reader.readAsDataURL(file);
  };

  els.btnExportMd.onclick = () => {
    if (!activeNotebook || activeNotebook.docType !== 'textdoc') return;
    const md = htmlToMarkdown(els.textDocEditor);
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const safeName = (activeNotebook.title || 'document').replace(/[^a-zA-Z0-9\u00C0-\u024F\u1E00-\u1EFF_-]+/g, '_');
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${safeName}.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    setStatus('Đã xuất .md');
  };

  els.btnCancelFolder.onclick = closeFolderModal;
  els.btnSaveFolder.onclick = submitFolderModal;
  els.folderModal.addEventListener('click', (e) => { if (e.target === els.folderModal) closeFolderModal(); });
  els.folderNameInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); submitFolderModal(); }
    else if (e.key === 'Escape') closeFolderModal();
  });
  els.folderModalTabs.addEventListener('click', (e) => {
    const tab = e.target.closest('[data-ftab]');
    if (!tab) return;
    for (const t of els.folderModalTabs.querySelectorAll('[data-ftab]')) t.classList.toggle('is-active', t === tab);
    els.folderColorPanel.hidden = tab.dataset.ftab !== 'color';
    els.folderIconPanel.hidden = tab.dataset.ftab !== 'icon';
  });

  els.rootDropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
    els.rootDropZone.classList.add('is-drop-target');
  });
  els.rootDropZone.addEventListener('dragleave', () => els.rootDropZone.classList.remove('is-drop-target'));
  els.rootDropZone.addEventListener('drop', async (e) => {
    e.preventDefault();
    els.rootDropZone.classList.remove('is-drop-target');
    const nbId = draggingNotebookId || (e.dataTransfer && e.dataTransfer.getData('text/plain'));
    if (nbId) await moveNotebookToFolder(nbId, null);
  });

  // Floating Pen Dock: Pen / Pencil / Highlighter / Tape + Chevron Popovers
  els.inkModeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-ink]');
    if (!btn) return;
    e.stopPropagation();
    const clickedChevron = !!e.target.closest('.np-chev');
    const mode = btn.dataset.ink;
    if (clickedChevron) {
      canvasEngine.inkMode = mode;
      syncPenDockUI();
      selectInkMode(mode, btn, true);
    } else {
      selectInkMode(mode, btn, true);
    }
  });

  els.btnDrawShape.onclick = (e) => {
    e.stopPropagation();
    toggleDrawShapeMode();
  };

  els.inkSizeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-inksize]');
    if (!btn) return;
    const cfg = canvasEngine.getActiveInkCfg();
    cfg.size = Number(btn.dataset.inksize) || cfg.size;
    syncPenDockUI();
  });

  els.btnPenDashCycle.onclick = () => {
    const cfg = canvasEngine.instrumentCfg.pen;
    const idx = DASH_ORDER.indexOf(cfg.dash || 'solid');
    cfg.dash = DASH_ORDER[(idx + 1) % DASH_ORDER.length];
    syncPenDockUI();
  };

  els.inkColorGroup.addEventListener('click', (e) => {
    const dot = e.target.closest('[data-inkcolor]');
    if (!dot) return;
    canvasEngine.getActiveInkCfg().color = dot.dataset.inkcolor;
    syncPenDockUI();
  });

  els.btnCustomColor.onclick = (e) => {
    e.stopPropagation();
    const cfg = canvasEngine.getActiveInkCfg();
    openThemedColorPicker(els.btnCustomColor, cfg.color, (hex) => {
      cfg.color = hex;
      syncPenDockUI();
    });
  };

  // Pen Settings Popover controls
  els.penNibGroup.addEventListener('click', (e) => {
    const card = e.target.closest('[data-penstyle]');
    if (!card) return;
    canvasEngine.instrumentCfg.pen.penStyle = card.dataset.penstyle;
    syncPenPopoverUI();
  });

  els.rngTipSharpness.addEventListener('input', () => {
    canvasEngine.instrumentCfg.pen.tipSharpness = Number(els.rngTipSharpness.value);
    syncPenPopoverUI();
  });

  els.rngPressureSens.addEventListener('input', () => {
    canvasEngine.instrumentCfg.pen.pressureSens = Number(els.rngPressureSens.value);
    syncPenPopoverUI();
  });

  els.rngStabilization.addEventListener('input', () => {
    canvasEngine.instrumentCfg.pen.stabilization = Number(els.rngStabilization.value);
    syncPenPopoverUI();
  });

  els.rngPenSize.addEventListener('input', () => {
    canvasEngine.instrumentCfg.pen.size = Number(els.rngPenSize.value);
    syncPenDockUI();
    syncPenPopoverUI();
  });

  els.rngPenOpacity.addEventListener('input', () => {
    canvasEngine.instrumentCfg.pen.opacity = Number(els.rngPenOpacity.value) / 100;
    syncPenPopoverUI();
  });

  els.chkHoldToShape.onchange = () => {
    canvasEngine.holdToShape = els.chkHoldToShape.checked;
  };

  // Instrument Settings Popover (Pencil / Highlighter / Tape)
  els.rngInstSize.addEventListener('input', () => {
    const mode = canvasEngine.inkMode;
    if (mode === 'pen') return;
    canvasEngine.instrumentCfg[mode].size = Number(els.rngInstSize.value);
    syncPenDockUI();
    syncInstPopoverUI(mode);
  });

  els.rngInstOpacity.addEventListener('input', () => {
    const mode = canvasEngine.inkMode;
    if (mode === 'pen') return;
    canvasEngine.instrumentCfg[mode].opacity = Number(els.rngInstOpacity.value) / 100;
    syncInstPopoverUI(mode);
  });

  // Eraser Floating Dock
  els.eraserModeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-emode]');
    if (!btn) return;
    canvasEngine.eraserMode = btn.dataset.emode;
    for (const b of els.eraserModeGroup.querySelectorAll('[data-emode]')) b.classList.toggle('is-active', b === btn);
  });

  els.eraserSizeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-esize]');
    if (!btn) return;
    canvasEngine.eraserSize = Number(btn.dataset.esize) || 24;
    for (const b of els.eraserSizeGroup.querySelectorAll('[data-esize]')) b.classList.toggle('is-active', b === btn);
  });

  els.btnClearPage.onclick = () => {
    if (confirm('Xóa toàn bộ nội dung trên trang hiện tại?')) canvasEngine.clearPage();
  };

  // Shape & Arrows Floating Dock + Stroke Settings Popover
  els.shapeTypeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-shape]');
    if (!btn) return;
    canvasEngine.shapeType = btn.dataset.shape;
    for (const b of els.shapeTypeGroup.querySelectorAll('[data-shape]')) b.classList.toggle('is-active', b === btn);
  });

  els.shapeColorGroup.addEventListener('click', (e) => {
    const dot = e.target.closest('[data-shcolor]');
    if (!dot) return;
    canvasEngine.shapeColor = dot.dataset.shcolor;
    for (const d of els.shapeColorGroup.querySelectorAll('[data-shcolor]')) d.classList.toggle('is-active', d === dot);
  });

  els.btnStrokeSettings.onclick = (e) => {
    e.stopPropagation();
    const opening = els.strokePopover.hidden;
    closeAllPopovers();
    if (opening) {
      positionPopoverUnder(els.strokePopover, els.btnStrokeSettings);
      els.strokePopover.hidden = false;
    }
  };

  els.shapeDashGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-sdash]');
    if (!btn) return;
    canvasEngine.shapeDash = btn.dataset.sdash;
    for (const b of els.shapeDashGroup.querySelectorAll('[data-sdash]')) b.classList.toggle('is-active', b === btn);
  });

  els.shapeThicknessRange.addEventListener('input', () => {
    const v = Number(els.shapeThicknessRange.value) || 3;
    canvasEngine.shapeSize = v;
    els.strokeWidthVal.textContent = `${v.toFixed(1)} px`;
    els.valShapeWidth.textContent = `${v.toFixed(1)} px`;
  });

  els.chkShapeRounded.onchange = () => { canvasEngine.shapeRounded = els.chkShapeRounded.checked; };

  els.arrowStartGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-astart]');
    if (!btn) return;
    canvasEngine.arrowStart = btn.dataset.astart;
    for (const b of els.arrowStartGroup.querySelectorAll('[data-astart]')) b.classList.toggle('is-accent', b === btn);
  });

  els.arrowEndGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-aend]');
    if (!btn) return;
    canvasEngine.arrowEnd = btn.dataset.aend;
    for (const b of els.arrowEndGroup.querySelectorAll('[data-aend]')) b.classList.toggle('is-accent', b === btn);
  });

  // Sticky Note Floating Dock
  els.stickyColorGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-scolor]');
    if (!btn) return;
    canvasEngine.stickyColor = btn.dataset.scolor;
    for (const b of els.stickyColorGroup.querySelectorAll('[data-scolor]')) b.classList.toggle('is-active', b === btn);
  });

  // Lasso Floating Dock + Filter Popover
  els.lassoModeGroup.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-lmode]');
    if (!btn) return;
    canvasEngine.lassoMode = btn.dataset.lmode;
    for (const b of els.lassoModeGroup.querySelectorAll('[data-lmode]')) b.classList.toggle('is-active', b === btn);
  });

  els.btnLassoFilter.onclick = (e) => {
    e.stopPropagation();
    const opening = els.lassoPopover.hidden;
    closeAllPopovers();
    if (opening) {
      positionPopoverUnder(els.lassoPopover, els.btnLassoFilter);
      els.lassoPopover.hidden = false;
    }
  };

  els.lassoFilterList.addEventListener('change', (e) => {
    const cb = e.target.closest('[data-lfilter]');
    if (cb) canvasEngine.lassoFilter[cb.dataset.lfilter] = cb.checked;
  });

  // Selection pill & context menu
  els.selPill.addEventListener('click', (e) => {
    e.stopPropagation();
    const btn = e.target.closest('[data-action]');
    if (btn) runSelectionAction(btn.dataset.action);
  });

  els.btnOpenCtxMenu.onclick = (e) => {
    e.stopPropagation();
    const r = els.btnOpenCtxMenu.getBoundingClientRect();
    openContextMenu(r.left, r.bottom + 6);
  };

  els.contextMenu.addEventListener('click', (e) => {
    e.stopPropagation();
    const btn = e.target.closest('[data-action]');
    if (btn && !btn.disabled) runSelectionAction(btn.dataset.action);
  });

  document.addEventListener('pointerdown', (e) => {
    if (!e.target.closest('.np-popover, .np-context-menu, .np-new-menu, .xy-color-popover, .xy-choice-popover, #btnNewMenu, #inkModeGroup, #btnStrokeSettings, #btnLassoFilter, #btnOpenCtxMenu')) {
      closeAllPopovers();
    }
  });

  // Paper Template & Tone
  els.selectTemplate.onchange = () => {
    const page = currentPage();
    if (!page) return;
    history.push(page);
    page.template = els.selectTemplate.value;
    activeNotebook.defaultTemplate = page.template;
    canvasEngine.renderStatic();
    syncUndoRedo();
    scheduleSave();
  };

  els.selectTone.onchange = () => {
    if (!activeNotebook) return;
    if (activeNotebook.docType === 'textdoc') {
      activeNotebook.defaultPaperTone = els.selectTone.value;
      els.textDocEditor.dataset.tone = els.selectTone.value;
      scheduleSave();
      return;
    }
    const page = currentPage();
    if (!page) return;
    history.push(page);
    page.paperTone = els.selectTone.value;
    activeNotebook.defaultPaperTone = page.paperTone;
    if (page.paperTone === 'dark' && canvasEngine.instrumentCfg.pen.color === '#111827') {
      canvasEngine.instrumentCfg.pen.color = '#f8fafc';
      syncPenDockUI();
    } else if (page.paperTone !== 'dark' && canvasEngine.instrumentCfg.pen.color === '#f8fafc') {
      canvasEngine.instrumentCfg.pen.color = '#111827';
      syncPenDockUI();
    }
    canvasEngine.renderStatic();
    renderPageList();
    syncUndoRedo();
    scheduleSave();
  };

  els.btnStylusOnly.onclick = () => {
    canvasEngine.stylusOnly = !canvasEngine.stylusOnly;
    els.btnStylusOnly.setAttribute('aria-pressed', String(canvasEngine.stylusOnly));
  };

  // Image & Animated GIF Insert (works both inside current canvas AND from "+New -> Image / GIF")
  els.btnInsertImage.onclick = () => { pendingNewDocFromImage = false; els.imageFileInput.click(); };
  els.imageFileInput.onchange = () => {
    const file = els.imageFileInput.files && els.imageFileInput.files[0];
    els.imageFileInput.value = '';
    const createNew = pendingNewDocFromImage;
    pendingNewDocFromImage = false;
    if (!file) return;
    const isGif = file.type === 'image/gif' || /\.gif$/i.test(file.name);
    const reader = new FileReader();
    reader.onload = async () => {
      const img = new Image();
      img.onload = async () => {
        if (createNew) {
          const title = file.name.replace(/\.[^.]+$/, '').slice(0, 60) || 'Ảnh ghi chú';
          const nb = createNotebook(title, 'blank', 'white', null, 'notebook');
          notebooks.unshift(nb);
          await saveNotebook(nb);
          openNotebook(nb);
        }
        canvasEngine.addImageItem(reader.result, img.naturalWidth, img.naturalHeight, isGif);
        selectTool('lasso');
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  };

  // Offline PDF Import
  els.btnImportPdf.onclick = () => els.pdfFileInput.click();
  els.pdfFileInput.onchange = async () => {
    const file = els.pdfFileInput.files && els.pdfFileInput.files[0];
    els.pdfFileInput.value = '';
    if (!file) return;
    try {
      await importPdfFile(file);
    } catch (err) {
      setStatus('Lỗi nhập PDF');
      alert(`Không thể đọc file PDF: ${err && err.message ? err.message : err}`);
    }
  };

  // Pages
  els.btnAddPage.onclick = () => {
    if (!activeNotebook || activeNotebook.docType === 'textdoc') return;
    const isBoard = activeNotebook.docType === 'whiteboard';
    const page = createPage({
      template: activeNotebook.defaultTemplate || (isBoard ? 'dot' : 'lined'),
      paperTone: activeNotebook.defaultPaperTone || (isBoard ? 'white' : 'cream'),
      width: isBoard ? canvasEngine.pageWidth : undefined,
      height: isBoard ? canvasEngine.pageHeight : undefined,
    });
    activeNotebook.pages[page.id] = page;
    activeNotebook.pageOrder.push(page.id);
    openPage(page.id);
    scheduleSave();
  };

  els.btnDupPage.onclick = () => {
    const cur = currentPage();
    if (!activeNotebook || !cur) return;
    const clone = createPage({
      template: cur.template,
      paperTone: cur.paperTone,
      width: cur.width,
      height: cur.height,
      pdfBg: cur.pdfBg,
      strokes: JSON.parse(JSON.stringify(cur.strokes || [])),
      shapes: JSON.parse(JSON.stringify(cur.shapes || [])),
      stickies: JSON.parse(JSON.stringify(cur.stickies || [])),
      texts: JSON.parse(JSON.stringify(cur.texts || [])),
      images: JSON.parse(JSON.stringify(cur.images || [])),
    });
    activeNotebook.pages[clone.id] = clone;
    const idx = activeNotebook.pageOrder.indexOf(cur.id);
    activeNotebook.pageOrder.splice(idx + 1, 0, clone.id);
    openPage(clone.id);
    scheduleSave();
  };

  els.btnZoomOut.onclick = () => applyZoom(canvasEngine.zoom - 0.15);
  els.btnZoomIn.onclick = () => applyZoom(canvasEngine.zoom + 0.15);
  els.btnZoomReset.onclick = () => applyZoom(1.0);

  els.viewport.addEventListener('wheel', (e) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      applyZoom(canvasEngine.zoom + (e.deltaY < 0 ? 0.1 : -0.1));
    }
  }, { passive: false });

  // Export & Import .xynote + PNG
  els.btnExportXynote.onclick = () => {
    if (!activeNotebook) return;
    const thumb = activeNotebook.docType === 'textdoc' ? '' : canvasEngine.exportThumbnail(220);
    const blob = exportXynote(activeNotebook, thumb);
    const safeName = (activeNotebook.title || 'notebook').replace(/[^a-zA-Z0-9\u00C0-\u024F\u1E00-\u1EFF_-]+/g, '_');
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${safeName}.xynote`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    setStatus('Đã xuất .xynote');
  };

  els.btnImportXynote.onclick = () => els.xynoteFileInput.click();
  els.xynoteFileInput.onchange = async () => {
    const file = els.xynoteFileInput.files && els.xynoteFileInput.files[0];
    els.xynoteFileInput.value = '';
    if (!file) return;
    try {
      const buf = await file.arrayBuffer();
      const imported = await importXynote(buf);
      notebooks.unshift(imported);
      await saveNotebook(imported);
      openNotebook(imported);
      setStatus('Đã nhập .xynote');
    } catch (err) {
      alert(err && err.message ? err.message : 'Không đọc được file .xynote.');
    }
  };

  els.btnExportPng.onclick = () => {
    if (!activeNotebook) return;
    const url = canvasEngine.exportPngDataUrl();
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(activeNotebook.title || 'page').replace(/\s+/g, '_')}.png`;
    a.click();
  };

  // Intercept Ctrl+ / Ctrl- / Ctrl0 globally in capture phase so ONLY the Notepad canvas zooms (never Chrome UI!)
  function handleZoomShortcut(action) {
    if (activeNotebook && activeNotebook.docType === 'textdoc') return;
    if (action === 'in') applyZoom(canvasEngine.zoom + 0.12);
    else if (action === 'out') applyZoom(canvasEngine.zoom - 0.12);
    else if (action === 'reset') applyZoom(1.0);
  }

  window.addEventListener('keydown', (e) => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
    const k = e.key, c = e.code;
    if (k === '+' || k === '=' || c === 'Equal' || c === 'NumpadAdd') {
      e.preventDefault();
      handleZoomShortcut('in');
    } else if (k === '-' || k === '_' || c === 'Minus' || c === 'NumpadSubtract') {
      e.preventDefault();
      handleZoomShortcut('out');
    } else if (k === '0' || c === 'Digit0' || c === 'Numpad0') {
      e.preventDefault();
      handleZoomShortcut('reset');
    }
  }, true);

  window.addEventListener('message', (e) => {
    if (e.origin !== location.origin || !e.data || typeof e.data !== 'object') return;
    if (e.data.type === 'xyallia-notepad-zoom') handleZoomShortcut(e.data.action);
  });

  // Keyboard shortcuts (ignore when typing inside inputs or Rich-Text document!)
  window.addEventListener('keydown', (e) => {
    if (e.target && (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName) || e.target.isContentEditable)) return;
    if (activeNotebook && activeNotebook.docType === 'textdoc') return;
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === 'z') {
      e.preventDefault();
      if (e.shiftKey) els.btnRedo.click(); else els.btnUndo.click();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); els.btnRedo.click(); return; }
    if ((e.ctrlKey || e.metaKey) && k === 'c' && canvasEngine.selection) { e.preventDefault(); canvasEngine.copySelection(); setStatus('Đã sao chép'); return; }
    if ((e.ctrlKey || e.metaKey) && k === 'x' && canvasEngine.selection) { e.preventDefault(); canvasEngine.cutSelection(); return; }
    if ((e.ctrlKey || e.metaKey) && k === 'v' && canvasEngine.clipboard) { e.preventDefault(); canvasEngine.pasteClipboard(); return; }
    if ((e.ctrlKey || e.metaKey) && k === 'd' && canvasEngine.selection) { e.preventDefault(); canvasEngine.duplicateSelection(); return; }
    if (e.key === 'Delete' || e.key === 'Backspace') {
      if (canvasEngine.selection) { e.preventDefault(); canvasEngine.deleteSelection(); }
      return;
    }
    if (e.code === 'Space' && !previousToolBeforeSpace) {
      e.preventDefault();
      previousToolBeforeSpace = canvasEngine.tool;
      selectTool('hand');
      return;
    }
    if (!e.ctrlKey && !e.metaKey && !e.altKey) {
      if (k === 'd') { toggleDrawShapeMode(); return; }
      const map = { l: 'lasso', p: 'pen', e: 'eraser', t: 'text', n: 'sticky', s: 'shape' };
      if (map[k]) selectTool(map[k]);
    }
  });

  window.addEventListener('keyup', (e) => {
    if (e.code === 'Space' && previousToolBeforeSpace) {
      selectTool(previousToolBeforeSpace);
      previousToolBeforeSpace = null;
    }
  });
}

async function boot() {
  // Seamless integration when embedded inside Xyallia main web shell
  if (window.self !== window.top) {
    document.body.classList.add('is-embedded');
    window.addEventListener('message', (e) => {
      if (e.origin !== location.origin || !e.data || typeof e.data !== 'object') return;
      if (e.data.type === 'xyallia-sidebar-state') {
        document.body.classList.toggle('parent-sb-collapsed', !!e.data.collapsed);
      }
    });
    document.addEventListener('pointerdown', () => {
      try { window.parent.postMessage({ type: 'xyallia-collapse-sidebar' }, location.origin); } catch (_) {}
    }, true);
    try { window.parent.postMessage({ type: 'xyallia-query-sidebar-state' }, location.origin); } catch (_) {}
  }

  buildFolderModalPickers();
  bindUI();
  try { folders = await listFolders(); } catch (_) { folders = []; }
  try { notebooks = await listNotebooks(); } catch (_) { notebooks = []; }
  if (!notebooks.length) {
    const starter = createNotebook('Ghi chú đầu tiên', 'lined', 'cream');
    notebooks = [starter];
    await saveNotebook(starter).catch(() => {});
  }
  openNotebook(notebooks[0]);
  selectTool('pen');
  syncPenDockUI();
  syncPenPopoverUI();
  fitViewportZoom();
  setStatus('Đã lưu cục bộ');
}

boot();
