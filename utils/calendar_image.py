import io
import calendar
from datetime import date, timedelta
from pathlib import Path
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    pass


def get_fonts():
    fonts = {}
    try:
        fonts['header'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 24)
        fonts['subtitle'] = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 12)
        fonts['weekday'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 13)
        fonts['day'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 15)
        fonts['event'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 11)
        fonts['timeline'] = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 13)
        fonts['timeline_header'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 20)
    except IOError:
        default_font = ImageFont.load_default()
        fonts['header'] = default_font
        fonts['subtitle'] = default_font
        fonts['weekday'] = default_font
        fonts['day'] = default_font
        fonts['event'] = default_font
        fonts['timeline'] = default_font
        fonts['timeline_header'] = default_font
    return fonts


def render_month_calendar(
    year: int,
    month: int,
    busy_dates: dict[int, list[tuple[int, int]]] | None = None,
    today: date | None = None,
) -> io.BytesIO:
    """
    Render a month calendar as a PNG image matching the web dashboard's paper aesthetic.
    
    Args:
        year: Calendar year
        month: Calendar month (1-12)
        busy_dates: Optional dict mapping day-of-month to list of (start_hour, end_hour) busy slots.
        today: Optional date to highlight as "today" with an orange border.
               Defaults to date.today().
    
    Returns:
        BytesIO containing the PNG image data, seeked to 0.
    """
    if busy_dates is None:
        busy_dates = {}
    if today is None:
        today = date.today()

    width, height = 840, 580
    bg_paper = "#f5f2e9"
    card_bg = "#ffffff"
    ink = "#151515"
    orange_today = "#ef6c22"
    peach_busy = "#ffd6b8"
    muted = "#777777"

    img = Image.new("RGB", (width, height), bg_paper)
    draw = ImageDraw.Draw(img)
    fonts = get_fonts()

    # Neubrutalist shadow & card
    draw.rounded_rectangle([18, 18, width - 14, height - 14], radius=14, fill=ink)
    draw.rounded_rectangle([15, 15, width - 17, height - 17], radius=14, fill=card_bg, outline=ink, width=3)

    # Header
    title = f"THÁNG {month}/{year}"
    draw.text((35, 30), title, font=fonts['header'], fill=ink)
    draw.text((35, 60), "Lịch cá nhân · UTC+7", font=fonts['subtitle'], fill=muted)

    # Weekday labels
    weekdays = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
    grid_x = 35
    grid_y = 95
    grid_w = width - 70
    cell_gap = 6
    cell_w = (grid_w - (len(weekdays) - 1) * cell_gap) / 7
    cell_h = 68

    for i, wd in enumerate(weekdays):
        cx = grid_x + i * (cell_w + cell_gap)
        bbox = draw.textbbox((0, 0), wd, font=fonts['weekday'])
        tw = bbox[2] - bbox[0]
        draw.text((cx + (cell_w - tw) / 2, grid_y), wd, font=fonts['weekday'], fill=muted)

    # 42-day calendar grid (matches web dashboard calendar logic)
    cal_start_y = grid_y + 24
    first_weekday = date(year, month, 1).weekday()  # 0 is Monday
    total_days = calendar.monthrange(year, month)[1]

    for idx in range(42):
        r = idx // 7
        c = idx % 7
        cx = grid_x + c * (cell_w + cell_gap)
        cy = cal_start_y + r * (cell_h + cell_gap)

        day_num = idx - first_weekday + 1
        inside = (1 <= day_num <= total_days)

        if inside:
            dt = date(year, month, day_num)
            is_today = (dt == today)
            cell_fill = card_bg
            border_color = orange_today if is_today else "#222222"
            border_w = 3 if is_today else 1
            num_color = orange_today if is_today else ink
            display_num = str(day_num)
        else:
            if day_num < 1:
                prev_m_end = date(year, month, 1) - timedelta(days=1)
                display_num = str(prev_m_end.day + day_num)
            else:
                display_num = str(day_num - total_days)
            cell_fill = "#faf8f4"
            border_color = "#e2ded5"
            border_w = 1
            num_color = "#b0aca3"

        # Draw cell box
        draw.rounded_rectangle(
            [cx, cy, cx + cell_w, cy + cell_h],
            radius=8,
            fill=cell_fill,
            outline=border_color,
            width=border_w,
        )

        # Draw day number
        draw.text((cx + 8, cy + 6), display_num, font=fonts['day'], fill=num_color)

        # Draw busy badge if scheduled
        if inside and day_num in busy_dates and busy_dates[day_num]:
            slots = busy_dates[day_num]
            sh, eh = slots[0]
            if (sh, eh) == (0, 24):
                text = "Cả ngày"
            else:
                text = f"{sh:02d}:00–{eh:02d}:00"
            if len(slots) > 1:
                text = f"{text} (+{len(slots)-1})"

            badge_y = cy + 34
            badge_h = 24
            draw.rounded_rectangle(
                [cx + 6, badge_y, cx + cell_w - 6, badge_y + badge_h],
                radius=5,
                fill=peach_busy,
                outline=ink,
                width=1,
            )
            # Clip or fit text within badge
            bbox = draw.textbbox((0, 0), text, font=fonts['event'])
            bw = bbox[2] - bbox[0]
            max_bw = cell_w - 18
            if bw > max_bw:
                text = "Bận"
            draw.text((cx + 10, badge_y + 4), text, font=fonts['event'], fill=ink)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_day_hours(
    day_date: date,
    busy_hours: list[tuple[int, int]] | None = None,
) -> io.BytesIO:
    """
    Render a detailed 24-hour view for a single day showing busy slots in paper aesthetic.
    
    Args:
        day_date: The date to render
        busy_hours: List of (start_hour, end_hour) busy slots for this day
    
    Returns:
        BytesIO containing the PNG image data.
    """
    if busy_hours is None:
        busy_hours = []

    width, height = 320, 560
    bg_paper = "#f5f2e9"
    card_bg = "#ffffff"
    ink = "#151515"
    peach_busy = "#ffd6b8"
    grid_color = "#e2ded5"

    img = Image.new("RGB", (width, height), bg_paper)
    draw = ImageDraw.Draw(img)
    fonts = get_fonts()

    # Shadow & Card
    draw.rounded_rectangle([13, 13, width - 9, height - 9], radius=12, fill=ink)
    draw.rounded_rectangle([10, 10, width - 12, height - 12], radius=12, fill=card_bg, outline=ink, width=3)

    # Header
    header_str = day_date.strftime("%d/%m/%Y")
    draw.text((25, 20), header_str, font=fonts['timeline_header'], fill=ink)
    draw.text((25, 45), "Khung giờ chi tiết", font=fonts['subtitle'], fill="#777777")

    # Timeline
    timeline_y_start = 75
    timeline_h = height - 25 - timeline_y_start
    hour_h = timeline_h / 24

    is_busy = [False] * 24
    for start, end in busy_hours:
        start = max(0, min(23, start))
        end = max(0, min(24, end))
        for h in range(start, end):
            is_busy[h] = True

    left_margin = 65
    bar_width = width - left_margin - 25

    for h in range(24):
        y = timeline_y_start + h * hour_h

        if h % 3 == 0 or h == 0 or h == 23:
            label = f"{h:02d}:00"
            bbox = draw.textbbox((0, 0), label, font=fonts['timeline'])
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            draw.text((left_margin - tw - 8, y + (hour_h - th) / 2 - 2), label, font=fonts['timeline'], fill="#777777")

        color = peach_busy if is_busy[h] else card_bg
        border = ink if is_busy[h] else grid_color
        draw.rectangle(
            [left_margin, y + 1, left_margin + bar_width, y + hour_h - 1],
            fill=color,
            outline=border,
            width=1,
        )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf
