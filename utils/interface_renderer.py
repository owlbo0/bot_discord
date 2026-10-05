"""Renders the TempVoice-style button guide image using Pillow.
Displays 10 pill buttons in 2 rows x 5 columns with icons and English uppercase labels,
plus the 'Press the buttons below to use the interface' text directly below the pills.
"""
from __future__ import annotations

import io
from PIL import Image, ImageDraw, ImageFont

# ── Colors matching Discord Embed Dark Theme & TempVoice ─────────────
BG_COLOR = (43, 45, 49, 255)         # #2b2d31 Authentic Discord embed background
PILL_BG = (30, 31, 34, 255)          # #1e1f22 Dark pill button surface
PILL_BORDER = (56, 58, 64, 255)      # #383a40 Crisp subtle border stroke
TEXT_COLOR = (242, 243, 245, 255)    # #f2f3f5 White bold text
SUBTEXT_COLOR = (181, 186, 193, 255) # #b5bac1 Discord secondary text


def _get_font(path_name: str, size: int):
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{path_name}", size)
    except Exception:
        try:
            return ImageFont.truetype(path_name, size)
        except Exception:
            return ImageFont.load_default()


BUTTONS = [
    # Row 1 (5 buttons)
    [
        ("🚀", "START"),
        ("📚", "STUDY"),
        ("💪", "GYM"),
        ("🍲", "MEAL"),
        ("💧", "DRINK"),
    ],
    # Row 2 (5 buttons)
    [
        ("😴", "SLEEP"),
        ("🔥", "STREAK"),
        ("📅", "CALENDAR"),
        ("📖", "RULES"),
        ("🔄", "RESET"),
    ],
]


def render_tempvoice_interface_image() -> io.BytesIO:
    """
    Render a clean, spacious, high-resolution Pill Button Grid image matching TempVoice Interface.
    Base size: 980 x 255 (rendered at 2x scale 1960 x 510 for crystal-sharp, large display).
    """
    scale = 2
    base_w, base_h = 980, 255
    w, h = base_w * scale, base_h * scale
    img = Image.new("RGBA", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    font_emoji = _get_font("seguiemj.ttf", int(23 * scale))
    font_text = _get_font("segoeuib.ttf", int(18.5 * scale))
    font_subtext = _get_font("segoeui.ttf", int(16.5 * scale))

    rows = len(BUTTONS)
    cols = 5
    margin_x = int(32 * scale)
    margin_top = int(24 * scale)
    gap_x = int(16 * scale)
    gap_y = int(18 * scale)

    pill_w = (w - 2 * margin_x - (cols - 1) * gap_x) / cols
    pill_h = int(70 * scale)
    corner_radius = int(12 * scale)

    # 1. Draw 10 Pill Buttons
    for r_idx, row in enumerate(BUTTONS):
        for c_idx, (icon, label) in enumerate(row):
            x0 = margin_x + c_idx * (pill_w + gap_x)
            y0 = margin_top + r_idx * (pill_h + gap_y)
            x1 = x0 + pill_w
            y1 = y0 + pill_h

            # Draw rounded rectangle for pill
            draw.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=corner_radius,
                fill=PILL_BG,
                outline=PILL_BORDER,
                width=max(1, int(1.8 * scale)),
            )

            # Measure icon & text independently
            bbox_i = draw.textbbox((0, 0), icon, font=font_emoji)
            iw = bbox_i[2] - bbox_i[0]
            ih = bbox_i[3] - bbox_i[1]

            bbox_t = draw.textbbox((0, 0), label, font=font_text)
            tw = bbox_t[2] - bbox_t[0]
            th = bbox_t[3] - bbox_t[1]

            spacing = int(11 * scale)
            total_content_w = iw + spacing + tw
            start_x = x0 + (pill_w - total_content_w) / 2

            icon_y = y0 + (pill_h - ih) / 2 - int(2 * scale)
            text_y = y0 + (pill_h - th) / 2 - int(1.5 * scale)

            draw.text((start_x, icon_y), icon, font=font_emoji, fill=TEXT_COLOR)
            draw.text((start_x + iw + spacing, text_y), label, font=font_text, fill=TEXT_COLOR)

    # 2. Draw 'Press the buttons below to use the interface'
    subtext = "Press the buttons below to use the interface"
    sub_y = margin_top + rows * pill_h + (rows - 1) * gap_y + int(26 * scale)
    draw.text((margin_x, sub_y), subtext, font=font_subtext, fill=SUBTEXT_COLOR)

    # Downscale with Lanczos for smooth antialiasing
    final_img = img.resize((base_w, base_h), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    final_img.save(out, format="PNG", optimize=True)
    out.seek(0)
    return out


def get_guide_panel_image() -> io.BytesIO:
    """Return the 4-panel infographic guide card image as BytesIO."""
    from pathlib import Path
    guide_path = Path(__file__).resolve().parent.parent / "assets" / "guide_panel.png"
    if guide_path.exists():
        with open(guide_path, "rb") as f:
            buf = io.BytesIO(f.read())
            buf.seek(0)
            return buf
    return render_tempvoice_interface_image()

