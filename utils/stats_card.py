"""Duolingo & Dank Memer style Streak Dashboard: Discord Embed with Unicode Progress Bars + Clean Vector Calendar Grid Image."""
from __future__ import annotations

import io
import math
import calendar as _cal
from datetime import date, datetime
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont
import discord

# ── Color Palette for Calendar Grid (Clean Light Mode) ────────────────
BG_CANVAS = "#f8fafc"         # Slate-50 soft background
BG_CARD = "#ffffff"           # Crisp white card surface
SHADOW_COLOR = "#e2e8f0"      # Subtle card shadow
BORDER_CARD = "#e2e8f0"       # Border stroke

TEXT_DARK = "#1e293b"         # Slate-900 (Dates & Headers)
TEXT_MUTED = "#64748b"        # Slate-500
TEXT_LIGHT = "#94a3b8"        # Slate-400 (Future/Muted days)

COLOR_ORANGE = "#ff9600"      # Duolingo streak orange
COLOR_ORANGE_DARK = "#e67300" # Bottom shadow for tactile 3D badges
COLOR_ORANGE_LIGHT = "#ffe5b4"# Connector bar between consecutive completed days

COLOR_YELLOW = "#f59e0b"      # Incomplete day amber
COLOR_YELLOW_BG = "#fef3c7"   # Incomplete soft yellow badge
COLOR_YELLOW_BORDER = "#fcd34d"
COLOR_YELLOW_TEXT = "#92400e"

COLOR_GRAY_PILL = "#f1f5f9"   # Inactive past day badge
COLOR_GRAY_TEXT = "#64748b"


def get_calendar_font(size: int):
    """Load standard system font for digits and ASCII weekdays only (zero tofu error)."""
    font_paths = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in font_paths:
        try:
            return ImageFont.truetype(p, size)
        except IOError:
            continue
    return ImageFont.load_default()


def generate_progress_bar(
    current: int | float,
    total: int | float,
    length: int = 10,
    filled_char: str = "▰",
    empty_char: str = "▱",
) -> str:
    """
    Generate a reusable Dank Memer style Unicode progress bar.
    Example: ▰▰▰▰▰▱▱▱▱▱ 50%
    """
    if total <= 0:
        ratio = 1.0 if current > 0 else 0.0
    else:
        ratio = max(0.0, min(1.0, float(current) / float(total)))

    filled = int(round(ratio * length))
    empty = length - filled
    pct = int(round(ratio * 100))
    return f"`{filled_char * filled}{empty_char * empty}` **{pct}%**"


def make_unicode_bar(pct: float, length: int = 10) -> str:
    """Convenience wrapper for block characters."""
    return generate_progress_bar(pct, 1.0, length=length, filled_char="▰", empty_char="▱")


def format_display_val(cat_key: str, raw_val: str) -> str:
    """Guarantee default units are always present in display strings."""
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


