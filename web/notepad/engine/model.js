/* Canonical Document Model, Geometry, Partial Eraser & Undo/Redo Stack */
export const SCHEMA_VERSION = 3;
export const PAGE_WIDTH = 960;
export const PAGE_HEIGHT = 1358; // Crisp A4 aspect ratio (1 : 1.414)
export const WHITEBOARD_WIDTH = 2800;
export const WHITEBOARD_HEIGHT = 2000; // Expansive Whiteboard workspace (~4.3x A4)

export function uid(prefix = 'id') {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `${prefix}_${crypto.randomUUID().replace(/-/g, '').slice(0, 12)}`;
  }
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

export function createPage(opts = {}) {
  return {
    id: opts.id || uid('p'),
    template: opts.template || 'lined',
    paperTone: opts.paperTone || 'cream',
    width: opts.width || PAGE_WIDTH,
    height: opts.height || PAGE_HEIGHT,
    pdfBg: opts.pdfBg || '', // Optional rendered PDF page dataUrl
    strokes: Array.isArray(opts.strokes) ? opts.strokes : [],
    shapes: Array.isArray(opts.shapes) ? opts.shapes : [],
    stickies: Array.isArray(opts.stickies) ? opts.stickies : [],
    texts: Array.isArray(opts.texts) ? opts.texts : [],
    images: Array.isArray(opts.images) ? opts.images : [],
    updatedAt: Date.now(),
  };
}

export function hydratePage(page) {
  if (!page.strokes) page.strokes = [];
  if (!page.shapes) page.shapes = [];
  if (!page.stickies) page.stickies = [];
  if (!page.texts) page.texts = [];
  if (!page.images) page.images = [];
  if (typeof page.pdfBg !== 'string') page.pdfBg = '';
  return page;
}

export function createFolder(name = 'Thư mục mới', color = '#38bdf8', icon = 'none') {
  const now = Date.now();
  return {
    id: uid('fld'),
    name: String(name || 'Thư mục mới').trim().slice(0, 60) || 'Thư mục mới',
    color: color || '#38bdf8',
    icon: icon || 'none',
    collapsed: false,
    createdAt: now,
    updatedAt: now,
  };
}

export function createNotebook(title = 'Sổ tay mới', template = 'lined', paperTone = 'cream', folderId = null, docType = 'notebook') {
  const isBoard = docType === 'whiteboard';
  const pageOpts = isBoard
    ? { template: template || 'dot', paperTone: paperTone || 'white', width: WHITEBOARD_WIDTH, height: WHITEBOARD_HEIGHT }
    : { template, paperTone };
  const firstPage = createPage(pageOpts);
  const now = Date.now();
  return {
    id: uid('nb'),
    schemaVersion: SCHEMA_VERSION,
    docType: docType || 'notebook', // notebook | textdoc | whiteboard | quicknote
    title: String(title || 'Sổ tay mới').trim().slice(0, 80),
    folderId: folderId || null,
    defaultTemplate: pageOpts.template,
    defaultPaperTone: pageOpts.paperTone,
    contentHtml: docType === 'textdoc' ? '<h1>Ghi chú mới</h1><p>Bắt đầu soạn thảo văn bản của bạn tại đây...</p>' : '',
    pageOrder: [firstPage.id],
    pages: { [firstPage.id]: firstPage },
    createdAt: now,
    updatedAt: now,
  };
}

export function nextZIndex(page) {
  let maxZ = 0;
  for (const list of [page.strokes, page.shapes, page.stickies, page.texts, page.images]) {
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (item && Number.isFinite(item.zIndex) && item.zIndex > maxZ) maxZ = item.zIndex;
    }
  }
  return maxZ + 1;
}

export function minZIndex(page) {
  let minZ = 1;
  for (const list of [page.strokes, page.shapes, page.stickies, page.texts, page.images]) {
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      if (item && Number.isFinite(item.zIndex) && item.zIndex < minZ) minZ = item.zIndex;
    }
  }
  return minZ - 1;
}

