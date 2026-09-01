"""Voice Channel Creator & Multi-User Voice Tracker with Pomodoro Health Breaks & Celebrations."""
from __future__ import annotations

import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands, tasks

from config import settings
from db.database import connection

# active_sessions: {channel_id: {"cat_name": str, "guild_id": int, "is_temp": bool, "members": {user_id: {"session_seconds": int, "last_break_reminded_hour": int, "completed_notified": bool}}}}
active_sessions: dict[int, dict] = {}
pending_voice_intents: dict[int, dict] = {}


def parse_time_to_seconds(val_str: str) -> int:
    """Parse time string like '4h', '30m', '1h30p', '2' into total seconds."""
    s = val_str.lower().strip()
    clean = s.replace(",", ".").replace(" ", "")
    try:
        hrs = float(clean)
        return int(hrs * 3600)
    except ValueError:
        pass

    total = 0
    import re
    h_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|tiếng|tieng|giờ|gio|h)", s)
    if h_match:
        total += int(float(h_match.group(1)) * 3600)
    m_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:minutes?|mins?|phút|phut|p|m)", s)
    if m_match:
        total += int(float(m_match.group(1)) * 60)
    return total if total > 0 else 3600


def format_seconds_to_hm(seconds: int) -> str:
    """Convert seconds to human readable 'Xh Yp' string."""
    hrs = seconds // 3600
    mins = (seconds % 3600) // 60
    if hrs > 0 and mins > 0:
        return f"{hrs}h{mins:02d}p"
    elif hrs > 0:
        return f"{hrs}h"
    else:
        return f"{mins} phút"


class VoiceSessionControlView(discord.ui.View):
    """Interactive button inside Voice Channel text chat for live stats."""

    def __init__(self, cat_name: str, target_sec: int):
        super().__init__(timeout=None)
        self.cat_name = cat_name
        self.target_sec = target_sec

    @discord.ui.button(label="Xem thời gian đã học/tập", emoji="📊", style=discord.ButtonStyle.primary, custom_id="voice_check_progress")
    async def check_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = str(interaction.user.id)
        today_str = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()

        async with connection() as db:
            row = await db.execute_fetchall(
                "SELECT seconds_spent, target_seconds FROM voice_time_tracking WHERE discord_id=? AND category_name=? AND calendar_date=?",
                (uid, self.cat_name, today_str),
            )
            spent = row[0]["seconds_spent"] if row else 0
            tgt = row[0]["target_seconds"] if row else self.target_sec

        spent_str = format_seconds_to_hm(spent)
        tgt_str = format_seconds_to_hm(tgt)
        pct = min(100, int((spent / tgt) * 100)) if tgt > 0 else 100

        await interaction.response.send_message(
            f"⏱️ **Tiến độ {self.cat_name.capitalize()} hôm nay của {interaction.user.display_name}:**\n"
            f"• Đã tích lũy: **`{spent_str}`** / **`{tgt_str}`** ({pct}%)\n"
            f"• Trạng thái: {'✅ Đã hoàn thành mục tiêu!' if pct >= 100 else '⏳ Đang tiếp tục tính giờ...'}",
            ephemeral=True,
        )


