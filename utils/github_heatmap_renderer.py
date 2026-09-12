"""Renders the authentic GitHub-style Contribution Heatmap with 5 green levels.
Colors:
- Level 0 (0/5 done): #161b22
- Level 1 (1/5 done): #0e4429
- Level 2 (2/5 done): #006d32
- Level 3 (3-4/5 done): #26a641
- Level 4 (5/5 all done): #39d353
"""
from __future__ import annotations

import io
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

# ── GitHub Dark Theme Colors ─────────────────────────────────────────
BG_COLOR = (13, 17, 23)          # #0d1117 GitHub background
BORDER_CARD = (48, 54, 61)       # #30363d Card border stroke
TEXT_PRIMARY = (230, 237, 243)   # #e6edf3 White bold
TEXT_MUTED = (125, 133, 144)     # #7d8590 Gray label

# 5 Contribution Green Levels
COLOR_LEVELS = [
    (22, 27, 34),     # Level 0: #161b22 (0/5)
    (14, 68, 41),     # Level 1: #0e4429 (1/5)
    (0, 109, 50),     # Level 2: #006d32 (2/5)
    (38, 166, 65),    # Level 3: #26a641 (3-4/5)
    (57, 211, 83),    # Level 4: #39d353 (5/5 all done!)
]
COLOR_TODAY_RING = (88, 166, 255) # #58a6ff Blue accent ring for today


def _get_font(size: int, bold: bool = False):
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


