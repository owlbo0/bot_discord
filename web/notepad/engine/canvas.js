/* 2-Layer 120Hz Ink & Object Canvas Engine v3
 * Realistic Fountain (calligraphic angle+velocity), Ball (uniform), Brush (expressive taper),
 * Textured Graphite Pencil (independent opacity/grain), Clean Solid Tape (no dashed line),
 * Draw Shape (D) instant snap (line/rect/ellipse/triangle/arc), Standard & Stroke Erasers,
 * Shapes/Arrows, Sticky Notes, Live Animated GIFs, PDF Backgrounds, Lasso + Canva 4-corner Resize.
 */
import {
  PAGE_WIDTH,
  PAGE_HEIGHT,
  uid,
  hydratePage,
  nextZIndex,
  minZIndex,
  computeStrokeBounds,
  ensureStrokeBounds,
  getShapeBounds,
  getTextBounds,
  getStickyBounds,
  getImageBounds,
  bboxIntersects,
  hitTestStroke,
  splitStrokeByEraser,
  hitTestShape,
  strokeInLasso,
  detectGeometricShape,
  detectDrawShape,
} from './model.js';
import { drawPaperTemplate } from './templates.js';

function applyLineDash(ctx, style, size) {
  const s = Math.max(2, size || 3);
  if (style === 'dashed') ctx.setLineDash([s * 3.2, s * 2.2]);
  else if (style === 'dotted') ctx.setLineDash([s * 0.4, s * 2.2]);
  else ctx.setLineDash([]);
}

function drawArrowhead(ctx, tipX, tipY, angle, size, style, color) {
  if (!style || style === 'none') return;
  const len = Math.max(11, size * 3.8);
  const spread = Math.PI / 6.2;
  const x1 = tipX - len * Math.cos(angle - spread);
  const y1 = tipY - len * Math.sin(angle - spread);
  const x2 = tipX - len * Math.cos(angle + spread);
  const y2 = tipY - len * Math.sin(angle + spread);

  ctx.save();
  ctx.setLineDash([]);
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = Math.max(1.8, size);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(tipX, tipY);
  ctx.lineTo(x2, y2);
  if (style === 'filled') {
    ctx.closePath();
    ctx.fill();
  } else {
    ctx.stroke();
  }
  ctx.restore();
}

export function drawShapeOnCtx(ctx, sh) {
  const x1 = sh.x1, y1 = sh.y1, x2 = sh.x2, y2 = sh.y2;
  const left = Math.min(x1, x2), top = Math.min(y1, y2);
  const w = Math.abs(x2 - x1), h = Math.abs(y2 - y1);
  const color = sh.color || '#1e293b';
  const size = sh.size || 3;

  ctx.save();
  ctx.strokeStyle = color;
  ctx.fillStyle = sh.fill || 'transparent';
  ctx.lineWidth = size;
  ctx.lineCap = 'round';
  ctx.lineJoin = sh.rounded ? 'round' : 'miter';
  if (sh.opacity != null) ctx.globalAlpha = sh.opacity;
  applyLineDash(ctx, sh.dash, size);

  if (sh.shapeType === 'line') {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    const ang = Math.atan2(y2 - y1, x2 - x1);
    drawArrowhead(ctx, x2, y2, ang, size, sh.arrowEnd, color);
    drawArrowhead(ctx, x1, y1, ang + Math.PI, size, sh.arrowStart, color);
  } else if (sh.shapeType === 'arc' && sh.cx != null && sh.cy != null) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.quadraticCurveTo(sh.cx, sh.cy, x2, y2);
    ctx.stroke();
  } else if (sh.shapeType === 'polyline' && Array.isArray(sh.points) && sh.points.length >= 2) {
    ctx.lineJoin = sh.rounded ? 'round' : 'miter';
    ctx.miterLimit = 6;
    ctx.beginPath();
    ctx.moveTo(sh.points[0][0], sh.points[0][1]);
    for (let i = 1; i < sh.points.length; i++) ctx.lineTo(sh.points[i][0], sh.points[i][1]);
    if (sh.closed) ctx.closePath();
    if (sh.closed && sh.fill && sh.fill !== 'transparent') ctx.fill();
    ctx.stroke();
  } else if (sh.shapeType === 'elbow') {
    const midX = (x1 + x2) / 2;
    const r = sh.rounded ? Math.min(14, Math.abs(midX - x1) / 2, Math.abs(y2 - y1) / 2) : 0;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    if (r > 1) {
      const dx1 = Math.sign(midX - x1);
      const dy = Math.sign(y2 - y1);
      ctx.lineTo(midX - dx1 * r, y1);
      ctx.quadraticCurveTo(midX, y1, midX, y1 + dy * r);
      ctx.lineTo(midX, y2 - dy * r);
      ctx.quadraticCurveTo(midX, y2, midX + dx1 * r, y2);
      ctx.lineTo(x2, y2);
    } else {
      ctx.lineTo(midX, y1);
      ctx.lineTo(midX, y2);
      ctx.lineTo(x2, y2);
    }
    ctx.stroke();
    drawArrowhead(ctx, x2, y2, x2 >= midX ? 0 : Math.PI, size, sh.arrowEnd, color);
    drawArrowhead(ctx, x1, y1, x1 <= midX ? Math.PI : 0, size, sh.arrowStart, color);
  } else if (sh.shapeType === 'curved') {
    const cx1 = x1 + (x2 - x1) * 0.55, cy1 = y1;
    const cx2 = x1 + (x2 - x1) * 0.45, cy2 = y2;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.bezierCurveTo(cx1, cy1, cx2, cy2, x2, y2);
    ctx.stroke();
    drawArrowhead(ctx, x2, y2, Math.atan2(y2 - cy2, x2 - cx2), size, sh.arrowEnd, color);
    drawArrowhead(ctx, x1, y1, Math.atan2(y1 - cy1, x1 - cx1), size, sh.arrowStart, color);
  } else if (sh.shapeType === 'rect' || sh.shapeType === 'roundrect') {
    const r = (sh.shapeType === 'roundrect' || sh.rounded) ? Math.min(18, w * 0.25, h * 0.25) : 0;
    ctx.beginPath();
    if (r > 0 && typeof ctx.roundRect === 'function') ctx.roundRect(left, top, w, h, r);
    else ctx.rect(left, top, w, h);
    if (sh.fill && sh.fill !== 'transparent') ctx.fill();
    ctx.stroke();
  } else if (sh.shapeType === 'ellipse') {
    ctx.beginPath();
    ctx.ellipse(left + w / 2, top + h / 2, Math.max(1, w / 2), Math.max(1, h / 2), 0, 0, Math.PI * 2);
    if (sh.fill && sh.fill !== 'transparent') ctx.fill();
    ctx.stroke();
  } else if (sh.shapeType === 'triangle') {
    ctx.beginPath();
    ctx.moveTo(left + w / 2, top);
    ctx.lineTo(left + w, top + h);
    ctx.lineTo(left, top + h);
    ctx.closePath();
    if (sh.fill && sh.fill !== 'transparent') ctx.fill();
    ctx.stroke();
  } else if (sh.shapeType === 'diamond') {
    ctx.beginPath();
    ctx.moveTo(left + w / 2, top);
    ctx.lineTo(left + w, top + h / 2);
    ctx.lineTo(left + w / 2, top + h);
    ctx.lineTo(left, top + h / 2);
    ctx.closePath();
    if (sh.fill && sh.fill !== 'transparent') ctx.fill();
    ctx.stroke();
  }

  ctx.restore();
}

function drawStickyOnCtx(ctx, st) {
  const x = st.x, y = st.y, w = st.w || 220, h = st.h || 220;
  ctx.save();
  ctx.shadowColor = 'rgba(15, 23, 42, 0.16)';
  ctx.shadowBlur = 14;
  ctx.shadowOffsetY = 5;
  ctx.fillStyle = st.bg || '#bfdbfe';
  ctx.beginPath();
  if (typeof ctx.roundRect === 'function') ctx.roundRect(x, y, w, h, 8);
  else ctx.rect(x, y, w, h);
  ctx.fill();
  ctx.restore();

  ctx.save();
  ctx.beginPath();
  ctx.rect(x + 12, y + 12, Math.max(10, w - 24), Math.max(10, h - 38));
  ctx.clip();
  ctx.fillStyle = '#1e293b';
  const fontSize = st.fontSize || 17;
  ctx.font = `500 ${fontSize}px system-ui, -apple-system, 'Segoe UI', sans-serif`;
  ctx.textBaseline = 'top';
  const maxW = Math.max(40, w - 24);
  const rawLines = String(st.text || '').split('\n');
  let drawY = y + 14;
  const lh = fontSize * 1.42;
  for (const para of rawLines) {
    const words = para.split(' ');
    let line = '';
    for (const word of words) {
      const test = line ? `${line} ${word}` : word;
      if (ctx.measureText(test).width > maxW && line) {
        ctx.fillText(line, x + 14, drawY);
        drawY += lh;
        line = word;
      } else {
        line = test;
      }
    }
    ctx.fillText(line, x + 14, drawY);
    drawY += lh;
  }
  ctx.restore();

  if (st.author) {
    ctx.save();
    ctx.fillStyle = 'rgba(30, 41, 59, 0.58)';
    ctx.font = '600 11px system-ui, -apple-system, sans-serif';
    ctx.textBaseline = 'bottom';
    ctx.fillText(st.author, x + 12, y + h - 8);
    ctx.restore();
  }
}

/* Deterministic pseudo-random for pencil grain so strokes never shimmer when re-rendered! */
function hashGrain(i, seed) {
  const v = Math.sin(i * 12.9898 + seed * 78.233) * 43758.5453;
  return v - Math.floor(v);
}

export function drawStrokeOnCtx(ctx, stroke, paperTone = 'cream') {
  const pts = stroke.points;
  if (!pts || !pts.length) return;

  ctx.save();
  ctx.lineJoin = 'round';
  ctx.strokeStyle = stroke.color || '#111827';
  ctx.fillStyle = stroke.color || '#111827';

  // 1. Clean Solid Study Tape (NO dashed center line!)
  if (stroke.tool === 'tape') {
    ctx.lineCap = 'butt';
    ctx.lineWidth = Math.max(18, (stroke.size || 6) * 4.2);
    ctx.globalAlpha = stroke.revealed ? 0.14 : (stroke.opacity ?? 0.98);
    ctx.strokeStyle = stroke.color || '#ef4444';
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) {
      const prev = pts[i - 1], curr = pts[i];
      ctx.quadraticCurveTo(prev[0], prev[1], (prev[0] + curr[0]) / 2, (prev[1] + curr[1]) / 2);
    }
    ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
    ctx.stroke();
    ctx.restore();
    return;
  }

  // 2. Highlighter (translucent flat marker under dark ink)
  if (stroke.tool === 'highlighter') {
    ctx.lineCap = 'butt';
    ctx.globalAlpha = stroke.opacity ?? 0.34;
    if (paperTone !== 'dark') ctx.globalCompositeOperation = 'multiply';
    ctx.lineWidth = (stroke.size || 10) * 2.2;
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) {
      const prev = pts[i - 1], curr = pts[i];
      ctx.quadraticCurveTo(prev[0], prev[1], (prev[0] + curr[0]) / 2, (prev[1] + curr[1]) / 2);
    }
    ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
    ctx.stroke();
    ctx.restore();
    return;
  }

  // 3. Textured Graphite Pencil (soft translucent grain + organic graphite feel!)
  if (stroke.tool === 'pencil') {
    const baseSize = Math.max(1.5, stroke.size || 3.5);
    const baseAlpha = stroke.opacity ?? 0.58;
    ctx.lineCap = 'round';
    ctx.strokeStyle = stroke.color || '#3f3f46';
    ctx.fillStyle = stroke.color || '#3f3f46';

    // Core soft graphite pass
    ctx.globalAlpha = baseAlpha * 0.55;
    ctx.lineWidth = baseSize * 0.92;
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) {
      const prev = pts[i - 1], curr = pts[i];
      ctx.quadraticCurveTo(prev[0], prev[1], (prev[0] + curr[0]) / 2, (prev[1] + curr[1]) / 2);
    }
    ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
    ctx.stroke();

    // Deterministic graphite grain speckles along stroke
    const seed = (stroke.id || '').split('').reduce((a, c) => a + c.charCodeAt(0), 7);
    const grainSpread = baseSize * 0.55;
    for (let i = 1; i < pts.length; i++) {
      const p0 = pts[i - 1], p1 = pts[i];
      const dist = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]);
      const steps = Math.max(1, Math.min(10, Math.ceil(dist / 2.6)));
      for (let s = 0; s < steps; s++) {
        const t = s / steps;
        const bx = p0[0] + (p1[0] - p0[0]) * t;
        const by = p0[1] + (p1[1] - p0[1]) * t;
        for (let g = 0; g < 3; g++) {
          const idx = i * 31 + s * 7 + g;
          const ox = (hashGrain(idx, seed) - 0.5) * 2 * grainSpread;
          const oy = (hashGrain(idx + 19, seed) - 0.5) * 2 * grainSpread;
          const r = 0.55 + hashGrain(idx + 37, seed) * Math.min(1.4, baseSize * 0.25);
          ctx.globalAlpha = baseAlpha * (0.35 + hashGrain(idx + 53, seed) * 0.6);
          ctx.fillRect(bx + ox, by + oy, r, r);
        }
      }
    }
    ctx.restore();
    return;
  }

  // 4. Pen family: Ball Pen (uniform), Fountain Pen (calligraphic thick/thin), Brush Pen (dramatic taper)
  ctx.lineCap = 'round';
  const baseSize = stroke.size || 3;
  ctx.globalAlpha = stroke.opacity ?? 1.0;
  applyLineDash(ctx, stroke.dash, baseSize);

  if (pts.length === 1) {
    ctx.beginPath();
    ctx.arc(pts[0][0], pts[0][1], baseSize * 0.55, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
    return;
  }

  // Ball Pen or dashed/dotted: strictly UNIFORM width (nét đều tăm tắp!)
  if (stroke.penStyle === 'ball' || (stroke.dash && stroke.dash !== 'solid')) {
    ctx.lineWidth = baseSize;
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) {
      const prev = pts[i - 1], curr = pts[i];
      ctx.quadraticCurveTo(prev[0], prev[1], (prev[0] + curr[0]) / 2, (prev[1] + curr[1]) / 2);
    }
    ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
    ctx.stroke();
    ctx.restore();
    return;
  }

  // Fountain Pen & Brush Pen: visible calligraphic thick/thin variation!
  const sharpness = (stroke.tipSharpness ?? 50) / 100;     // 0..1
  const sensitivity = (stroke.pressureSens ?? 50) / 100;   // 0..1
  const isBrush = stroke.penStyle === 'brush';
  const nibAngle = -Math.PI / 5; // Classic 36° fountain pen nib angle

  for (let i = 1; i < pts.length; i++) {
    const p0 = i === 1 ? pts[0] : [
      (pts[i - 2][0] + pts[i - 1][0]) / 2,
      (pts[i - 2][1] + pts[i - 1][1]) / 2,
      pts[i - 1][2] ?? 0.5,
    ];
    const p1 = pts[i - 1];
    const p2 = i === pts.length - 1 ? pts[i] : [
      (pts[i - 1][0] + pts[i][0]) / 2,
      (pts[i - 1][1] + pts[i][1]) / 2,
      pts[i][2] ?? 0.5,
    ];

    const dx = p2[0] - p0[0];
    const dy = p2[1] - p0[1];
    const angle = Math.atan2(dy, dx);
    const pressure = Math.max(0.15, Math.min(1.0, p1[2] ?? 0.5));

    // Taper smoothly at the very start & end of the stroke
    const prog = i / Math.max(1, pts.length - 1);
    const endTaper = Math.min(1, Math.min(prog * 8, (1 - prog) * 8) * 0.6 + 0.4);

    let widthFactor;
    if (isBrush) {
      // Brush Pen: dramatic expressive width variation (very thin upstrokes, lush thick downstrokes)
      const pressScale = 0.25 + pressure * (1.2 + sensitivity * 1.1);
      widthFactor = pressScale * endTaper;
    } else {
      // Fountain Pen: calligraphic ribbon — thick on downstrokes, crisp thin on up/horizontal strokes!
      const angleFactor = 0.32 + 0.68 * Math.abs(Math.sin(angle - nibAngle));
      const nibMix = (1 - sharpness * 0.65) + angleFactor * (sharpness * 0.95);
      const pressMix = (1 - sensitivity * 0.5) + pressure * (0.45 + sensitivity * 0.95);
      widthFactor = nibMix * pressMix * (0.72 + 0.28 * endTaper);
    }

    ctx.lineWidth = Math.max(0.65, baseSize * widthFactor);
    ctx.beginPath();
    ctx.moveTo(p0[0], p0[1]);
    ctx.quadraticCurveTo(p1[0], p1[1], p2[0], p2[1]);
    ctx.stroke();
  }
  ctx.restore();
}

export class NotepadCanvas {
  constructor(opts) {
    this.stageEl = opts.stageEl;
    this.staticCanvas = opts.staticCanvas;
    this.activeCanvas = opts.activeCanvas;
    this.mediaLayer = opts.mediaLayer;
    this.overlayEl = opts.overlayEl;
    this.history = opts.history;
    this.onChange = opts.onChange || (() => {});
    this.onSelectionChange = opts.onSelectionChange || (() => {});
    this.onRequestTextEdit = opts.onRequestTextEdit || (() => {});
    this.onRequestStickyEdit = opts.onRequestStickyEdit || (() => {});
    this.onContextAction = opts.onContextAction || (() => {});

    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.staticCtx = this.staticCanvas.getContext('2d');
    this.activeCtx = this.activeCanvas.getContext('2d');

    this.page = null;
    this.zoom = 1;

    // Active primary tool: lasso | pen | eraser | text | sticky | shape | hand
    this.tool = 'pen';

    // Active writing instrument inside the floating Pen Dock: pen | pencil | highlighter | tape
    this.inkMode = 'pen';
    this.drawShapeMode = false; // Draw Shape (D) toggle inside Pen Dock!

    // Independent per-instrument settings (each has its own color, thickness & opacity!)
    this.instrumentCfg = {
      pen: {
        penStyle: 'fountain', // fountain | ball | brush
        dash: 'solid',
        size: 3.2,
        color: '#111827',
        opacity: 1.0,
        tipSharpness: 60,
        pressureSens: 60,
        stabilization: 25,
      },
      pencil: {
        dash: 'solid',
        size: 4.0,
        color: '#3f3f46',
        opacity: 0.62,
      },
      highlighter: {
        dash: 'solid',
        size: 10,
        color: '#fde047',
        opacity: 0.36,
      },
      tape: {
        dash: 'solid',
        size: 7,
        color: '#ef4444',
        opacity: 0.98,
      },
    };

    this.eraserMode = 'standard'; // standard | stroke
    this.eraserSize = 24;

    this.shapeType = 'line';      // line | elbow | curved | rect | roundrect | ellipse | triangle | diamond
    this.shapeDash = 'solid';
    this.shapeSize = 3;
    this.shapeColor = '#111827';
    this.shapeRounded = true;
    this.arrowStart = 'none';
    this.arrowEnd = 'filled';

    this.stickyColor = '#bfdbfe';
    this.authorName = 'Ghi chú';

    this.lassoMode = 'freehand';
    this.lassoFilter = {
      handwriting: true,
      images: true,
      shapes: true,
      arrows: true,
      texts: true,
      tape: true,
      stickies: true,
    };

    this.stylusOnly = false;
    this.holdToShape = true;

    this.imageCache = new Map();
    this.clipboard = null;
    this.activePointerId = null;
    this.currentStroke = null;
    this.currentShape = null;
    this.holdTimer = null;
    this.snappedShapePreview = null;
    this.erasedDuringDrag = false;
    this.lassoPath = null;
    this.lassoRectStart = null;
    this.selection = null;
    this.dragState = null;
    this.panState = null;
    this._ctxClickTimer = null;
    this._lastClickTime = 0;

    this.pageWidth = PAGE_WIDTH;
    this.pageHeight = PAGE_HEIGHT;
    this._setupCanvases(PAGE_WIDTH, PAGE_HEIGHT);
    this._bindEvents();
  }

  getActiveInkCfg() {
    return this.instrumentCfg[this.inkMode] || this.instrumentCfg.pen;
  }

  _setupCanvases(w = PAGE_WIDTH, h = PAGE_HEIGHT) {
    this.pageWidth = Math.max(400, Number(w) || PAGE_WIDTH);
    this.pageHeight = Math.max(400, Number(h) || PAGE_HEIGHT);
    const nativeDpr = Math.min(window.devicePixelRatio || 1, 2);
    const maxSafeDpr = Math.sqrt(8_000_000 / (this.pageWidth * this.pageHeight));
    this.dpr = Math.max(1, Math.min(nativeDpr, maxSafeDpr));

    this.stageEl.style.width = `${this.pageWidth}px`;
    this.stageEl.style.height = `${this.pageHeight}px`;

    for (const c of [this.staticCanvas, this.activeCanvas]) {
      c.width = Math.round(this.pageWidth * this.dpr);
      c.height = Math.round(this.pageHeight * this.dpr);
      c.style.width = `${this.pageWidth}px`;
      c.style.height = `${this.pageHeight}px`;
    }
    this.staticCtx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    this.activeCtx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
  }

  setPage(page) {
    this.page = page ? hydratePage(page) : null;
    if (this.page) {
      const pw = this.page.width || PAGE_WIDTH;
      const ph = this.page.height || PAGE_HEIGHT;
      if (pw !== this.pageWidth || ph !== this.pageHeight) {
        this._setupCanvases(pw, ph);
      }
    }
    this.clearSelection();
    this.renderStatic();
    this.clearActive();
  }

  setZoom(nextZoom) {
    this.zoom = Math.max(0.25, Math.min(3.0, Number(nextZoom) || 1));
    this.stageEl.style.transform = `scale(${this.zoom})`;
    return this.zoom;
  }

  setTool(tool) {
    this.tool = tool;
    if (tool !== 'lasso') this.clearSelection();
    this.activeCanvas.dataset.tool = tool;
  }

  clearSelection() {
    this.selection = null;
    this.lassoPath = null;
    this.lassoRectStart = null;
    this.clearActive();
    this.onSelectionChange(null);
  }

  _allSelectedItems() {
    if (!this.page || !this.selection) return [];
    const out = [];
    const push = (kind, arr, set) => {
      for (const item of arr || []) if (set.has(item.id)) out.push({ kind, item });
    };
    push('stroke', this.page.strokes, this.selection.strokeIds);
    push('shape', this.page.shapes, this.selection.shapeIds);
    push('sticky', this.page.stickies, this.selection.stickyIds);
    push('text', this.page.texts, this.selection.textIds);
    push('image', this.page.images, this.selection.imageIds);
    return out;
  }

  isSelectionLocked() {
    const items = this._allSelectedItems();
    return items.length > 0 && items.every((x) => Boolean(x.item.locked));
  }

  _recomputeSelectionBbox() {
    if (!this.selection || !this.page) return;
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    const expand = (b) => {
      if (b[0] < minX) minX = b[0];
      if (b[1] < minY) minY = b[1];
      if (b[2] > maxX) maxX = b[2];
      if (b[3] > maxY) maxY = b[3];
    };
    for (const { kind, item } of this._allSelectedItems()) {
      if (kind === 'stroke') expand(ensureStrokeBounds(item));
      else if (kind === 'shape') expand(getShapeBounds(item));
      else if (kind === 'sticky') expand(getStickyBounds(item));
      else if (kind === 'text') expand(getTextBounds(item));
      else if (kind === 'image') expand(getImageBounds(item));
    }
    if (!Number.isFinite(minX)) {
      this.clearSelection();
      return;
    }
    this.selection.bbox = [minX, minY, maxX, maxY];
  }

  copySelection() {
    const items = this._allSelectedItems();
    if (!items.length) return false;
    this.clipboard = JSON.parse(JSON.stringify(items));
    return true;
  }

  cutSelection() {
    if (!this.copySelection()) return false;
    return this.deleteSelection();
  }