class VoiceCreator(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.track_voice_timer.start()

    def cog_unload(self):
        self.track_voice_timer.cancel()

    @tasks.loop(seconds=30)
    async def track_voice_timer(self):
        """Track active study/gym voice sessions for ALL members in the room every 30 seconds."""
        now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh"))
        today_str = now.date().isoformat()

        for ch_id, sess in list(active_sessions.items()):
            cat = sess["cat_name"]
            guild = self.bot.get_guild(sess["guild_id"])
            if not guild:
                continue
            channel = guild.get_channel(ch_id)
            if not channel:
                active_sessions.pop(ch_id, None)
                continue

            # Get all human members currently inside this voice room
            human_members = [m for m in channel.members if not m.bot]
            if len(human_members) == 0:
                if sess.get("is_temp", False):
                    try:
                        await channel.delete(reason="Phòng học/tập trống, tự động dọn dẹp.")
                    except Exception:
                        pass
                    active_sessions.pop(ch_id, None)
                continue

            current_member_ids = {m.id for m in human_members}

            # Remove members who left this session
            for stored_id in list(sess["members"].keys()):
                if stored_id not in current_member_ids:
                    sess["members"].pop(stored_id, None)

            # Process every member currently in the room
            for member in human_members:
                uid = str(member.id)

                # Initialize tracking for members joining later (e.g. friends joining 1 hour later)
                if member.id not in sess["members"]:
                    sess["members"][member.id] = {
                        "session_seconds": 0,
                        "last_break_reminded_hour": 0,
                        "completed_notified": False,
                    }
                    try:
                        embed_join = discord.Embed(
                            title=f"👋 Chào mừng {member.display_name} vào phòng {cat.capitalize()}!",
                            description=(
                                f"Bot đã tự động **bắt đầu tính giờ riêng** cho {member.mention}.\n"
                                "Cứ sau mỗi 1 tiếng học, bot sẽ nhắc bạn nghỉ ngơi 5 phút để giữ gìn sức khỏe!"
                            ),
                            color=discord.Colour.blue(),
                        )
                        await channel.send(content=member.mention, embed=embed_join)
                    except Exception:
                        pass

                m_data = sess["members"][member.id]
                m_data["session_seconds"] += 30
                current_session_sec = m_data["session_seconds"]

                # Health Break Reminder: Every 1 hour (3600 seconds) for this specific user
                hours_passed = current_session_sec // 3600
                if hours_passed > m_data.get("last_break_reminded_hour", 0):
                    m_data["last_break_reminded_hour"] = hours_passed
                    try:
                        embed_break = discord.Embed(
                            title="☕ Lời Nhắc Nghỉ Ngơi (Nghỉ 5 Phút)",
                            description=(
                                f"**{member.mention} đã học liên tục được `{hours_passed} tiếng` rồi!**\n\n"
                                "👉 Hãy tạm dừng 5 phút, đứng dậy vươn vai, uống một cốc nước và nhìn ra xa để thư giãn mắt nhé!\n"
                                "*Nghỉ ngơi hợp lý sẽ giúp bạn tập trung và đạt hiệu suất cao hơn.*"
                            ),
                            color=discord.Colour.teal(),
                        )
                        await channel.send(content=member.mention, embed=embed_break)
                    except Exception:
                        pass

                # Accumulate 30 seconds into Database for this specific member
                async with connection() as db:
                    target_rows = await db.execute_fetchall(
                        "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                        (uid, cat),
                    )
                    target_sec = parse_time_to_seconds(target_rows[0]["target_value"]) if target_rows else 3600

                    await db.execute(
                        "INSERT INTO voice_time_tracking(discord_id, category_name, calendar_date, seconds_spent, target_seconds) "
                        "VALUES(?,?,?,30,?) "
                        "ON CONFLICT(discord_id, category_name, calendar_date) DO UPDATE SET "
                        "seconds_spent = seconds_spent + 30, target_seconds = ?",
                        (uid, cat, today_str, target_sec, target_sec),
                    )

                    track_row = await db.execute_fetchall(
                        "SELECT seconds_spent, target_seconds FROM voice_time_tracking "
                        "WHERE discord_id=? AND category_name=? AND calendar_date=?",
                        (uid, cat, today_str),
                    )
                    if track_row and track_row[0]["seconds_spent"] >= track_row[0]["target_seconds"]:
                        await db.execute(
                            "INSERT OR REPLACE INTO daily_target_completion"
                            "(discord_id, category_name, calendar_date, done, done_at) "
                            "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                            (uid, cat, today_str),
                        )
                        total_t = await db.execute_fetchall("SELECT COUNT(*) AS cnt FROM user_targets WHERE discord_id=?", (uid,))
                        done_t = await db.execute_fetchall("SELECT COUNT(*) AS cnt FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1", (uid, today_str))
                        if total_t and done_t and total_t[0]["cnt"] > 0 and done_t[0]["cnt"] >= total_t[0]["cnt"]:
                            await db.execute("INSERT OR REPLACE INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES(?,?,1)", (uid, today_str))

                        # Send Celebration message once per user
                        if not m_data.get("completed_notified", False):
                            m_data["completed_notified"] = True
                            tgt_str = format_seconds_to_hm(target_sec)
                            try:
                                embed_done = discord.Embed(
                                    title="🎉 CHÚC MỪNG HOÀN THÀNH MỤC TIÊU!",
                                    description=(
                                        f"Tuyệt vời quá {member.mention}! Bạn đã tích lũy đủ **`{tgt_str}`** cho mục tiêu **{cat.capitalize()}** hôm nay!\n\n"
                                        "✨ **Tiến độ đã được tự động tích Done 100% vào chuỗi Streak của bạn.**"
                                    ),
                                    color=discord.Colour.green(),
                                    timestamp=datetime.now(),
                                )
                                embed_done.set_footer(text="Giữ vững phong độ rèn luyện mỗi ngày nhé! 🔥")
                                await channel.send(content=member.mention, embed=embed_done)
                            except Exception:
                                pass
                    await db.commit()

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        """Detect when user joins Creator Channel, create room, and send live start dashboard."""
        if member.bot:
            return

        if after.channel:
            ch_name_lower = after.channel.name.lower()
            is_creator_channel = "creator channel" in ch_name_lower or "+" in ch_name_lower or "creator" in ch_name_lower

            intent = pending_voice_intents.get(member.id)
            if is_creator_channel or intent:
                intent = pending_voice_intents.pop(member.id, None)
                cat = intent["cat_name"] if intent else "study"
                target_sec = intent["target_seconds"] if intent else 3600
                emoji = "📚" if cat in ("study", "learn") else "💪"
                channel_name = f"{emoji} {cat.capitalize()} - {member.display_name}"

                category = after.channel.category
                guild = member.guild

                target_voice_channel = after.channel
                is_temp = False

                bot_member = guild.me
                perms = after.channel.permissions_for(bot_member) if after.channel else None

                if perms and perms.manage_channels and perms.move_members:
                    try:
                        new_channel = await guild.create_voice_channel(
                            name=channel_name,
                            category=category,
                            user_limit=0,  # Không giới hạn người
                            reason=f"Tạo phòng {cat} tự động cho {member.display_name}",
                        )
                        await member.move_to(new_channel)
                        target_voice_channel = new_channel
                        is_temp = True
                    except Exception as e:
                        print(f"Lỗi tạo voice room: {e}")

                active_sessions[target_voice_channel.id] = {
                    "cat_name": cat,
                    "guild_id": guild.id,
                    "is_temp": is_temp,
                    "members": {
                        member.id: {
                            "session_seconds": 0,
                            "last_break_reminded_hour": 0,
                            "completed_notified": False,
                        }
                    },
                }

                # Send Start Dashboard into the Voice Channel's text chat
                try:
                    tgt_disp = format_seconds_to_hm(target_sec)
                    embed_start = discord.Embed(
                        title=f"🟢 Phiên {cat.capitalize()} Đã Bắt Đầu!",
                        description=(
                            f"Chào mừng {member.mention} và các bạn cùng phòng đến với không gian rèn luyện!\n\n"
                            f"• 🎯 **Mục tiêu của bạn:** `{tgt_disp}`\n"
                            f"• 👥 **Nhiều người cùng học:** Bất kỳ ai tham gia phòng đều được **tính giờ độc lập theo thời điểm vào phòng**.\n"
                            f"• ⏳ **Trạng thái:** Bot đang tự động tính giờ (mỗi 30s ghi nhận DB)\n"
                            f"• ☕ **Nghỉ ngơi lành mạnh:** Cứ sau mỗi **1 tiếng**, bot sẽ tự động nhắc bạn nghỉ 5 phút.\n"
                            f"• 🏆 **Tự động hoàn thành:** Đủ giờ sẽ tự động tick Done 100% vào Streak!"
                        ),
                        color=discord.Colour.from_rgb(34, 197, 94),
                        timestamp=datetime.now(),
                    )
                    embed_start.set_footer(text="Nhấn nút bên dưới để xem thời gian đã tích lũy bất kỳ lúc nào")
                    view = VoiceSessionControlView(cat_name=cat, target_sec=target_sec)
                    await target_voice_channel.send(content=member.mention, embed=embed_start, view=view)
                except Exception as e:
                    print(f"Lỗi gửi bảng chào mừng voice: {e}")

        # Clean up empty temp rooms
        if before.channel and before.channel.id in active_sessions:
            sess = active_sessions[before.channel.id]
            if len(before.channel.members) == 0 and sess.get("is_temp", False):
                try:
                    await before.channel.delete(reason="Phòng trống, tự động dọn dẹp.")
                except Exception:
                    pass
                active_sessions.pop(before.channel.id, None)


async def setup(bot):
    await bot.add_cog(VoiceCreator(bot))
