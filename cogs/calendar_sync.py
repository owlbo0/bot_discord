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
from utils.streak_helper import is_server_admin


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
        """Match event tag (e.g. 'khoa', 'rippomap') to a discord_id scoped to guild when available."""
        tag_norm = _normalize_name(tag)
        if not tag_norm:
            return None

        if guild:
            for m in guild.members:
                if m.bot:
                    continue
                disp_norm = _normalize_name(m.display_name)
                name_norm = _normalize_name(m.name)
                if tag_norm in (disp_norm, name_norm) or tag_norm in disp_norm or disp_norm in tag_norm:
                    return str(m.id)
            return None

        u_rows = await db.execute_fetchall("SELECT discord_id, username FROM users")
        for r in u_rows:
            uid = r["discord_id"]
            uname = r["username"] or ""
            if _normalize_name(uname) == tag_norm or tag_norm in _normalize_name(uname):
                return uid
        return None

    async def sync_events(self, url: str, guild: discord.Guild | None = None) -> tuple[int, list[str]]:
        """Download iCal, parse events, and store busy overrides in Database."""
        ics_text = await fetch_ics_text(url)
        events = parse_ics_events(ics_text)

        today = local_now().date()
        cutoff = today + timedelta(days=30)
        synced_count = 0
        details: list[str] = []

        if guild is None:
            if settings.guild_id:
                guild = self.bot.get_guild(settings.guild_id)
            if not guild and self.bot.guilds:
                guild = self.bot.guilds[0]

        async with connection() as db:
            for ev in events:
                if ev.event_date < today or ev.event_date > cutoff:
                    continue
                if not ev.user_tag:
                    continue
                matched_uid = await self._match_user(db, ev.user_tag, guild)
                if not matched_uid:
                    continue

                date_str = ev.event_date.isoformat()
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
        """Automatically sync each guild's calendar feed every 30 minutes."""
        try:
            for guild in list(self.bot.guilds):
                async with connection() as db:
                    enabled = await get_setting(db, "calendar_auto_sync_enabled", guild.id, fallback_global=True)
                    if enabled == "0":
                        continue
                    saved_url = await get_setting(db, "calendar_ics_url", guild.id)
                    if not saved_url and (not settings.guild_id or guild.id == settings.guild_id):
                        saved_url = DEFAULT_CALENDAR_URL
                if not saved_url:
                    continue
                try:
                    await self.sync_events(saved_url, guild=guild)
                except Exception as ge:
                    print(f"[CalendarSync] Lỗi tự động đồng bộ guild {guild.id}: {ge}")
        except Exception as e:
            print(f"[CalendarSync] Lỗi tự động đồng bộ: {e}")

    @auto_sync_calendar.before_loop
    async def before_auto_sync(self):
        await self.bot.wait_until_ready()

    @commands.hybrid_command(name="calendar_link", aliases=["calendar_sync"], description="Gắn link Google Calendar (.ics) chung cho server và đồng bộ ngay")
    async def calendar_sync(self, ctx, url: str | None = None):
        """Manual trigger to sync calendar and optionally save new ics URL."""
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền gắn/đồng bộ lịch chung.", ephemeral=True)

        await ctx.defer(ephemeral=True)

        gid = ctx.guild.id if ctx.guild else 0
        async with connection() as db:
            if url:
                await set_setting(db, "calendar_ics_url", url.strip(), gid)
                await db.commit()
                target_url = url.strip()
            else:
                saved = await get_setting(db, "calendar_ics_url", gid)
                target_url = saved or DEFAULT_CALENDAR_URL

        if not target_url:
            return await ctx.send("Chưa có link Google Calendar (.ics) cho server này. Hãy nhập: `/calendar_link <url>`", ephemeral=True)

        try:
            count, details = await self.sync_events(target_url, guild=ctx.guild)
            await ctx.send("Đã thực hiện đồng bộ lịch thành công.", ephemeral=True)

            # Also post update to #calender channel
            if ctx.guild:
                cal_ch = await resolve_channel(ctx.guild, "calendar", bot=self.bot)
                if cal_ch and count > 0:
                    today = local_now().date()
                    buf = render_month_calendar(today.year, today.month, today=today)
                    file = discord.File(buf, filename="calendar_month.png")
                    c_embed = discord.Embed(
                        title=f"LỊCH THÁNG {today.month}/{today.year}",
                        description=f"Đã cập nhật lịch bận từ Google Calendar vào hệ thống.",
                        color=discord.Colour.blurple(),
                        timestamp=local_now(),
                    )
                    c_embed.set_image(url="attachment://calendar_month.png")
                    await cal_ch.send(embed=c_embed, file=file, view=CalendarBoardView(self.bot))
        except Exception as e:
            await ctx.send(f"Lỗi khi đồng bộ lịch: `{e}`", ephemeral=True)

    @commands.command(name="calendar_status", description="Xem trạng thái đồng bộ và lịch bận sắp tới từ Google Calendar")
    async def calendar_status(self, ctx):
        """Check current calendar integration status and upcoming busy overrides."""
        today_str = local_now().date().isoformat()
        gid = ctx.guild.id if ctx.guild else 0
        async with connection() as db:
            saved_url = await get_setting(db, "calendar_ics_url", gid)
            rows = await db.execute_fetchall(
                "SELECT discord_id, busy_date, start_time, end_time FROM busy_date_overrides "
                "WHERE busy_date >= ? ORDER BY busy_date, start_time LIMIT 15",
                (today_str,),
            )
        if ctx.guild:
            rows = [r for r in rows if ctx.guild.get_member(int(r["discord_id"])) is not None]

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


class CalendarBoardView(discord.ui.View):
    """Persistent interactive view for the public #calendar channel."""

    def __init__(self, bot=None):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(
        label="Calender",
        style=discord.ButtonStyle.primary,
        custom_id="cal_board_open_calendar",
        row=0,
    )
    async def btn_open_calendar(self, interaction: discord.Interaction, button: discord.ui.Button):
        from web.dashboard import async_create_page_view
        await interaction.response.send_message(
            "Nhấn nút bên dưới để mở Calendar cá nhân:",
            view=await async_create_page_view(interaction.user.id, only="calendar"),
            ephemeral=True,
        )

    @discord.ui.button(
        label="Dashboard",
        style=discord.ButtonStyle.secondary,
        custom_id="cal_board_open_dashboard",
        row=0,
    )
    async def btn_open_dashboard(self, interaction: discord.Interaction, button: discord.ui.Button):
        from web.dashboard import async_create_page_view
        await interaction.response.send_message(
            "Nhấn nút bên dưới để mở Dashboard cá nhân:",
            view=await async_create_page_view(interaction.user.id, only="dashboard"),
            ephemeral=True,
        )

    @discord.ui.button(
        label="Set Time",
        style=discord.ButtonStyle.secondary,
        custom_id="cal_board_set_busy",
        row=0,
    )
    async def btn_set_busy(self, interaction: discord.Interaction, button: discord.ui.Button):
        from cogs.panel_hub import TimeSettingsView, _require_allowed
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_message(
            "Chọn cách thiết lập khung giờ bận:",
            view=TimeSettingsView(),
            ephemeral=True,
        )

    @discord.ui.button(
        label="Sync",
        style=discord.ButtonStyle.secondary,
        custom_id="cal_board_sync",
        row=0,
    )
    async def btn_sync(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        today_str = local_now().date().isoformat()
        gid = interaction.guild.id if interaction.guild else 0
        async with connection() as db:
            saved_url = await get_setting(db, "calendar_ics_url", gid)
            rows = await db.execute_fetchall(
                "SELECT discord_id, busy_date, start_time, end_time FROM busy_date_overrides "
                "WHERE busy_date >= ? ORDER BY busy_date, start_time LIMIT 10",
                (today_str,),
            )
        if interaction.guild:
            rows = [r for r in rows if interaction.guild.get_member(int(r["discord_id"])) is not None]
        status_lines = []
        for r in rows:
            time_disp = "Cả ngày" if not r["start_time"] else f"{r['start_time']}–{r['end_time']}"
            status_lines.append(f"• Ngày **{r['busy_date']}**: <@{r['discord_id']}> ({time_disp})")

        status_text = "\n".join(status_lines) if status_lines else "*Hiện không có lịch bận nào sắp tới.*"
        await interaction.followup.send(
            f"**Trạng thái đồng bộ Google Calendar:**\n"
            f"• Trạng thái: `{'Đã kết nối' if (saved_url or DEFAULT_CALENDAR_URL) else 'Chưa cấu hình'}`\n"
            f"• Lịch bận sắp tới:\n{status_text}",
            ephemeral=True,
        )


async def setup(bot):
    cog = CalendarSync(bot)
    await bot.add_cog(cog)
    bot.add_view(CalendarBoardView(bot))

