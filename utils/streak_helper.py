"""Unified helper for streaks, whitelist checking, and daily completions."""
from __future__ import annotations

import os
from datetime import date, timedelta
from zoneinfo import ZoneInfo
import discord

from config import local_now, settings


def is_server_admin(member: discord.User | discord.Member | None) -> bool:
    """Return True if member is Host/Maintainer, Guild Owner, or has Administrator / Manage Server."""
    if not member:
        return False
    if member.id in (settings.host_id, settings.maintainer_id) and member.id != 0:
        return True
    guild = getattr(member, "guild", None)
    if guild is not None and getattr(guild, "owner_id", None) == member.id:
        return True
    perms = getattr(member, "guild_permissions", None)
    if perms is not None and (perms.administrator or perms.manage_guild):
        return True
    return False


async def is_user_allowed(db, discord_id: str | int) -> bool:
    """Allow all server members to use Xyallia freely; opt-in to Streak board is handled via /join."""
    return True


async def ensure_user_record(db, member: discord.User | discord.Member):
    """Ensure a record exists in the users table."""
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(member.id), member.name),
    )


async def refresh_user_streak(db, discord_id: str, as_of_date: date | None = None) -> int:
    """
    Recalculate and update current_streak and max_streak based on all_tasks_done=1 days.
    Streak increments for consecutive completed days ending either today or yesterday.
    """
    if as_of_date is None:
        as_of_date = local_now().date()

    rows = await db.execute_fetchall(
        "SELECT calendar_date FROM daily_completion "
        "WHERE discord_id=? AND all_tasks_done=1 ORDER BY calendar_date DESC",
        (discord_id,),
    )
    completed = {date.fromisoformat(str(row["calendar_date"])) for row in rows}

    streak = 0
    cursor = as_of_date

    # If today is not completed yet, check if streak from yesterday is still valid
    if cursor not in completed:
        cursor -= timedelta(days=1)

    while cursor in completed:
        streak += 1
        cursor -= timedelta(days=1)

    await db.execute(
        "UPDATE users SET current_streak=?, max_streak=MAX(max_streak, ?) "
        "WHERE discord_id=?",
        (streak, streak, discord_id),
    )
    return streak


async def evaluate_daily_completion(db, discord_id: str, target_date_str: str) -> bool:
    """
    Check if user completed ALL configured targets for target_date_str.
    Returns True if completed and updates daily_completion table.
    """
    target_rows = await db.execute_fetchall(
        "SELECT category_name FROM user_targets WHERE discord_id=?",
        (discord_id,),
    )
    if not target_rows:
        return False

    all_cats = {r["category_name"] for r in target_rows}

    done_rows = await db.execute_fetchall(
        "SELECT category_name FROM daily_target_completion "
        "WHERE discord_id=? AND calendar_date=? AND done=1",
        (discord_id, target_date_str),
    )
    done_cats = {r["category_name"] for r in done_rows}

    all_done = all_cats.issubset(done_cats)
    await db.execute(
        "INSERT OR REPLACE INTO daily_completion(discord_id, calendar_date, all_tasks_done) "
        "VALUES(?,?,?)",
        (discord_id, target_date_str, 1 if all_done else 0),
    )
    if all_done:
        as_of = date.fromisoformat(target_date_str)
        await refresh_user_streak(db, discord_id, as_of)

    return all_done
