"""Daily 06:00 and 23:00 Automated Scheduler in #set-mission."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import discord
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from discord.ext import commands

from config import settings
from db.database import connection
from utils.stats_card import format_display_val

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
        self.scheduler = AsyncIOScheduler(timezone=ZoneInfo("Asia/Ho_Chi_Minh"))
        # 06:00 Morning Kickoff
        self.scheduler.add_job(self.morning_kickoff, "cron", hour=6, minute=0, id="morning_6h", replace_existing=True)
        # 23:00 Night Recap
        self.scheduler.add_job(self.night_recap, "cron", hour=23, minute=0, id="night_23h", replace_existing=True)
        self.scheduler.start()

    async def morning_kickoff(self):
        """06:00 AM: Announce daily targets to all active users in #set-mission."""
        channel = self.bot.get_channel(settings.channel_id)
        if not channel:
            return

        async with connection() as db:
            active_users = await db.execute_fetchall("SELECT discord_id, username FROM users WHERE is_active=1")
            if not active_users:
                return

            lines = []
            for u in active_users:
                uid = u["discord_id"]
                targets = await db.execute_fetchall(
                    "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
                    (uid,),
                )
                if not targets:
                    continue

                target_parts = []
                for t in targets:
                    cat = t["category_name"]
                    emoji = CATEGORY_EMOJIS.get(cat, "📌")
                    disp = format_display_val(cat, t["target_value"])
                    target_parts.append(f"{emoji} {cat.capitalize()} ({disp})")

                if target_parts:
                    lines.append(f"<@{uid}> — " + ", ".join(target_parts))

        if lines:
            embed = discord.Embed(
                title="🌅 Chào Buổi Sáng — Mục Tiêu Ngày Mới (06:00)",
                description="Chúc các bạn một ngày mới tràn đầy năng lượng! Dưới đây là mục tiêu hôm nay của bạn:\n\n" + "\n".join(lines),
                color=discord.Colour.orange(),
                timestamp=datetime.now(),
            )
            embed.set_footer(text="Hãy dùng các nút bên dưới kênh #set-mission để hoàn thành nhé!")
            await channel.send(embed=embed)

    async def night_recap(self):
        """23:00 PM: Announce daily completion recap to active users in #set-mission."""
        channel = self.bot.get_channel(settings.channel_id)
        if not channel:
            return

        today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
        today_str = today.isoformat()

        async with connection() as db:
            active_users = await db.execute_fetchall("SELECT discord_id, username, current_streak, max_streak FROM users WHERE is_active=1")
            if not active_users:
                return

            lines = []
            for u in active_users:
                uid = u["discord_id"]
                targets = await db.execute_fetchall("SELECT category_name, target_value FROM user_targets WHERE discord_id=?", (uid,))
                if not targets:
                    continue

                comp_rows = await db.execute_fetchall(
                    "SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1",
                    (uid, today_str),
                )
                done_cats = {r["category_name"] for r in comp_rows}

                recap_parts = []
                for t in targets:
                    cat = t["category_name"]
                    emoji = CATEGORY_EMOJIS.get(cat, "📌")
                    is_done = cat in done_cats
                    disp = format_display_val(cat, t["target_value"])

                    if cat in ("study", "gym", "sleep"):
                        status_str = "100%" if is_done else "0%"
                    elif cat in ("meal", "drink"):
                        val_num = t["target_value"].split()[0]
                        unit = "bữa" if cat == "meal" else "lít"
                        status_str = f"{val_num}/{val_num} {unit}" if is_done else f"0/{val_num} {unit}"
                    else:
                        status_str = "100%" if is_done else "0%"

                    recap_parts.append(f"{emoji} {cat.capitalize()} ({status_str})")

                # Update streak: Keep streak if active
                if done_cats:
                    new_streak = u["current_streak"] + 1
                    new_max = max(u["max_streak"], new_streak)
                    await db.execute("UPDATE users SET current_streak=?, max_streak=? WHERE discord_id=?", (new_streak, new_max, uid))
                    await db.execute("INSERT OR REPLACE INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES(?,?,?)", (uid, today_str, 1 if len(done_cats) >= len(targets) else 0))

                lines.append(f"<@{uid}> — " + ", ".join(recap_parts))

            await db.commit()

        if lines:
            embed = discord.Embed(
                title="🌙 Tổng Kết Mục Tiêu Trong Ngày (23:00)",
                description="Đã tới 23:00! Dưới đây là kết quả hoàn thành hôm nay của các thành viên:\n\n" + "\n".join(lines),
                color=discord.Colour.purple(),
                timestamp=datetime.now(),
            )
            embed.set_footer(text="Bảng điều khiển 11 nút vẫn sẵn sàng cho ngày mới!")
            await channel.send(embed=embed)

    def cog_unload(self):
        self.scheduler.shutdown(wait=False)


async def setup(bot):
    await bot.add_cog(ReminderScheduler(bot))
