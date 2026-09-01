import io
import calendar
from datetime import date
from pathlib import Path
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    pass

def get_fonts():
    fonts = {}
    try:
        fonts['header'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 28)
        fonts['weekday'] = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
        fonts['day'] = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
        fonts['day_bold'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 18)
        fonts['timeline'] = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 14)
        fonts['timeline_header'] = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 20)
    except IOError:
        default_font = ImageFont.load_default()
        fonts['header'] = default_font
        fonts['weekday'] = default_font
        fonts['day'] = default_font
        fonts['day_bold'] = default_font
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
    Render a month calendar as a PNG image.
    
    Args:
        year: Calendar year
        month: Calendar month (1-12)
        busy_dates: Optional dict mapping day-of-month to list of (start_hour, end_hour) busy slots.
                    Days with entries will be highlighted with a red indicator.
        today: Optional date to highlight as "today" with a blurple circle.
               Defaults to date.today().
    
    Returns:
        BytesIO containing the PNG image data, seeked to 0.
    """
    if busy_dates is None:
        busy_dates = {}
    if today is None:
        today = date.today()
        
    width, height = 820, 520
    bg_color = "#2b2d31"
    card_color = "#1e1f22"
    text_color = "#ffffff"
    muted_color = "#b5bac1"
    grid_color = "#3f4147"
    day_color = "#dcddde"
    today_color = "#5865f2"
    busy_color = "#ed4245"
    
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    
    # Draw card background (rounded rectangle)
    pad = 15
    draw.rounded_rectangle(
        [pad, pad, width - pad, height - pad],
        radius=10,
        fill=card_color,
        outline=grid_color,
        width=1
    )
    
    fonts = get_fonts()
    
    # Draw header
    month_names = ["", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6", 
                   "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"]
    header_text = f"{month_names[month]} {year}"
    
    bbox = draw.textbbox((0, 0), header_text, font=fonts['header'])
    header_w = bbox[2] - bbox[0]
    draw.text(((width - header_w) / 2, pad + 15), header_text, font=fonts['header'], fill=text_color)
    
    # Draw weekdays
    weekdays = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
    col_width = (width - 2 * pad - 20) / 7
    row_height = 65
    grid_start_y = pad + 70
    
    for i, wd in enumerate(weekdays):
        color = muted_color if i >= 5 else text_color
        bbox = draw.textbbox((0, 0), wd, font=fonts['weekday'])
        w = bbox[2] - bbox[0]
        x = pad + 10 + i * col_width + (col_width - w) / 2
        draw.text((x, grid_start_y), wd, font=fonts['weekday'], fill=color)
        
    # Draw grid
    cal = calendar.monthcalendar(year, month)
    cal_start_y = grid_start_y + 30
    
    for row_idx, week in enumerate(cal):
        for col_idx, day in enumerate(week):
            if day == 0:
                continue
                
            x_start = pad + 10 + col_idx * col_width
            y_start = cal_start_y + row_idx * row_height
            
            # Highlight today
            is_today = (today.year == year and today.month == month and today.day == day)
            if is_today:
                circle_radius = 16
                center_x = x_start + col_width / 2
                center_y = y_start + 20
                draw.ellipse(
                    [center_x - circle_radius, center_y - circle_radius,
                     center_x + circle_radius, center_y + circle_radius],
                    fill=today_color
                )
                
            # Draw day number
            day_str = str(day)
            font_to_use = fonts['day_bold'] if is_today else fonts['day']
            color_to_use = text_color if is_today else day_color
            
            bbox = draw.textbbox((0, 0), day_str, font=font_to_use)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            
            draw.text(
                (x_start + (col_width - w) / 2, y_start + 20 - h / 2 - 4),
                day_str,
                font=font_to_use,
                fill=color_to_use
            )
            
            # Draw busy indicator
            if day in busy_dates and busy_dates[day]:
                ind_r = 4
                ind_x = x_start + col_width / 2
                ind_y = y_start + 40
                draw.ellipse(
                    [ind_x - ind_r, ind_y - ind_r, ind_x + ind_r, ind_y + ind_r],
                    fill=busy_color
                )
                
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf

def render_day_hours(
    day_date: date,
    busy_hours: list[tuple[int, int]] | None = None,
) -> io.BytesIO:
    """
    Render a detailed 24-hour view for a single day showing busy slots.
    
    Args:
        day_date: The date to render
        busy_hours: List of (start_hour, end_hour) busy slots for this day
    
    Returns:
        BytesIO containing the PNG image data.
    """
    if busy_hours is None:
        busy_hours = []
        
    width, height = 300, 500
    bg_color = "#2b2d31"
    card_color = "#1e1f22"
    text_color = "#ffffff"
    grid_color = "#3f4147"
    busy_color = "#ed4245"
    free_color = "#2b2d31"
    
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    fonts = get_fonts()
    
    pad = 10
    draw.rounded_rectangle(
        [pad, pad, width - pad, height - pad],
        radius=8,
        fill=card_color,
        outline=grid_color,
        width=1
    )
    
    # Header
    header_str = day_date.strftime("%d/%m/%Y")
    bbox = draw.textbbox((0, 0), header_str, font=fonts['timeline_header'])
    hw = bbox[2] - bbox[0]
    draw.text(((width - hw) / 2, pad + 10), header_str, font=fonts['timeline_header'], fill=text_color)
    
    # Timeline
    timeline_y_start = pad + 50
    timeline_h = height - pad - 20 - timeline_y_start
    hour_h = timeline_h / 24
    
    is_busy = [False] * 24
    for start, end in busy_hours:
        start = max(0, min(23, start))
        end = max(0, min(24, end))
        for h in range(start, end):
            is_busy[h] = True
            
    left_margin = pad + 40
    bar_width = width - left_margin - pad - 20
    
    for h in range(24):
        y = timeline_y_start + h * hour_h
        
        if h % 3 == 0 or h == 0 or h == 23:
            label = f"{h:02d}:00"
            bbox = draw.textbbox((0, 0), label, font=fonts['timeline'])
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            draw.text((left_margin - tw - 10, y + (hour_h - th)/2 - 2), label, font=fonts['timeline'], fill=text_color)
            
        color = busy_color if is_busy[h] else free_color
        draw.rectangle(
            [left_margin, y + 1, left_margin + bar_width, y + hour_h - 1],
            fill=color,
            outline=grid_color
        )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf
