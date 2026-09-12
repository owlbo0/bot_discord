"""Helper to maintain persistent, auto-updating GitHub Heatmap cards in #streak."""
from __future__ import annotations

from datetime import date, timedelta
import discord
from discord.ext import commands

from config import local_now
from db.database import connection
from utils.channel_resolver import resolve_channel
from utils.github_heatmap_renderer import render_github_heatmap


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

    async with connection() as db:
        # Fetch user info
        u_row = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak, mascot_url FROM users WHERE discord_id=?",
            (uid,),
        )
        if not u_row:
            return False

        username = u_row[0]["username"] or f"User-{uid}"
        current_streak = u_row[0]["current_streak"] or 0
        max_streak = u_row[0]["max_streak"] or current_streak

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

    # Render GitHub Heatmap PNG
    buf = render_github_heatmap(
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
        status_text = "🟢 **100% hoàn thành hôm nay!** Chuỗi Streak được bảo toàn! ✨"
    elif done_today_count > 0:
        color = 0x26A641  # Level 3
        status_text = f"🟡 **Đã xong {done_today_count}/{total_targets} mục tiêu.** Cố lên trước 23:00!"
    else:
        color = 0x161B22 if current_streak == 0 else 0x0E4429
        status_text = "⚪ **Chưa hoàn thành mục tiêu nào hôm nay.** Hãy vào room để cày nhé!"

    embed = discord.Embed(
        title=f"🟩 {display_name.upper()} — HABIT CONTRIBUTION GRAPH",
        description=(
            f"🔥 **Chuỗi ngày:** `{current_streak} ngày liên tiếp` (Kỷ lục: `{max_streak}`)\n"
            f"🎯 **Hôm nay:** `{done_today_count}/{total_targets}` mục tiêu\n"
            f"{status_text}"
        ),
        color=color,
        timestamp=local_now(),
    )
    if avatar_url:
        embed.set_author(name=f"{display_name} (@{username})", icon_url=avatar_url)
    embed.set_image(url="attachment://github_heatmap.png")
    embed.set_footer(text="5 cấp độ màu GitHub: 0 ➔ 5 mục tiêu • Tự động cập nhật tức thì!")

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