export function computeStrokeBounds(points, size = 3) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (let i = 0; i < points.length; i++) {
    const p = points[i];
    if (p[0] < minX) minX = p[0];
    if (p[1] < minY) minY = p[1];
    if (p[0] > maxX) maxX = p[0];
    if (p[1] > maxY) maxY = p[1];
  }
  const pad = Math.max(4, size);
  return [minX - pad, minY - pad, maxX + pad, maxY + pad];
}

export function ensureStrokeBounds(stroke) {
  if (!stroke.bbox || stroke.bbox.length !== 4) {
    stroke.bbox = computeStrokeBounds(stroke.points || [], stroke.size || 3);
  }
  return stroke.bbox;
}

export function getShapeBounds(sh) {
  const pad = Math.max(6, (sh.size || 3) * 2);
  if (sh.shapeType === 'polyline' && Array.isArray(sh.points) && sh.points.length) {
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    for (const p of sh.points) {
      if (p[0] < minX) minX = p[0];
      if (p[1] < minY) minY = p[1];
      if (p[0] > maxX) maxX = p[0];
      if (p[1] > maxY) maxY = p[1];
    }
    return [minX - pad, minY - pad, maxX + pad, maxY + pad];
  }
  let x1 = Math.min(sh.x1, sh.x2);
  let y1 = Math.min(sh.y1, sh.y2);
  let x2 = Math.max(sh.x1, sh.x2);
  let y2 = Math.max(sh.y1, sh.y2);
  if (sh.shapeType === 'arc' && sh.cx != null && sh.cy != null) {
    const midX = 0.25 * sh.x1 + 0.5 * sh.cx + 0.25 * sh.x2;
    const midY = 0.25 * sh.y1 + 0.5 * sh.cy + 0.25 * sh.y2;
    x1 = Math.min(x1, midX); x2 = Math.max(x2, midX);
    y1 = Math.min(y1, midY); y2 = Math.max(y2, midY);
  }
  return [x1 - pad, y1 - pad, x2 + pad, y2 + pad];
}

export function getTextBounds(t) {
  const fontSize = t.fontSize || 22;
  const lines = String(t.text || '').split('\n');
  const maxChars = Math.max(4, ...lines.map((l) => l.length));
  const w = t.w || Math.max(120, Math.round(maxChars * fontSize * 0.58));
  const h = t.h || Math.max(36, Math.round(lines.length * fontSize * 1.42));
  return [t.x, t.y, t.x + w, t.y + h];
}

export function getStickyBounds(st) {
  return [st.x, st.y, st.x + (st.w || 220), st.y + (st.h || 220)];
}

export function getImageBounds(im) {
  return [im.x, im.y, im.x + (im.w || 200), im.y + (im.h || 200)];
}

export function bboxIntersects(a, b) {
  return !(a[2] < b[0] || a[0] > b[2] || a[3] < b[1] || a[1] > b[3]);
}

export function distToSegmentSq(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const lenSq = dx * dx + dy * dy;
  if (lenSq === 0) {
    const ex = px - x1, ey = py - y1;
    return ex * ex + ey * ey;
  }
  let t = ((px - x1) * dx + (py - y1) * dy) / lenSq;
  if (t < 0) t = 0;
  else if (t > 1) t = 1;
  const cx = x1 + t * dx;
  const cy = y1 + t * dy;
  const ex = px - cx, ey = py - cy;
  return ex * ex + ey * ey;
}

export function hitTestStroke(stroke, x, y, radius = 12) {
  const b = ensureStrokeBounds(stroke);
  if (x < b[0] - radius || x > b[2] + radius || y < b[1] - radius || y > b[3] + radius) {
    return false;
  }
  const pts = stroke.points || [];
  if (!pts.length) return false;
  const thr = radius + (stroke.size || 3) * 0.6;
  const thrSq = thr * thr;
  if (pts.length === 1) {
    const dx = x - pts[0][0], dy = y - pts[0][1];
    return dx * dx + dy * dy <= thrSq;
  }
  for (let i = 1; i < pts.length; i++) {
    if (distToSegmentSq(x, y, pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]) <= thrSq) {
      return true;
    }
  }
  return false;
}

