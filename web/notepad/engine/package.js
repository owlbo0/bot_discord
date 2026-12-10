/* Zero-dependency standard ZIP Packager for .xynote files (CRC32 + Store)
 * Supports strokes, shapes/arrows, sticky notes, text boxes, PNG/JPG/WebP, animated GIFs & PDF backgrounds.
 */
import { SCHEMA_VERSION, createPage, uid } from './model.js';

const encoder = new TextEncoder();
const decoder = new TextDecoder();

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    }
    table[i] = c >>> 0;
  }
  return table;
})();

function crc32(bytes) {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) {
    crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function buildZip(entries) {
  const localParts = [];
  const centralParts = [];
  let offset = 0;

  for (const entry of entries) {
    const nameBytes = encoder.encode(entry.name);
    const data = entry.data instanceof Uint8Array ? entry.data : encoder.encode(String(entry.data));
    const crc = crc32(data);

    const local = new Uint8Array(30 + nameBytes.length);
    const lv = new DataView(local.buffer);
    lv.setUint32(0, 0x04034b50, true);
    lv.setUint16(4, 20, true);
    lv.setUint16(6, 0x0800, true);
    lv.setUint16(8, 0, true);
    lv.setUint16(10, 0, true);
    lv.setUint16(12, 0, true);
    lv.setUint32(14, crc, true);
    lv.setUint32(18, data.length, true);
    lv.setUint32(22, data.length, true);
    lv.setUint16(26, nameBytes.length, true);
    lv.setUint16(28, 0, true);
    local.set(nameBytes, 30);

    const central = new Uint8Array(46 + nameBytes.length);
    const cv = new DataView(central.buffer);
    cv.setUint32(0, 0x02014b50, true);
    cv.setUint16(4, 20, true);
    cv.setUint16(6, 20, true);
    cv.setUint16(8, 0x0800, true);
    cv.setUint16(10, 0, true);
    cv.setUint16(12, 0, true);
    cv.setUint16(14, 0, true);
    cv.setUint32(16, crc, true);
    cv.setUint32(20, data.length, true);
    cv.setUint32(24, data.length, true);
    cv.setUint16(28, nameBytes.length, true);
    cv.setUint16(30, 0, true);
    cv.setUint16(32, 0, true);
    cv.setUint16(34, 0, true);
    cv.setUint16(36, 0, true);
    cv.setUint32(38, 0, true);
    cv.setUint32(42, offset, true);
    central.set(nameBytes, 46);

    localParts.push(local, data);
    centralParts.push(central);
    offset += local.length + data.length;
  }

  let centralSize = 0;
  for (const c of centralParts) centralSize += c.length;

  const eocd = new Uint8Array(22);
  const ev = new DataView(eocd.buffer);
  ev.setUint32(0, 0x06054b50, true);
  ev.setUint16(4, 0, true);
  ev.setUint16(6, 0, true);
  ev.setUint16(8, entries.length, true);
  ev.setUint16(10, entries.length, true);
  ev.setUint32(12, centralSize, true);
  ev.setUint32(16, offset, true);
  ev.setUint16(20, 0, true);

  return new Blob([...localParts, ...centralParts, eocd], { type: 'application/x-xynote' });
}

async function parseZip(arrayBuffer) {
  const bytes = new Uint8Array(arrayBuffer);
  const dv = new DataView(arrayBuffer);
  let eocdOffset = -1;
  for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65558); i--) {
    if (dv.getUint32(i, true) === 0x06054b50) {
      eocdOffset = i;
      break;
    }
  }
  if (eocdOffset < 0) throw new Error('Tệp không đúng định dạng gói .xynote (ZIP).');

  const count = dv.getUint16(eocdOffset + 10, true);
  let ptr = dv.getUint32(eocdOffset + 16, true);
  const files = new Map();

  for (let i = 0; i < count; i++) {
    if (dv.getUint32(ptr, true) !== 0x02014b50) break;
    const method = dv.getUint16(ptr + 10, true);
    const compSize = dv.getUint32(ptr + 20, true);
    const nameLen = dv.getUint16(ptr + 28, true);
    const extraLen = dv.getUint16(ptr + 30, true);
    const commentLen = dv.getUint16(ptr + 32, true);
    const localOffset = dv.getUint32(ptr + 42, true);
    const name = decoder.decode(bytes.subarray(ptr + 46, ptr + 46 + nameLen));
    ptr += 46 + nameLen + extraLen + commentLen;

    const lNameLen = dv.getUint16(localOffset + 26, true);
    const lExtraLen = dv.getUint16(localOffset + 28, true);
    const dataStart = localOffset + 30 + lNameLen + lExtraLen;
    const rawSlice = bytes.subarray(dataStart, dataStart + compSize);

    if (method === 0) {
      files.set(name, rawSlice);
    } else if (method === 8 && typeof DecompressionStream !== 'undefined') {
      const ds = new DecompressionStream('deflate-raw');
      const stream = new Blob([rawSlice]).stream().pipeThrough(ds);
      const buf = await new Response(stream).arrayBuffer();
      files.set(name, new Uint8Array(buf));
    } else {
      throw new Error(`Không hỗ trợ phương thức nén ZIP ${method}.`);
    }
  }
  return files;
}

function dataUrlToBytes(dataUrl) {
  const comma = dataUrl.indexOf(',');
  if (comma < 0) return { mime: 'image/png', bytes: new Uint8Array(0) };
  const header = dataUrl.slice(0, comma);
  const mimeMatch = header.match(/data:([^;]+)/i);
  const mime = mimeMatch ? mimeMatch[1].toLowerCase() : 'image/png';
  const bin = atob(dataUrl.slice(comma + 1));
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return { mime, bytes: out };
}

function bytesToDataUrl(bytes, mime = 'image/png') {
  let bin = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    bin += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return `data:${mime};base64,${btoa(bin)}`;
}

function extFromMime(mime) {
  if (mime.includes('gif')) return 'gif';
  if (mime.includes('jpeg') || mime.includes('jpg')) return 'jpg';
  if (mime.includes('webp')) return 'webp';
  return 'png';
}

function mimeFromExt(name) {
  const ext = String(name || '').split('.').pop().toLowerCase();
  if (ext === 'gif') return 'image/gif';
  if (ext === 'jpg' || ext === 'jpeg') return 'image/jpeg';
  if (ext === 'webp') return 'image/webp';
  return 'image/png';
}

export function exportXynote(notebook, thumbnailDataUrl = '') {
  const entries = [];
  const assetMap = new Map();

  const storeDataUrl = (dataUrl, prefix) => {
    if (!dataUrl || !dataUrl.startsWith('data:')) return '';
    let ref = assetMap.get(dataUrl);
    if (!ref) {
      const { mime, bytes } = dataUrlToBytes(dataUrl);
      ref = `assets/${prefix}_${uid('a')}.${extFromMime(mime)}`;
      assetMap.set(dataUrl, ref);
      entries.push({ name: ref, data: bytes });
    }
    return ref;
  };

  const manifest = {
    schemaVersion: SCHEMA_VERSION,
    format: 'xynote',
    id: notebook.id,
    docType: notebook.docType || 'notebook',
    title: notebook.title,
    defaultTemplate: notebook.defaultTemplate || 'lined',
    defaultPaperTone: notebook.defaultPaperTone || 'cream',
    contentHtml: notebook.contentHtml || '',
    pageOrder: notebook.pageOrder || [],
    exportedAt: new Date().toISOString(),
  };

  for (const pid of manifest.pageOrder) {
    const page = notebook.pages[pid];
    if (!page) continue;

    const serializedImages = (page.images || []).map((img) => {
      if (img.dataUrl && img.dataUrl.startsWith('data:')) {
        const assetRef = storeDataUrl(img.dataUrl, 'img');
        const { dataUrl, ...rest } = img;
        return { ...rest, assetRef };
      }
      return img;
    });

    const pdfBgRef = page.pdfBg ? storeDataUrl(page.pdfBg, 'pdf') : '';

    const pagePayload = {
      id: page.id,
      template: page.template,
      paperTone: page.paperTone,
      width: page.width,
      height: page.height,
      pdfBgRef,
      strokes: page.strokes || [],
      shapes: page.shapes || [],
      stickies: page.stickies || [],
      texts: page.texts || [],
      images: serializedImages,
    };
    entries.push({
      name: `pages/${page.id}.json`,
      data: JSON.stringify(pagePayload),
    });
  }

  if (thumbnailDataUrl && thumbnailDataUrl.startsWith('data:')) {
    const { bytes } = dataUrlToBytes(thumbnailDataUrl);
    entries.push({ name: 'thumbnail.png', data: bytes });
  }

  entries.unshift({
    name: 'manifest.json',
    data: JSON.stringify(manifest, null, 2),
  });

  return buildZip(entries);
}

