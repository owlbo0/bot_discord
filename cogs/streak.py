"""Streak cog – /done, /stats, /freeze, /leaderboard with light-theme Duolingo streak stats card."""
from __future__ import annotations

import io
import calendar as _cal
from datetime import date, datetime, timedelta

import discord
from discord.ext import commands

from config import settings
from db.database import connection
from utils.stats_card import render_stats_card

CATEGORY_CONFIG = {
    "meal": {"label": "Meal", "emoji": "🍲"},
    "drink": {"label": "Drink", "emoji": "💧"},
    "gym": {"label": "Gym", "emoji": "💪"},
    "study": {"label": "Study", "emoji": "📚"},
    "sleep": {"label": "Sleep", "emoji": "😴"},
}

# ── Helpers ────────────────────────────────────────────────────────────


async def _ensure_user(db, author):
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(author.id), author.name),
    )


async def _refresh_streak(db, discord_id: str, today: date) -> None:
    rows = await db.execute_fetchall(
        "SELECT calendar_date FROM daily_completion "
        "WHERE discord_id=? AND all_tasks_done=1 ORDER BY calendar_date DESC",
        (discord_id,),
    )
    completed = {date.fromisoformat(str(row["calendar_date"])) for row in rows}
    streak = 0
    cursor = today
    while cursor in completed:
        streak += 1
        cursor -= timedelta(days=1)

    await db.execute(
        "UPDATE users SET current_streak=?, max_streak=MAX(max_streak, ?) "
        "WHERE discord_id=?",
        (streak, streak, discord_id),
    )


async def _build_duolingo_stats_card(db, member: discord.Member) -> io.BytesIO:
    uid = str(member.id)
    today = date.today()

    # 1. User configured targets
    target_rows = await db.execute_fetchall(
        "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
        (uid,),
    )
    user_targets = {r["category_name"]: r["target_value"] for r in target_rows}

    # 2. Today's completions
    comp_rows = await db.execute_fetchall(
        "SELECT category_name FROM daily_target_completion "
        "WHERE discord_id=? AND calendar_date=? AND done=1",
        (uid, today.isoformat()),
    )
    today_done_cats = {r["category_name"] for r in comp_rows}
    today_completions = {k: (k in today_done_cats) for k in user_targets}

    # 3. User streak info
    user_row = await db.execute_fetchall(
        "SELECT current_streak, max_streak FROM users WHERE discord_id=?",
        (uid,),
    )
    curr_streak = user_row[0]["current_streak"] if user_row else 0
    max_streak = user_row[0]["max_streak"] if user_row else 0

    # 4. Month statuses
    _, last_day = _cal.monthrange(today.year, today.month)
    start_m = date(today.year, today.month, 1).isoformat()
    end_m = date(today.year, today.month, last_day).isoformat()

    month_done_rows = await db.execute_fetchall(
        "SELECT calendar_date, COUNT(DISTINCT category_name) AS cnt "
        "FROM daily_target_completion "
        "WHERE discord_id=? AND calendar_date >= ? AND calendar_date <= ? AND done=1 "
        "GROUP BY calendar_date",
        (uid, start_m, end_m),
    )
    done_by_date = {str(r["calendar_date"]): r["cnt"] for r in month_done_rows}

    daily_all_done_rows = await db.execute_fetchall(
        "SELECT calendar_date FROM daily_completion "
        "WHERE discord_id=? AND calendar_date >= ? AND calendar_date <= ? AND all_tasks_done=1",
        (uid, start_m, end_m),
    )
    all_done_dates = {str(r["calendar_date"]) for r in daily_all_done_rows}

    total_targets_cnt = len(user_targets)
    day_statuses: dict[int, str] = {}

    for d in range(1, last_day + 1):
        cur_d = date(today.year, today.month, d)
        cur_d_str = cur_d.isoformat()
        if cur_d > today:
            day_statuses[d] = "future"
        elif cur_d == today:
            if total_targets_cnt > 0 and len(today_done_cats) >= total_targets_cnt:
                day_statuses[d] = "full"
            elif len(today_done_cats) > 0:
                day_statuses[d] = "partial"
            else:
                day_statuses[d] = "none"
        else:  # Past days
            if cur_d_str in all_done_dates or (total_targets_cnt > 0 and done_by_date.get(cur_d_str, 0) >= total_targets_cnt):
                day_statuses[d] = "full"
            elif done_by_date.get(cur_d_str, 0) > 0:
                day_statuses[d] = "partial"
            else:
                day_statuses[d] = "none"

    # Avatar bytes
    avatar_bytes: bytes | None = None
    if member.display_avatar:
        try:
            avatar_bytes = await member.display_avatar.read()
        except Exception:
            pass

    return render_stats_card(
        username=member.name,
        display_name=member.display_name,
        discord_id=uid,
        avatar_bytes=avatar_bytes,
        user_targets=user_targets,
        today_completions=today_completions,
        current_streak=curr_streak,
        max_streak=max_streak,
        year=today.year,
        month=today.month,
        day_statuses=day_statuses,
        today_day=today.day,
    )


# ── Done UI ────────────────────────────────────────────────────────────


class DoneView(discord.ui.View):
    """Select menu with targets the user hasn't completed today."""

    def __init__(self, targets: list[dict], user_id: int):
        super().__init__(timeout=300)
        self.user_id = user_id

        options = []
        for r in targets:
            cat = r["category_name"]
            cfg = CATEGORY_CONFIG.get(cat, {"label": cat, "emoji": "📌"})
            label = f"{cfg['label']} ({r['target_value']})"
            options.append(discord.SelectOption(
                label=label[:100],
                value=cat,
                emoji=cfg["emoji"],
            ))

        self.select = discord.ui.Select(
            placeholder="Chọn mục tiêu đã hoàn thành hôm nay",
            min_values=1,
            max_values=min(25, len(options)),
            options=options,
        )
        self.select.callback = self._noop
        self.add_item(self.select)

    async def _noop(self, interaction: discord.Interaction):
        await interaction.response.defer()

    @discord.ui.button(label="Xác nhận", style=discord.ButtonStyle.success, row=1)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bảng chọn này không thuộc về bạn.", ephemeral=True)
        async with connection() as db:
            today_str = date.today().isoformat()
            for cat in self.select.values:
                await db.execute(
                    "INSERT OR REPLACE INTO daily_target_completion"
                    "(discord_id, category_name, calendar_date, done, done_at) "
                    "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                    (str(self.user_id), cat, today_str),
                )
            await db.commit()

            # Check if all user targets are done today
            total_rows = await db.execute_fetchall(
                "SELECT COUNT(*) AS cnt FROM user_targets WHERE discord_id=?",
                (str(self.user_id),),
            )
            done_rows = await db.execute_fetchall(
                "SELECT COUNT(*) AS cnt FROM daily_target_completion "
                "WHERE discord_id=? AND calendar_date=? AND done=1",
                (str(self.user_id), today_str),
            )
            total = total_rows[0]["cnt"] if total_rows else 0
            done = done_rows[0]["cnt"] if done_rows else 0
            if total > 0 and done >= total:
                await db.execute(
                    "INSERT OR REPLACE INTO daily_completion"
                    "(discord_id, calendar_date, all_tasks_done) VALUES(?,?,1)",
                    (str(self.user_id), today_str),
                )
                await _refresh_streak(db, str(self.user_id), date.today())
                await db.commit()

        await interaction.response.edit_message(content="✅ Đã ghi nhận hoàn thành mục tiêu hôm nay!", view=None)


# ── Interactive Stats View ─────────────────────────────────────────────


class StatsButtonsView(discord.ui.View):
    """Stats card view with in-place refresh button."""

    def __init__(self, member: discord.Member):
        super().__init__(timeout=300)
        self.member = member

    @discord.ui.button(label="Làm mới", emoji="🔄", style=discord.ButtonStyle.secondary)
    async def reload(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message("Bảng này không thuộc về bạn.", ephemeral=True)
        async with connection() as db:
            buf = await _build_duolingo_stats_card(db, self.member)
        await interaction.response.edit_message(
            attachments=[discord.File(buf, filename="stats.png")],
            view=self,
        )


# ── Cog ────────────────────────────────────────────────────────────────


class Streak(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="done", description="Đánh dấu mục tiêu đã hoàn thành hôm nay")
    async def done(self, ctx):
        await ctx.defer(ephemeral=True)
        uid = str(ctx.author.id)
        today_str = date.today().isoformat()

        async with connection() as db:
            await _ensure_user(db, ctx.author)
            await db.commit()

            targets = await db.execute_fetchall(
                "SELECT ut.category_name, ut.target_value FROM user_targets ut "
                "WHERE ut.discord_id=? AND NOT EXISTS ("
                "  SELECT 1 FROM daily_target_completion dtc "
                "  WHERE dtc.discord_id=ut.discord_id AND dtc.category_name=ut.category_name "
                "  AND dtc.calendar_date=? AND dtc.done=1"
                ")",
                (uid, today_str),
            )

        if not targets:
            async with connection() as db:
                all_targets = await db.execute_fetchall(
                    "SELECT 1 FROM user_targets WHERE discord_id=?", (uid,)
                )
            if not all_targets:
                return await ctx.send(
                    "⚠️ Bạn chưa cài đặt mục tiêu nào. Hãy gõ `/task` để cài đặt mục tiêu trước nhé!",
                    ephemeral=True,
                )
            return await ctx.send("✅ Bạn đã hoàn thành hết mục tiêu hôm nay!", ephemeral=True)

        await ctx.send("Chọn các mục tiêu đã hoàn thành:", view=DoneView(targets, ctx.author.id), ephemeral=True)

    @commands.hybrid_command(name="stats", description="Xem thẻ tiến độ & lịch streak chuỗi ngày (Duolingo Style)")
    async def stats(self, ctx, member: discord.Member | None = None):
        await ctx.defer(ephemeral=True)
        target = member or ctx.author

        async with connection() as db:
            await _ensure_user(db, target)
            await db.commit()
            buf = await _build_duolingo_stats_card(db, target)

        await ctx.send(
            file=discord.File(buf, filename="stats.png"),
            view=StatsButtonsView(target),
            ephemeral=True,
        )

    @commands.hybrid_command(name="freeze", description="Dùng một lượt freeze")
    async def freeze(self, ctx):
        today = date.today()
        uid = str(ctx.author.id)
        async with connection() as db:
            await _ensure_user(db, ctx.author)
            row = await db.execute_fetchall(
                "SELECT streak_freeze_available FROM users WHERE discord_id=?",
                (uid,),
            )
            if not row or row[0]["streak_freeze_available"] < 1:
                return await ctx.reply("❄️ Bạn chưa có lượt freeze.", ephemeral=True)

            already_protected = await db.execute_fetchall(
                "SELECT 1 FROM daily_completion WHERE discord_id=? AND calendar_date=?",
                (uid, today.isoformat()),
            )
            if already_protected:
                return await ctx.reply("Hôm nay streak đã được bảo vệ hoặc đã hoàn thành.", ephemeral=True)

            await db.execute(
                "UPDATE users SET streak_freeze_available=streak_freeze_available-1 "
                "WHERE discord_id=?",
                (uid,),
            )
            await db.execute(
                "INSERT INTO daily_completion(discord_id, calendar_date, all_tasks_done) "
                "VALUES(?,?,1)",
                (uid, today.isoformat()),
            )
            await _refresh_streak(db, uid, today)
            await db.commit()
        await ctx.reply("❄️ Đã dùng một lượt freeze.", ephemeral=True)

    @commands.hybrid_command(name="leaderboard", description="Xem bảng xếp hạng streak")
    async def leaderboard(self, ctx):
        async with connection() as db:
            rows = await db.execute_fetchall(
                "SELECT discord_id, current_streak, max_streak "
                "FROM users ORDER BY current_streak DESC, max_streak DESC LIMIT 10"
            )
        if not rows:
            return await ctx.reply("Chưa có dữ liệu streak.", ephemeral=True)

        lines = []
        medals = ["🥇", "🥈", "🥉"]
        for i, r in enumerate(rows):
            medal = medals[i] if i < 3 else f"**{i+1}.**"
            lines.append(f"{medal} <@{r['discord_id']}> — 🔥 {r['current_streak']} ngày (max: {r['max_streak']})")
        await ctx.reply("**🏆 Leaderboard**\n" + "\n".join(lines))


async def setup(bot):
    await bot.add_cog(Streak(bot))