/* Standard Eraser: splits a stroke where the circular eraser touches, returning remaining fragments */
export function splitStrokeByEraser(stroke, ex, ey, radius) {
  const b = ensureStrokeBounds(stroke);
  if (ex < b[0] - radius || ex > b[2] + radius || ey < b[1] - radius || ey > b[3] + radius) {
    return { changed: false, pieces: [stroke] };
  }
  const pts = stroke.points || [];
  if (!pts.length) return { changed: false, pieces: [] };
  const thr = radius + (stroke.size || 3) * 0.45;
  const thrSq = thr * thr;

  // Subdivide long segments slightly so erasing the middle of a straight line works smoothly
  const dense = [];
  for (let i = 0; i < pts.length; i++) {
    if (i > 0) {
      const prev = pts[i - 1];
      const curr = pts[i];
      const d = Math.hypot(curr[0] - prev[0], curr[1] - prev[1]);
      if (d > Math.max(8, radius * 0.5)) {
        const steps = Math.min(40, Math.ceil(d / Math.max(6, radius * 0.45)));
        for (let s = 1; s < steps; s++) {
          const t = s / steps;
          dense.push([
            Math.round((prev[0] + (curr[0] - prev[0]) * t) * 10) / 10,
            Math.round((prev[1] + (curr[1] - prev[1]) * t) * 10) / 10,
            prev[2] ?? 0.5,
          ]);
        }
      }
    }
    dense.push(pts[i]);
  }

  let changed = false;
  const pieces = [];
  let current = [];

  for (let i = 0; i < dense.length; i++) {
    const p = dense[i];
    const dx = p[0] - ex;
    const dy = p[1] - ey;
    if (dx * dx + dy * dy <= thrSq) {
      changed = true;
      if (current.length >= 2) {
        pieces.push({
          ...stroke,
          id: pieces.length === 0 ? stroke.id : uid('st'),
          points: current,
          bbox: computeStrokeBounds(current, stroke.size || 3),
        });
      }
      current = [];
    } else {
      current.push(p);
    }
  }
  if (current.length >= 2) {
    pieces.push({
      ...stroke,
      id: pieces.length === 0 ? stroke.id : uid('st'),
      points: current,
      bbox: computeStrokeBounds(current, stroke.size || 3),
    });
  }

  if (!changed) return { changed: false, pieces: [stroke] };
  return { changed: true, pieces };
}

export function hitTestShape(sh, x, y, pad = 12) {
  const b = getShapeBounds(sh);
  if (x < b[0] - pad || x > b[2] + pad || y < b[1] - pad || y > b[3] + pad) return false;
  const thrSq = (pad + (sh.size || 3)) ** 2;
  if (sh.shapeType === 'polyline' && Array.isArray(sh.points) && sh.points.length >= 2) {
    if (sh.closed && pointInPolygon(x, y, sh.points)) return true;
    for (let i = 1; i < sh.points.length; i++) {
      if (distToSegmentSq(x, y, sh.points[i - 1][0], sh.points[i - 1][1], sh.points[i][0], sh.points[i][1]) <= thrSq) return true;
    }
    if (sh.closed) {
      const last = sh.points[sh.points.length - 1];
      if (distToSegmentSq(x, y, last[0], last[1], sh.points[0][0], sh.points[0][1]) <= thrSq) return true;
    }
    return false;
  }
  if (sh.shapeType === 'arc' && sh.cx != null && sh.cy != null) {
    let px = sh.x1, py = sh.y1;
    for (let i = 1; i <= 16; i++) {
      const t = i / 16, u = 1 - t;
      const nx = u * u * sh.x1 + 2 * u * t * sh.cx + t * t * sh.x2;
      const ny = u * u * sh.y1 + 2 * u * t * sh.cy + t * t * sh.y2;
      if (distToSegmentSq(x, y, px, py, nx, ny) <= thrSq) return true;
      px = nx; py = ny;
    }
    return false;
  }
  const isConnector = sh.shapeType === 'line' || sh.shapeType === 'elbow' || sh.shapeType === 'curved';
  if (!isConnector) return true; // Clicking anywhere inside/center of closed shape selects it cleanly!
  if (sh.shapeType === 'line') {
    return distToSegmentSq(x, y, sh.x1, sh.y1, sh.x2, sh.y2) <= thrSq;
  }
  if (sh.shapeType === 'elbow') {
    const midX = (sh.x1 + sh.x2) / 2;
    return (
      distToSegmentSq(x, y, sh.x1, sh.y1, midX, sh.y1) <= thrSq ||
      distToSegmentSq(x, y, midX, sh.y1, midX, sh.y2) <= thrSq ||
      distToSegmentSq(x, y, midX, sh.y2, sh.x2, sh.y2) <= thrSq
    );
  }
  // Curved connector: sample 14 points along cubic curve
  const cx1 = sh.x1 + (sh.x2 - sh.x1) * 0.5;
  const cy1 = sh.y1;
  const cx2 = sh.x1 + (sh.x2 - sh.x1) * 0.5;
  const cy2 = sh.y2;
  let px = sh.x1, py = sh.y1;
  for (let i = 1; i <= 14; i++) {
    const t = i / 14;
    const u = 1 - t;
    const nx = u * u * u * sh.x1 + 3 * u * u * t * cx1 + 3 * u * t * t * cx2 + t * t * t * sh.x2;
    const ny = u * u * u * sh.y1 + 3 * u * u * t * cy1 + 3 * u * t * t * cy2 + t * t * t * sh.y2;
    if (distToSegmentSq(x, y, px, py, nx, ny) <= thrSq) return true;
    px = nx; py = ny;
  }
  return false;
}

