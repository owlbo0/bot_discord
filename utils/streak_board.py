"""Helper to maintain persistent, auto-updating GitHub Heatmap cards in #streak."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
import weakref
import discord
from discord.ext import commands

from config import local_now
from db.database import connection
from utils.channel_resolver import resolve_channel
from utils.github_heatmap_renderer import render_github_heatmap


DEFAULT_MIN_INTERVAL = 0.4


class _StreakBoardCoordinator:
    def __init__(self, min_interval: float = DEFAULT_MIN_INTERVAL):
        self.pending_timers: dict[tuple[int, str], asyncio.Task] = {}
        self.active_tasks: dict[tuple[int, str], asyncio.Task] = {}
        self.latest_args: dict[tuple[int, str], tuple[commands.Bot, discord.Guild]] = {}
        self.in_flight: set[tuple[int, str]] = set()
        self.dirty: set[tuple[int, str]] = set()
        self.rate_lock = asyncio.Lock()
        self.last_dispatch_mono: float = 0.0
        self.min_interval = min_interval


_coordinators: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, _StreakBoardCoordinator] = (
    weakref.WeakKeyDictionary()
)


def _get_coordinator() -> _StreakBoardCoordinator:
    loop = asyncio.get_running_loop()
    coord = _coordinators.get(loop)
    if coord is None:
        coord = _StreakBoardCoordinator()
        _coordinators[loop] = coord
    return coord


async def _run_paced_update(
    coord: _StreakBoardCoordinator,
    bot: commands.Bot,
    guild: discord.Guild,
    uid: str,
) -> bool:
    loop = asyncio.get_running_loop()
    async with coord.rate_lock:
        if coord.last_dispatch_mono > 0.0:
            wait = coord.min_interval - (loop.time() - coord.last_dispatch_mono)
            if wait > 0:
                await asyncio.sleep(wait)
        coord.last_dispatch_mono = loop.time()
        return await update_member_streak_board(bot, guild, uid)


async def _debounced_worker(
    coord: _StreakBoardCoordinator,
    key: tuple[int, str],
    delay: float,
) -> None:
    try:
        if delay > 0:
            await asyncio.sleep(delay)
    except asyncio.CancelledError:
        return
    finally:
        if coord.pending_timers.get(key) is asyncio.current_task():
            coord.pending_timers.pop(key, None)

    coord.in_flight.add(key)
    try:
        while True:
            coord.dirty.discard(key)
            bot, guild = coord.latest_args[key]
            uid = key[1]
            try:
                await _run_paced_update(coord, bot, guild, uid)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"[StreakBoard] Scheduled update failed for {uid}: {exc}")
            if key not in coord.dirty:
                break
    finally:
        coord.in_flight.discard(key)
        coord.dirty.discard(key)
        if coord.active_tasks.get(key) is asyncio.current_task():
            coord.active_tasks.pop(key, None)


def schedule_member_streak_board_update(
    bot: commands.Bot,
    guild: discord.Guild | None,
    discord_id: str | int,
    *,
    delay: float = 1.5,
) -> asyncio.Task | None:
    """Schedule a debounced, per-user coalesced, rate-paced streak card update."""
    if not guild:
        return None
    uid = str(discord_id)
    key = (guild.id, uid)
    coord = _get_coordinator()
    coord.latest_args[key] = (bot, guild)

    if key in coord.in_flight:
        coord.dirty.add(key)
        return coord.active_tasks.get(key)

    old_task = coord.pending_timers.pop(key, None)
    if old_task and not old_task.done():
        old_task.cancel()

    task = asyncio.create_task(_debounced_worker(coord, key, delay))
    coord.pending_timers[key] = task
    coord.active_tasks[key] = task
    return task


async def update_member_streak_board(
    bot: commands.Bot,
    guild: discord.Guild,
    discord_id: str | int,
) -> bool:
    """
    Generate or update the user's dedicated GitHub Contribution Heatmap message in #streak.
    """
    uid = str(discord_id)
    streak_ch = await resolve_channel(guild, "streak", bot=bot)
    if not streak_ch:
        return False

    today = local_now().date()
    today_str = today.isoformat()

    member = guild.get_member(int(uid))
    display_name = member.display_name if member else f"User-{uid}"
    username = member.name if member else f"user_{uid}"

    async with connection() as db:
        # Fetch user info or ensure user exists
        u_row = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak, mascot_url FROM users WHERE discord_id=?",
            (uid,),
        )
        if not u_row:
            await db.execute(
                "INSERT OR IGNORE INTO users(discord_id, username, joined_at, is_active) "
                "VALUES(?,?,CURRENT_TIMESTAMP,1)",
                (uid, username),
            )
            await db.commit()
            u_row = await db.execute_fetchall(
                "SELECT username, current_streak, max_streak, mascot_url FROM users WHERE discord_id=?",
                (uid,),
            )

        current_streak = (u_row[0]["current_streak"] if u_row else 0) or 0
        max_streak = (u_row[0]["max_streak"] if u_row else 0) or current_streak
        mascot_url = u_row[0]["mascot_url"] if u_row else None

        # Fetch configured targets
        t_rows = await db.execute_fetchall(
            "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
            (uid,),
        )
        user_targets = {r["category_name"]: r["target_value"] for r in t_rows}
        total_targets = len(user_targets)

        # Fetch completions today
        c_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1",
            (uid, today_str),
        )
        today_done_cats = {r["category_name"] for r in c_rows}
        done_today_count = len([c for c in user_targets if c in today_done_cats])

        # Fetch historical task completions for the last 24 weeks (168 days)
        cutoff_date = (today - timedelta(weeks=24)).isoformat()
        done_rows = await db.execute_fetchall(
            "SELECT calendar_date, COUNT(DISTINCT category_name) AS cnt "
            "FROM daily_target_completion "
            "WHERE discord_id=? AND calendar_date >= ? AND done=1 "
            "GROUP BY calendar_date",
            (uid, cutoff_date),
        )
        daily_counts = {str(r["calendar_date"]): int(r["cnt"]) for r in done_rows}

        # Check existing card message
        card_row = await db.execute_fetchall(
            "SELECT message_id, channel_id FROM user_streak_cards WHERE discord_id=?",
            (uid,),
        )

    # Render GitHub Heatmap PNG off the event loop
    buf = await asyncio.to_thread(
        render_github_heatmap,
        username=username,
        daily_done_counts=daily_counts,
        current_streak=current_streak,
        max_streak=max_streak,
        num_weeks=24,
        today=today,
    )
    file = discord.File(buf, filename="github_heatmap.png")

    # Member Discord Object
    member = guild.get_member(int(uid))
    display_name = member.display_name if member else username
    avatar_url = member.display_avatar.url if member and member.display_avatar else None

    # Embed color based on completion
    if total_targets > 0 and done_today_count >= total_targets:
        color = 0x39D353  # Neon green (Level 4: 100%)
    elif done_today_count > 0:
        color = 0x26A641  # Level 3
    else:
        color = 0x161B22 if current_streak == 0 else 0x0E4429

    embed = discord.Embed(
        title=f"{display_name.upper()} — CONTRIBUTION GRAPH",
        color=color,
        timestamp=local_now(),
    )
    if avatar_url:
        embed.set_author(name=f"{display_name} (@{username})", icon_url=avatar_url)

    embed.add_field(
        name="Chuỗi ngày hiện tại",
        value=f"## `{current_streak} ngày`",
        inline=True,
    )
    embed.add_field(
        name="Mục tiêu hôm nay",
        value=f"## `{done_today_count} / {total_targets}`",
        inline=True,
    )
    embed.set_image(url="attachment://github_heatmap.png")
    embed.set_footer(text="Cập nhật thời gian thực")

    # Edit or send message
    msg = None
    if card_row:
        old_msg_id = card_row[0]["message_id"]
        old_ch_id = card_row[0]["channel_id"]
        if str(streak_ch.id) == old_ch_id:
            try:
                msg = await streak_ch.fetch_message(int(old_msg_id))
                await msg.edit(embed=embed, attachments=[file])
            except Exception:
                msg = None

    if not msg:
        try:
            msg = await streak_ch.send(embed=embed, file=file)
            async with connection() as db:
                await db.execute(
                    "INSERT INTO user_streak_cards(discord_id, message_id, channel_id, updated_at) "
                    "VALUES(?,?,?,CURRENT_TIMESTAMP) "
                    "ON CONFLICT(discord_id) DO UPDATE SET message_id=excluded.message_id, channel_id=excluded.channel_id, updated_at=CURRENT_TIMESTAMP",
                    (uid, str(msg.id), str(streak_ch.id)),
                )
                await db.commit()
        except Exception as e:
            print(f"[StreakBoard] Failed to send card in #streak: {e}")
            return False

    return True


async def sync_all_streak_cards(bot: commands.Bot, guild: discord.Guild) -> int:
    """
    Ensure all challenge members (Host + allowed_users) have an up-to-date card in #streak.
    """
    from config import settings
    async with connection() as db:
        rows = await db.execute_fetchall("SELECT discord_id FROM allowed_users")

    user_ids = {str(settings.host_id)}
    for r in rows:
        user_ids.add(str(r["discord_id"]))

    coord = _get_coordinator()
    success_count = 0
    for uid in user_ids:
        try:
            ok = await _run_paced_update(coord, bot, guild, uid)
            if ok:
                success_count += 1
        except Exception as e:
            print(f"[StreakSync] Error updating streak card for {uid}: {e}")

    return success_count


async def remove_member_streak_card(bot: commands.Bot, guild: discord.Guild, discord_id: str | int):
    """Delete a user's streak card message from #streak and clear DB record."""
    uid = str(discord_id)
    async with connection() as db:
        row = await db.execute_fetchall(
            "SELECT message_id, channel_id FROM user_streak_cards WHERE discord_id=?",
            (uid,),
        )
        await db.execute("DELETE FROM user_streak_cards WHERE discord_id=?", (uid,))
        await db.commit()

    if row:
        try:
            streak_ch = guild.get_channel(int(row[0]["channel_id"]))
            if streak_ch:
                msg = await streak_ch.fetch_message(int(row[0]["message_id"]))
                await msg.delete()
        except Exception:
            pass
