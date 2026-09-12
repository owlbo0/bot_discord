"""Streak cog – /done, /stats, /freeze, /leaderboard with Discord Embed & authentic GitHub Contribution Heatmap."""
from __future__ import annotations

import asyncio
import io
import calendar as _cal
from datetime import date, datetime, timedelta

import discord
from discord.ext import commands

from config import local_now, settings
from db.database import connection
from utils.stats_card import build_streak_embed, format_display_val
from utils.streak_helper import is_user_allowed, refresh_user_streak, evaluate_daily_completion
from utils.github_heatmap_renderer import render_github_heatmap
from utils.streak_board import update_member_streak_board

CATEGORY_CONFIG = {
    "meal": {"label": "Meal", "emoji": "🍲"},
    "drink": {"label": "Drink", "emoji": "💧"},
    "gym": {"label": "Gym", "emoji": "💪"},
    "study": {"label": "Study", "emoji": "📚"},
    "sleep": {"label": "Sleep", "emoji": "😴"},
}


async def _ensure_user(db, author: discord.User | discord.Member):
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(author.id), author.name),
    )


async def _build_duolingo_stats(db, member: discord.Member | discord.User) -> tuple[discord.Embed, discord.File]:
    uid = str(member.id)
    today = local_now().date()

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

    # 3. User streak info & mascot
    curr_streak = await refresh_user_streak(db, uid, today)
    user_row = await db.execute_fetchall(
        "SELECT max_streak, mascot_url FROM users WHERE discord_id=?",
        (uid,),
    )
    max_streak = user_row[0]["max_streak"] if user_row else curr_streak
    mascot_url = user_row[0]["mascot_url"] if user_row else None

    # 4. Fetch 24-week counts for GitHub Heatmap
    cutoff = (today - timedelta(weeks=24)).isoformat()
    done_rows = await db.execute_fetchall(
        "SELECT calendar_date, COUNT(DISTINCT category_name) AS cnt "
        "FROM daily_target_completion "
        "WHERE discord_id=? AND calendar_date >= ? AND done=1 "
        "GROUP BY calendar_date",
        (uid, cutoff),
    )
    daily_counts = {str(r["calendar_date"]): int(r["cnt"]) for r in done_rows}

    embed = build_streak_embed(
        member=member,
        user_targets=user_targets,
        today_completions=today_completions,
        current_streak=curr_streak,
        max_streak=max_streak,
        mascot_url=mascot_url,
    )

    buf = render_github_heatmap(
        username=member.display_name,
        daily_done_counts=daily_counts,
        current_streak=curr_streak,
        max_streak=max_streak,
        num_weeks=24,
        today=today,
    )
    file = discord.File(buf, filename="github_heatmap.png")
    embed.set_image(url="attachment://github_heatmap.png")
    return embed, file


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
        uid = str(self.user_id)
        today_str = local_now().date().isoformat()

        async with connection() as db:
            for cat in self.select.values:
                await db.execute(
                    "INSERT OR REPLACE INTO daily_target_completion"
                    "(discord_id, category_name, calendar_date, done, done_at) "
                    "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                    (uid, cat, today_str),
                )
            await evaluate_daily_completion(db, uid, today_str)
            await db.commit()

        if interaction.guild:
            asyncio.create_task(update_member_streak_board(interaction.client, interaction.guild, self.user_id))

        await interaction.response.edit_message(content="✅ Đã ghi nhận hoàn thành mục tiêu hôm nay!", view=None)


# ── Interactive Stats View ─────────────────────────────────────────────


