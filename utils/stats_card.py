"""Pillow-based Light Theme Duolingo-style Stats Card Renderer with Custom Mascot & 3D Cards."""
import io
import math
import calendar as _cal
from datetime import date, datetime
from PIL import Image, ImageDraw, ImageFont

# ── Color Palette (Modern 3D Light Mode) ──────────────────────────────
BG_PAGE = "#eef2f6"           # Soft modern background making cards pop
BG_CARD = "#ffffff"           # Pure white card surface
SHADOW_COLOR = "#d5dbe3"      # Soft drop shadow for 3D elevation
BORDER_CARD = "#e2e8f0"       # Clean card border
BORDER_BOTTOM = "#cbd5e1"     # Tactile bottom edge

TEXT_DARK = "#1e293b"         # Rich slate-900 text
TEXT_MUTED = "#64748b"        # Slate-500 subtitle
TEXT_LIGHT = "#94a3b8"        # Slate-400 placeholder

COLOR_ORANGE = "#ff9600"      # Duolingo streak orange
COLOR_ORANGE_DARK = "#e67300" # Bottom shade for 3D buttons
COLOR_ORANGE_LIGHT = "#ffe5b4"# Streak connector pill
COLOR_YELLOW = "#f59e0b"      # Warning/incomplete amber
COLOR_YELLOW_BG = "#fef3c7"   # Incomplete soft yellow badge
COLOR_YELLOW_BORDER = "#fcd34d"
COLOR_YELLOW_TEXT = "#92400e" # Dark amber text
COLOR_GREEN = "#22c55e"       # Success green for progress
COLOR_GREEN_BG = "#dcfce7"
COLOR_GRAY_PILL = "#e2e8f0"   # Inactive day circle
COLOR_GRAY_TEXT = "#64748b"


def get_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except IOError:
        return ImageFont.load_default()


def format_display_val(cat_key: str, raw_val: str) -> str:
    """Guarantee default units are always present in display."""
    raw_val = str(raw_val).strip()
    clean = raw_val.replace(",", ".").replace(" ", "")
    try:
        float(clean)
        if cat_key == "meal":
            return f"{raw_val} bữa"
        elif cat_key == "drink":
            return f"{raw_val} lít"
        elif cat_key in ("sleep", "study", "gym"):
            return f"{raw_val}h"
    except ValueError:
        pass
    return raw_val


def draw_3d_card(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, radius: int = 16, fill: str = BG_CARD):
    """Draw a card with a tactile 3D drop shadow."""
    draw.rounded_rectangle([x, y + 4, x + w, y + h + 4], radius=radius, fill=SHADOW_COLOR)
    draw.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=fill, outline=BORDER_CARD, width=2)
    draw.line([x + radius, y + h, x + w - radius, y + h], fill=BORDER_BOTTOM, width=2)


def draw_vector_star(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: str):
    """Draw a sparkling 4-point star."""
    points = [
        (cx, cy - r),
        (cx + r * 0.25, cy - r * 0.25),
        (cx + r, cy),
        (cx + r * 0.25, cy + r * 0.25),
        (cx, cy + r),
        (cx - r * 0.25, cy + r * 0.25),
        (cx - r, cy),
        (cx - r * 0.25, cy - r * 0.25),
    ]
    draw.polygon(points, fill=color)


def draw_vector_flame(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int):
    """Draw a vibrant flame icon with zero font dependency."""
    draw.ellipse([cx - size, cy - size * 0.8, cx + size, cy + size * 1.1], fill=COLOR_ORANGE)
    draw.polygon([(cx, cy - size * 1.5), (cx - size * 0.85, cy), (cx + size * 0.85, cy)], fill=COLOR_ORANGE)
    draw.ellipse([cx - size * 0.55, cy - size * 0.3, cx + size * 0.55, cy + size * 0.85], fill="#fde047")
    draw.polygon([(cx, cy - size * 0.9), (cx - size * 0.45, cy + size * 0.2), (cx + size * 0.45, cy + size * 0.2)], fill="#fde047")


def draw_vector_badge(draw: ImageDraw.ImageDraw, x: int, y: int, cat_key: str, scale: int = 2):
    """Draw a sharp vector category badge."""
    size = 18 * scale
    radius = size // 2
    cx, cy = x + radius, y + radius

    colors = {
        "meal": "#fb923c",
        "drink": "#38bdf8",
        "sleep": "#818cf8",
        "study": "#22c55e",
        "gym": "#f43f5e",
    }
    bg = colors.get(cat_key, COLOR_ORANGE)
    draw.ellipse([x, y, x + size, y + size], fill=bg)

    if cat_key == "meal":
        draw.chord([cx - 5*scale, cy - 3*scale, cx + 5*scale, cy + 5*scale], start=0, end=180, fill="#ffffff")
        draw.line([cx - 5*scale, cy - 3*scale, cx + 5*scale, cy - 3*scale], fill="#ffffff", width=scale)
    elif cat_key == "drink":
        draw.ellipse([cx - 4*scale, cy - 2*scale, cx + 4*scale, cy + 5*scale], fill="#ffffff")
        draw.polygon([(cx, cy - 5*scale), (cx - 3*scale, cy), (cx + 3*scale, cy)], fill="#ffffff")
    elif cat_key == "sleep":
        draw.ellipse([cx - 4*scale, cy - 4*scale, cx + 4*scale, cy + 4*scale], fill="#ffffff")
        draw.ellipse([cx - 2*scale, cy - 5*scale, cx + 5*scale, cy + 3*scale], fill=bg)
    elif cat_key in ("study", "learn"):
        draw.rectangle([cx - 5*scale, cy - 4*scale, cx - 1*scale, cy + 4*scale], fill="#ffffff")
        draw.rectangle([cx + 1*scale, cy - 4*scale, cx + 5*scale, cy + 4*scale], fill="#ffffff")
    elif cat_key == "gym":
        draw.line([cx - 4*scale, cy, cx + 4*scale, cy], fill="#ffffff", width=2*scale)
        draw.rectangle([cx - 5*scale, cy - 3*scale, cx - 3*scale, cy + 3*scale], fill="#ffffff")
        draw.rectangle([cx + 3*scale, cy - 3*scale, cx + 5*scale, cy + 3*scale], fill="#ffffff")


def draw_rich_mascot(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: int = 2):
    """Draw the cheerful default Duolingo mascot with depth, eyes, smile, and sparkles."""
    draw.ellipse([cx - 32 * scale, cy - 30 * scale, cx + 32 * scale, cy + 30 * scale], fill=COLOR_ORANGE)
    draw.ellipse([cx - 26 * scale, cy - 10 * scale, cx + 26 * scale, cy + 30 * scale], fill=COLOR_ORANGE_DARK)
    draw.ellipse([cx - 20 * scale, cy - 20 * scale, cx + 20 * scale, cy + 18 * scale], fill=COLOR_YELLOW)

    draw.ellipse([cx - 12 * scale, cy - 12 * scale, cx + 12 * scale, cy + 12 * scale], fill="#ffffff")
    draw.ellipse([cx - 6 * scale, cy - 5 * scale, cx - 2 * scale, cy + 1 * scale], fill=TEXT_DARK)
    draw.ellipse([cx + 2 * scale, cy - 5 * scale, cx + 6 * scale, cy + 1 * scale], fill=TEXT_DARK)
    draw.ellipse([cx - 5 * scale, cy - 4 * scale, cx - 3 * scale, cy - 2 * scale], fill="#ffffff")
    draw.ellipse([cx + 3 * scale, cy - 4 * scale, cx + 5 * scale, cy - 2 * scale], fill="#ffffff")
    draw.arc([cx - 4 * scale, cy - 1 * scale, cx + 4 * scale, cy + 5 * scale], start=0, end=180, fill=COLOR_ORANGE_DARK, width=scale)

    draw_vector_star(draw, cx + 38 * scale, cy - 25 * scale, 8 * scale, COLOR_YELLOW)
    draw_vector_star(draw, cx - 42 * scale, cy - 15 * scale, 6 * scale, COLOR_YELLOW)


