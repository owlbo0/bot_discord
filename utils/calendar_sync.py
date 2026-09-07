"""Google Calendar iCal (.ics) parser for community busy schedule sync."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
import aiohttp

DEFAULT_CALENDAR_URL = (
    "https://calendar.google.com/calendar/ical/"
    "9337e47fbd8f57abd400f6be52c9fae23d968634c77153ed291b8c0b6c342272%40group.calendar.google.com/"
    "private-cf4383e0b0ca3f9ee4539ac5cde06840/basic.ics"
)

VIETNAM_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _unfold_ics_lines(text: str) -> list[str]:
    """Unfold RFC 5545 lines (lines starting with space/tab are continuations)."""
    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    unfolded: list[str] = []
    for line in raw_lines:
        if not line:
            continue
        if line.startswith(" ") or line.startswith("\t"):
            if unfolded:
                unfolded[-1] += line[1:]
            else:
                unfolded.append(line.lstrip())
        else:
            unfolded.append(line)
    return unfolded


def _parse_ics_datetime(val_str: str) -> datetime | date:
    """Parse iCal datetime or date string into Vietnam timezone aware datetime or date."""
    clean = val_str.strip()
    # Format DATE: YYYYMMDD
    if len(clean) == 8 and clean.isdigit():
        return date(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))

    # Format DATETIME with Z: YYYYMMDDTHHMMSSZ (UTC)
    if clean.endswith("Z"):
        dt_utc = datetime.strptime(clean[:-1], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
        return dt_utc.astimezone(VIETNAM_TZ)

    # Format DATETIME local: YYYYMMDDTHHMMSS
    if "T" in clean:
        dt_local = datetime.strptime(clean[:15], "%Y%m%dT%H%M%S")
        return dt_local.replace(tzinfo=VIETNAM_TZ)

    return date.today()


def extract_user_tag(summary: str) -> tuple[str | None, str]:
    """
    Extract user tag from summary.
    Examples:
        "[khoa] Đi học" -> ("khoa", "Đi học")
        "khoa: Đi học"  -> ("khoa", "Đi học")
        "@khoa Đi học"  -> ("khoa", "Đi học")
    """
    s = summary.strip()
    bracket_match = re.match(r"^\[\s*([a-zA-Z0-9_\.\-]+)\s*\]\s*(.*)$", s)
    if bracket_match:
        return bracket_match.group(1).lower(), bracket_match.group(2).strip()

    colon_match = re.match(r"^([a-zA-Z0-9_\.\-]+)\s*:\s*(.*)$", s)
    if colon_match:
        return colon_match.group(1).lower(), colon_match.group(2).strip()

    at_match = re.match(r"^@([a-zA-Z0-9_\.\-]+)\s+(.*)$", s)
    if at_match:
        return at_match.group(1).lower(), at_match.group(2).strip()

    return None, s


class CalendarEvent:
    def __init__(
        self,
        summary: str,
        user_tag: str | None,
        event_date: date,
        start_time: str | None,
        end_time: str | None,
        is_all_day: bool = False,
    ):
        self.summary = summary
        self.user_tag = user_tag
        self.event_date = event_date
        self.start_time = start_time
        self.end_time = end_time
        self.is_all_day = is_all_day

    def __repr__(self) -> str:
        return (
            f"<CalendarEvent tag={self.user_tag} date={self.event_date} "
            f"{self.start_time}-{self.end_time} summary='{self.summary}'>"
        )


async def fetch_ics_text(url: str) -> str:
    """Fetch ics data via HTTP request."""
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            resp.raise_for_status()
            return await resp.text()


def parse_ics_events(ics_text: str) -> list[CalendarEvent]:
    """Parse unfolded lines of ics into list of CalendarEvent."""
    lines = _unfold_ics_lines(ics_text)
    events: list[CalendarEvent] = []

    in_event = False
    cur_props: dict[str, str] = {}

    for line in lines:
        line_clean = line.strip()
        if line_clean == "BEGIN:VEVENT":
            in_event = True
            cur_props = {}
            continue
        elif line_clean == "END:VEVENT":
            if in_event:
                ev = _process_event_props(cur_props)
                if ev:
                    events.append(ev)
            in_event = False
            continue

        if in_event and ":" in line:
            key_part, val_part = line.split(":", 1)
            prop_name = key_part.split(";")[0].strip().upper()
            cur_props[prop_name] = val_part.strip()

    return events


def _process_event_props(props: dict[str, str]) -> CalendarEvent | None:
    summary_raw = props.get("SUMMARY", "").replace("\\,", ",").replace("\\;", ";")
    if not summary_raw:
        return None

    user_tag, clean_summary = extract_user_tag(summary_raw)

    dtstart_raw = props.get("DTSTART")
    dtend_raw = props.get("DTEND")
    if not dtstart_raw:
        return None

    dt_start = _parse_ics_datetime(dtstart_raw)
    dt_end = _parse_ics_datetime(dtend_raw) if dtend_raw else None

    # Handle All-Day event (DTSTART is date)
    if isinstance(dt_start, date) and not isinstance(dt_start, datetime):
        event_date = dt_start
        return CalendarEvent(
            summary=clean_summary or summary_raw,
            user_tag=user_tag,
            event_date=event_date,
            start_time=None,  # All day busy
            end_time=None,
            is_all_day=True,
        )

    # Handle Timed event (DTSTART is datetime in Vietnam TZ)
    event_date = dt_start.date()
    start_time_str = dt_start.strftime("%H:%M")

    if dt_end and isinstance(dt_end, datetime):
        end_time_str = dt_end.strftime("%H:%M")
    else:
        end_time_str = "23:59"

    return CalendarEvent(
        summary=clean_summary or summary_raw,
        user_tag=user_tag,
        event_date=event_date,
        start_time=start_time_str,
        end_time=end_time_str,
        is_all_day=False,
    )