export function pointInPolygon(x, y, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i][0], yi = polygon[i][1];
    const xj = polygon[j][0], yj = polygon[j][1];
    const intersect = ((yi > y) !== (yj > y)) && (x < ((xj - xi) * (y - yi)) / ((yj - yi) || 1e-9) + xi);
    if (intersect) inside = !inside;
  }
  return inside;
}

export function strokeInLasso(stroke, polygon, polyBbox, rectMode = false) {
  const b = ensureStrokeBounds(stroke);
  if (!bboxIntersects(b, polyBbox)) return false;
  if (rectMode) return true;
  const pts = stroke.points || [];
  if (!pts.length) return false;
  let hits = 0;
  const step = Math.max(1, Math.floor(pts.length / 16));
  let samples = 0;
  for (let i = 0; i < pts.length; i += step) {
    samples++;
    if (pointInPolygon(pts[i][0], pts[i][1], polygon)) hits++;
  }
  return hits >= Math.max(1, Math.ceil(samples * 0.45));
}

/* Ramer-Douglas-Peucker simplification for crisp corner & polygon recognition */
function rdpSimplify(pts, epsilon) {
  if (!pts || pts.length <= 2) return pts ? pts.map((p) => [p[0], p[1]]) : [];
  const first = pts[0], last = pts[pts.length - 1];
  let maxDistSq = -1, index = 0;
  for (let i = 1; i < pts.length - 1; i++) {
    const dSq = distToSegmentSq(pts[i][0], pts[i][1], first[0], first[1], last[0], last[1]);
    if (dSq > maxDistSq) { maxDistSq = dSq; index = i; }
  }
  if (maxDistSq > epsilon * epsilon) {
    const left = rdpSimplify(pts.slice(0, index + 1), epsilon);
    const right = rdpSimplify(pts.slice(index), epsilon);
    return left.slice(0, -1).concat(right);
  }
  return [[first[0], first[1]], [last[0], last[1]]];
}

function snapOrthoSegment(p0, p1, maxDeg = 7.5) {
  const dx = p1[0] - p0[0], dy = p1[1] - p0[1];
  const len = Math.hypot(dx, dy);
  if (len < 12) return [p1[0], p1[1]];
  const deg = Math.abs(Math.atan2(dy, dx) * 180 / Math.PI);
  if (deg <= maxDeg || Math.abs(deg - 180) <= maxDeg) return [p1[0], p0[1]];
  if (Math.abs(deg - 90) <= maxDeg) return [p0[0], p1[1]];
  return [p1[0], p1[1]];
}