export async function importXynote(arrayBuffer) {
  const files = await parseZip(arrayBuffer);
  const manifestBytes = files.get('manifest.json');
  if (!manifestBytes) throw new Error('Thiếu manifest.json trong file .xynote.');
  const manifest = JSON.parse(decoder.decode(manifestBytes));

  const newNotebookId = uid('nb');
  const pages = {};
  const pageOrder = [];

  for (const pid of manifest.pageOrder || []) {
    const pBytes = files.get(`pages/${pid}.json`);
    if (!pBytes) continue;
    const rawPage = JSON.parse(decoder.decode(pBytes));
    const hydratedImages = (rawPage.images || []).map((img) => {
      if (img.assetRef && files.has(img.assetRef)) {
        return { ...img, dataUrl: bytesToDataUrl(files.get(img.assetRef), mimeFromExt(img.assetRef)) };
      }
      return img;
    });
    const pdfBg = rawPage.pdfBgRef && files.has(rawPage.pdfBgRef)
      ? bytesToDataUrl(files.get(rawPage.pdfBgRef), mimeFromExt(rawPage.pdfBgRef))
      : (rawPage.pdfBg || '');

    const cleanPage = createPage({
      id: rawPage.id || pid,
      template: rawPage.template || manifest.defaultTemplate || 'lined',
      paperTone: rawPage.paperTone || manifest.defaultPaperTone || 'cream',
      width: rawPage.width,
      height: rawPage.height,
      pdfBg,
      strokes: Array.isArray(rawPage.strokes) ? rawPage.strokes : [],
      shapes: Array.isArray(rawPage.shapes) ? rawPage.shapes : [],
      stickies: Array.isArray(rawPage.stickies) ? rawPage.stickies : [],
      texts: Array.isArray(rawPage.texts) ? rawPage.texts : [],
      images: hydratedImages,
    });
    pages[cleanPage.id] = cleanPage;
    pageOrder.push(cleanPage.id);
  }

  if (!pageOrder.length) {
    const fallback = createPage({
      template: manifest.defaultTemplate || 'lined',
      paperTone: manifest.defaultPaperTone || 'cream',
    });
    pages[fallback.id] = fallback;
    pageOrder.push(fallback.id);
  }

  const now = Date.now();
  return {
    id: newNotebookId,
    schemaVersion: SCHEMA_VERSION,
    docType: manifest.docType || 'notebook',
    title: String(manifest.title || 'Sổ đã nhập').slice(0, 80),
    folderId: null,
    defaultTemplate: manifest.defaultTemplate || 'lined',
    defaultPaperTone: manifest.defaultPaperTone || 'cream',
    contentHtml: typeof manifest.contentHtml === 'string' ? manifest.contentHtml : '',
    pageOrder,
    pages,
    createdAt: now,
    updatedAt: now,
  };
}
