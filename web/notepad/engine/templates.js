/* Paper Templates & Tones Renderer (Vector crisp at any zoom) */
export const PAPER_TONES = {
  white: { label: 'Trắng', bg: '#ffffff', line: '#e2e8f0', margin: '#f87171', dot: '#cbd5e1', text: '#0f172a' },
  cream: { label: 'Giấy kem', bg: '#fbf7ee', line: '#e6dcc8', margin: '#e57373', dot: '#cbbba0', text: '#1c1917' },
  dark:  { label: 'Giấy tối', bg: '#1a1d24', line: '#2c3240', margin: '#b95c5c', dot: '#424b5e', text: '#e5e7eb' },
};

export const PAPER_TEMPLATES = {
  blank:   'Trống',
  lined:   'Kẻ ngang',
  grid:    'Ô ly',
  dot:     'Chấm bi',
  cornell: 'Cornell Note',
};

export function drawPaperTemplate(ctx, width, height, template = 'lined', toneKey = 'cream') {
  const tone = PAPER_TONES[toneKey] || PAPER_TONES.cream;
  ctx.save();
  ctx.fillStyle = tone.bg;
  ctx.fillRect(0, 0, width, height);

  if (template === 'blank') {
    ctx.restore();
    return;
  }

  const step = 36;
  ctx.lineWidth = 1;

  if (template === 'lined') {
    ctx.strokeStyle = tone.line;
    ctx.beginPath();
    for (let y = 108; y < height - 36; y += step) {
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(width, y + 0.5);
    }
    ctx.stroke();

    // Soft left margin line
    ctx.strokeStyle = tone.margin;
    ctx.globalAlpha = 0.55;
    ctx.beginPath();
    ctx.moveTo(104.5, 0);
    ctx.lineTo(104.5, height);
    ctx.stroke();
  } else if (template === 'grid') {
    ctx.strokeStyle = tone.line;
    ctx.beginPath();
    for (let x = step; x < width; x += step) {
      ctx.moveTo(x + 0.5, 0);
      ctx.lineTo(x + 0.5, height);
    }
    for (let y = step; y < height; y += step) {
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(width, y + 0.5);
    }
    ctx.stroke();
  } else if (template === 'dot') {
    ctx.fillStyle = tone.dot;
    for (let y = step; y < height; y += step) {
      for (let x = step; x < width; x += step) {
        ctx.beginPath();
        ctx.arc(x, y, 1.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  } else if (template === 'cornell') {
    const headerY = 128;
    const footerY = height - 196;
    const cueX = 276;

    // Ruled lines inside main note area
    ctx.strokeStyle = tone.line;
    ctx.beginPath();
    for (let y = headerY + step; y < footerY; y += step) {
      ctx.moveTo(cueX, y + 0.5);
      ctx.lineTo(width - 28, y + 0.5);
    }
    for (let y = footerY + step; y < height - 28; y += step) {
      ctx.moveTo(28, y + 0.5);
      ctx.lineTo(width - 28, y + 0.5);
    }
    ctx.stroke();

    // Structural Cornell dividers
    ctx.strokeStyle = tone.margin;
    ctx.lineWidth = 1.6;
    ctx.globalAlpha = 0.7;
    ctx.beginPath();
    ctx.moveTo(28, headerY);
    ctx.lineTo(width - 28, headerY);
    ctx.moveTo(cueX, headerY);
    ctx.lineTo(cueX, footerY);
    ctx.moveTo(28, footerY);
    ctx.lineTo(width - 28, footerY);
    ctx.stroke();

    // Subtle Vietnamese section labels
    ctx.globalAlpha = 0.45;
    ctx.fillStyle = tone.text;
    ctx.font = '600 13px system-ui, -apple-system, sans-serif';
    ctx.fillText('TIÊU ĐỀ / NGÀY', 32, 46);
    ctx.fillText('TỪ KHÓA / CÂU HỎI', 32, headerY + 26);
    ctx.fillText('GHI CHÚ CHÍNH', cueX + 18, headerY + 26);
    ctx.fillText('TÓM TẮT CUỐI TRANG', 32, footerY + 26);
  }

  ctx.restore();
}