function snapPolylineAngles(verts) {
  if (verts.length < 2) return verts;
  const out = [[Math.round(verts[0][0] * 10) / 10, Math.round(verts[0][1] * 10) / 10]];
  for (let i = 1; i < verts.length; i++) {
    const prev = out[i - 1];
    const snapped = snapOrthoSegment(prev, verts[i], 7.5);
    out.push([Math.round(snapped[0] * 10) / 10, Math.round(snapped[1] * 10) / 10]);
  }
  return out;
}

function polylineFitError(rawPts, verts, closed = false) {
  let sum = 0;
  const segCount = closed ? verts.length : verts.length - 1;
  for (let i = 0; i < rawPts.length; i++) {
    const px = rawPts[i][0], py = rawPts[i][1];
    let bestSq = Infinity;
    for (let s = 0; s < segCount; s++) {
      const a = verts[s], b = verts[(s + 1) % verts.length];
      const dSq = distToSegmentSq(px, py, a[0], a[1], b[0], b[1]);
      if (dSq < bestSq) bestSq = dSq;
    }
    sum += Math.sqrt(bestSq);
  }
  return sum / Math.max(1, rawPts.length);
}

function maxTurnAngleDeg(verts) {
  let maxDeg = 0;
  for (let i = 1; i < verts.length - 1; i++) {
    const v1x = verts[i][0] - verts[i - 1][0], v1y = verts[i][1] - verts[i - 1][1];
    const v2x = verts[i + 1][0] - verts[i][0], v2y = verts[i + 1][1] - verts[i][1];
    const l1 = Math.hypot(v1x, v1y), l2 = Math.hypot(v2x, v2y);
    if (l1 < 8 || l2 < 8) continue;
    const cosA = Math.max(-1, Math.min(1, (v1x * v2x + v1y * v2y) / (l1 * l2)));
    const turn = Math.acos(cosA) * 180 / Math.PI; // 0 = straight, 90 = right angle, 180 = hairpin
    if (turn > maxDeg) maxDeg = turn;
  }
  return maxDeg;
}

function arcFitError(rawPts, x1, y1, cx, cy, x2, y2) {
  const samples = [];
  for (let i = 0; i <= 24; i++) {
    const t = i / 24, u = 1 - t;
    samples.push([u * u * x1 + 2 * u * t * cx + t * t * x2, u * u * y1 + 2 * u * t * cy + t * t * y2]);
  }
  let sum = 0;
  for (let i = 0; i < rawPts.length; i++) {
    const px = rawPts[i][0], py = rawPts[i][1];
    let bestSq = Infinity;
    for (let s = 1; s < samples.length; s++) {
      const dSq = distToSegmentSq(px, py, samples[s - 1][0], samples[s - 1][1], samples[s][0], samples[s][1]);
      if (dSq < bestSq) bestSq = dSq;
    }
    sum += Math.sqrt(bestSq);
  }
  return sum / Math.max(1, rawPts.length);
}

export function detectGeometricShape(points) {
  if (!points || points.length < 5) return null;
  const first = points[0];
  const last = points[points.length - 1];
  let totalLen = 0;
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (let i = 0; i < points.length; i++) {
    const p = points[i];
    if (p[0] < minX) minX = p[0];
    if (p[1] < minY) minY = p[1];
    if (p[0] > maxX) maxX = p[0];
    if (p[1] > maxY) maxY = p[1];
    if (i > 0) totalLen += Math.hypot(p[0] - points[i - 1][0], p[1] - points[i - 1][1]);
  }
  if (totalLen < 20) return null;
  const endDist = Math.hypot(last[0] - first[0], last[1] - first[1]);
  const w = Math.max(1, maxX - minX);
  const h = Math.max(1, maxY - minY);
  const diag = Math.hypot(w, h);

  // 1. Crisp single straight line (with gentle horizontal/vertical axis alignment)
  let maxChordDev = 0;
  for (let i = 1; i < points.length - 1; i++) {
    const d = Math.sqrt(distToSegmentSq(points[i][0], points[i][1], first[0], first[1], last[0], last[1]));
    if (d > maxChordDev) maxChordDev = d;
  }
  if (endDist / totalLen >= 0.90 && maxChordDev <= Math.max(8, endDist * 0.085)) {
    const snappedEnd = snapOrthoSegment(first, last, 6.5);
    return { shapeType: 'line', x1: first[0], y1: first[1], x2: snappedEnd[0], y2: snappedEnd[1] };
  }

  // 2. Closed shapes: prefer sharp-corner polygons (triangle / rect / polygon) over ellipse when corners are sharp!
  if (endDist <= Math.max(36, diag * 0.30) && w > 18 && h > 18) {
    const simp = rdpSimplify(points, Math.max(10, diag * 0.06));
    if (simp.length >= 2 && Math.hypot(simp[simp.length - 1][0] - simp[0][0], simp[simp.length - 1][1] - simp[0][1]) < Math.max(24, diag * 0.22)) {
      simp.pop();
    }
    const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
    const rx = w / 2, ry = h / 2;
    let ellipseErr = 0, rectErr = 0;
    for (let i = 0; i < points.length; i++) {
      const px = points[i][0], py = points[i][1];
      ellipseErr += Math.abs(Math.hypot((px - cx) / rx, (py - cy) / ry) - 1);
      const dEdge = Math.min(Math.abs(px - minX), Math.abs(px - maxX), Math.abs(py - minY), Math.abs(py - maxY));
      rectErr += dEdge / Math.min(rx, ry);
    }
    ellipseErr /= points.length;
    rectErr /= points.length;

    if (simp.length === 3 && polylineFitError(points, simp, true) <= Math.max(10, diag * 0.055)) {
      return { shapeType: 'polyline', points: simp, closed: true, x1: minX, y1: minY, x2: maxX, y2: maxY };
    }
    if (simp.length === 4) {
      if (rectErr < 0.24 && rectErr <= ellipseErr * 1.15) {
        return { shapeType: 'rect', x1: minX, y1: minY, x2: maxX, y2: maxY };
      }
      if (polylineFitError(points, simp, true) <= Math.max(10, diag * 0.055) && ellipseErr > 0.14) {
        return { shapeType: 'polyline', points: simp, closed: true, x1: minX, y1: minY, x2: maxX, y2: maxY };
      }
    }
    if (ellipseErr < rectErr * 0.90 && ellipseErr < 0.22) {
      return { shapeType: 'ellipse', x1: minX, y1: minY, x2: maxX, y2: maxY };
    }
    if (rectErr < 0.26) {
      return { shapeType: 'rect', x1: minX, y1: minY, x2: maxX, y2: maxY };
    }
    if (simp.length >= 3 && simp.length <= 6 && polylineFitError(points, simp, true) <= Math.max(10, diag * 0.055)) {
      return { shapeType: 'polyline', points: simp, closed: true, x1: minX, y1: minY, x2: maxX, y2: maxY };
    }
  }
  return null;
}

/* Smart Draw Shape (D): prioritizes sharp corners / right-angle axes & polylines for charts,
 * and ONLY snaps to a smooth quadratic arc when the stroke has smooth corner-free curvature! */
export function detectDrawShape(points) {
  const basic = detectGeometricShape(points);
  if (basic) return basic;
  if (!points || points.length < 6) return null;

  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const p of points) {
    if (p[0] < minX) minX = p[0];
    if (p[1] < minY) minY = p[1];
    if (p[0] > maxX) maxX = p[0];
    if (p[1] > maxY) maxY = p[1];
  }
  const diag = Math.hypot(maxX - minX, maxY - minY);
  if (diag < 18) return null;

  const first = points[0];
  const last = points[points.length - 1];
  const chord = Math.hypot(last[0] - first[0], last[1] - first[1]);

  // Simplify open stroke via RDP and prune tiny accidental hooks at start/end
  let simp = rdpSimplify(points, Math.max(9, diag * 0.052));
  while (simp.length > 3 && Math.hypot(simp[1][0] - simp[0][0], simp[1][1] - simp[0][1]) < Math.max(12, diag * 0.07)) {
    simp.shift();
  }
  while (simp.length > 3 && Math.hypot(simp[simp.length - 1][0] - simp[simp.length - 2][0], simp[simp.length - 1][1] - simp[simp.length - 2][1]) < Math.max(12, diag * 0.07)) {
    simp.pop();
  }

  // Candidate A: Sharp-cornered Polyline (L-shape 90° chart axes, step graphs, zigzags, brackets)
  const polyErr = simp.length >= 3 && simp.length <= 8 ? polylineFitError(points, simp, false) : Infinity;
  const maxTurn = simp.length >= 3 ? maxTurnAngleDeg(simp) : 0;

  // Candidate B: Smooth Quadratic Arc
  const mid = points[Math.floor(points.length / 2)];
  const cx = 2 * mid[0] - 0.5 * (first[0] + last[0]);
  const cy = 2 * mid[1] - 0.5 * (first[1] + last[1]);
  const aErr = chord >= 20 ? arcFitError(points, first[0], first[1], cx, cy, last[0], last[1]) : Infinity;

  // If stroke has a clear corner (e.g. >= 38° turn, such as a 90° right angle!) AND hugs the straight segments,
  // ALWAYS preserve sharp corners as a crisp polyline instead of rounding it into an arc!
  const hasSharpCorner = simp.length >= 3 && simp.length <= 8 && maxTurn >= 38 && polyErr <= Math.max(9, diag * 0.052);
  if (hasSharpCorner && polyErr <= aErr * 1.35) {
    const snapped = snapPolylineAngles(simp);
    return { shapeType: 'polyline', points: snapped, closed: false, x1: minX, y1: minY, x2: maxX, y2: maxY };
  }

  // Otherwise, ONLY snap to smooth arc if it truly fits a smooth curve cleanly
  if (chord >= 20 && aErr <= Math.max(11, chord * 0.085) && aErr < polyErr * 0.92) {
    return { shapeType: 'arc', x1: first[0], y1: first[1], x2: last[0], y2: last[1], cx, cy };
  }

  // Fallback for multi-segment charts/diagrams with clean straight segments
  if (simp.length >= 3 && simp.length <= 9 && polyErr <= Math.max(12, diag * 0.065)) {
    const snapped = snapPolylineAngles(simp);
    return { shapeType: 'polyline', points: snapped, closed: false, x1: minX, y1: minY, x2: maxX, y2: maxY };
  }

  return null;
}

export class PageHistory {
  constructor(limit = 60) {
    this.limit = limit;
    this.undoMap = new Map();
    this.redoMap = new Map();
  }

  _snap(page) {
    return JSON.stringify({
      strokes: page.strokes || [],
      shapes: page.shapes || [],
      stickies: page.stickies || [],
      texts: page.texts || [],
      images: page.images || [],
      template: page.template,
      paperTone: page.paperTone,
    });
  }

  push(page) {
    const stack = this.undoMap.get(page.id) || [];
    stack.push(this._snap(page));
    if (stack.length > this.limit) stack.shift();
    this.undoMap.set(page.id, stack);
    this.redoMap.set(page.id, []);
  }

  canUndo(pageId) {
    return (this.undoMap.get(pageId) || []).length > 0;
  }

  canRedo(pageId) {
    return (this.redoMap.get(pageId) || []).length > 0;
  }

  undo(page) {
    const stack = this.undoMap.get(page.id);
    if (!stack || !stack.length) return false;
    const redo = this.redoMap.get(page.id) || [];
    redo.push(this._snap(page));
    this.redoMap.set(page.id, redo);
    const prev = JSON.parse(stack.pop());
    Object.assign(page, prev, { updatedAt: Date.now() });
    return true;
  }

  redo(page) {
    const redo = this.redoMap.get(page.id);
    if (!redo || !redo.length) return false;
    const stack = this.undoMap.get(page.id) || [];
    stack.push(this._snap(page));
    this.undoMap.set(page.id, stack);
    const next = JSON.parse(redo.pop());
    Object.assign(page, next, { updatedAt: Date.now() });
    return true;
  }
}