  pasteClipboard(offsetX = 28, offsetY = 28) {
    if (!this.page || !this.clipboard || !this.clipboard.length) return false;
    this.history.push(this.page);
    const sel = {
      strokeIds: new Set(),
      shapeIds: new Set(),
      stickyIds: new Set(),
      textIds: new Set(),
      imageIds: new Set(),
      bbox: [0, 0, 0, 0],
    };
    for (const entry of this.clipboard) {
      const clone = JSON.parse(JSON.stringify(entry.item));
      clone.locked = false;
      clone.zIndex = nextZIndex(this.page);
      if (entry.kind === 'stroke') {
        clone.id = uid('st');
        clone.points = (clone.points || []).map((p) => [p[0] + offsetX, p[1] + offsetY, p[2]]);
        clone.bbox = computeStrokeBounds(clone.points, clone.size);
        this.page.strokes.push(clone);
        sel.strokeIds.add(clone.id);
      } else if (entry.kind === 'shape') {
        clone.id = uid('sh');
        clone.x1 += offsetX; clone.y1 += offsetY; clone.x2 += offsetX; clone.y2 += offsetY;
        if (clone.cx != null) clone.cx += offsetX;
        if (clone.cy != null) clone.cy += offsetY;
        this.page.shapes.push(clone);
        sel.shapeIds.add(clone.id);
      } else if (entry.kind === 'sticky') {
        clone.id = uid('stk');
        clone.x += offsetX; clone.y += offsetY;
        this.page.stickies.push(clone);
        sel.stickyIds.add(clone.id);
      } else if (entry.kind === 'text') {
        clone.id = uid('txt');
        clone.x += offsetX; clone.y += offsetY;
        this.page.texts.push(clone);
        sel.textIds.add(clone.id);
      } else if (entry.kind === 'image') {
        clone.id = uid('img');
        clone.x += offsetX; clone.y += offsetY;
        this.page.images.push(clone);
        sel.imageIds.add(clone.id);
      }
    }
    this.selection = sel;
    this._recomputeSelectionBbox();
    this.renderStatic();
    this.renderActiveSelection();
    this.onSelectionChange(this.selection);
    this.onChange();
    return true;
  }

  duplicateSelection() {
    if (!this.copySelection()) return false;
    return this.pasteClipboard(26, 26);
  }

  bringSelectionToFront() {
    const items = this._allSelectedItems();
    if (!items.length || !this.page) return false;
    this.history.push(this.page);
    let z = nextZIndex(this.page);
    for (const { item } of items) item.zIndex = z++;
    this.renderStatic();
    this.onChange();
    return true;
  }

  sendSelectionToBack() {
    const items = this._allSelectedItems();
    if (!items.length || !this.page) return false;
    this.history.push(this.page);
    let z = minZIndex(this.page);
    for (const { item } of items) item.zIndex = z--;
    this.renderStatic();
    this.onChange();
    return true;
  }

  toggleLockSelection() {
    const items = this._allSelectedItems();
    if (!items.length || !this.page) return false;
    this.history.push(this.page);
    const nextLocked = !this.isSelectionLocked();
    for (const { item } of items) item.locked = nextLocked;
    this.renderActiveSelection();
    this.onSelectionChange(this.selection);
    this.onChange();
    return nextLocked;
  }

  editSelectedItem() {
    const items = this._allSelectedItems();
    if (items.length !== 1) return false;
    const { kind, item } = items[0];
    if (kind === 'text') { this.onRequestTextEdit(item); return true; }
    if (kind === 'sticky') { this.onRequestStickyEdit(item); return true; }
    return false;
  }

  deleteSelection() {
    if (!this.page || !this.selection) return false;
    const items = this._allSelectedItems();
    if (!items.length || items.every((x) => x.item.locked)) return false;
    this.history.push(this.page);
    const keep = (arr, set) => (arr || []).filter((it) => !set.has(it.id) || Boolean(it.locked));
    this.page.strokes = keep(this.page.strokes, this.selection.strokeIds);
    this.page.shapes = keep(this.page.shapes, this.selection.shapeIds);
    this.page.stickies = keep(this.page.stickies, this.selection.stickyIds);
    this.page.texts = keep(this.page.texts, this.selection.textIds);
    this.page.images = keep(this.page.images, this.selection.imageIds);
    this.clearSelection();
    this.renderStatic();
    this.onChange();
    return true;
  }

  clearPage() {
    if (!this.page) return;
    if (!this.page.strokes.length && !this.page.shapes.length && !this.page.stickies.length && !this.page.texts.length && !this.page.images.length) return;
    this.history.push(this.page);
    this.page.strokes = [];
    this.page.shapes = [];
    this.page.stickies = [];
    this.page.texts = [];
    this.page.images = [];
    this.clearSelection();
    this.renderStatic();
    this.onChange();
  }

  addImageItem(dataUrl, natW, natH, isGif = false) {
    if (!this.page) return;
    this.history.push(this.page);
    const maxW = 420;
    const scale = natW > maxW ? maxW / natW : 1;
    const w = Math.max(48, Math.round(natW * scale));
    const h = Math.max(48, Math.round(natH * scale));
    const item = {
      id: uid('img'),
      dataUrl,
      isGif: Boolean(isGif || dataUrl.startsWith('data:image/gif')),
      x: Math.round((this.pageWidth - w) / 2),
      y: Math.round(Math.min(this.pageHeight > 1500 ? (this.pageHeight - h) / 2 : 260, (this.pageHeight - h) / 2)),
      w,
      h,
      zIndex: nextZIndex(this.page),
      locked: false,
    };
    this.page.images.push(item);
    this.renderStatic();
    this.setTool('lasso');
    this._selectSingle('image', item);
    this.onChange();
  }

  upsertTextItem(item) {
    if (!this.page) return;
    this.history.push(this.page);
    const idx = this.page.texts.findIndex((t) => t.id === item.id);
    if (!item.text.trim()) {
      if (idx >= 0) this.page.texts.splice(idx, 1);
    } else if (idx >= 0) {
      this.page.texts[idx] = { ...this.page.texts[idx], ...item };
    } else {
      this.page.texts.push({ zIndex: nextZIndex(this.page), locked: false, ...item });
    }
    this.renderStatic();
    this.onChange();
  }

  upsertStickyItem(item) {
    if (!this.page) return;
    this.history.push(this.page);
    const idx = this.page.stickies.findIndex((s) => s.id === item.id);
    if (idx >= 0) {
      this.page.stickies[idx] = { ...this.page.stickies[idx], ...item };
    } else {
      this.page.stickies.push({
        w: 220, h: 220, bg: this.stickyColor, author: this.authorName,
        zIndex: nextZIndex(this.page), locked: false, ...item,
      });
    }
    this.renderStatic();
    this.onChange();
  }

  _selectSingle(kind, item) {
    const sel = {
      strokeIds: new Set(), shapeIds: new Set(), stickyIds: new Set(),
      textIds: new Set(), imageIds: new Set(), bbox: [0, 0, 0, 0],
    };
    if (kind === 'stroke') sel.strokeIds.add(item.id);
    else if (kind === 'shape') sel.shapeIds.add(item.id);
    else if (kind === 'sticky') sel.stickyIds.add(item.id);
    else if (kind === 'text') sel.textIds.add(item.id);
    else if (kind === 'image') sel.imageIds.add(item.id);
    this.selection = sel;
    this._recomputeSelectionBbox();
    this.renderActiveSelection();
    this.onSelectionChange(this.selection);
  }

  _getLoadedImage(dataUrl) {
    let entry = this.imageCache.get(dataUrl);
    if (entry) return entry;
    const img = new Image();
    entry = { img, loaded: false };
    this.imageCache.set(dataUrl, entry);
    img.onload = () => { entry.loaded = true; this.renderStatic(); };
    img.src = dataUrl;
    return entry;
  }

  _syncMediaLayer() {
    if (!this.mediaLayer || !this.page) return;
    const gifItems = (this.page.images || []).filter((im) => im.isGif || (im.dataUrl && im.dataUrl.startsWith('data:image/gif')));
    if (!gifItems.length) { this.mediaLayer.innerHTML = ''; return; }
    const existing = new Map();
    for (const node of Array.from(this.mediaLayer.children)) existing.set(node.dataset.id, node);
    const aliveIds = new Set();
    for (const im of gifItems) {
      aliveIds.add(im.id);
      let el = existing.get(im.id);
      if (!el) {
        el = document.createElement('img');
        el.className = 'np-gif-node';
        el.dataset.id = im.id;
        el.src = im.dataUrl;
        el.draggable = false;
        this.mediaLayer.append(el);
      }
      el.style.left = `${im.x}px`;
      el.style.top = `${im.y}px`;
      el.style.width = `${im.w}px`;
      el.style.height = `${im.h}px`;
      el.style.zIndex = String(Math.max(1, (im.zIndex || 1) + 50));
    }
    for (const [id, node] of existing.entries()) if (!aliveIds.has(id)) node.remove();
  }

