"""Shared calendar data for the interactive website; no Discord message publishing."""
from __future__ import annotations

import calendar
import hashlib
import re
from dataclasses import dataclass
from datetime import date

import db.database as database
from db.database import connection

MEMBER_COLORS = ('#ffd6b8', '#b7dfd0', '#bad8ef', '#e3c4dc', '#d5cff0', '#f4df99')
_PRIVACY_READY_PATHS: set[str] = set()
_CALENDAR_VERSION: int = 1


def get_calendar_version() -> int:
    return _CALENDAR_VERSION


def bump_calendar_version() -> int:
    global _CALENDAR_VERSION
    _CALENDAR_VERSION += 1
    return _CALENDAR_VERSION


@dataclass(frozen=True)
class CalendarEntry:
    user_id: str
    name: str
    start_time: str
    end_time: str
    source: str = 'recurring'
    title: str = 'Lịch bận'
    reason: str = ''
    custom_color: str = ''
    entry_id: int | None = None
    is_public: bool = True

    @property
    def time_label(self):
        return 'Cả ngày' if (self.start_time, self.end_time) == ('00:00', '23:59') else f'{self.start_time}–{self.end_time}'

    @property
    def color(self):
        if re.fullmatch(r'#[0-9a-fA-F]{6}', self.custom_color):
            return self.custom_color.lower()
        return MEMBER_COLORS[int(hashlib.sha256(self.user_id.encode()).hexdigest()[:8], 16) % len(MEMBER_COLORS)]


async def ensure_calendar_privacy_columns(db) -> None:
    db_key = str(database.DB_PATH)
    if db_key in _PRIVACY_READY_PATHS:
        return
    for table in ('user_busy_schedule', 'busy_date_overrides'):
        rows = await db.execute_fetchall(f'PRAGMA table_info({table})')
        cols = {r['name'] for r in rows}
        if 'is_public' not in cols:
            await db.execute(f'ALTER TABLE {table} ADD COLUMN is_public INTEGER DEFAULT 1')
    _PRIVACY_READY_PATHS.add(db_key)


def month_entries(year, month, members, recurring, overrides) -> dict[int, list[CalendarEntry]]:
    """An explicit free-day override suppresses the recurring slot for that date."""
    result = {}
    recurring_by_user = {str(row['discord_id']): row for row in recurring}
    overrides_by_day = {(str(row['discord_id']), str(row['busy_date'])): row for row in overrides}
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        day_key = date(year, month, day).isoformat()
        entries = []
        for uid, name in members.items():
            override = overrides_by_day.get((uid, day_key))
            slot = override if override is not None else recurring_by_user.get(uid)
            if slot is None or slot['start_time'] is None or slot['end_time'] is None:
                continue
            slot = dict(slot)
            raw_pub = slot.get('is_public', 1)
            is_pub = True if raw_pub is None else bool(int(raw_pub))
            entries.append(CalendarEntry(
                uid, name, slot['start_time'], slot['end_time'], 'override' if override is not None else 'recurring',
                title=slot.get('title') or 'Lịch bận', reason=slot.get('reason') or '', custom_color=slot.get('color') or '',
                is_public=is_pub,
            ))
        if entries:
            result[day] = sorted(entries, key=lambda e: (e.start_time, e.name.casefold(), e.user_id))
    return result


async def guild_calendar_entries(guild, year: int, month: int):
    members = {str(m.id): m.display_name for m in guild.members if not m.bot}
    first = date(year, month, 1).isoformat()
    last = date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    async with connection() as db:
        await ensure_calendar_privacy_columns(db)
        recurring = await db.execute_fetchall('SELECT discord_id, start_time, end_time, title, reason, color, is_public FROM user_busy_schedule')
        overrides = await db.execute_fetchall(
            'SELECT discord_id, busy_date, start_time, end_time, title, reason, color, is_public FROM busy_date_overrides '
            'WHERE busy_date BETWEEN ? AND ?', (first, last),
        )
        imported = await db.execute_fetchall(
            'SELECT * FROM imported_busy_events WHERE busy_date BETWEEN ? AND ?', (first, last))
    result = month_entries(year, month, members, recurring, overrides)
    for row in imported:
        uid = str(row['discord_id'])
        if uid not in members:
            continue
        day = date.fromisoformat(row['busy_date']).day
        result.setdefault(day, []).append(CalendarEntry(
            uid, members[uid], row['start_time'], row['end_time'], 'imported', row['title'], row['reason'], row['color'], row['id'], True))
    for entries in result.values():
        entries.sort(key=lambda e: (e.start_time, e.name.casefold(), e.user_id))
    return result


async def community_calendar_data(bot, user_id: str, year: int, month: int, guild_id: str | None = None):
    # A signed personal link cannot inspect a server the user has not joined.
    accessible = [g for g in bot.guilds if g.get_member(int(user_id))]
    if guild_id:
        guild = next((g for g in accessible if str(g.id) == str(guild_id)), None)
        if guild is None:
            raise PermissionError('Bạn không có quyền xem lịch của server này.')
    else:
        guild = accessible[0] if accessible else None
    if guild is None:
        return {'guildId': None, 'guildName': '', 'guilds': [], 'events': [], 'year': year, 'month': month, 'userId': user_id}
    entries = await guild_calendar_entries(guild, year, month)
    events = []
    for day, rows in entries.items():
        day_key = date(year, month, day).isoformat()
        for entry in rows:
            if not entry.is_public and entry.user_id != user_id:
                continue
            events.append({
                'id': f'import:{entry.entry_id}' if entry.entry_id else f'{entry.user_id}:{day_key}',
                'entryId': entry.entry_id, 'userId': entry.user_id, 'name': entry.name,
                'date': day_key, 'start': entry.start_time, 'end': entry.end_time,
                'timeLabel': entry.time_label, 'source': entry.source, 'color': entry.color,
                'title': entry.title, 'reason': entry.reason,
                'isPublic': entry.is_public,
                'editable': entry.user_id == user_id,
            })
    return {
        'guildId': str(guild.id), 'guildName': guild.name,
        'guilds': [{'id': str(g.id), 'name': g.name} for g in accessible],
        'userId': user_id, 'year': year, 'month': month, 'events': events,
    }
