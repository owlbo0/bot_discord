"""Calendar cog – /botcelendar to start challenge, /end for detailed final report."""
from datetime import datetime, date, timedelta

import discord
from discord.ext import commands

from config import settings
from db.database import connection


class Calendar(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="botcelendar", description="Bắt đầu thử thách")
    async def start_challenge(self, ctx):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("Bạn không có quyền dùng lệnh này.", ephemeral=True)
        await ctx.defer()
        async with connection() as db:
            started_at = datetime.now(settings.timezone).isoformat()
            await db.execute(
                "INSERT OR REPLACE INTO challenge(id, started_at, ended_at) "
                "VALUES(1, COALESCE((SELECT started_at FROM challenge WHERE id=1), ?), NULL)",
                (started_at,),
            )
            await db.commit()
        await ctx.send(
            "🚀 Đã bắt đầu thử thách! "
            "Hãy dùng `/addlearn` và `/addgym` để tạo nhiệm vụ."
        )

    @commands.hybrid_command(name="end", description="Kết thúc và xem báo cáo tổng hợp")
    async def end_challenge(self, ctx):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("Bạn không có quyền dùng lệnh này.", ephemeral=True)
        await ctx.defer()

        async with connection() as db:
            # Mark challenge as ended
            await db.execute(
                "UPDATE challenge SET ended_at=? WHERE id=1",
                (datetime.now(settings.timezone).isoformat(),),
            )
            await db.commit()

            # Get all users
            users = await db.execute_fetchall(
                "SELECT discord_id, username, current_streak, max_streak FROM users "
                "ORDER BY current_streak DESC, max_streak DESC"
            )

            if not users:
                return await ctx.send("Chưa có dữ liệu thành viên nào.")

            # Gather stats for each user
            ranking = []
            for u in users:
                uid = u["discord_id"]

                # Total Learn completed
                learn_rows = await db.execute_fetchall(
                    "SELECT COUNT(*) AS cnt FROM daily_task_completion d "
                    "JOIN category_tasks ct ON ct.id=d.category_task_id "
                    "JOIN categories c ON c.id=ct.category_id "
                    "WHERE d.discord_id=? AND c.name='learn' AND d.done=1",
                    (uid,),
                )
                learn_total = learn_rows[0]["cnt"] if learn_rows else 0

                # Total Gym completed
                gym_rows = await db.execute_fetchall(
                    "SELECT COUNT(*) AS cnt FROM daily_task_completion d "
                    "JOIN category_tasks ct ON ct.id=d.category_task_id "
                    "JOIN categories c ON c.id=ct.category_id "
                    "WHERE d.discord_id=? AND c.name='gym' AND d.done=1",
                    (uid,),
                )
                gym_total = gym_rows[0]["cnt"] if gym_rows else 0

                # Total days with all tasks done
                days_rows = await db.execute_fetchall(
                    "SELECT COUNT(*) AS cnt FROM daily_completion "
                    "WHERE discord_id=? AND all_tasks_done=1",
                    (uid,),
                )
                days_done = days_rows[0]["cnt"] if days_rows else 0

                total_completion = learn_total + gym_total
                ranking.append({
                    "uid": uid,
                    "username": u["username"],
                    "learn": learn_total,
                    "gym": gym_total,
                    "total": total_completion,
                    "days": days_done,
                    "streak": u["current_streak"],
                    "max_streak": u["max_streak"],
                })

            # Sort by total completion
            ranking.sort(key=lambda x: x["total"], reverse=True)

        # Build embed
        embed = discord.Embed(
            title="🏁 Báo Cáo Tổng Hợp Challenge",
            color=discord.Colour.gold(),
            timestamp=datetime.now(settings.timezone),
        )

        medals = ["🥇", "🥈", "🥉"]
        for i, r in enumerate(ranking):
            medal = medals[i] if i < 3 else f"**#{i+1}**"
            embed.add_field(
                name=f"{medal} {r['username']}",
                value=(
                    f"📚 Learn: **{r['learn']}** tasks\n"
                    f"💪 Gym: **{r['gym']}** tasks\n"
                    f"📅 Ngày hoàn thành: **{r['days']}**\n"
                    f"🔥 Streak: **{r['streak']}** (max: {r['max_streak']})"
                ),
                inline=True,
            )

        embed.set_footer(text="Challenge đã kết thúc • Chúc mừng tất cả thành viên!")
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Calendar(bot))