  renderStatic() {
    if (!this.page) return;
    const ctx = this.staticCtx;
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    if (this.page.pdfBg) {
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, this.pageWidth, this.pageHeight);
      const cached = this._getLoadedImage(this.page.pdfBg);
      if (cached.loaded) ctx.drawImage(cached.img, 0, 0, this.pageWidth, this.pageHeight);
    } else {
      drawPaperTemplate(ctx, this.pageWidth, this.pageHeight, this.page.template, this.page.paperTone);
    }

    const drawList = [];
    for (const im of this.page.images || []) {
      const isGif = im.isGif || (im.dataUrl && im.dataUrl.startsWith('data:image/gif'));
      if (!isGif) drawList.push({ z: im.zIndex ?? 1, order: 1, kind: 'image', item: im });
    }
    for (const st of this.page.stickies || []) drawList.push({ z: st.zIndex ?? 2, order: 2, kind: 'sticky', item: st });
    for (const s of this.page.strokes || []) {
      const defOrder = s.tool === 'highlighter' ? 3 : (s.tool === 'tape' ? 6 : 4);
      drawList.push({ z: s.zIndex ?? defOrder, order: defOrder, kind: 'stroke', item: s });
    }
    for (const sh of this.page.shapes || []) drawList.push({ z: sh.zIndex ?? 4, order: 4, kind: 'shape', item: sh });
    for (const t of this.page.texts || []) drawList.push({ z: t.zIndex ?? 5, order: 5, kind: 'text', item: t });
    drawList.sort((a, b) => (a.z - b.z) || (a.order - b.order));

    for (const entry of drawList) {
      if (entry.kind === 'image') {
        const im = entry.item;
        const cached = this._getLoadedImage(im.dataUrl);
        if (cached.loaded) ctx.drawImage(cached.img, im.x, im.y, im.w, im.h);
        else { ctx.fillStyle = 'rgba(148,163,184,0.22)'; ctx.fillRect(im.x, im.y, im.w, im.h); }
      } else if (entry.kind === 'sticky') drawStickyOnCtx(ctx, entry.item);
      else if (entry.kind === 'stroke') drawStrokeOnCtx(ctx, entry.item, this.page.paperTone);
      else if (entry.kind === 'shape') drawShapeOnCtx(ctx, entry.item);
      else if (entry.kind === 'text') {
        const t = entry.item;
        ctx.save();
        ctx.fillStyle = t.color || (this.page.paperTone === 'dark' ? '#e5e7eb' : '#1e293b');
        const fontSize = t.fontSize || 22;
        ctx.font = `500 ${fontSize}px system-ui, -apple-system, 'Segoe UI', sans-serif`;
        ctx.textBaseline = 'top';
        const lines = String(t.text || '').split('\n');
        const lh = fontSize * 1.38;
        for (let i = 0; i < lines.length; i++) ctx.fillText(lines[i], t.x, t.y + i * lh);
        ctx.restore();
      }
    }