def render_stats_card(
    username: str,
    display_name: str,
    discord_id: str,
    avatar_bytes: bytes | None,
    user_targets: dict[str, str],
    today_completions: dict[str, bool],
    current_streak: int,
    max_streak: int,
    year: int,
    month: int,
    day_statuses: dict[int, str],
    today_day: int,
    mascot_bytes: bytes | None = None,
) -> io.BytesIO:
    """Render 3D Light-Theme Duolingo Streak Card with optional Custom Mascot."""
    width = 460
    scale = 2

    font_name = get_font("C:/Windows/Fonts/segoeuib.ttf", 18 * scale)
    font_sub = get_font("C:/Windows/Fonts/segoeui.ttf", 12 * scale)
    font_sec = get_font("C:/Windows/Fonts/segoeuib.ttf", 13 * scale)
    font_body = get_font("C:/Windows/Fonts/segoeui.ttf", 12 * scale)
    font_body_bold = get_font("C:/Windows/Fonts/segoeuib.ttf", 12 * scale)
    font_streak_num = get_font("C:/Windows/Fonts/segoeuib.ttf", 46 * scale)
    font_streak_lbl = get_font("C:/Windows/Fonts/segoeuib.ttf", 18 * scale)
    font_month = get_font("C:/Windows/Fonts/segoeuib.ttf", 16 * scale)
    font_day_hdr = get_font("C:/Windows/Fonts/segoeuib.ttf", 11 * scale)
    font_day = get_font("C:/Windows/Fonts/segoeuib.ttf", 12 * scale)

    has_study = "study" in user_targets or "learn" in user_targets
    has_gym = "gym" in user_targets
    has_compact = any(k in user_targets for k in ("meal", "drink", "sleep"))

    extra_h = 0
    if has_compact:
        extra_h += 42
    if has_study:
        extra_h += 36
    if has_gym:
        extra_h += 36
    if not user_targets:
        extra_h += 30

    height = 690 + extra_h

    img = Image.new("RGBA", (width * scale, height * scale), BG_PAGE)
    draw = ImageDraw.Draw(img)

    card_x = 20 * scale
    card_w = (width - 40) * scale
    curr_y = 20 * scale

    # ── 1. Top User Profile Card ───────────────────────────────────────
    card1_h = 68 * scale
    draw_3d_card(draw, card_x, curr_y, card_w, card1_h, radius=16 * scale)

    av_x, av_y = card_x + 12 * scale, curr_y + 10 * scale
    av_size = 48 * scale
    if avatar_bytes:
        try:
            av = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA")
            av = av.resize((av_size, av_size), Image.Resampling.LANCZOS)
            mask = Image.new("L", (av_size, av_size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, av_size, av_size], fill=255)
            av_out = Image.new("RGBA", (av_size, av_size), (0, 0, 0, 0))
            av_out.paste(av, (0, 0), mask)
            img.paste(av_out, (av_x, av_y), av_out)
        except Exception:
            draw.ellipse([av_x, av_y, av_x + av_size, av_y + av_size], fill=COLOR_ORANGE)
    else:
        draw.ellipse([av_x, av_y, av_x + av_size, av_y + av_size], fill=COLOR_ORANGE)

    draw.text((av_x + av_size + 14 * scale, curr_y + 14 * scale), display_name, font=font_name, fill=TEXT_DARK)
    draw.text((av_x + av_size + 14 * scale, curr_y + 38 * scale), f"@{username}  •  ID: {discord_id}", font=font_sub, fill=TEXT_MUTED)

    curr_y += card1_h + 16 * scale

    # ── 2. Today's Targets Progress Section ────────────────────────────
    target_card_h = (40 * scale) + (extra_h * scale)
    draw_3d_card(draw, card_x, curr_y, card_w, target_card_h, radius=16 * scale)

    draw.text((card_x + 16 * scale, curr_y + 12 * scale), "TIẾN ĐỘ HÔM NAY", font=font_sec, fill=TEXT_DARK)
    ty = curr_y + 38 * scale

    if not user_targets:
        draw.text((card_x + 16 * scale, ty), "Chưa cài đặt mục tiêu nào. Hãy dùng nút bên dưới để cài đặt!", font=font_sub, fill=TEXT_MUTED)
        ty += 24 * scale
    else:
        compact_items = []
        if "meal" in user_targets:
            done = today_completions.get("meal", False)
            status_symbol = "✓" if done else "○"
            disp = format_display_val("meal", user_targets["meal"])
            compact_items.append(f"Meal: {status_symbol} {disp}")
        if "drink" in user_targets:
            done = today_completions.get("drink", False)
            status_symbol = "✓" if done else "○"
            disp = format_display_val("drink", user_targets["drink"])
            compact_items.append(f"Drink: {status_symbol} {disp}")
        if "sleep" in user_targets:
            done = today_completions.get("sleep", False)
            status_symbol = "✓" if done else "○"
            disp = format_display_val("sleep", user_targets["sleep"])
            compact_items.append(f"Sleep: {status_symbol} {disp}")

        if compact_items:
            comp_box_h = 30 * scale
            draw.rounded_rectangle([card_x + 12 * scale, ty, card_x + card_w - 12 * scale, ty + comp_box_h], radius=8 * scale, fill="#f1f5f9", outline="#e2e8f0", width=scale)
            comp_text = "   •   ".join(compact_items)
            draw.text((card_x + 22 * scale, ty + 7 * scale), comp_text, font=font_body_bold, fill=TEXT_DARK)
            ty += comp_box_h + 10 * scale

        def draw_progress_row(cat_key: str, label_title: str, raw_target_val: str, is_done: bool, bar_color: str):
            nonlocal ty
            draw_vector_badge(draw, card_x + 16 * scale, ty - scale, cat_key, scale=scale)
            draw.text((card_x + 40 * scale, ty + 1 * scale), label_title, font=font_body_bold, fill=TEXT_DARK)

            bar_x = card_x + 105 * scale
            bar_w = 190 * scale
            bar_h = 14 * scale
            pct = 1.0 if is_done else 0.0

            draw.rounded_rectangle([bar_x, ty + 2 * scale, bar_x + bar_w, ty + 2 * scale + bar_h], radius=bar_h // 2, fill="#e2e8f0")
            if pct > 0:
                draw.rounded_rectangle([bar_x, ty + 2 * scale, bar_x + bar_w, ty + 2 * scale + bar_h], radius=bar_h // 2, fill=bar_color)
                draw.line([bar_x + 6 * scale, ty + 4 * scale, bar_x + bar_w - 6 * scale, ty + 4 * scale], fill="#ffffff", width=scale)

            disp = format_display_val(cat_key, raw_target_val)
            status_text = f"{int(pct * 100)}% ({disp})"
            draw.text((bar_x + bar_w + 14 * scale, ty), status_text, font=font_body_bold, fill=COLOR_GREEN if is_done else TEXT_MUTED)
            ty += 30 * scale

        if "study" in user_targets:
            draw_progress_row("study", "Study", user_targets["study"], today_completions.get("study", False), COLOR_GREEN)
        elif "learn" in user_targets:
            draw_progress_row("study", "Study", user_targets["learn"], today_completions.get("learn", False), COLOR_GREEN)

        if "gym" in user_targets:
            draw_progress_row("gym", "Gym", user_targets["gym"], today_completions.get("gym", False), COLOR_ORANGE)

    curr_y += target_card_h + 16 * scale

    # ── 3. Duolingo Streak Header with Mascot ──────────────────────────
    streak_banner_h = 75 * scale
    draw.text((card_x + 20 * scale, curr_y), str(current_streak), font=font_streak_num, fill=COLOR_ORANGE)
    draw.text((card_x + 20 * scale, curr_y + 46 * scale), "Chuỗi ngày", font=font_streak_lbl, fill=COLOR_ORANGE)

    # Custom Mascot or Default Mascot
    mascot_x = card_x + card_w - 75 * scale
    mascot_y = curr_y + 8 * scale
    if mascot_bytes:
        try:
            m_img = Image.open(io.BytesIO(mascot_bytes)).convert("RGBA")
            m_img = m_img.resize((64 * scale, 64 * scale), Image.Resampling.LANCZOS)
            img.paste(m_img, (mascot_x, mascot_y), m_img)
            draw_vector_star(draw, mascot_x + 68 * scale, mascot_y + 5 * scale, 8 * scale, COLOR_YELLOW)
        except Exception:
            draw_rich_mascot(draw, card_x + card_w - 45 * scale, curr_y + 36 * scale, scale=scale)
    else:
        draw_rich_mascot(draw, card_x + card_w - 45 * scale, curr_y + 36 * scale, scale=scale)

    curr_y += streak_banner_h + 10 * scale

    # ── 4. Calendar Card Box ───────────────────────────────────────────
    cal_card_h = 320 * scale
    draw_3d_card(draw, card_x, curr_y, card_w, cal_card_h, radius=20 * scale)

    month_name = _cal.month_name[month]
    draw.text((card_x + 20 * scale, curr_y + 18 * scale), f"{month_name} {year}", font=font_month, fill=TEXT_DARK)
    draw.text((card_x + card_w - 60 * scale, curr_y + 18 * scale), "<   >", font=font_month, fill=TEXT_LIGHT)

    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    col_w = (card_w - 24 * scale) / 7
    grid_start_x = card_x + 12 * scale
    grid_start_y = curr_y + 54 * scale

    for i, wd in enumerate(weekdays):
        cx = grid_start_x + (i + 0.5) * col_w
        draw.text((cx - 12 * scale, grid_start_y), wd, font=font_day_hdr, fill=TEXT_LIGHT)

    weeks = _cal.monthcalendar(year, month)
    cell_y = grid_start_y + 24 * scale
    cell_h = 38 * scale

    for w_idx, week in enumerate(weeks):
        for i in range(6):
            d1, d2 = week[i], week[i+1]
            if d1 != 0 and d2 != 0:
                st1 = day_statuses.get(d1, "none")
                st2 = day_statuses.get(d2, "none")
                if st1 in ("full", "partial") and st2 in ("full", "partial"):
                    x1 = grid_start_x + (i + 0.5) * col_w
                    x2 = grid_start_x + (i + 1.5) * col_w
                    cy = cell_y + (w_idx + 0.5) * cell_h
                    draw.rounded_rectangle([x1, cy - 14 * scale, x2, cy + 14 * scale], radius=14 * scale, fill=COLOR_ORANGE_LIGHT)

        for i, d in enumerate(week):
            if d == 0:
                continue
            cx = grid_start_x + (i + 0.5) * col_w
            cy = cell_y + (w_idx + 0.5) * cell_h
            status = day_statuses.get(d, "future" if d > today_day else "none")

            r = 15 * scale
            if status == "full":
                draw.ellipse([cx - r, cy - r + 2*scale, cx + r, cy + r + 2*scale], fill=COLOR_ORANGE_DARK)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_ORANGE)
                num_str = str(d)
                offset = 4 * scale if len(num_str) == 1 else 7 * scale
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill="#ffffff")
            elif status == "partial":
                # Incomplete day (Yellow 3D badge - Streak is kept!)
                draw.ellipse([cx - r, cy - r + 2*scale, cx + r, cy + r + 2*scale], fill=COLOR_YELLOW)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_YELLOW_BG, outline=COLOR_YELLOW_BORDER, width=2*scale)
                num_str = str(d)
                offset = 4 * scale if len(num_str) == 1 else 7 * scale
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=COLOR_YELLOW_TEXT)
            elif status == "none":
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_GRAY_PILL)
                num_str = str(d)
                offset = 4 * scale if len(num_str) == 1 else 7 * scale
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=COLOR_GRAY_TEXT)
            else:
                num_str = str(d)
                offset = 4 * scale if len(num_str) == 1 else 7 * scale
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=TEXT_LIGHT)

            if d == today_day:
                draw.ellipse([cx - r - 2*scale, cy - r - 2*scale, cx + r + 2*scale, cy + r + 2*scale], outline=COLOR_ORANGE, width=2*scale)

    curr_y += cal_card_h + 16 * scale

    # ── 5. Bottom Longest Streak Box ───────────────────────────────────
    bot_card_h = 58 * scale
    draw_3d_card(draw, card_x, curr_y, card_w, bot_card_h, radius=16 * scale)

    draw.text((card_x + 20 * scale, curr_y + 10 * scale), "Chuỗi dài nhất", font=font_sub, fill=TEXT_MUTED)
    draw_vector_flame(draw, card_x + 28 * scale, curr_y + 38 * scale, size=8 * scale)
    draw.text((card_x + 44 * scale, curr_y + 26 * scale), f"{max_streak} ngày", font=font_name, fill=TEXT_DARK)

    final_img = img.resize((width, height), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    final_img.save(out, format="PNG")
    out.seek(0)
    return out