class StatsButtonsView(discord.ui.View):
    """Stats view with in-place refresh button."""

    def __init__(self, member: discord.Member | discord.User):
        super().__init__(timeout=300)
        self.member = member

    @discord.ui.button(label="Làm mới", emoji="🔄", style=discord.ButtonStyle.secondary)
    async def reload(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.member.id:
            return await interaction.response.send_message("Bảng này không thuộc về bạn.", ephemeral=True)
        async with connection() as db:
            embed, file = await _build_duolingo_stats(db, self.member)
        await interaction.response.edit_message(
            embed=embed,
            attachments=[file],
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
        today_str = local_now().date().isoformat()

        async with connection() as db:
            if not await is_user_allowed(db, ctx.author.id):
                return await ctx.send("⛔ Bạn chưa được Host thêm vào danh sách thử nghiệm.", ephemeral=True)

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
                    "⚠️ Bạn chưa cài đặt mục tiêu nào. Hãy nhấn nút **Mục tiêu** trên bảng điều khiển để cài đặt nhé!",
                    ephemeral=True,
                )
            return await ctx.send("✅ Bạn đã hoàn thành hết mục tiêu hôm nay!", ephemeral=True)

        await ctx.send("Chọn các mục tiêu đã hoàn thành:", view=DoneView(targets, ctx.author.id), ephemeral=True)

    @commands.hybrid_command(name="stats", description="Xem thẻ tiến độ & lịch streak chuỗi ngày (Duolingo Style)")
    async def stats(self, ctx, member: discord.Member | None = None):
        await ctx.defer(ephemeral=True)
        target = member or ctx.author

        async with connection() as db:
            if not await is_user_allowed(db, ctx.author.id):
                return await ctx.send("⛔ Bạn chưa được Host thêm vào danh sách thử nghiệm.", ephemeral=True)

            await _ensure_user(db, target)
            await db.commit()
            embed, file = await _build_duolingo_stats(db, target)

        await ctx.send(
            embed=embed,
            file=file,
            view=StatsButtonsView(target),
            ephemeral=True,
        )

    @commands.hybrid_command(name="freeze", description="Dùng một lượt freeze bảo vệ streak")
    async def freeze(self, ctx):
        today = local_now().date()
        uid = str(ctx.author.id)
        async with connection() as db:
            if not await is_user_allowed(db, ctx.author.id):
                return await ctx.reply("⛔ Bạn chưa được Host thêm vào danh sách thử nghiệm.", ephemeral=True)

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
            await refresh_user_streak(db, uid, today)
            await db.commit()

        if ctx.guild:
            asyncio.create_task(update_member_streak_board(self.bot, ctx.guild, ctx.author.id))

        await ctx.reply("❄️ Đã dùng một lượt freeze thành công!", ephemeral=True)

    @commands.hybrid_command(name="streak_board_sync", description="Host/Admin: Đồng bộ và làm mới bảng vàng GitHub Heatmap trong #streak")
    async def streak_board_sync(self, ctx):
        await ctx.defer(ephemeral=True)
        is_host = ctx.author.id == settings.host_id
        is_admin = ctx.author.guild_permissions.administrator or ctx.author.guild_permissions.manage_guild
        if not (is_host or is_admin):
            return await ctx.send("⛔ Lệnh này chỉ dành cho Host hoặc Quản trị viên.", ephemeral=True)

        async with connection() as db:
            rows = await db.execute_fetchall("SELECT discord_id FROM allowed_users")

        user_ids = {str(settings.host_id)}
        for r in rows:
            user_ids.add(str(r["discord_id"]))

        count = 0
        for uid in user_ids:
            try:
                ok = await update_member_streak_board(self.bot, ctx.guild, uid)
                if ok:
                    count += 1
            except Exception as e:
                print(f"[StreakSync] Error updating {uid}: {e}")

        await ctx.send(f"✅ Đã đồng bộ thành công {count} thẻ GitHub Contribution Graph trong kênh `#streak`!", ephemeral=True)

    @commands.hybrid_command(name="leaderboard", description="Xem bảng xếp hạng streak")
    async def leaderboard(self, ctx):
        async with connection() as db:
            rows = await db.execute_fetchall(
                "SELECT discord_id, current_streak, max_streak "
                "FROM users WHERE is_active=1 ORDER BY current_streak DESC, max_streak DESC LIMIT 10"
            )
        if not rows:
            return await ctx.reply("Chưa có dữ liệu streak.", ephemeral=True)

        lines = []
        medals = ["🥇", "🥈", "🥉"]
        for i, r in enumerate(rows):
            medal = medals[i] if i < 3 else f"**{i+1}.**"
            lines.append(f"{medal} <@{r['discord_id']}> — 🔥 {r['current_streak']} ngày (kỷ lục: {r['max_streak']})")
        await ctx.reply("**🏆 Leaderboard**\n" + "\n".join(lines))


async def setup(bot):
    await bot.add_cog(Streak(bot))
