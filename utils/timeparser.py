"""Rule-based parser for Vietnamese weekly busy schedules.

Examples: ``8h-17h thứ 2-4 + 7h-11h thứ 3, chủ nhật``.
The result uses ISO weekdays: Monday=0 ... Sunday=6.
"""
from dataclasses import dataclass
import re

DAY = {"2": 0, "3": 1, "4": 2, "5": 3, "6": 4, "7": 5, "cn": 6, "chunhat": 6, "chủnhật": 6}

@dataclass(frozen=True)
class BusySlot:
    weekday: int
    start_time: str
    end_time: str

def _time(value: str) -> str:
    m = re.fullmatch(r"\s*(\d{1,2})(?:h|:)(\d{2})?\s*", value.lower())
    if not m or int(m.group(1)) > 23 or (m.group(2) and int(m.group(2)) > 59):
        raise ValueError(f"Giờ không hợp lệ: {value}")
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"

def _days(value: str) -> list[int]:
    value = re.sub(r"\s+", "", value.lower()).replace("thứ", "thu")
    value = value.replace("chủnhật", "cn").replace("chunhat", "cn")
    value = re.sub(r"thu([2-7])", r"\1", value)
    found: list[int] = []
    for part in re.split(r"[,;]", value):
        if not part: continue
        if "-" in part and not part.startswith("thu-"):
            a, b = part.split("-", 1)
            if a not in DAY or b not in DAY: raise ValueError(f"Thứ không hợp lệ: {part}")
            x, y = DAY[a], DAY[b]
            seq = list(range(x, y + 1)) if x <= y else list(range(x, 7)) + list(range(0, y + 1))
            found.extend(seq)
        else:
            key = part.replace("thu", "")
            if key not in DAY: raise ValueError(f"Thứ không hợp lệ: {part}")
            found.append(DAY[key])
    return list(dict.fromkeys(found))

def parse_schedule(text: str) -> list[BusySlot]:
    """Parse one or more ``time + weekdays`` groups into sorted slots."""
    if not text or not text.strip(): raise ValueError("Lịch bận không được để trống")
    groups = [g.strip() for g in re.split(r"\s*\+\s*", text) if g.strip()]
    result: list[BusySlot] = []
    for group in groups:
        m = re.match(r"^\s*(\d{1,2}(?:h|:)(?:\d{2})?)\s*-\s*(\d{1,2}(?:h|:)(?:\d{2})?)\s+(.+?)\s*$", group, re.I)
        if not m: raise ValueError(f"Không hiểu nhóm lịch: {group}")
        start, end = _time(m.group(1)), _time(m.group(2))
        if start >= end: raise ValueError("Giờ bắt đầu phải trước giờ kết thúc")
        for day in _days(m.group(3)): result.append(BusySlot(day, start, end))
    return sorted(result, key=lambda x: (x.weekday, x.start_time))
