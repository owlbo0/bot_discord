"""Automated Scheduler in #deadline: 06:00 Kickoff, 23:00 Night Recap & Hourly Free-Time Reminders."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Literal
import discord
from discord.ext import commands, tasks
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import local_now, settings
from db.database import connection, get_setting, set_setting
from utils.stats_card import format_display_val
from utils.streak_helper import is_server_admin, is_user_allowed, evaluate_daily_completion
from utils.channel_resolver import resolve_channel
from utils.streak_board import schedule_member_streak_board_update
from cogs.voice_creator import active_sessions

CATEGORY_EMOJIS = {
    "meal": "🍲",
    "drink": "💧",
    "gym": "💪",
    "study": "📚",
    "sleep": "😴",
}


class ReminderScheduler(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler(timezone=settings.timezone)
        # 06:00 Morning Kickoff (allow up to 1 hour grace time if bot starts slightly late)
        self.scheduler.add_job(self.morning_kickoff, "cron", hour=6, minute=0, id="morning_6h", replace_existing=True, misfire_grace_time=3600)
        # 23:00 Night Recap
        self.scheduler.add_job(self.night_recap, "cron", hour=23, minute=0, id="night_23h", replace_existing=True, misfire_grace_time=3600)
        # 00:00 Midnight Reset (clean up and refresh #huong-dan, #streak, #calender)
        self.scheduler.add_job(self.daily_midnight_reset, "cron", hour=0, minute=0, id="midnight_0h", replace_existing=True, misfire_grace_time=3600)
        self.scheduler.start()

        # In-memory timestamp tracker: {user_id: datetime of last free-time reminder}
        self.last_free_reminded: dict[str, datetime] = {}
        # In-memory timestamp tracker: {user_id: datetime of last voice room reminder}
        self.last_voice_reminded: dict[str, datetime] = {}
        self.hourly_free_time_check.start()
        self.upcoming_schedule_reminder_check.start()

    def cog_unload(self):
        self.scheduler.shutdown(wait=False)
        self.hourly_free_time_check.cancel()
        self.upcoming_schedule_reminder_check.cancel()

    async def _get_target_channel(self, guild: discord.Guild | None = None) -> discord.TextChannel | None:
        """Find the designated #deadline channel (fallback to config or db)."""
        if guild:
            ch = await resolve_channel(guild, "deadline", bot=self.bot)
            if ch:
                return ch

        for g in self.bot.guilds:
            ch = await resolve_channel(g, "deadline", bot=self.bot)
            if ch:
                return ch

        ch_id = settings.channel_id
        if ch_id:
            ch = self.bot.get_channel(ch_id)
            if ch:
                return ch

        async with connection() as db:
            saved_id = await get_setting(db, "mission_channel_id")
            if saved_id:
                try:
                    ch = self.bot.get_channel(int(saved_id))
                    if ch:
                        return ch
                except ValueError:
                    pass
        return None

    async def _is_server_deadline_muted(self, db) -> bool:
        return (await get_setting(db, "deadline_muted_server") or "0") == "1"

    async def _is_user_deadline_muted(self, db, uid: str | int) -> bool:
        if await self._is_server_deadline_muted(db):
            return True
        return (await get_setting(db, f"deadline_muted_user_{uid}") or "0") == "1"

    async def morning_kickoff(self):
        """06:00 AM: Direct individual reminder to each member (only they see their own tasks, no icons)."""
        async with connection() as db:
            if await self._is_server_deadline_muted(db):
                return
            active_users = await db.execute_fetchall(
                "SELECT discord_id, username FROM users WHERE is_active=1"
            )
            if not active_users:
                return

            for u in active_users:
                uid = u["discord_id"]
                if not await is_user_allowed(db, uid) or await self._is_user_deadline_muted(db, uid):
                    continue

                targets = await db.execute_fetchall(
                    "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
                    (uid,),
                )
                if not targets:
                    continue

                target_parts = []
                for t in targets:
                    cat = t["category_name"]
                    disp = format_display_val(cat, t["target_value"])
                    target_parts.append(f"{cat.capitalize()} ({disp})")

                if not target_parts:
                    continue

                msg_text = f"Lời nhắc <@{uid}> - {', '.join(target_parts)}"

                # Send directly to the member so only they see their own message
                user = self.bot.get_user(int(uid))
                if not user:
                    try:
                        user = await self.bot.fetch_user(int(uid))
                    except Exception:
                        user = None

                sent_dm = False
                if user:
                    try:
                        await user.send(msg_text)
                        sent_dm = True
                    except Exception:
                        sent_dm = False

                if not sent_dm:
                    ch = await self._get_target_channel()
                    if ch:
                        try:
                            await ch.send(msg_text)
                        except Exception:
                            pass

    async def night_recap(self):
        """23:00 PM: Announce daily completion recap & evaluate streak rules in #deadline."""
        channel = await self._get_target_channel()
        if not channel:
            return

        today = local_now().date()
        today_str = today.isoformat()

        async with connection() as db:
            server_muted = await self._is_server_deadline_muted(db)
            active_users = await db.execute_fetchall(
                "SELECT discord_id, username, current_streak, max_streak FROM users WHERE is_active=1"
            )
            if not active_users:
                return

            lines = []
            updated_uids: list[str] = []
            for u in active_users:
                uid = u["discord_id"]
                if not await is_user_allowed(db, uid):
                    continue

                targets = await db.execute_fetchall(
                    "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
                    (uid,),
                )
                if not targets:
                    continue

                updated_uids.append(uid)

                comp_rows = await db.execute_fetchall(
                    "SELECT category_name FROM daily_target_completion "
                    "WHERE discord_id=? AND calendar_date=? AND done=1",
                    (uid, today_str),
                )
                done_cats = {r["category_name"] for r in comp_rows}

                recap_parts = []
                for t in targets:
                    cat = t["category_name"]
                    is_done = cat in done_cats
                    disp = format_display_val(cat, t["target_value"])
                    status_lbl = "Xong" if is_done else "Chưa"
                    recap_parts.append(f"{cat.capitalize()} ({disp}) [{status_lbl}]")

                # Check if user is currently inside an active voice room started before 23:00 (late completion in progress)
                is_currently_in_late_voice = False
                for ch_id, sess in active_sessions.items():
                    if int(uid) in sess.get("members", {}):
                        m_info = sess["members"][int(uid)]
                        if m_info.get("is_late_eligible", False):
                            is_currently_in_late_voice = True
                            break

                all_done = await evaluate_daily_completion(db, uid, today_str)

                if all_done:
                    lines.append(f"<@{uid}> — **Hoàn thành 100%** (" + ", ".join(recap_parts) + ")")
                elif is_currently_in_late_voice:
                    lines.append(f"<@{uid}> — **Đang trong phòng qua 23:00** (" + ", ".join(recap_parts) + ")")
                else:
                    # Failed today's challenge: streak resets to 0
                    await db.execute(
                        "UPDATE users SET current_streak=0 WHERE discord_id=?",
                        (uid,),
                    )
                    lines.append(f"<@{uid}> — **Chưa hoàn thành đủ mục tiêu** (" + ", ".join(recap_parts) + ")")

            await db.commit()

        if lines and not server_muted:
            embed = discord.Embed(
                title="TỔNG KẾT MỤC TIÊU TRONG NGÀY (23:00)",
                description="Dưới đây là kết quả hoàn thành hôm nay của các thành viên:\n\n" + "\n".join(lines),
                color=discord.Colour.purple(),
                timestamp=local_now(),
            )
            embed.set_footer(text="Kết quả được cập nhật trực tiếp vào bảng Streak.")
            await channel.send(embed=embed)

        if channel and channel.guild:
            for uid in updated_uids:
                schedule_member_streak_board_update(self.bot, channel.guild, uid, delay=0.5)

    @tasks.loop(minutes=15)
    async def hourly_free_time_check(self):
        """Every 15 minutes, check if any active user is currently in their FREE TIME and has pending voice tasks."""
        now = local_now()
        # Only remind between 07:00 and 22:30
        if now.hour < 7 or now.hour >= 23:
            return

        channel = await self._get_target_channel()
        if not channel:
            return

        today_str = now.date().isoformat()
        current_time_str = now.strftime("%H:%M")

        # Find all users currently inside voice channels in the guild
        guild = channel.guild
        voice_active_uids = {m.id for vc in guild.voice_channels for m in vc.members}

        async with connection() as db:
            if await self._is_server_deadline_muted(db):
                return
            active_users = await db.execute_fetchall(
                "SELECT discord_id FROM users WHERE is_active=1"
            )

            for u in active_users:
                uid = u["discord_id"]
                if not await is_user_allowed(db, uid) or await self._is_user_deadline_muted(db, uid):
                    continue

                # If user is currently in voice, skip reminder
                if int(uid) in voice_active_uids:
                    continue

                # Check if user has incomplete Study or Gym tasks today
                pending_voice_cats = []
                for cat in ("study", "gym"):
                    target_row = await db.execute_fetchall(
                        "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                        (uid, cat),
                    )
                    if not target_row:
                        continue

                    done_row = await db.execute_fetchall(
                        "SELECT 1 FROM daily_target_completion WHERE discord_id=? AND category_name=? AND calendar_date=? AND done=1",
                        (uid, cat, today_str),
                    )
                    if not done_row:
                        pending_voice_cats.append((cat, target_row[0]["target_value"]))

                if not pending_voice_cats:
                    continue  # No pending study/gym

                # Check user's schedule to see if they are currently FREE
                is_busy = False
                # 1. Check one-day override first
                override = await db.execute_fetchall(
                    "SELECT start_time, end_time FROM busy_date_overrides WHERE discord_id=? AND busy_date=?",
                    (uid, today_str),
                )
                if override:
                    sh, eh = override[0]["start_time"], override[0]["end_time"]
                    if sh is not None and eh is not None:
                        if sh <= current_time_str <= eh:
                            is_busy = True
                else:
                    # 2. Check general recurring busy schedule
                    normal = await db.execute_fetchall(
                        "SELECT start_time, end_time FROM user_busy_schedule WHERE discord_id=?",
                        (uid,),
                    )
                    if normal:
                        sh, eh = normal[0]["start_time"], normal[0]["end_time"]
                        if sh <= current_time_str <= eh:
                            is_busy = True

                # Imported schedules can contain several separate busy slots in a day.
                imported_busy = await db.execute_fetchall(
                    'SELECT 1 FROM imported_busy_events WHERE discord_id=? AND busy_date=? '
                    'AND start_time<=? AND end_time>=? LIMIT 1',
                    (uid, today_str, current_time_str, current_time_str),
                )
                if is_busy or imported_busy:
                    continue  # User is in busy slot, do not disturb

                # User is FREE and has unfinished tasks!
                # Rate limit: remind at most once per 55 minutes
                last_time = self.last_free_reminded.get(uid)
                if last_time and (now - last_time) < timedelta(minutes=55):
                    continue

                self.last_free_reminded[uid] = now

                # Send reminder to the channel
                remind_parts = [f"{c.capitalize()} ({v})" for c, v in pending_voice_cats]
                remind_msg = f"<@{uid}> - chưa hoàn thành nhiệm vụ: {', '.join(remind_parts)}"
                try:
                    await channel.send(remind_msg)
                except Exception:
                    pass

    @hourly_free_time_check.before_loop
    async def before_hourly_check(self):
        await self.bot.wait_until_ready()

    @tasks.loop(minutes=1)
    async def upcoming_schedule_reminder_check(self):
        await self.send_upcoming_schedule_reminders()

    @upcoming_schedule_reminder_check.before_loop
    async def before_schedule_reminder_check(self):
        await self.bot.wait_until_ready()

    async def _send_private_dm(self, uid: str, text: str) -> bool:
        try:
            uid_int = int(uid)
        except (ValueError, TypeError):
            return False
        user = self.bot.get_user(uid_int)
        if not user:
            try:
                user = await self.bot.fetch_user(uid_int)
            except Exception:
                return False
        try:
            await user.send(text)
            return True
        except Exception:
            return False

    async def send_upcoming_schedule_reminders(self, now: datetime | None = None, lead_minutes: int = 60) -> int:
        now = now or local_now()
        today = now.date()
        today_str = today.isoformat()
        tomorrow_str = (today + timedelta(days=1)).isoformat()
        lead = timedelta(minutes=lead_minutes)

        async with connection() as db:
            await db.execute(
                "CREATE TABLE IF NOT EXISTS schedule_reminders_sent ("
                "reminder_key TEXT PRIMARY KEY, discord_id TEXT NOT NULL, "
                "event_date TEXT NOT NULL, sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            imported = await db.execute_fetchall(
                "SELECT id, discord_id, busy_date, start_time, end_time, title, reason "
                "FROM imported_busy_events WHERE busy_date IN (?, ?)",
                (today_str, tomorrow_str),
            )
            overrides = await db.execute_fetchall(
                "SELECT discord_id, busy_date, start_time, end_time, title, reason "
                "FROM busy_date_overrides WHERE busy_date IN (?, ?) AND start_time IS NOT NULL",
                (today_str, tomorrow_str),
            )
            candidates = []
            for row in imported:
                candidates.append((
                    f"imported:{row['id']}:{row['busy_date']}:{row['start_time']}",
                    str(row['discord_id']),
                    str(row['busy_date']),
                    str(row['start_time']),
                    str(row['end_time'] or ''),
                    str(row['title'] or 'Lịch đã đăng ký').strip() or 'Lịch đã đăng ký',
                    str(row['reason'] or '').strip(),
                ))
            for row in overrides:
                st = str(row['start_time'] or '')
                et = str(row['end_time'] or '')
                if st == '00:00' and et == '23:59':
                    continue
                candidates.append((
                    f"override:{row['discord_id']}:{row['busy_date']}:{st}",
                    str(row['discord_id']),
                    str(row['busy_date']),
                    st,
                    et,
                    str(row['title'] or 'Lịch bận đã đăng ký').strip() or 'Lịch bận đã đăng ký',
                    str(row['reason'] or '').strip(),
                ))

            sent_count = 0
            for key, uid, day_str, start_str, end_str, title, reason in candidates:
                try:
                    ev_date = date.fromisoformat(day_str)
                    hh, mm = map(int, start_str.split(':'))
                    event_start = datetime(ev_date.year, ev_date.month, ev_date.day, hh, mm, tzinfo=now.tzinfo)
                except (ValueError, TypeError):
                    continue

                remind_at = event_start - lead
                if not (remind_at <= now < event_start):
                    continue

                already = await db.execute_fetchall(
                    "SELECT 1 FROM schedule_reminders_sent WHERE reminder_key=?",
                    (key,),
                )
                if already:
                    continue

                mins_left = max(1, round((event_start - now).total_seconds() / 60))
                countdown = "1 giờ nữa" if 55 <= mins_left <= 65 else f"{mins_left} phút nữa"
                date_vn = ev_date.strftime("%d/%m/%Y")
                time_range = f"{start_str} – {end_str}" if end_str else start_str
                dm_text = (
                    f"Hôm nay bạn <@{uid}> có lịch **{title}**\n"
                    f"• Thời gian: **{time_range}** ({date_vn}) · còn **{countdown}** hãy chuẩn bị"
                )

                if await self._send_private_dm(uid, dm_text):
                    await db.execute(
                        "INSERT OR IGNORE INTO schedule_reminders_sent(reminder_key, discord_id, event_date) VALUES(?,?,?)",
                        (key, uid, day_str),
                    )
                    sent_count += 1

            if sent_count:
                cutoff = (today - timedelta(days=30)).isoformat()
                await db.execute("DELETE FROM schedule_reminders_sent WHERE event_date < ?", (cutoff,))
                await db.commit()
            return sent_count

    async def daily_midnight_reset(self):
        """00:00 AM: Reset messages and refresh status across #huong-dan, #streak, and #calender."""
        for guild in self.bot.guilds:
            # 1. Reset #huong-dan: Clean non-bot chatter, keep only the single dashboard panel
            try:
                huongdan_ch = await resolve_channel(guild, "huongdan", bot=self.bot)
                if huongdan_ch:
                    async with connection() as db:
                        panel_msg_id = await get_setting(db, "panel_message_id")
                    if panel_msg_id:
                        await huongdan_ch.purge(limit=50, check=lambda m: str(m.id) != str(panel_msg_id))
            except Exception as e:
                print(f"[DailyReset] huongdan cleanup error: {e}")

            # 2. Reset #streak: Update GitHub Heatmap cards for all active members into new day
            try:
                from utils.streak_board import sync_all_streak_cards
                await sync_all_streak_cards(self.bot, guild)
            except Exception as e:
                print(f"[DailyReset] streak cards refresh error: {e}")

            # 3. Reset #calender: Purge old month posts and publish refreshed month calendar
            try:
                cal_ch = await resolve_channel(guild, "calendar", bot=self.bot)
                if cal_ch:
                    await cal_ch.purge(limit=20, check=lambda m: m.author.id == self.bot.user.id)
                    from utils.calendar_image import render_month_calendar
                    today = local_now().date()
                    buf = render_month_calendar(today.year, today.month, today=today)
                    file = discord.File(buf, filename="calendar_month.png")
                    c_embed = discord.Embed(
                        title=f"📅 LỊCH THÁNG {today.month}/{today.year} — BẮT ĐẦU NGÀY MỚI",
                        description=f"Hôm nay là ngày **{today.strftime('%d/%m/%Y')}**.\nLịch trình và các khung giờ bận được đồng bộ tự động từ Google Calendar.",
                        color=discord.Colour.blurple(),
                        timestamp=local_now(),
                    )
                    c_embed.set_image(url="attachment://calendar_month.png")
                    from cogs.calendar_sync import CalendarBoardView
                    await cal_ch.send(embed=c_embed, file=file, view=CalendarBoardView(self.bot))
            except Exception as e:
                print(f"[DailyReset] calender refresh error: {e}")

    @commands.hybrid_command(name="end", description="Tắt / bật lại thông báo nhắc nhở ở kênh #deadline")
    async def end_deadline_reminders(self, ctx, scope: Literal["me", "server"] = "me"):
        if scope == "server" and not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có thể tắt thông báo `#deadline` cho cả server. Bạn dùng `/end` (mặc định) để tắt riêng cho mình nhé.", ephemeral=True)

        key = "deadline_muted_server" if scope == "server" else f"deadline_muted_user_{ctx.author.id}"
        async with connection() as db:
            currently_muted = (await get_setting(db, key) or "0") == "1"
            next_val = "0" if currently_muted else "1"
            await set_setting(db, key, next_val)
            await db.commit()

        if scope == "server":
            msg = (
                "🔔 Đã **bật lại** thông báo nhắc nhở tại kênh `#deadline` cho toàn server."
                if currently_muted
                else "🔕 Đã **tắt** toàn bộ thông báo nhắc nhở tại kênh `#deadline` cho cả server (tính Streak ngầm lúc 23:00 vẫn giữ nguyên). Gõ `/end server` lần nữa để bật lại."
            )
        else:
            msg = (
                "🔔 Đã **bật lại** thông báo nhắc nhở `#deadline` cho bạn."
                if currently_muted
                else "🔕 Đã **tắt** thông báo nhắc nhở `#deadline` cho riêng bạn (không còn bị tag nhắc mỗi giờ). Gõ `/end` lần nữa để bật lại."
            )
        await ctx.reply(msg, ephemeral=True)

    @commands.command(name="daily_reset_now", description="Admin: Kích hoạt dọn dẹp và reset tin nhắn các kênh (huong-dan, streak, calendar)")
    async def daily_reset_now(self, ctx):
        if not is_server_admin(ctx.author):
            return await ctx.send("Chỉ Chủ server hoặc Quản trị viên mới có quyền thực hiện thao tác này.", ephemeral=True)
        await ctx.defer(ephemeral=True)
        await self.daily_midnight_reset()
        await ctx.send("Đã thực hiện dọn dẹp và làm mới các kênh thành công.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(ReminderScheduler(bot))
