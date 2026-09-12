"""Renders the TempVoice-style button guide image using Pillow.
Displays 10 pill buttons in 2 rows x 5 columns with icons and English uppercase labels.
"""
from __future__ import annotations

import io
from PIL import Image, ImageDraw, ImageFont

# ── Colors matching Discord Dark Theme & TempVoice ────────────────────
BG_COLOR = (30, 31, 34)         # #1e1f22 Discord dark card
PILL_BG = (43, 45, 49)          # #2b2d31 Pill button surface
PILL_BORDER = (63, 65, 71)      # #3f4147 Pill border stroke
TEXT_COLOR = (242, 243, 245)    # #f2f3f5 White bold text
ACCENT_RED = (237, 66, 69)      # #ed4245 Left border bar


def _get_font(size: int, bold: bool = True):
    font_paths = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in font_paths:
        try:
            return ImageFont.truetype(p, size)
        except IOError:
            continue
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
    Render a clean, high-resolution Pill Button Grid image matching TempVoice Interface.
    Size: 720 x 140 (rendered at 2x scale 1440 x 280 for crystal crisp sharpness).
    """
    scale = 2
    w, h = 720 * scale, 130 * scale
    img = Image.new("RGBA", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    font_text = _get_font(13 * scale, bold=True)
    font_emoji = _get_font(14 * scale, bold=False)

    rows = len(BUTTONS)
    cols = 5
    margin_x = 18 * scale
    margin_y = 16 * scale
    gap_x = 10 * scale
    gap_y = 12 * scale

    pill_w = (w - 2 * margin_x - (cols - 1) * gap_x) / cols
    pill_h = (h - 2 * margin_y - (rows - 1) * gap_y) / rows
    corner_radius = int(7 * scale)

    for r_idx, row in enumerate(BUTTONS):
        for c_idx, (icon, label) in enumerate(row):
            x0 = margin_x + c_idx * (pill_w + gap_x)
            y0 = margin_y + r_idx * (pill_h + gap_y)
            x1 = x0 + pill_w
            y1 = y0 + pill_h

            # Draw rounded rectangle for pill
            draw.rounded_rectangle(
                [x0, y0, x1, y1],
                radius=corner_radius,
                fill=PILL_BG,
                outline=PILL_BORDER,
                width=int(1.5 * scale),
            )

            # Measure text and icon
            full_text = f"{icon}  {label}"
            try:
                bbox = draw.textbbox((0, 0), full_text, font=font_text)
                text_w = bbox[2] - bbox[0]
                text_h = bbox[3] - bbox[1]
            except Exception:
                text_w = len(full_text) * 8 * scale
                text_h = 14 * scale

            tx = x0 + (pill_w - text_w) / 2
            ty = y0 + (pill_h - text_h) / 2 - (2 * scale)

            draw.text((tx, ty), full_text, font=font_text, fill=TEXT_COLOR)

    # Downscale with Lanczos for smooth antialiasing
    final_img = img.resize((720, 130), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    final_img.save(out, format="PNG", optimize=True)
    out.seek(0)
    return out
