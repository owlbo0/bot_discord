"""Google Calendar background sync cog: reads group iCal feed and updates busy schedules."""
from __future__ import annotations

import unicodedata
from datetime import date, timedelta
import discord
from discord.ext import commands, tasks

from config import local_now, settings
from db.database import connection, get_setting, set_setting
from utils.calendar_sync import (
    DEFAULT_CALENDAR_URL,
    fetch_ics_text,
    parse_ics_events,
    CalendarEvent,
)
from utils.channel_resolver import resolve_channel
from utils.calendar_image import render_month_calendar


def _normalize_name(s: str) -> str:
    """Normalize string for fuzzy matching (lowercase, strip diacritics and special characters)."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s.lower() if c.isalnum())


class CalendarSync(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.auto_sync_calendar.start()

    def cog_unload(self):
        self.auto_sync_calendar.cancel()

    async def _match_user(self, db, tag: str, guild: discord.Guild | None) -> str | None:
        """Match event tag (e.g. 'khoa', 'rippomap') to a discord_id."""
        tag_norm = _normalize_name(tag)
        if not tag_norm:
            return None

        # 1. Check in database users table
        u_rows = await db.execute_fetchall("SELECT discord_id, username FROM users")
        for r in u_rows:
            uid = r["discord_id"]
            uname = r["username"] or ""
            if _normalize_name(uname) == tag_norm or tag_norm in _normalize_name(uname):
                return uid

        # 2. Check guild members (display_name, global_name)
        if guild:
            for m in guild.members:
                if m.bot:
                    continue
                disp_norm = _normalize_name(m.display_name)
                name_norm = _normalize_name(m.name)
                if tag_norm in (disp_norm, name_norm) or tag_norm in disp_norm or disp_norm in tag_norm:
                    return str(m.id)

        return None

    async def sync_events(self, url: str) -> tuple[int, list[str]]:
        """Download iCal, parse events, and store busy overrides in Database."""
        ics_text = await fetch_ics_text(url)
        events = parse_ics_events(ics_text)

        today = local_now().date()
        cutoff = today + timedelta(days=30)
        synced_count = 0
        details: list[str] = []

        guild = None
        if settings.guild_id:
            guild = self.bot.get_guild(settings.guild_id)
        if not guild and self.bot.guilds:
            guild = self.bot.guilds[0]

        async with connection() as db:
            for ev in events:
                # Filter events within 30 days
                if ev.event_date < today or ev.event_date > cutoff:
                    continue

                if not ev.user_tag:
                    continue

                matched_uid = await self._match_user(db, ev.user_tag, guild)
                if not matched_uid:
                    continue

                date_str = ev.event_date.isoformat()
                # Insert or update busy_date_overrides
                await db.execute(
                    "INSERT INTO busy_date_overrides(discord_id, busy_date, start_time, end_time, updated_at) "
                    "VALUES(?,?,?,?,CURRENT_TIMESTAMP) "
                    "ON CONFLICT(discord_id, busy_date) DO UPDATE SET "
                    "start_time=excluded.start_time, end_time=excluded.end_time, updated_at=CURRENT_TIMESTAMP",
                    (matched_uid, date_str, ev.start_time, ev.end_time),
                )
                synced_count += 1
                time_range = "Cả ngày" if ev.is_all_day else f"{ev.start_time}–{ev.end_time}"
                details.append(f"• <@{matched_uid}>: Ngày `{date_str}` ({time_range}) — *{ev.summary}*")

            await db.commit()

        return synced_count, details

    @tasks.loop(minutes=30)
    async def auto_sync_calendar(self):
        """Automatically sync calendar feed every 30 minutes."""
        try:
            async with connection() as db:
                saved_url = await get_setting(db, "calendar_ics_url")
                url = saved_url or DEFAULT_CALENDAR_URL

            await self.sync_events(url)
        except Exception as e:
            print(f"[CalendarSync] Lỗi tự động đồng bộ: {e}")

    @auto_sync_calendar.before_loop
    async def before_auto_sync(self):
        await self.bot.wait_until_ready()

    @commands.hybrid_command(name="calendar_sync", description="Host/Maintainer đồng bộ lịch nhóm Google Calendar ngay lập tức")
    async def calendar_sync(self, ctx, url: str | None = None):
        """Manual trigger to sync calendar and optionally save new ics URL."""
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
            return await ctx.reply("❌ Chỉ Host hoặc Maintainer mới có quyền đồng bộ lịch.", ephemeral=True)

        await ctx.defer(ephemeral=True)

        async with connection() as db:
            if url:
                await set_setting(db, "calendar_ics_url", url.strip())
                target_url = url.strip()
            else:
                saved = await get_setting(db, "calendar_ics_url")
                target_url = saved or DEFAULT_CALENDAR_URL

        try:
            count, details = await self.sync_events(target_url)
            msg = f"📅 **Đồng bộ Lịch Google Nhóm thành công!**\nĐã cập nhật **{count} sự kiện bận** trong 30 ngày tới."
            if details:
                msg += "\n\n" + "\n".join(details[:10])
                if len(details) > 10:
                    msg += f"\n*... và {len(details) - 10} sự kiện khác.*"
            else:
                msg += "\n*(Chưa có sự kiện nào gắn tag [tên] trong 30 ngày tới trên lịch)*"

            await ctx.send(msg, ephemeral=True)

            # Also post update to #calender channel
            if ctx.guild:
                cal_ch = await resolve_channel(ctx.guild, "calendar", bot=self.bot)
                if cal_ch and count > 0:
                    today = local_now().date()
                    buf = render_month_calendar(today.year, today.month, today=today)
                    file = discord.File(buf, filename="calendar_month.png")
                    c_embed = discord.Embed(
                        title=f"📅 CẬP NHẬT LỊCH THÁNG {today.month}/{today.year}",
                        description=f"Host vừa đồng bộ **{count} sự kiện bận** từ Google Calendar vào hệ thống.",
                        color=discord.Colour.blurple(),
                        timestamp=local_now(),
                    )
                    c_embed.set_image(url="attachment://calendar_month.png")
                    await cal_ch.send(embed=c_embed, file=file)
        except Exception as e:
            await ctx.send(f"❌ Lỗi khi đồng bộ lịch: `{e}`", ephemeral=True)

    @commands.hybrid_command(name="calendar_status", description="Xem trạng thái đồng bộ và lịch bận sắp tới từ Google Calendar")
    async def calendar_status(self, ctx):
        """Check current calendar integration status and upcoming busy overrides."""
        today_str = local_now().date().isoformat()
        async with connection() as db:
            saved_url = await get_setting(db, "calendar_ics_url")
            rows = await db.execute_fetchall(
                "SELECT discord_id, busy_date, start_time, end_time FROM busy_date_overrides "
                "WHERE busy_date >= ? ORDER BY busy_date, start_time LIMIT 15",
                (today_str,),
            )

        active_url = "Đã kết nối (Lịch nhóm)" if saved_url or DEFAULT_CALENDAR_URL else "Chưa cài đặt"
        embed = discord.Embed(
            title="📅 TRẠNG THÁI ĐỒNG BỘ GOOGLE CALENDAR",
            description=f"• **Kết nối:** `{active_url}`\n• **Tự động quét:** Cứ mỗi **30 phút**\n\n**📌 Lịch bận sắp tới của các thành viên:**",
            color=discord.Colour.blue(),
            timestamp=local_now(),
        )

        if rows:
            lines = []
            for r in rows:
                time_disp = "Cả ngày" if not r["start_time"] else f"{r['start_time']}–{r['end_time']}"
                lines.append(f"• <@{r['discord_id']}>: Ngày `{r['busy_date']}` ({time_disp})")
            embed.add_field(name="Lịch bận đã ghi nhận", value="\n".join(lines), inline=False)
        else:
            embed.add_field(name="Lịch bận", value="*Hiện tại chưa có lịch bận nào được ghi nhận.*", inline=False)

        embed.set_footer(text="Ghi [tên] ở tiêu đề sự kiện Google Calendar để bot tự nhận diện")
        await ctx.reply(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(CalendarSync(bot))