def render_github_heatmap(
    username: str,
    daily_done_counts: dict[str, int],  # {YYYY-MM-DD: count_of_tasks_done (0 to 5)}
    current_streak: int,
    max_streak: int,
    num_weeks: int = 24,  # 24 weeks (~6 months) gives large, readable cells
    today: date | None = None,
) -> io.BytesIO:
    """
    Render a crisp, large high-DPI GitHub Contribution Heatmap as PNG.
    """
    today = today or date.today()
    scale = 2

    # Heatmap grid layout - enlarged cells and spacious gaps
    cell_size = 17 * scale
    cell_gap = int(4.5 * scale)
    corner_radius = int(3.5 * scale)

    # 7 rows for days of week (Mon=0 to Sun=6)
    grid_rows = 7
    grid_cols = num_weeks

    # Margins and paddings
    pad_left = int(75 * scale)
    pad_top = int(80 * scale)
    pad_right = int(36 * scale)
    pad_bottom = int(55 * scale)

    grid_w = grid_cols * cell_size + (grid_cols - 1) * cell_gap
    grid_h = grid_rows * cell_size + (grid_rows - 1) * cell_gap

    w = pad_left + grid_w + pad_right
    h = pad_top + grid_h + pad_bottom

    img = Image.new("RGBA", (w, h), BG_COLOR)
    draw = ImageDraw.Draw(img)

    # Outer border card
    draw.rounded_rectangle(
        [6 * scale, 6 * scale, w - 6 * scale, h - 6 * scale],
        radius=int(8 * scale),
        outline=BORDER_CARD,
        width=max(1, int(1.2 * scale)),
    )

    font_title = _get_font(int(15.5 * scale), bold=True)
    font_streak = _get_font(int(14 * scale), bold=False)
    font_labels = _get_font(int(11.5 * scale), bold=False)
    font_legend = _get_font(int(11 * scale), bold=False)

    # ── Header Text ───────────────────────────────────────────────────
    total_period_contributions = sum(daily_done_counts.values())
    title_text = f"{total_period_contributions} contributions in {num_weeks} weeks"
    draw.text((pad_left, int(22 * scale)), title_text, font=font_title, fill=TEXT_PRIMARY)

    streak_text = f"🔥 Current: {current_streak}d  •  Best: {max_streak}d"
    bbox_s = draw.textbbox((0, 0), streak_text, font=font_streak)
    sw = bbox_s[2] - bbox_s[0]
    streak_x = max(pad_left + 350 * scale, w - pad_right - sw)
    draw.text((streak_x, int(23 * scale)), streak_text, font=font_streak, fill=TEXT_MUTED)

    # ── Calculate Date Matrix ─────────────────────────────────────────
    # The last column represents the current week containing `today`
    # today.weekday(): Mon=0 ... Sun=6
    start_of_current_week = today - timedelta(days=today.weekday())
    first_week_start = start_of_current_week - timedelta(weeks=grid_cols - 1)

    # Day labels on the left: Mon (0), Wed (2), Fri (4)
    day_labels = {0: "Mon", 2: "Wed", 4: "Fri"}
    for r_idx, label in day_labels.items():
        y_pos = pad_top + r_idx * (cell_size + cell_gap) + (cell_size - 11 * scale) / 2
        draw.text((pad_left - int(38 * scale), y_pos), label, font=font_labels, fill=TEXT_MUTED)

    # Month labels on top
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    last_month_drawn = -1
    last_col_drawn = -10

    for c_idx in range(grid_cols):
        col_start_date = first_week_start + timedelta(weeks=c_idx)
        col_x = pad_left + c_idx * (cell_size + cell_gap)

        # Draw month label if month changes and not colliding with previous label
        if col_start_date.month != last_month_drawn and (c_idx - last_col_drawn >= 3):
            draw.text((col_x, pad_top - int(22 * scale)), month_names[col_start_date.month - 1], font=font_labels, fill=TEXT_MUTED)
            last_month_drawn = col_start_date.month
            last_col_drawn = c_idx

        # Draw 7 day cells in this column
        for r_idx in range(7):
            cur_date = col_start_date + timedelta(days=r_idx)
            cur_str = cur_date.isoformat()

            cell_x = col_x
            cell_y = pad_top + r_idx * (cell_size + cell_gap)

            if cur_date > today:
                # Future day: faint outline or subtle fill
                draw.rounded_rectangle(
                    [cell_x, cell_y, cell_x + cell_size, cell_y + cell_size],
                    radius=corner_radius,
                    fill=(18, 22, 28),
                )
            else:
                cnt = daily_done_counts.get(cur_str, 0)
                # Map 0..5 tasks to 5 color levels
                if cnt <= 0:
                    level = 0
                elif cnt == 1:
                    level = 1
                elif cnt == 2:
                    level = 2
                elif cnt in (3, 4):
                    level = 3
                else:
                    level = 4  # 5/5 tasks done (100%)

                fill_col = COLOR_LEVELS[level]

                # Draw cell
                draw.rounded_rectangle(
                    [cell_x, cell_y, cell_x + cell_size, cell_y + cell_size],
                    radius=corner_radius,
                    fill=fill_col,
                )

                # Highlight today with glowing outline
                if cur_date == today:
                    draw.rounded_rectangle(
                        [cell_x - 1 * scale, cell_y - 1 * scale, cell_x + cell_size + 1 * scale, cell_y + cell_size + 1 * scale],
                        radius=corner_radius,
                        outline=COLOR_TODAY_RING,
                        width=int(1.5 * scale),
                    )

    # ── Legend at Bottom ──────────────────────────────────────────────
    legend_y = pad_top + grid_h + int(20 * scale)
    draw.text((pad_left, legend_y), "Daily habits: Meal • Drink • Sleep • Study • Gym", font=font_legend, fill=TEXT_MUTED)

    # Less ■ ■ ■ ■ ■ More
    leg_x = w - pad_right - int(180 * scale)
    draw.text((leg_x, legend_y), "Less", font=font_legend, fill=TEXT_MUTED)
    leg_x += int(36 * scale)

    for col in COLOR_LEVELS:
        draw.rounded_rectangle(
            [leg_x, legend_y + 1 * scale, leg_x + 13 * scale, legend_y + 14 * scale],
            radius=int(2.5 * scale),
            fill=col,
        )
        leg_x += int(18 * scale)

    draw.text((leg_x + int(4 * scale), legend_y), "More", font=font_legend, fill=TEXT_MUTED)

    # Resize down with Lanczos for anti-aliasing
    final_w = w // scale
    final_h = h // scale
    final_img = img.resize((final_w, final_h), Image.Resampling.LANCZOS)

    out = io.BytesIO()
    final_img.save(out, format="PNG", optimize=True)
    out.seek(0)
    return out