    ctx.restore();
    this._syncMediaLayer();
  }

  clearActive() {
    this.activeCtx.save();
    this.activeCtx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    this.activeCtx.clearRect(0, 0, this.pageWidth, this.pageHeight);
    this.activeCtx.restore();
  }

  renderActiveSelection() {
    this.clearActive();
    if (!this.selection) return;
    const ctx = this.activeCtx;
    const [x1, y1, x2, y2] = this.selection.bbox;
    const locked = this.isSelectionLocked();

    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.strokeStyle = locked ? '#94a3b8' : '#3b82f6';
    ctx.lineWidth = 1.8;
    if (locked) ctx.setLineDash([6, 4]);
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

    if (!locked) {
      const hs = 11;
      const corners = [[x1, y1], [x2, y1], [x1, y2], [x2, y2]];
      ctx.setLineDash([]);
      ctx.fillStyle = '#ffffff';
      ctx.strokeStyle = '#3b82f6';
      ctx.lineWidth = 2;
      for (const [cx, cy] of corners) {
        ctx.fillRect(cx - hs / 2, cy - hs / 2, hs, hs);
        ctx.strokeRect(cx - hs / 2, cy - hs / 2, hs, hs);
      }
    }
    ctx.restore();
  }

  _hitCornerHandle(x, y) {
    if (!this.selection || this.isSelectionLocked()) return null;
    const [x1, y1, x2, y2] = this.selection.bbox;
    const pad = 14 / Math.max(0.5, this.zoom);
    for (const [name, hx, hy] of [['nw', x1, y1], ['ne', x2, y1], ['sw', x1, y2], ['se', x2, y2]]) {
      if (Math.abs(x - hx) <= pad && Math.abs(y - hy) <= pad) return name;
    }
    return null;
  }

  _hitTestDirectObject(x, y) {
    if (!this.page) return null;
    const candidates = [];
    if (this.lassoFilter.images) {
      for (const im of this.page.images || []) {
        const b = getImageBounds(im);
        if (x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]) candidates.push({ z: im.zIndex ?? 1, kind: 'image', item: im });
      }
    }
    if (this.lassoFilter.stickies) {
      for (const st of this.page.stickies || []) {
        const b = getStickyBounds(st);
        if (x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]) candidates.push({ z: st.zIndex ?? 2, kind: 'sticky', item: st });
      }
    }
    if (this.lassoFilter.texts) {
      for (const t of this.page.texts || []) {
        const b = getTextBounds(t);
        if (x >= b[0] - 6 && x <= b[2] + 6 && y >= b[1] - 6 && y <= b[3] + 6) candidates.push({ z: t.zIndex ?? 5, kind: 'text', item: t });
      }
    }
    for (const sh of this.page.shapes || []) {
      const isArrow = sh.shapeType === 'line' || sh.shapeType === 'elbow' || sh.shapeType === 'curved';
      if (isArrow && !this.lassoFilter.arrows) continue;
      if (!isArrow && !this.lassoFilter.shapes) continue;
      if (hitTestShape(sh, x, y, 12)) candidates.push({ z: sh.zIndex ?? 4, kind: 'shape', item: sh });
    }
    if (this.lassoFilter.tape) {
      for (const s of this.page.strokes || []) {
        if (s.tool === 'tape' && hitTestStroke(s, x, y, 14)) candidates.push({ z: s.zIndex ?? 6, kind: 'stroke', item: s });
      }
    }
    if (!candidates.length) return null;
    candidates.sort((a, b) => b.z - a.z);
    return candidates[0];
  }

  exportThumbnail(maxW = 220) {
    const scale = maxW / this.pageWidth;
    const tmp = document.createElement('canvas');
    tmp.width = Math.round(this.pageWidth * scale);
    tmp.height = Math.round(this.pageHeight * scale);
    tmp.getContext('2d').drawImage(this.staticCanvas, 0, 0, tmp.width, tmp.height);
    return tmp.toDataURL('image/png');
  }

  exportPngDataUrl() {
    const tmp = document.createElement('canvas');
    tmp.width = this.staticCanvas.width;
    tmp.height = this.staticCanvas.height;
    const tctx = tmp.getContext('2d');
    tctx.drawImage(this.staticCanvas, 0, 0);
    if (this.mediaLayer) {
      tctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      for (const im of this.page?.images || []) {
        if (im.isGif || (im.dataUrl && im.dataUrl.startsWith('data:image/gif'))) {
          const domImg = this.mediaLayer.querySelector(`img[data-id="${im.id}"]`);
          if (domImg && domImg.complete) tctx.drawImage(domImg, im.x, im.y, im.w, im.h);
        }
      }
    }
    return tmp.toDataURL('image/png');
  }

  _toPagePoint(e) {
    const rect = this.activeCanvas.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * this.pageWidth;
    const y = ((e.clientY - rect.top) / rect.height) * this.pageHeight;
    const rawP = e.pointerType === 'pen' && e.pressure > 0 ? e.pressure : 0.55;
    return [Math.round(x * 10) / 10, Math.round(y * 10) / 10, Math.round(rawP * 100) / 100];
  }

  _clearHoldTimer() {
    if (this.holdTimer) { clearTimeout(this.holdTimer); this.holdTimer = null; }
  }

  _clearCtxClickTimer() {
    if (this._ctxClickTimer) { clearTimeout(this._ctxClickTimer); this._ctxClickTimer = null; }
  }

  _scheduleHoldShapeCheck() {
    this._clearHoldTimer();
    if (!this.holdToShape || !this.currentStroke || this.tool !== 'pen' || this.inkMode === 'tape') return;
    this.holdTimer = setTimeout(() => {
      if (!this.currentStroke) return;
      const detected = detectDrawShape(this.currentStroke.points);
      if (detected) {
        this.snappedShapePreview = {
          id: uid('sh'),
          shapeType: detected.shapeType,
          x1: detected.x1, y1: detected.y1, x2: detected.x2, y2: detected.y2,
          cx: detected.cx, cy: detected.cy,
          points: detected.points, closed: detected.closed,
          color: this.currentStroke.color,
          size: this.currentStroke.size,
          opacity: this.currentStroke.opacity,
          dash: this.currentStroke.dash || 'solid',
          rounded: false,
          arrowStart: 'none', arrowEnd: 'none',
          zIndex: nextZIndex(this.page), locked: false,
        };
        this.clearActive();
        drawShapeOnCtx(this.activeCtx, this.snappedShapePreview);
      }
    }, 460);
  }

  _bindEvents() {
    const canvas = this.activeCanvas;

    canvas.addEventListener('contextmenu', (e) => {
      if (!this.page) return;
      const pt = this._toPagePoint(e);
      if (this.selection) {
        const [x1, y1, x2, y2] = this.selection.bbox;
        if (pt[0] >= x1 && pt[0] <= x2 && pt[1] >= y1 && pt[1] <= y2) {
          e.preventDefault();
          this.onContextAction(e.clientX, e.clientY);
          return;
        }
      }
      const hit = this._hitTestDirectObject(pt[0], pt[1]);
      if (hit) {
        e.preventDefault();
        if (this.tool !== 'lasso') this.setTool('lasso');
        this._selectSingle(hit.kind, hit.item);
        this.onContextAction(e.clientX, e.clientY);
      }
    });

    canvas.addEventListener('dblclick', (e) => {
      this._clearCtxClickTimer();
      if (!this.page || this.tool !== 'lasso') return;
      const pt = this._toPagePoint(e);
      const hit = this._hitTestDirectObject(pt[0], pt[1]);
      if (hit && hit.kind === 'text') this.onRequestTextEdit(hit.item);
      else if (hit && hit.kind === 'sticky') this.onRequestStickyEdit(hit.item);
    });

    canvas.addEventListener('pointerdown', (e) => {
      if (!this.page) return;
      if (e.button === 2) return;
      if (this.stylusOnly && e.pointerType === 'touch' && this.tool !== 'hand') return;

      if (this.tool === 'hand' || e.button === 1) {
        const scroller = this.stageEl.closest('.np-canvas-viewport');
        if (!scroller) return;
        this.panState = {
          id: e.pointerId, startX: e.clientX, startY: e.clientY,
          scrollLeft: scroller.scrollLeft, scrollTop: scroller.scrollTop, scroller,
        };
        canvas.setPointerCapture(e.pointerId);
        e.preventDefault();
        return;
      }

      const pt = this._toPagePoint(e);

      if (this.tool === 'text') {
        const hitText = (this.page.texts || []).find((t) => {
          const b = getTextBounds(t);
          return pt[0] >= b[0] - 8 && pt[0] <= b[2] + 8 && pt[1] >= b[1] - 8 && pt[1] <= b[3] + 8;
        });
        this.onRequestTextEdit(hitText || { id: uid('txt'), x: pt[0], y: pt[1], text: '', color: this.instrumentCfg.pen.color, fontSize: 22 });
        return;
      }

      if (this.tool === 'sticky') {
        const hitSticky = (this.page.stickies || []).find((st) => {
          const b = getStickyBounds(st);
          return pt[0] >= b[0] && pt[0] <= b[2] && pt[1] >= b[1] && pt[1] <= b[3];
        });
        if (hitSticky) this.onRequestStickyEdit(hitSticky);
        else {
          const created = {
            id: uid('stk'),
            x: Math.max(12, Math.min(this.pageWidth - 232, Math.round(pt[0] - 110))),
            y: Math.max(12, Math.min(this.pageHeight - 232, Math.round(pt[1] - 110))),
            w: 220, h: 220, bg: this.stickyColor, text: '', author: this.authorName,
            zIndex: nextZIndex(this.page), locked: false,
          };
          this.upsertStickyItem(created);
          this.onRequestStickyEdit(created);
        }
        return;
      }

      if (this.tool === 'lasso') {
        const now = Date.now();
        const isRapidDouble = (now - this._lastClickTime) < 280;
        this._lastClickTime = now;
        if (isRapidDouble) this._clearCtxClickTimer();

        const handle = this._hitCornerHandle(pt[0], pt[1]);
        if (handle && this.selection) {
          this.history.push(this.page);
          this.dragState = {
            mode: 'resize', handle, id: e.pointerId, startX: pt[0], startY: pt[1], moved: false,
            origBbox: this.selection.bbox.slice(),
            origItems: JSON.parse(JSON.stringify(this._allSelectedItems())),
          };
          canvas.setPointerCapture(e.pointerId);
          e.preventDefault();
          return;
        }

        if (this.selection) {
          const [x1, y1, x2, y2] = this.selection.bbox;
          if (pt[0] >= x1 && pt[0] <= x2 && pt[1] >= y1 && pt[1] <= y2) {
            if (!this.isSelectionLocked()) this.history.push(this.page);
            this.dragState = {
              mode: 'move', id: e.pointerId, startX: pt[0], startY: pt[1], lastX: pt[0], lastY: pt[1],
              moved: false, clientX: e.clientX, clientY: e.clientY, isDouble: isRapidDouble,
            };
            canvas.setPointerCapture(e.pointerId);
            e.preventDefault();
            return;
          }
        }

        const hitObj = this._hitTestDirectObject(pt[0], pt[1]);
        if (hitObj) {
          if (hitObj.kind === 'stroke' && hitObj.item.tool === 'tape') {
            hitObj.item.revealed = !hitObj.item.revealed;
            this.renderStatic();
            this.onChange();
          }
          this._selectSingle(hitObj.kind, hitObj.item);
          if (!hitObj.item.locked) {
            this.history.push(this.page);
            this.dragState = {
              mode: 'move', id: e.pointerId, startX: pt[0], startY: pt[1], lastX: pt[0], lastY: pt[1],
              moved: false, clientX: e.clientX, clientY: e.clientY, isDouble: isRapidDouble,
            };
            canvas.setPointerCapture(e.pointerId);
          }
          e.preventDefault();
          return;
        }

        this.clearSelection();
        this.activePointerId = e.pointerId;
        canvas.setPointerCapture(e.pointerId);
        e.preventDefault();
        if (this.lassoMode === 'rect') this.lassoRectStart = pt;
        else this.lassoPath = [pt];
        return;
      }

      this.activePointerId = e.pointerId;
      canvas.setPointerCapture(e.pointerId);
      e.preventDefault();

      if (this.tool === 'eraser') {
        this.erasedDuringDrag = false;
        this._eraseAt(pt[0], pt[1]);
        this._drawEraserRing(pt[0], pt[1]);
        return;
      }

      if (this.tool === 'shape') {
        this.currentShape = {
          id: uid('sh'),
          shapeType: this.shapeType,
          x1: pt[0], y1: pt[1], x2: pt[0], y2: pt[1],
          color: this.shapeColor,
          size: this.shapeSize,
          dash: this.shapeDash,
          rounded: this.shapeRounded,
          arrowStart: this.arrowStart,
          arrowEnd: this.arrowEnd,
          zIndex: nextZIndex(this.page),
          locked: false,
        };
        this.clearActive();
        return;
      }

      // Writing tools (Pen / Pencil / Highlighter / Tape)
      const cfg = this.getActiveInkCfg();
      this.snappedShapePreview = null;
      this.currentStroke = {
        id: uid('st'),
        tool: this.inkMode, // pen | pencil | highlighter | tape
        penStyle: this.inkMode === 'pen' ? cfg.penStyle : this.inkMode,
        dash: cfg.dash || 'solid',
        color: cfg.color,
        size: cfg.size,
        opacity: cfg.opacity,
        tipSharpness: cfg.tipSharpness ?? 60,
        pressureSens: cfg.pressureSens ?? 60,
        zIndex: nextZIndex(this.page),
        locked: false,
        points: [pt],
      };
      this.clearActive();
      drawStrokeOnCtx(this.activeCtx, this.currentStroke, this.page.paperTone);
      this._scheduleHoldShapeCheck();
    });

    canvas.addEventListener('pointermove', (e) => {
      if (this.panState && e.pointerId === this.panState.id) {
        this.panState.scroller.scrollLeft = this.panState.scrollLeft - (e.clientX - this.panState.startX);
        this.panState.scroller.scrollTop = this.panState.scrollTop - (e.clientY - this.panState.startY);
        return;
      }

      if (this.dragState && e.pointerId === this.dragState.id) {
        const pt = this._toPagePoint(e);
        if (this.dragState.mode === 'move') {
          if (this.isSelectionLocked()) return;
          const dx = pt[0] - this.dragState.lastX;
          const dy = pt[1] - this.dragState.lastY;
          if (Math.hypot(pt[0] - this.dragState.startX, pt[1] - this.dragState.startY) > 3) this.dragState.moved = true;
          this.dragState.lastX = pt[0]; this.dragState.lastY = pt[1];
          this._translateSelection(dx, dy);
          this.renderStatic();
          this.renderActiveSelection();
          this.onSelectionChange(this.selection);
        } else if (this.dragState.mode === 'resize') {
          this.dragState.moved = true;
          this._applyResizeDrag(pt[0], pt[1]);
          this.renderStatic();
          this.renderActiveSelection();
          this.onSelectionChange(this.selection);
        }
        return;
      }

      if (this.activePointerId === null && this.tool === 'lasso' && this.selection) {
        const pt = this._toPagePoint(e);
        const h = this._hitCornerHandle(pt[0], pt[1]);
        if (h === 'nw' || h === 'se') canvas.style.cursor = 'nwse-resize';
        else if (h === 'ne' || h === 'sw') canvas.style.cursor = 'nesw-resize';
        else canvas.style.cursor = '';
      }

      if (this.activePointerId !== e.pointerId || !this.page) return;
      const events = typeof e.getCoalescedEvents === 'function' ? e.getCoalescedEvents() : [e];
      const list = events.length ? events : [e];

      if (this.tool === 'eraser') {
        let lastPt = null;
        for (const ev of list) { lastPt = this._toPagePoint(ev); this._eraseAt(lastPt[0], lastPt[1]); }
        if (lastPt) this._drawEraserRing(lastPt[0], lastPt[1]);
        return;
      }

      if (this.tool === 'lasso') {
        const pt = this._toPagePoint(e);
        if (this.lassoMode === 'rect' && this.lassoRectStart) this._drawLassoRect(this.lassoRectStart, pt);
        else if (this.lassoPath) { this.lassoPath.push(pt); this._drawLassoPath(); }
        return;
      }

      if (this.tool === 'shape' && this.currentShape) {
        const pt = this._toPagePoint(e);
        this.currentShape.x2 = pt[0]; this.currentShape.y2 = pt[1];
        this.clearActive();
        drawShapeOnCtx(this.activeCtx, this.currentShape);
        return;
      }

      if (!this.currentStroke) return;
      const stab = (this.instrumentCfg.pen.stabilization || 0) / 100;
      const smoothAlpha = this.inkMode === 'pen' ? (1 - stab * 0.72) : 0.88;
      let moved = false;

      for (const ev of list) {
        const rawPt = this._toPagePoint(ev);
        const prev = this.currentStroke.points[this.currentStroke.points.length - 1];
        const dist = Math.hypot(rawPt[0] - prev[0], rawPt[1] - prev[1]);
        if (dist >= 1.2) {
          const sx = prev[0] + (rawPt[0] - prev[0]) * smoothAlpha;
          const sy = prev[1] + (rawPt[1] - prev[1]) * smoothAlpha;
          let pVal = rawPt[2];
          if (ev.pointerType !== 'pen') {
            // Velocity-driven pressure simulation for mouse (slower = heavier, faster = lighter)
            const targetP = Math.max(0.18, Math.min(0.95, 0.92 - dist * 0.024));
            pVal = prev[2] + (targetP - prev[2]) * 0.45;
          }
          this.currentStroke.points.push([
            Math.round(sx * 10) / 10,
            Math.round(sy * 10) / 10,
            Math.round(pVal * 100) / 100,
          ]);
          moved = true;
        }
      }
      if (moved) {
        this.snappedShapePreview = null;
        this.clearActive();
        drawStrokeOnCtx(this.activeCtx, this.currentStroke, this.page.paperTone);
        this._scheduleHoldShapeCheck();
      }
    });

    const finishPointer = (e) => {
      if (this.panState && e.pointerId === this.panState.id) { this.panState = null; return; }
      if (this.dragState && e.pointerId === this.dragState.id) {
        const ds = this.dragState;
        this.dragState = null;
        this._clearCtxClickTimer();
        if (ds.moved) this.onChange();
        return;
      }
      if (this.activePointerId !== e.pointerId) return;
      this.activePointerId = null;
      this._clearHoldTimer();

      if (this.tool === 'eraser') {
        this.clearActive();
        if (this.erasedDuringDrag) this.onChange();
        this.erasedDuringDrag = false;
        return;
      }

      if (this.tool === 'lasso') { this._finalizeLasso(this._toPagePoint(e)); return; }

      if (this.tool === 'shape' && this.currentShape) {
        const sh = this.currentShape;
        this.currentShape = null;
        this.clearActive();
        if (Math.hypot(sh.x2 - sh.x1, sh.y2 - sh.y1) >= 6) {
          this.history.push(this.page);
          this.page.shapes.push(sh);
          this.renderStatic();
          this.onChange();
        }
        return;
      }

      if (!this.currentStroke || !this.page) return;
      this.history.push(this.page);

      // Draw Shape (D) mode: immediately snaps freehand stroke into crisp line/rect/ellipse/polyline/arc!
      let finalShape = this.snappedShapePreview;
      if (!finalShape && this.drawShapeMode && this.inkMode !== 'tape') {
        const detected = detectDrawShape(this.currentStroke.points);
        if (detected) {
          finalShape = {
            id: uid('sh'),
            shapeType: detected.shapeType,
            x1: detected.x1, y1: detected.y1, x2: detected.x2, y2: detected.y2,
            cx: detected.cx, cy: detected.cy,
            points: detected.points, closed: detected.closed,
            color: this.currentStroke.color,
            size: this.currentStroke.size,
            opacity: this.currentStroke.opacity,
            dash: this.currentStroke.dash || 'solid',
            rounded: false,
            arrowStart: 'none', arrowEnd: 'none',
            zIndex: nextZIndex(this.page), locked: false,
          };
        }
      }

      if (finalShape) {
        this.page.shapes.push(finalShape);
      } else {
        const st = this.currentStroke;
        st.bbox = computeStrokeBounds(st.points, st.size);
        this.page.strokes.push(st);
      }
      this.currentStroke = null;
      this.snappedShapePreview = null;
      this.clearActive();
      this.renderStatic();
      this.onChange();
    };

    canvas.addEventListener('pointerup', finishPointer);
    canvas.addEventListener('pointercancel', finishPointer);
  }

  _drawEraserRing(x, y) {
    this.clearActive();
    const ctx = this.activeCtx;
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.beginPath();
    ctx.arc(x, y, this.eraserSize / 2, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(249, 115, 22, 0.14)';
    ctx.strokeStyle = '#f97316';
    ctx.lineWidth = 1.5;
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  _eraseAt(x, y) {
    if (!this.page) return;
    const radius = Math.max(6, this.eraserSize / 2);
    let anyChanged = false;

    if (this.eraserMode === 'standard') {
      const nextStrokes = [];
      for (const s of this.page.strokes || []) {
        if (s.locked) { nextStrokes.push(s); continue; }
        const res = splitStrokeByEraser(s, x, y, radius);
        if (res.changed) anyChanged = true;
        for (const piece of res.pieces) nextStrokes.push(piece);
      }
      if (anyChanged) {
        if (!this.erasedDuringDrag) { this.history.push(this.page); this.erasedDuringDrag = true; }
        this.page.strokes = nextStrokes;
        this.renderStatic();
      }
      return;
    }

    const keepStrokes = [];
    for (const s of this.page.strokes || []) {
      if (!s.locked && hitTestStroke(s, x, y, radius)) anyChanged = true;
      else keepStrokes.push(s);
    }
    const keepShapes = [];
    for (const sh of this.page.shapes || []) {
      if (!sh.locked && hitTestShape(sh, x, y, radius)) anyChanged = true;
      else keepShapes.push(sh);
    }
    if (anyChanged) {
      if (!this.erasedDuringDrag) { this.history.push(this.page); this.erasedDuringDrag = true; }
      this.page.strokes = keepStrokes;
      this.page.shapes = keepShapes;
      this.renderStatic();
    }
  }

  _drawLassoPath() {
    this.clearActive();
    if (!this.lassoPath || this.lassoPath.length < 2) return;
    const ctx = this.activeCtx;
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.strokeStyle = '#3b82f6';
    ctx.fillStyle = 'rgba(59, 130, 246, 0.08)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(this.lassoPath[0][0], this.lassoPath[0][1]);
    for (let i = 1; i < this.lassoPath.length; i++) ctx.lineTo(this.lassoPath[i][0], this.lassoPath[i][1]);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  _drawLassoRect(start, end) {
    this.clearActive();
    const ctx = this.activeCtx;
    const x = Math.min(start[0], end[0]), y = Math.min(start[1], end[1]);
    const w = Math.abs(end[0] - start[0]), h = Math.abs(end[1] - start[1]);
    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.strokeStyle = '#3b82f6';
    ctx.fillStyle = 'rgba(59, 130, 246, 0.08)';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 4]);
    ctx.fillRect(x, y, w, h);
    ctx.strokeRect(x, y, w, h);
    ctx.restore();
  }

  _finalizeLasso(endPt) {
    const rectMode = this.lassoMode === 'rect' && Boolean(this.lassoRectStart);
    let poly = this.lassoPath;
    let polyBbox = null;

    if (rectMode) {
      const s = this.lassoRectStart;
      polyBbox = [Math.min(s[0], endPt[0]), Math.min(s[1], endPt[1]), Math.max(s[0], endPt[0]), Math.max(s[1], endPt[1])];
      poly = [[polyBbox[0], polyBbox[1]], [polyBbox[2], polyBbox[1]], [polyBbox[2], polyBbox[3]], [polyBbox[0], polyBbox[3]]];
    } else if (poly && poly.length >= 4) {
      polyBbox = computeStrokeBounds(poly, 2);
    }

    this.lassoPath = null;
    this.lassoRectStart = null;
    if (!polyBbox || (polyBbox[2] - polyBbox[0] < 6 && polyBbox[3] - polyBbox[1] < 6) || !this.page) {
      this.clearActive();
      return;
    }

    const sel = {
      strokeIds: new Set(), shapeIds: new Set(), stickyIds: new Set(),
      textIds: new Set(), imageIds: new Set(), bbox: [0, 0, 0, 0],
    };

    for (const s of this.page.strokes || []) {
      const isTape = s.tool === 'tape';
      if (isTape && !this.lassoFilter.tape) continue;
      if (!isTape && !this.lassoFilter.handwriting) continue;
      if (strokeInLasso(s, poly, polyBbox, rectMode)) sel.strokeIds.add(s.id);
    }
    for (const sh of this.page.shapes || []) {
      const isArrow = sh.shapeType === 'line' || sh.shapeType === 'elbow' || sh.shapeType === 'curved';
      if (isArrow && !this.lassoFilter.arrows) continue;
      if (!isArrow && !this.lassoFilter.shapes) continue;
      if (bboxIntersects(getShapeBounds(sh), polyBbox)) sel.shapeIds.add(sh.id);
    }
    if (this.lassoFilter.stickies) {
      for (const st of this.page.stickies || []) if (bboxIntersects(getStickyBounds(st), polyBbox)) sel.stickyIds.add(st.id);
    }
    if (this.lassoFilter.texts) {
      for (const t of this.page.texts || []) if (bboxIntersects(getTextBounds(t), polyBbox)) sel.textIds.add(t.id);
    }
    if (this.lassoFilter.images) {
      for (const im of this.page.images || []) if (bboxIntersects(getImageBounds(im), polyBbox)) sel.imageIds.add(im.id);
    }

    const total = sel.strokeIds.size + sel.shapeIds.size + sel.stickyIds.size + sel.textIds.size + sel.imageIds.size;
    if (!total) { this.clearSelection(); return; }
    this.selection = sel;
    this._recomputeSelectionBbox();
    this.renderActiveSelection();
    this.onSelectionChange(this.selection);
  }

  _translateSelection(dx, dy) {
    if (!this.selection || !this.page) return;
    for (const { kind, item } of this._allSelectedItems()) {
      if (item.locked) continue;
      if (kind === 'stroke') {
        for (let i = 0; i < item.points.length; i++) {
          item.points[i][0] = Math.round((item.points[i][0] + dx) * 10) / 10;
          item.points[i][1] = Math.round((item.points[i][1] + dy) * 10) / 10;
        }
        if (item.bbox) item.bbox = [item.bbox[0] + dx, item.bbox[1] + dy, item.bbox[2] + dx, item.bbox[3] + dy];
      } else if (kind === 'shape') {
        item.x1 += dx; item.y1 += dy; item.x2 += dx; item.y2 += dy;
        if (item.cx != null) item.cx += dx;
        if (item.cy != null) item.cy += dy;
        if (Array.isArray(item.points)) {
          for (let i = 0; i < item.points.length; i++) {
            item.points[i][0] = Math.round((item.points[i][0] + dx) * 10) / 10;
            item.points[i][1] = Math.round((item.points[i][1] + dy) * 10) / 10;
          }
        }
      } else {
        item.x += dx; item.y += dy;
      }
    }
    this._recomputeSelectionBbox();
  }

  _applyResizeDrag(px, py) {
    const ds = this.dragState;
    if (!ds || !this.selection) return;
    const [ox1, oy1, ox2, oy2] = ds.origBbox;
    const origW = Math.max(16, ox2 - ox1);
    const origH = Math.max(16, oy2 - oy1);

    let nx1 = ox1, ny1 = oy1, nx2 = ox2, ny2 = oy2;
    if (ds.handle.includes('w')) nx1 = Math.min(ox2 - 24, px);
    if (ds.handle.includes('e')) nx2 = Math.max(ox1 + 24, px);
    if (ds.handle.includes('n')) ny1 = Math.min(oy2 - 24, py);
    if (ds.handle.includes('s')) ny2 = Math.max(oy1 + 24, py);

    const isSingleImage = ds.origItems.length === 1 && ds.origItems[0].kind === 'image';
    if (isSingleImage) {
      const sx = (nx2 - nx1) / origW, sy = (ny2 - ny1) / origH;
      const s = Math.max(0.15, (sx + sy) / 2);
      const targetW = origW * s, targetH = origH * s;
      if (ds.handle.includes('w')) nx1 = ox2 - targetW; else nx2 = ox1 + targetW;
      if (ds.handle.includes('n')) ny1 = oy2 - targetH; else ny2 = oy1 + targetH;
    }

    const scaleX = (nx2 - nx1) / origW, scaleY = (ny2 - ny1) / origH;
    const mapX = (x) => Math.round((nx1 + (x - ox1) * scaleX) * 10) / 10;
    const mapY = (y) => Math.round((ny1 + (y - oy1) * scaleY) * 10) / 10;

    const byKey = new Map();
    for (const entry of ds.origItems) byKey.set(`${entry.kind}:${entry.item.id}`, entry.item);

    for (const { kind, item } of this._allSelectedItems()) {
      if (item.locked) continue;
      const orig = byKey.get(`${kind}:${item.id}`);
      if (!orig) continue;
      if (kind === 'stroke') {
        item.points = orig.points.map((p) => [mapX(p[0]), mapY(p[1]), p[2]]);
        item.bbox = computeStrokeBounds(item.points, item.size || 3);
      } else if (kind === 'shape') {
        item.x1 = mapX(orig.x1); item.y1 = mapY(orig.y1);
        item.x2 = mapX(orig.x2); item.y2 = mapY(orig.y2);
        if (orig.cx != null) item.cx = mapX(orig.cx);
        if (orig.cy != null) item.cy = mapY(orig.cy);
        if (Array.isArray(orig.points)) {
          item.points = orig.points.map((p) => [mapX(p[0]), mapY(p[1])]);
        }
      } else if (kind === 'image' || kind === 'sticky') {
        item.x = mapX(orig.x); item.y = mapY(orig.y);
        item.w = Math.max(36, Math.round((orig.w || 200) * scaleX));
        item.h = Math.max(36, Math.round((orig.h || 200) * scaleY));
      } else if (kind === 'text') {
        item.x = mapX(orig.x); item.y = mapY(orig.y);
        item.fontSize = Math.max(11, Math.min(96, Math.round((orig.fontSize || 22) * ((scaleX + scaleY) / 2))));
      }
    }
    this.selection.bbox = [nx1, ny1, nx2, ny2];
  }
}