def render_calendar_grid(
    year: int,
    month: int,
    day_statuses: dict[int, str],
    today_day: int,
) -> io.BytesIO:
    """
    Render a pure, high-resolution Calendar Grid image.
    Contains ONLY numbers (0-9) and standard English 3-letter weekdays (Mon..Sun).
    Completely avoids rendering complex Unicode display_names in Pillow to prevent tofu font boxes.
    """
    scale = 2
    width = 460
    height = 320

    img = Image.new("RGBA", (width * scale, height * scale), BG_CANVAS)
    draw = ImageDraw.Draw(img)

    # Card background with 3D drop shadow
    pad_x = 12 * scale
    pad_y = 10 * scale
    card_w = width * scale - (pad_x * 2)
    card_h = height * scale - (pad_y * 2)
    radius = 16 * scale

    draw.rounded_rectangle(
        [pad_x, pad_y + 4 * scale, pad_x + card_w, pad_y + card_h + 4 * scale],
        radius=radius,
        fill=SHADOW_COLOR,
    )
    draw.rounded_rectangle(
        [pad_x, pad_y, pad_x + card_w, pad_y + card_h],
        radius=radius,
        fill=BG_CARD,
        outline=BORDER_CARD,
        width=2 * scale,
    )

    font_month = get_calendar_font(18 * scale)
    font_day_hdr = get_calendar_font(12 * scale)
    font_day = get_calendar_font(13 * scale)

    # Month Header (e.g. 'September 2026')
    month_name = _cal.month_name[month]
    header_str = f"{month_name} {year}"
    draw.text((pad_x + 18 * scale, pad_y + 16 * scale), header_str, font=font_month, fill=TEXT_DARK)
    draw.text((pad_x + card_w - 55 * scale, pad_y + 16 * scale), "<   >", font=font_month, fill=TEXT_LIGHT)

    # Weekday Headers: Mon, Tue, Wed, Thu, Fri, Sat, Sun
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    col_w = (card_w - 24 * scale) / 7
    grid_start_x = pad_x + 12 * scale
    grid_start_y = pad_y + 50 * scale

    for i, wd in enumerate(weekdays):
        cx = grid_start_x + (i + 0.5) * col_w
        draw.text((cx - 13 * scale, grid_start_y), wd, font=font_day_hdr, fill=TEXT_LIGHT)

    # Month Grid
    weeks = _cal.monthcalendar(year, month)
    cell_y = grid_start_y + 24 * scale
    cell_h = 36 * scale

    # 1. Draw connecting orange pills between consecutive completed days
    for w_idx, week in enumerate(weeks):
        for i in range(6):
            d1, d2 = week[i], week[i + 1]
            if d1 != 0 and d2 != 0:
                st1 = day_statuses.get(d1, "none")
                st2 = day_statuses.get(d2, "none")
                if st1 in ("full", "partial") and st2 in ("full", "partial"):
                    x1 = grid_start_x + (i + 0.5) * col_w
                    x2 = grid_start_x + (i + 1.5) * col_w
                    cy = cell_y + (w_idx + 0.5) * cell_h
                    draw.rounded_rectangle(
                        [x1, cy - 13 * scale, x2, cy + 13 * scale],
                        radius=13 * scale,
                        fill=COLOR_ORANGE_LIGHT,
                    )

    # 2. Draw Day Badges
    for w_idx, week in enumerate(weeks):
        for i, d in enumerate(week):
            if d == 0:
                continue
            cx = grid_start_x + (i + 0.5) * col_w
            cy = cell_y + (w_idx + 0.5) * cell_h
            status = day_statuses.get(d, "future" if d > today_day else "none")

            r = 14 * scale
            num_str = str(d)
            offset = 4 * scale if len(num_str) == 1 else 8 * scale

            if status == "full":
                # 3D Orange Duolingo Badge
                draw.ellipse([cx - r, cy - r + 2 * scale, cx + r, cy + r + 2 * scale], fill=COLOR_ORANGE_DARK)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_ORANGE)
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill="#ffffff")
            elif status == "partial":
                # Yellow Amber Badge (Streak maintained!)
                draw.ellipse([cx - r, cy - r + 2 * scale, cx + r, cy + r + 2 * scale], fill=COLOR_YELLOW)
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_YELLOW_BG, outline=COLOR_YELLOW_BORDER, width=2 * scale)
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=COLOR_YELLOW_TEXT)
            elif status == "none":
                # Missed/Uncompleted past day
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOR_GRAY_PILL)
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=COLOR_GRAY_TEXT)
            else:
                # Future day
                draw.text((cx - offset, cy - 7 * scale), num_str, font=font_day, fill=TEXT_LIGHT)

            # Highlight Today with an outer orange ring
            if d == today_day:
                draw.ellipse([cx - r - 2 * scale, cy - r - 2 * scale, cx + r + 2 * scale, cy + r + 2 * scale], outline=COLOR_ORANGE, width=2 * scale)

    final_img = img.resize((width, height), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    final_img.save(out, format="PNG")
    out.seek(0)
    return out


def build_streak_embed(
    member: discord.Member | discord.User,
    user_targets: dict[str, str],
    today_completions: dict[str, bool],
    current_streak: int,
    max_streak: int,
    mascot_url: str | None = None,
) -> discord.Embed:
    """
    Build a rich, beautiful Discord Embed displaying all text, progress bars, and streak counters.
    Discord natively renders any stylized Unicode display_name, eliminating font/tofu errors.
    """
    is_today_all_done = False
    if user_targets:
        is_today_all_done = all(today_completions.get(k, False) for k in user_targets)

    # Embed color: Duolingo orange if streak active, green if 100% completed today, otherwise blurple
    if is_today_all_done:
        embed_color = 0x57F287  # Discord Green
    elif current_streak > 0:
        embed_color = 0xFF9600  # Duolingo Orange
    else:
        embed_color = 0x5865F2  # Blurple

    embed = discord.Embed(
        title="🔥 BẢNG THEO DÕI TIẾN ĐỘ & STREAK",
        color=embed_color,
        timestamp=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")),
    )

    # 1. Author with display_name & avatar
    av_url = member.display_avatar.url if member.display_avatar else None
    embed.set_author(
        name=f"{member.display_name} (@{member.name})",
        icon_url=av_url,
    )

    # 2. Streak Summary Field
    streak_status = (
        "🎉 **Đã hoàn thành tất cả mục tiêu hôm nay!**"
        if is_today_all_done
        else "⏳ **Đang tiếp tục hoàn thành các mục tiêu trong ngày...**"
    )
    embed.add_field(
        name="🔥 Chuỗi ngày (Streak)",
        value=(
            f"• Hiện tại: **`{current_streak} ngày`** liên tiếp\n"
            f"• Kỷ lục: **`{max_streak} ngày`**\n"
            f"{streak_status}"
        ),
        inline=False,
    )

    # 3. Today's Targets Progress with Unicode Bars
    cat_config = {
        "meal": {"emoji": "🍲", "label": "Meal"},
        "drink": {"emoji": "💧", "label": "Drink"},
        "sleep": {"emoji": "😴", "label": "Sleep"},
        "study": {"emoji": "📚", "label": "Study"},
        "gym": {"emoji": "💪", "label": "Gym"},
    }

    progress_lines = []
    if not user_targets:
        progress_lines.append("*Chưa có mục tiêu nào được cài đặt.*")
    else:
        for cat, raw_tgt in user_targets.items():
            cfg = cat_config.get(cat, {"emoji": "📌", "label": cat.capitalize()})
            disp = format_display_val(cat, raw_tgt)
            is_done = today_completions.get(cat, False)

            if cat in ("study", "gym"):
                pct = 1.0 if is_done else 0.0
                bar_str = generate_progress_bar(pct, 1.0, length=10)
                status_icon = "✅" if is_done else "⏳"
                progress_lines.append(f"{cfg['emoji']} **{cfg['label']}**: {bar_str} ({disp}) {status_icon}")
            else:
                status_icon = "✅" if is_done else "⭕"
                progress_lines.append(f"{status_icon} {cfg['emoji']} **{cfg['label']}**: `{disp}`")

    embed.add_field(
        name="📊 Tiến Độ Hôm Nay",
        value="\n".join(progress_lines),
        inline=False,
    )

    # 4. Mascot Thumbnail or User Avatar (Dank Memer corner thumbnail style)
    if mascot_url and (mascot_url.startswith("http://") or mascot_url.startswith("https://")):
        embed.set_thumbnail(url=mascot_url)
    elif av_url:
        embed.set_thumbnail(url=av_url)

    # 5. Attach the clean Calendar Grid image at the bottom
    embed.set_image(url="attachment://calendar.png")
    embed.set_footer(text=f"ID: {member.id} • Chốt ngày lúc 23:00 (giờ VN)")

    return embed
