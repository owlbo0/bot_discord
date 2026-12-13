"""Voice Channel Creator & Multi-User Voice Tracker with Late Completion."""
from __future__ import annotations

import logging
import re
from typing import Literal

import discord
from discord.ext import commands, tasks

from config import local_now
from db.database import connection
from utils.streak_helper import is_user_allowed, evaluate_daily_completion

# active_sessions: {
#     channel_id: {
#         "cat_name": str,
#         "guild_id": int,
#         "is_temp": bool,
#         "controls_sent": bool,
#         "members": {
#             user_id: {
#                 "session_seconds": int,
#                 "completed_notified": bool,
#                 "target_date_str": str,   # YYYY-MM-DD that this user's session targets
#                 "joined_at_str": str,     # ISO timestamp when user joined
#                 "is_late_eligible": bool, # True if joined before 23:00 on target_date
#             }
#         }
#     }
# }
active_sessions: dict[int, dict] = {}
pending_voice_intents: dict[int, dict] = {}


def parse_time_to_seconds(val_str: str) -> int:
    """Parse time string like '4h', '30m', '1h30p', '2' into total seconds."""
    s = str(val_str).lower().strip()
    clean = s.replace(",", ".").replace(" ", "")
    try:
        hrs = float(clean)
        return int(hrs * 3600)
    except ValueError:
        pass

    total = 0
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
    """Interactive buttons inside Voice Channel text chat for selecting mode and checking stats."""

    def __init__(self, cat_name: str = "study", target_sec: int = 3600):
        super().__init__(timeout=None)
        self.cat_name = cat_name
        self.target_sec = target_sec

    @staticmethod
    def _resolve_session_channel_id(interaction: discord.Interaction) -> int | None:
        ch_id = interaction.channel.id if interaction.channel else None
        if ch_id and ch_id in active_sessions:
            return ch_id
        voice_state = getattr(interaction.user, "voice", None)
        v_ch = getattr(voice_state, "channel", None) if voice_state else None
        if v_ch and v_ch.id in active_sessions:
            return v_ch.id
        for sid, sess in active_sessions.items():
            if interaction.user.id in sess.get("members", {}):
                return sid
        return ch_id

    @discord.ui.button(label="Xem thời gian", style=discord.ButtonStyle.primary, custom_id="voice_check_progress", row=0)
    async def check_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = str(interaction.user.id)
        today_str = local_now().date().isoformat()

        # Find which activity this user is currently tracking
        ch_id = self._resolve_session_channel_id(interaction)
        current_act = "study"
        if ch_id and ch_id in active_sessions:
            member_data = active_sessions[ch_id].get("members", {}).get(interaction.user.id)
            if member_data:
                current_act = member_data.get("activity", "study")

        async with connection() as db:
            row = await db.execute_fetchall(
                "SELECT seconds_spent, target_seconds FROM voice_time_tracking "
                "WHERE discord_id=? AND category_name=? AND calendar_date=?",
                (uid, current_act, today_str),
            )
            tgt_row = await db.execute_fetchall(
                "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                (uid, current_act),
            )
            completed_row = await db.execute_fetchall(
                'SELECT 1 FROM daily_target_completion WHERE discord_id=? AND category_name=? AND calendar_date=? AND done=1',
                (uid, current_act, today_str),
            )
            spent = row[0]["seconds_spent"] if row else 0
            if tgt_row:
                tgt = parse_time_to_seconds(tgt_row[0]["target_value"])
            else:
                tgt = row[0]["target_seconds"] if row else self.target_sec

        spent_str = format_seconds_to_hm(spent)
        tgt_str = format_seconds_to_hm(tgt)
        pct = min(100, int((spent / tgt) * 100)) if tgt > 0 else 100

        status_text = "Đã hoàn thành mục tiêu" if completed_row or pct >= 100 else "Đang tiếp tục tính giờ"
        if completed_row and pct < 100:
            status_text += " (đã được công nhận; giờ voice là thời gian thực tế)"
        if pct < 100 and not completed_row:
            cog = interaction.client.get_cog("VoiceCreator")
            tracked = active_sessions.get(ch_id, {}).get("members", {}).get(interaction.user.id)
            if not cog or not cog.track_voice_timer.is_running() or not tracked:
                status_text = "Chưa theo dõi được phiên voice hiện tại"
            elif tracked.get("is_resting"):
                status_text = "Đang nghỉ — không tính giờ"
        await interaction.response.send_message(
            f"Tiến độ {current_act.capitalize()} hôm nay của {interaction.user.display_name}:\n"
            f"- Đang tính vào: {current_act.capitalize()}\n"
            f"- Đã tích lũy: {spent_str} / {tgt_str} ({pct}%)\n"
            f"- Trạng thái: {status_text}",
            ephemeral=True,
        )

    @discord.ui.button(label="Tính giờ Study", style=discord.ButtonStyle.secondary, custom_id="voice_select_study", row=0)
    async def select_study(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._switch_activity(interaction, "study")

    @discord.ui.button(label="Tính giờ Gym", style=discord.ButtonStyle.secondary, custom_id="voice_select_gym", row=0)
    async def select_gym(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._switch_activity(interaction, "gym")

    async def _switch_activity(self, interaction: discord.Interaction, new_act: str):
        ch_id = self._resolve_session_channel_id(interaction)
        if not ch_id or ch_id not in active_sessions:
            return await interaction.response.send_message(
                "Bạn cần ở trong phòng voice rèn luyện để thực hiện thao tác này.",
                ephemeral=True,
            )

        sess = active_sessions[ch_id]
        if interaction.user.id not in sess.get("members", {}):
            return await interaction.response.send_message(
                "Bạn chưa tham gia phòng voice này hoặc chưa được nhận diện.",
                ephemeral=True,
            )

        member_data = sess["members"][interaction.user.id]
        member_data["is_resting"] = False
        member_data["activity"] = new_act
        await interaction.response.send_message(
            f"Đã chuyển chế độ tính giờ của bạn sang: {new_act.capitalize()}.",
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
        try:
            await self._track_voice_tick()
        except Exception:
            logging.getLogger(__name__).exception("Voice timer tick failed; retrying next tick")

    @track_voice_timer.before_loop
    async def before_voice_timer(self):
        await self.bot.wait_until_ready()

    async def _track_voice_tick(self):
        """Track active study/gym voice sessions for ALL members in the room every 30 seconds."""
        now = local_now()
        current_today_str = now.date().isoformat()

        # Periodic sweep for orphaned empty mission rooms across all guilds
        for guild in self.bot.guilds:
            for ch in guild.voice_channels:
                ch_name_lower = ch.name.lower()
                if ch_name_lower.startswith("mission -") or ch_name_lower.startswith("✨ mission -"):
                    humans = [m for m in ch.members if not m.bot]
                    if humans and ch.id not in active_sessions:
                        active_sessions[ch.id] = {
                            "cat_name": "study", "guild_id": guild.id,
                            "is_temp": True, "members": {},
                        }
                    if len(humans) == 0:
                        try:
                            await ch.delete(reason="Dọn dẹp phòng Mission trống.")
                        except Exception:
                            pass
                        active_sessions.pop(ch.id, None)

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

            # Process each member currently in the room
            for member in human_members:
                uid = str(member.id)

                # Initialize tracking for members joining later
                if member.id not in sess["members"]:
                    # Check user's intended activity from pending_voice_intents or DB targets
                    user_act = "study"
                    if member.id in pending_voice_intents:
                        user_act = pending_voice_intents.pop(member.id).get("cat_name", "study")
                    else:
                        async with connection() as db:
                            t_rows = await db.execute_fetchall(
                                "SELECT category_name FROM user_targets WHERE discord_id=? AND category_name IN ('gym', 'study') ORDER BY updated_at DESC LIMIT 1",
                                (uid,),
                            )
                            if t_rows:
                                user_act = t_rows[0]["category_name"]
                            saved = await db.execute_fetchall(
                                "SELECT category_name FROM voice_sessions WHERE discord_id=? "
                                "AND channel_id=? AND session_date=? ORDER BY last_active_at DESC LIMIT 1",
                                (uid, str(ch_id), current_today_str),
                            )
                            if saved:
                                user_act = saved[0]["category_name"]

                    is_late_ok = now.hour < 23
                    sess["members"][member.id] = {
                        "activity": user_act,
                        "session_seconds": 0,
                        "last_break_reminded_hour": 0,
                        "completed_categories": set(),
                        "is_resting": False,
                        "rest_token": None,
                        "target_date_str": current_today_str,
                        "joined_at_str": now.isoformat(),
                        "is_late_eligible": is_late_ok,
                    }

                m_data = sess["members"][member.id]
                if m_data.get("is_resting", False):
                    continue
                voice_state = getattr(member, "voice", None)
                if voice_state and (getattr(voice_state, "self_deaf", False) or getattr(voice_state, "deaf", False)):
                    continue
                cat = m_data.get("activity", "study")
                m_data["session_seconds"] += 30
                current_session_sec = m_data["session_seconds"]

                # Target date calculation for Late Completion
                target_date_str = m_data.get("target_date_str", current_today_str)

                async with connection() as db:
                    # Skip tracking if user is not in whitelist
                    if not await is_user_allowed(db, member.id):
                        continue

                    await db.execute(
                        "INSERT INTO voice_sessions(discord_id, category_name, session_date, channel_id, "
                        "is_active, started_at, last_active_at) VALUES(?,?,?,?,1,?,?) "
                        "ON CONFLICT(discord_id, category_name) DO UPDATE SET "
                        "session_date=excluded.session_date, channel_id=excluded.channel_id, "
                        "is_active=1, last_active_at=excluded.last_active_at",
                        (uid, cat, target_date_str, str(ch_id), m_data['joined_at_str'], now.isoformat()),
                    )

                    target_rows = await db.execute_fetchall(
                        "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                        (uid, cat),
                    )
                    target_sec = parse_time_to_seconds(target_rows[0]["target_value"]) if target_rows else 3600

                    # Accumulate 30 seconds into Database
                    await db.execute(
                        "INSERT INTO voice_time_tracking(discord_id, category_name, calendar_date, seconds_spent, target_seconds) "
                        "VALUES(?,?,?,30,?) "
                        "ON CONFLICT(discord_id, category_name, calendar_date) DO UPDATE SET "
                        "seconds_spent = seconds_spent + 30, target_seconds = ?",
                        (uid, cat, target_date_str, target_sec, target_sec),
                    )

                    track_row = await db.execute_fetchall(
                        "SELECT seconds_spent, target_seconds FROM voice_time_tracking "
                        "WHERE discord_id=? AND category_name=? AND calendar_date=?",
                        (uid, cat, target_date_str),
                    )

                    # If reached target for target_date
                    if track_row and track_row[0]["seconds_spent"] >= track_row[0]["target_seconds"]:
                        is_completed_past_midnight = (target_date_str != current_today_str)

                        if is_completed_past_midnight:
                            # User is completing late for yesterday's target
                            # Check eligibility: must have joined before 23:00
                            if not m_data.get("is_late_eligible", False):
                                # Not eligible for late completion
                                pass
                            else:
                                # Check how many late completions user already used in this challenge
                                gid = str(channel.guild.id) if channel and channel.guild else "0"
                                late_cnt_row = await db.execute_fetchall(
                                    "SELECT COUNT(*) AS cnt FROM late_completions lc "
                                    "WHERE lc.discord_id=? AND lc.completed_at >= COALESCE("
                                    "(SELECT started_at FROM challenge WHERE guild_id IN (?, '0') "
                                    "ORDER BY CASE WHEN guild_id=? THEN 0 ELSE 1 END LIMIT 1), '2000-01-01')",
                                    (uid, gid, gid),
                                )
                                used_late_count = late_cnt_row[0]["cnt"] if late_cnt_row else 0

                                if used_late_count >= 5:
                                    if not m_data.get("completed_notified", False):
                                        m_data["completed_notified"] = True
                                        await channel.send(
                                            f"⚠️ {member.mention}, bạn đã sử dụng hết **5/5 lần hoàn thành muộn** trong challenge này.\n"
                                            f"Phiên này không được tính bù cho ngày hôm qua ({target_date_str}). Hãy sắp xếp hoàn thành trước 23:00 nhé!"
                                        )
                                else:
                                    # Record late completion
                                    await db.execute(
                                        "INSERT OR IGNORE INTO late_completions(discord_id, calendar_date, completed_at) "
                                        "VALUES(?,?,CURRENT_TIMESTAMP)",
                                        (uid, target_date_str),
                                    )
                                    await db.execute(
                                        "INSERT OR REPLACE INTO daily_target_completion"
                                        "(discord_id, category_name, calendar_date, done, done_at) "
                                        "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                                        (uid, cat, target_date_str),
                                    )
                                    await evaluate_daily_completion(db, uid, target_date_str)

                                    if not m_data.get("completed_notified", False):
                                        m_data["completed_notified"] = True
                                        new_cnt = used_late_count + 1
                                        warning_msg = ""
                                        if new_cnt >= 3 and new_cnt < 5:
                                            warning_msg = f" (đã dùng {new_cnt}/5 lần hoàn thành muộn)"
                                        elif new_cnt == 5:
                                            warning_msg = " (đã dùng hết 5/5 lần hoàn thành muộn)"

                                        msg_late = f"Chúc mừng {member.mention} đã hoàn thành {cat.capitalize()} cho ngày {target_date_str}!{warning_msg}"
                                        await channel.send(content=msg_late)
                        else:
                            # Normal on-time completion (before 23:00 or within the day)
                            already_completed_rows = await db.execute_fetchall(
                                "SELECT 1 FROM daily_target_completion "
                                "WHERE discord_id=? AND category_name=? AND calendar_date=? AND done=1",
                                (uid, cat, target_date_str),
                            )
                            await db.execute(
                                "INSERT OR REPLACE INTO daily_target_completion"
                                "(discord_id, category_name, calendar_date, done, done_at) "
                                "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                                (uid, cat, target_date_str),
                            )
                            await evaluate_daily_completion(db, uid, target_date_str)

                            completed_categories = m_data.setdefault("completed_categories", set())
                            if cat not in completed_categories and not already_completed_rows:
                                completed_categories.add(cat)
                                tgt_str = format_seconds_to_hm(target_sec)
                                try:
                                    await channel.send(content=f"Chúc mừng {member.mention} đã hoàn thành mục tiêu {cat.capitalize()} ({tgt_str}) hôm nay!")
                                except Exception:
                                    pass

                                completed_rows = await db.execute_fetchall(
                                    "SELECT category_name FROM daily_target_completion "
                                    "WHERE discord_id=? AND calendar_date=? AND done=1 "
                                    "AND category_name IN ('study', 'gym')",
                                    (uid, target_date_str),
                                )
                                completed_today = {row["category_name"] for row in completed_rows}
                                if (
                                    completed_today == {"study", "gym"}
                                    and not m_data.get("daily_summary_notified", False)
                                ):
                                    m_data["daily_summary_notified"] = True
                                    summary_msg = (
                                        f"Chúc mừng {member.mention} đã hoàn thành đủ 2 nhiệm vụ "
                                        "Gym và Study. Thời gian còn lại trong ngày, hãy cố gắng "
                                        "hoàn thành các mục tiêu khác nhé!"
                                    )
                                    try:
                                        await channel.send(content=summary_msg)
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
            # Only trigger room creation if entering the designated Creator Channel
            is_creator_channel = "creator channel" in ch_name_lower or ch_name_lower.startswith("➕") or "tạo phòng" in ch_name_lower

            if is_creator_channel:
                async with connection() as db:
                    if not await is_user_allowed(db, member.id):
                        try:
                            await member.send("Bạn chưa được Host thêm vào danh sách thử nghiệm. Hãy liên hệ Host để được thêm nhé!")
                        except Exception:
                            pass
                        return

                intent = pending_voice_intents.pop(member.id, None)
                cat = "study"
                target_sec = 3600

                async with connection() as db:
                    if intent:
                        cat = intent.get("cat_name", "study")
                        target_sec = intent.get("target_seconds", 3600)
                    else:
                        t_rows = await db.execute_fetchall(
                            "SELECT category_name, target_value FROM user_targets WHERE discord_id=? AND category_name IN ('gym', 'study') ORDER BY updated_at DESC LIMIT 1",
                            (str(member.id),),
                        )
                        if t_rows:
                            cat = t_rows[0]["category_name"]
                            target_sec = parse_time_to_seconds(t_rows[0]["target_value"])

                channel_name = f"Mission - {member.display_name}"

                category = after.channel.category
                guild = member.guild

                target_voice_channel = after.channel
                is_temp = False

                bot_member = guild.me
                perms = after.channel.permissions_for(bot_member) if after.channel else None

                now = local_now()
                is_late_ok = now.hour < 23

                def _make_session(temp_flag: bool) -> dict:
                    return {
                        "cat_name": cat,
                        "guild_id": guild.id,
                        "is_temp": temp_flag,
                        "members": {
                            member.id: {
                                "activity": cat,
                                "session_seconds": 0,
                                "last_break_reminded_hour": 0,
                                "completed_categories": set(),
                                "is_resting": False,
                                "rest_token": None,
                                "target_date_str": now.date().isoformat(),
                                "joined_at_str": now.isoformat(),
                                "is_late_eligible": is_late_ok,
                            }
                        },
                    }

                if perms and perms.manage_channels and perms.move_members:
                    created_channel = None
                    try:
                        created_channel = await guild.create_voice_channel(
                            name=channel_name,
                            category=category,
                            user_limit=0,  # Unlimited members
                            reason=f"Tạo phòng Mission tự động cho {member.display_name}",
                        )
                        # Register session BEFORE move_to so the subsequent on_voice_state_update
                        # sees member.id already enrolled and does not send a duplicate greeting.
                        active_sessions[created_channel.id] = _make_session(True)
                        await member.move_to(created_channel)
                        target_voice_channel = created_channel
                        is_temp = True
                    except Exception as e:
                        if created_channel is not None:
                            active_sessions.pop(created_channel.id, None)
                        print(f"Lỗi tạo voice room: {e}")

                if target_voice_channel.id not in active_sessions:
                    active_sessions[target_voice_channel.id] = _make_session(is_temp)

                # Send ONLY the 3 control buttons into the Voice Channel's text chat (no greeting, no TTS)
                sess = active_sessions.get(target_voice_channel.id)
                if sess is not None and not sess.get("controls_sent"):
                    sess["controls_sent"] = True
                    try:
                        view = VoiceSessionControlView(cat_name=cat, target_sec=target_sec)
                        await target_voice_channel.send(content="\u200b", view=view)
                    except Exception as e:
                        print(f"Lỗi gửi nút điều khiển voice: {e}")

            elif before.channel != after.channel:
                is_mission = (
                    after.channel.id in active_sessions
                    or ch_name_lower.startswith("mission -")
                    or ch_name_lower.startswith("✨ mission -")
                )
                if is_mission:
                    sess = active_sessions.get(after.channel.id)
                    # 1. Phục hồi session nếu bot vừa restart hoặc session bị mất trong RAM
                    if sess is None:
                        sess = {
                            "cat_name": "study",
                            "guild_id": member.guild.id,
                            "is_temp": ch_name_lower.startswith("mission -") or ch_name_lower.startswith("✨ mission -"),
                            "controls_sent": False,
                            "members": {},
                        }
                        active_sessions[after.channel.id] = sess

                    # 2. Ghi nhận thành viên vào phòng, chỉ gửi 3 nút nếu phòng chưa có (không chào, không TTS)
                    if member.id not in sess.get("members", {}):
                        cat = sess.get("cat_name", "study")
                        now = local_now()
                        sess["members"][member.id] = {
                            "activity": cat,
                            "session_seconds": 0,
                            "completed_categories": set(),
                            "is_resting": False,
                            "target_date_str": now.date().isoformat(),
                            "joined_at_str": now.isoformat(),
                            "is_late_eligible": now.hour < 23,
                        }
                        if not sess.get("controls_sent"):
                            sess["controls_sent"] = True
                            try:
                                view = VoiceSessionControlView(cat_name=cat)
                                await after.channel.send(content="\u200b", view=view)
                            except Exception as e:
                                print(f"Lỗi gửi nút điều khiển voice: {e}")

        # Dọn dẹp trạng thái khi thành viên rời khỏi phòng mission
        if before.channel and before.channel != after.channel:
            ch = before.channel
            ch_name_lower = ch.name.lower()
            is_mission = (
                ch.id in active_sessions
                or ch_name_lower.startswith("mission -")
                or ch_name_lower.startswith("✨ mission -")
            )
            if is_mission:
                sess = active_sessions.get(ch.id)
                if sess and member.id in sess.get("members", {}):
                    sess["members"].pop(member.id, None)

                humans = [m for m in ch.members if not m.bot]
                if len(humans) == 0:
                    try:
                        await ch.delete(reason="Phòng Mission không còn thành viên, tự động dọn dẹp.")
                    except Exception as e:
                        print(f"Lỗi xóa phòng voice: {e}")
                    active_sessions.pop(ch.id, None)

    @commands.command(name="select", description="Chọn mục tiêu tính giờ trong phòng voice (Gym hoặc Study)")
    async def select_activity(self, ctx, activity: Literal["gym", "study"]):
        """Allow any user currently in a voice session to switch tracking activity."""
        member = ctx.author
        if not member.voice or not member.voice.channel:
            return await ctx.reply("Bạn phải đang ở trong phòng voice rèn luyện mới dùng được lệnh này.", ephemeral=True)

        ch_id = member.voice.channel.id
        if ch_id not in active_sessions:
            return await ctx.reply("Kênh thoại này không phải là phòng rèn luyện do bot tạo.", ephemeral=True)

        sess = active_sessions[ch_id]
        if member.id not in sess.get("members", {}):
            return await ctx.reply("Bot chưa ghi nhận bạn trong phòng thoại này.", ephemeral=True)

        sess["members"][member.id]["activity"] = activity
        await ctx.reply(
            f"Đã thực hiện chọn tính giờ {activity.capitalize()} thành công.",
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(VoiceCreator(bot))
