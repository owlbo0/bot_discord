"""Visual busy-schedule cog – renders a month calendar image with interactive buttons."""
from __future__ import annotations

import calendar as _cal
import io
from datetime import date, timedelta

import discord
from discord.ext import commands

from db.database import connection

# Lazy import – created by the calendar-image subagent
_render_mod = None


def _get_renderer():
    global _render_mod
    if _render_mod is None:
        from utils import calendar_image as _mod
        _render_mod = _mod
    return _render_mod


# ── helpers ────────────────────────────────────────────────────────────

async def _fetch_busy(db, discord_id: str, year: int, month: int) -> dict[int, list[tuple[int, int]]]:
    """Return {day: [(start_h, end_h), ...]} for the given month."""
    first = date(year, month, 1)
    last_day = _cal.monthrange(year, month)[1]
    last = date(year, month, last_day)
    rows = await db.execute_fetchall(
        "SELECT busy_date, start_hour, end_hour FROM busy_slots "
        "WHERE discord_id=? AND busy_date BETWEEN ? AND ? ORDER BY busy_date, start_hour",
        (discord_id, first.isoformat(), last.isoformat()),
    )
    result: dict[int, list[tuple[int, int]]] = {}
    for r in rows:
        d = date.fromisoformat(r["busy_date"]) if isinstance(r["busy_date"], str) else r["busy_date"]
        result.setdefault(d.day, []).append((r["start_hour"], r["end_hour"]))
    return result


def _calendar_file(buf: io.BytesIO) -> discord.File:
    buf.seek(0)
    return discord.File(buf, filename="calendar.png")


# ── Hour-select view (after clicking a day) ────────────────────────────

class HourSelectView(discord.ui.View):
    """Let the user pick start and end hours, then save or delete."""

    def __init__(self, parent_view: "CalendarView", chosen_date: date):
        super().__init__(timeout=300)
        self.parent = parent_view
        self.chosen_date = chosen_date
        self.start_hour: int | None = None
        self.end_hour: int | None = None

        # Start-hour select (0-23)
        start_opts = [discord.SelectOption(label=f"{h}:00", value=str(h)) for h in range(24)]
        self.start_select = discord.ui.Select(
            placeholder="Giờ bắt đầu bận",
            min_values=1, max_values=1,
            options=start_opts,
            row=0,
        )
        self.start_select.callback = self._on_start
        self.add_item(self.start_select)

        # End-hour select (1-24)
        end_opts = [discord.SelectOption(label=f"{h}:00", value=str(h)) for h in range(1, 25)]
        self.end_select = discord.ui.Select(
            placeholder="Giờ kết thúc bận",
            min_values=1, max_values=1,
            options=end_opts,
            row=1,
        )
        self.end_select.callback = self._on_end
        self.add_item(self.end_select)

    async def _on_start(self, interaction: discord.Interaction):
        self.start_hour = int(self.start_select.values[0])
        await interaction.response.defer()

    async def _on_end(self, interaction: discord.Interaction):
        self.end_hour = int(self.end_select.values[0])
        await interaction.response.defer()

    @discord.ui.button(label="Lưu", style=discord.ButtonStyle.success, row=2)
    async def save(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.parent.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        if self.start_hour is None or self.end_hour is None:
            return await interaction.response.send_message("Hãy chọn cả giờ bắt đầu và kết thúc.", ephemeral=True)
        if self.start_hour >= self.end_hour:
            return await interaction.response.send_message("Giờ bắt đầu phải trước giờ kết thúc.", ephemeral=True)

        uid = str(self.parent.user_id)
        ds = self.chosen_date.isoformat()
        async with connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO busy_slots(discord_id, busy_date, start_hour, end_hour) "
                "VALUES(?,?,?,?)",
                (uid, ds, self.start_hour, self.end_hour),
            )
            await db.commit()

        # Return to calendar view
        await self.parent.refresh(interaction)

    @discord.ui.button(label="Xóa ngày này", style=discord.ButtonStyle.danger, row=2)
    async def delete_day(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.parent.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        uid = str(self.parent.user_id)
        ds = self.chosen_date.isoformat()
        async with connection() as db:
            await db.execute(
                "DELETE FROM busy_slots WHERE discord_id=? AND busy_date=?",
                (uid, ds),
            )
            await db.commit()
        await self.parent.refresh(interaction)

    @discord.ui.button(label="Quay lại", style=discord.ButtonStyle.secondary, row=2)
    async def back(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.parent.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        await self.parent.refresh(interaction)


# ── Main calendar view ─────────────────────────────────────────────────

class CalendarView(discord.ui.View):
    """Month calendar with day-buttons. Max 5 action rows used: nav + 4 week rows."""

    def __init__(self, user_id: int, year: int, month: int):
        super().__init__(timeout=600)
        self.user_id = user_id
        self.year = year
        self.month = month
        self._build_buttons()

    def _build_buttons(self):
        self.clear_items()
        weeks = _cal.monthcalendar(self.year, self.month)

        # Row 0: navigation  ◀  Month Year  ▶  Done
        self.add_item(_NavButton("◀", self, delta=-1, row=0))
        label = f"{_cal.month_name[self.month]} {self.year}"
        self.add_item(discord.ui.Button(label=label, style=discord.ButtonStyle.secondary, disabled=True, row=0))
        self.add_item(_NavButton("▶", self, delta=1, row=0))
        self.add_item(_DoneButton(self, row=0))

        # Rows 1-4: day buttons (we have 4 rows left; pack weeks)
        # Discord limits us to 5 rows × 5 buttons. With nav row, we have 4 rows × 5 = 20 slots.
        # A month can have up to 6 weeks × 7 days. We use a Select Menu for day picking instead
        # to stay within limits.
        day_options_1 = []
        day_options_2 = []
        for week in weeks:
            for d in week:
                if d == 0:
                    continue
                opt = discord.SelectOption(label=f"Ngày {d}", value=str(d))
                if d <= 15:
                    day_options_1.append(opt)
                else:
                    day_options_2.append(opt)

        if day_options_1:
            select1 = discord.ui.Select(
                placeholder="Chọn ngày (1-15)",
                min_values=1,
                max_values=1,
                options=day_options_1,
                row=1,
            )
            select1.callback = self._on_day_select
            self.add_item(select1)

        if day_options_2:
            select2 = discord.ui.Select(
                placeholder="Chọn ngày (16-31)",
                min_values=1,
                max_values=1,
                options=day_options_2,
                row=2,
            )
            select2.callback = self._on_day_select
            self.add_item(select2)

    async def _on_day_select(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        day = int(interaction.data["values"][0])
        chosen = date(self.year, self.month, day)
        view = HourSelectView(self, chosen)
        await interaction.response.edit_message(
            content=f"📅 Đặt giờ bận cho **{chosen.strftime('%d/%m/%Y')}**\nChọn giờ bắt đầu và kết thúc rồi bấm **Lưu**.",
            attachments=[],
            view=view,
        )

    async def render_image(self) -> io.BytesIO:
        renderer = _get_renderer()
        uid = str(self.user_id)
        async with connection() as db:
            busy = await _fetch_busy(db, uid, self.year, self.month)
        return renderer.render_month_calendar(self.year, self.month, busy_dates=busy)

    async def refresh(self, interaction: discord.Interaction):
        """Re-render the calendar image and restore the main calendar view."""
        self._build_buttons()
        buf = await self.render_image()
        await interaction.response.edit_message(
            content=f"📅 Chọn ngày để đặt lịch bận (tháng {self.month}/{self.year}):",
            attachments=[_calendar_file(buf)],
            view=self,
        )


class _NavButton(discord.ui.Button):
    def __init__(self, label: str, cal_view: CalendarView, delta: int, row: int):
        super().__init__(label=label, style=discord.ButtonStyle.primary, row=row)
        self.cal_view = cal_view
        self.delta = delta

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.cal_view.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        m = self.cal_view.month + self.delta
        y = self.cal_view.year
        if m < 1:
            m = 12; y -= 1
        elif m > 12:
            m = 1; y += 1
        self.cal_view.month = m
        self.cal_view.year = y
        await self.cal_view.refresh(interaction)


class _DoneButton(discord.ui.Button):
    def __init__(self, cal_view: CalendarView, row: int):
        super().__init__(label="Xong ✓", style=discord.ButtonStyle.success, row=row)
        self.cal_view = cal_view

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.cal_view.user_id:
            return await interaction.response.send_message("Không phải của bạn.", ephemeral=True)
        await interaction.response.edit_message(
            content="✅ Đã lưu lịch bận.",
            attachments=[],
            view=None,
        )


# ── Cog ────────────────────────────────────────────────────────────────

class Busy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="setbusy", description="Đặt lịch bận bằng giao diện lịch tháng")
    async def setbusy(self, ctx):
        await ctx.defer(ephemeral=True)

        # Register user if new
        async with connection() as db:
            await db.execute(
                "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
                "VALUES(?,?,CURRENT_TIMESTAMP)",
                (str(ctx.author.id), ctx.author.name),
            )
            await db.commit()

        today = date.today()
        view = CalendarView(ctx.author.id, today.year, today.month)
        buf = await view.render_image()

        await ctx.send(
            content=f"📅 Chọn ngày để đặt lịch bận (tháng {today.month}/{today.year}):",
            file=_calendar_file(buf),
            view=view,
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(Busy(bot))
