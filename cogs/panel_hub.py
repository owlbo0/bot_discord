"""Permanent #set-mission Panel with 12 Buttons, Auto-Category Creation, and Dual-Style Support."""
from __future__ import annotations

import io
import aiohttp
import calendar as _cal
from datetime import date, datetime
from typing import Literal

import discord
from discord.ext import commands

from config import settings
from db.database import connection
from utils.stats_card import render_stats_card, format_display_val
from cogs.voice_creator import pending_voice_intents, parse_time_to_seconds

CATEGORY_INFO = {
    "meal": {"label": "Meal", "emoji": "🍲", "hint": "VD: 2 (tự hiểu 2 bữa)", "unit": "bữa"},
    "drink": {"label": "Drink", "emoji": "💧", "hint": "VD: 2 (tự hiểu 2 lít)", "unit": "lít"},
    "sleep": {"label": "Sleep", "emoji": "😴", "hint": "VD: 8 (tự hiểu 8h)", "unit": "h"},
    "study": {"label": "Study", "emoji": "📚", "hint": "VD: 4 (tự hiểu 4h) hoặc 30m", "unit": "h"},
    "gym": {"label": "Gym", "emoji": "💪", "hint": "VD: 1 (tự hiểu 1h) hoặc 30m", "unit": "h"},
}


async def _ensure_user(db, author):
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(author.id), author.name),
    )


# ── Modals ─────────────────────────────────────────────────────────────


class SetTargetModal(discord.ui.Modal):
    def __init__(self, cat_key: str):
        cfg = CATEGORY_INFO[cat_key]
        super().__init__(title=f"Cài đặt mục tiêu: {cfg['label']}")
        self.cat_key = cat_key

        self.input = discord.ui.TextInput(
            label=f"Mục tiêu {cfg['label']} hàng ngày",
            placeholder=cfg["hint"],
            required=True,
            max_length=50,
        )
        self.add_item(self.input)

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.input.value.strip()
        val = format_display_val(self.cat_key, raw)
        uid = str(interaction.user.id)

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            await db.execute(
                "INSERT OR REPLACE INTO user_targets(discord_id, category_name, target_value, updated_at) "
                "VALUES(?,?,?,CURRENT_TIMESTAMP)",
                (uid, self.cat_key, val),
            )
            await db.commit()

        await interaction.response.send_message(
            f"✅ Đã lưu mục tiêu **{CATEGORY_INFO[self.cat_key]['label']}**: `{val}`",
            ephemeral=True,
        )


class StudyGymModal(discord.ui.Modal):
    def __init__(self, cat_key: str):
        label = "Học tập (Study)" if cat_key == "study" else "Tập luyện (Gym)"
        super().__init__(title=f"Thiết lập {label}")
        self.cat_key = cat_key

        self.input = discord.ui.TextInput(
            label=f"Bạn muốn {label.lower()} bao lâu hôm nay?",
            placeholder="VD: 4h, 30m, 1h30p hoặc 2 (tự hiểu 2h)",
            required=True,
            max_length=30,
        )
        self.add_item(self.input)

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.input.value.strip()
        val = format_display_val(self.cat_key, raw)
        sec = parse_time_to_seconds(val)
        uid = str(interaction.user.id)

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            await db.execute(
                "INSERT OR REPLACE INTO user_targets(discord_id, category_name, target_value, updated_at) "
                "VALUES(?,?,?,CURRENT_TIMESTAMP)",
                (uid, self.cat_key, val),
            )
            await db.commit()

        pending_voice_intents[interaction.user.id] = {
            "cat_name": self.cat_key,
            "target_seconds": sec,
        }

        emoji = "📚" if self.cat_key == "study" else "💪"
        await interaction.response.send_message(
            f"⏱️ **Đã thiết lập mục tiêu {self.cat_key.capitalize()}**: `{val}`\n"
            f"👉 Hãy bấm vào kênh voice **`+ Creator Channel`** bên trái. Bot sẽ tự động tạo phòng **{emoji} {self.cat_key.capitalize()} - {interaction.user.display_name}** và theo dõi đủ `{val}` để tự động hoàn thành cho bạn!",
            ephemeral=True,
        )


class AddMascotModal(discord.ui.Modal):
    def __init__(self):
        super().__init__(title="Thêm Linh Vật Cá Nhân (Mascot)")
        self.url_input = discord.ui.TextInput(
            label="Link ảnh linh vật (.png, .jpg, .gif)",
            placeholder="https://example.com/mascot.png",
            required=True,
            max_length=400,
        )
        self.add_item(self.url_input)

    async def on_submit(self, interaction: discord.Interaction):
        url = self.url_input.value.strip()
        uid = str(interaction.user.id)

        if not (url.startswith("http://") or url.startswith("https://")):
            return await interaction.response.send_message("❌ Link ảnh không hợp lệ. Phải bắt đầu bằng http:// hoặc https://", ephemeral=True)

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            await db.execute("UPDATE users SET mascot_url=? WHERE discord_id=?", (url, uid))
            await db.commit()

        await interaction.response.send_message("🖼️ **Đã lưu link ảnh linh vật cá nhân thành công!** Thẻ Streak của bạn sẽ hiển thị linh vật này.", ephemeral=True)


# ── Sub-views ──────────────────────────────────────────────────────────


class TargetActionSubView(discord.ui.View):
    """Sub-view when user clicks Meal, Drink, or Sleep: offers Set and Done."""

    def __init__(self, cat_key: str):
        super().__init__(timeout=180)
        self.cat_key = cat_key
        self.cfg = CATEGORY_INFO[cat_key]

    @discord.ui.button(label="Set Mục tiêu", emoji="⚙️", style=discord.ButtonStyle.primary)
    async def set_target(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(SetTargetModal(self.cat_key))

    @discord.ui.button(label="Đánh dấu Done", emoji="✅", style=discord.ButtonStyle.success)
    async def mark_done(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = str(interaction.user.id)
        today_str = date.today().isoformat()

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            t_row = await db.execute_fetchall(
                "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                (uid, self.cat_key),
            )
            if not t_row:
                return await interaction.response.send_message("⚠️ Bạn chưa cài đặt mục tiêu cho mục này. Hãy bấm **Set Mục tiêu** trước nhé!", ephemeral=True)

            await db.execute(
                "INSERT OR REPLACE INTO daily_target_completion(discord_id, category_name, calendar_date, done, done_at) "
                "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                (uid, self.cat_key, today_str),
            )

            total_t = await db.execute_fetchall("SELECT COUNT(*) AS cnt FROM user_targets WHERE discord_id=?", (uid,))
            done_t = await db.execute_fetchall("SELECT COUNT(*) AS cnt FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1", (uid, today_str))
            if total_t and done_t and total_t[0]["cnt"] > 0 and done_t[0]["cnt"] >= total_t[0]["cnt"]:
                await db.execute("INSERT OR REPLACE INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES(?,?,1)", (uid, today_str))
            await db.commit()

        await interaction.response.send_message(f"✅ Đã ghi nhận hoàn thành **{self.cfg['label']}** ({t_row[0]['target_value']}) hôm nay!", ephemeral=True)


# ── Shared Action Handlers ─────────────────────────────────────────────


async def handle_start(interaction: discord.Interaction):
    uid = str(interaction.user.id)
    async with connection() as db:
        await _ensure_user(db, interaction.user)
        targets = await db.execute_fetchall("SELECT 1 FROM user_targets WHERE discord_id=?", (uid,))
        if not targets:
            return await interaction.response.send_message(
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn các nút **Meal, Drink, Study, Gym, Sleep** bên dưới để đặt mục tiêu trước khi Start nhé!",
                ephemeral=True,
            )
        await db.execute("UPDATE users SET is_active=1 WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message(
        "🚀 **Bạn đã kích hoạt thử thách thành công!**\n"
        "• Hệ thống sẽ tự động gửi thông báo mục tiêu vào **06:00 sáng** hàng ngày.\n"
        "• Tự động tổng kết kết quả vào **23:00 đêm** tại kênh này.",
        ephemeral=True,
    )


async def handle_streak(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    uid = str(interaction.user.id)
    today = date.today()

    async with connection() as db:
        await _ensure_user(db, interaction.user)
        target_rows = await db.execute_fetchall("SELECT category_name, target_value FROM user_targets WHERE discord_id=?", (uid,))
        if not target_rows:
            return await interaction.followup.send("tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn **Meal, Drink, Study, Gym, Sleep** để cài đặt mục tiêu trước nhé!", ephemeral=True)

        user_targets = {r["category_name"]: r["target_value"] for r in target_rows}

        comp_rows = await db.execute_fetchall("SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1", (uid, today.isoformat()))
        today_done_cats = {r["category_name"] for r in comp_rows}
        today_completions = {k: (k in today_done_cats) for k in user_targets}

        user_row = await db.execute_fetchall("SELECT current_streak, max_streak, mascot_url FROM users WHERE discord_id=?", (uid,))
        curr_streak = user_row[0]["current_streak"] if user_row else 0
        max_streak = user_row[0]["max_streak"] if user_row else 0
        mascot_url = user_row[0]["mascot_url"] if user_row else None

        _, last_day = _cal.monthrange(today.year, today.month)
        start_m = date(today.year, today.month, 1).isoformat()
        end_m = date(today.year, today.month, last_day).isoformat()

        month_done_rows = await db.execute_fetchall(
            "SELECT calendar_date, COUNT(DISTINCT category_name) AS cnt FROM daily_target_completion "
            "WHERE discord_id=? AND calendar_date >= ? AND calendar_date <= ? AND done=1 GROUP BY calendar_date",
            (uid, start_m, end_m),
        )
        done_by_date = {str(r["calendar_date"]): r["cnt"] for r in month_done_rows}
        total_t = len(user_targets)

        day_statuses: dict[int, str] = {}
        for d in range(1, last_day + 1):
            cur_d = date(today.year, today.month, d)
            cur_d_str = cur_d.isoformat()
            if cur_d > today:
                day_statuses[d] = "future"
            elif cur_d == today:
                if total_t > 0 and len(today_done_cats) >= total_t:
                    day_statuses[d] = "full"
                elif len(today_done_cats) > 0:
                    day_statuses[d] = "partial"
                else:
                    day_statuses[d] = "none"
            else:
                cnt = done_by_date.get(cur_d_str, 0)
                if cnt >= total_t and total_t > 0:
                    day_statuses[d] = "full"
                elif cnt > 0:
                    day_statuses[d] = "partial"
                else:
                    day_statuses[d] = "none"

    av_bytes = None
    if interaction.user.display_avatar:
        try:
            av_bytes = await interaction.user.display_avatar.read()
        except Exception:
            pass

    mascot_bytes = None
    if mascot_url:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(mascot_url, timeout=5) as resp:
                    if resp.status == 200:
                        mascot_bytes = await resp.read()
        except Exception:
            pass

    buf = render_stats_card(
        username=interaction.user.name,
        display_name=interaction.user.display_name,
        discord_id=uid,
        avatar_bytes=av_bytes,
        user_targets=user_targets,
        today_completions=today_completions,
        current_streak=curr_streak,
        max_streak=max_streak,
        year=today.year,
        month=today.month,
        day_statuses=day_statuses,
        today_day=today.day,
        mascot_bytes=mascot_bytes,
    )

    await interaction.followup.send(file=discord.File(buf, filename="streak.png"), ephemeral=True)


async def handle_reset(interaction: discord.Interaction):
    uid = str(interaction.user.id)
    async with connection() as db:
        await _ensure_user(db, interaction.user)
        await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message("🔄 **Đã đặt lại toàn bộ mục tiêu của bạn.** (Chuỗi Streak vẫn được giữ nguyên!)", ephemeral=True)


async def handle_delete(interaction: discord.Interaction):
    uid = str(interaction.user.id)
    async with connection() as db:
        await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM daily_target_completion WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM daily_completion WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM voice_time_tracking WHERE discord_id=?", (uid,))
        await db.execute("UPDATE users SET current_streak=0, max_streak=0, is_active=0, mascot_url=NULL WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message("🗑️ **Đã bỏ cuộc & xóa sạch toàn bộ thông tin/streak của bạn về 0.**", ephemeral=True)


async def handle_rule(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📜 BẢNG QUY TẮC & HƯỚNG DẪN CHỨC NĂNG",
        description="Chào mừng bạn đến với hệ thống rèn luyện thói quen và duy trì chuỗi Streak mỗi ngày!",
        color=discord.Colour.gold(),
        timestamp=datetime.now(),
    )
    embed.add_field(
        name="🚀 START (Bắt đầu)",
        value="Kích hoạt tham gia thử thách. Hệ thống sẽ tự động gửi mục tiêu vào lúc **06:00 sáng** và tổng kết hoàn thành lúc **23:00 đêm** mỗi ngày.",
        inline=False,
    )
    embed.add_field(
        name="🍲 MEAL / 💧 DRINK / 😴 SLEEP",
        value="Bấm vào để **Set mục tiêu** (nhập số lượng/thời gian) và bấm **Đánh dấu Done** khi hoàn thành trong ngày.",
        inline=False,
    )
    embed.add_field(
        name="📚 STUDY / 💪 GYM (Phòng Voice Tự Động)",
        value="Nhập thời gian học/tập -> Bấm vào kênh voice `+ Creator Channel`. Bot sẽ tự động tạo phòng riêng và tích lũy thời gian cho từng người. Khi đủ giờ sẽ **tự động đánh dấu Done**!",
        inline=False,
    )
    embed.add_field(
        name="🔥 STREAK (Xem Chuỗi Ngày Duolingo)",
        value="Xem lịch tháng và chuỗi ngày của bạn.\n• 🟠 **Màu Cam:** Hoàn thành 100% tất cả mục tiêu.\n• 🟡 **Màu Vàng:** Chưa hoàn thành đủ các mục (*nhưng vẫn giữ được Streak!*).",
        inline=False,
    )
    embed.add_field(
        name="🔄 RESET (Đặt lại mục tiêu)",
        value="Xóa các mục tiêu cũ để cài đặt lại từ đầu. **Chuỗi Streak tích lũy vẫn được bảo toàn nguyên vẹn**.",
        inline=False,
    )
    embed.add_field(
        name="🖼️ ADD (Thêm Linh Vật Cá Nhân)",
        value="Nhập link ảnh (`.png`, `.jpg`, `.gif`) để gắn mascot cá nhân lên thẻ Streak của riêng bạn.",
        inline=False,
    )
    embed.add_field(
        name="🗑️ DELETE (Bỏ cuộc)",
        value="Hủy bỏ thử thách, xóa trắng toàn bộ dữ liệu mục tiêu và đưa chuỗi Streak về 0.",
        inline=False,
    )
    embed.add_field(
        name="🏁 END (Kết thúc)",
        value="Dành riêng cho Host để chốt kết quả và công bố bảng vàng thành tích cho toàn server.",
        inline=False,
    )
    embed.set_footer(text="Mọi thao tác cá nhân đều được phản hồi riêng tư chỉ bạn nhìn thấy.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


async def handle_end(interaction: discord.Interaction):
    if interaction.user.id != settings.host_id:
        return await interaction.response.send_message("❌ Chỉ Host mới có quyền bấm End kết thúc thử thách.", ephemeral=True)

    await interaction.response.defer()
    async with connection() as db:
        await db.execute("UPDATE challenge SET ended_at=? WHERE id=1", (datetime.now().isoformat(),))
        users = await db.execute_fetchall("SELECT discord_id, username, current_streak, max_streak FROM users WHERE is_active=1 ORDER BY current_streak DESC")

    embed = discord.Embed(
        title="🏁 Báo Cáo Tổng Hợp Thử Thách",
        description="Thử thách đã chính thức kết thúc! Dưới đây là bảng vàng thành tích:",
        color=discord.Colour.gold(),
        timestamp=datetime.now(),
    )
    if not users:
        embed.description = "Chưa có thành viên nào kích hoạt thử thách."
    else:
        medals = ["🥇", "🥈", "🥉"]
        for i, u in enumerate(users):
            medal = medals[i] if i < 3 else f"#{i+1}"
            embed.add_field(
                name=f"{medal} {u['username']}",
                value=f"🔥 Chuỗi hiện tại: **{u['current_streak']} ngày** | Kỷ lục: **{u['max_streak']} ngày**",
                inline=False,
            )
    await interaction.followup.send(embed=embed)


# ── Style 1: TempVoice Dark Icon-Grid Panel View (12 Buttons) ──────────


class TempVoicePanelHubView(discord.ui.View):
    """Sleek dark icon-only button panel matching TempVoice (12 buttons: 4x3)."""

    def __init__(self):
        super().__init__(timeout=None)

    # Row 0: 🚀 Start, 🍲 Meal, 💧 Drink, 😴 Sleep
    @discord.ui.button(emoji="🚀", style=discord.ButtonStyle.secondary, custom_id="tv_start", row=0)
    async def btn_start(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_start(interaction)

    @discord.ui.button(emoji="🍲", style=discord.ButtonStyle.secondary, custom_id="tv_meal", row=0)
    async def btn_meal(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🍲 **Cài đặt hoặc Đánh dấu Meal:**", view=TargetActionSubView("meal"), ephemeral=True)

    @discord.ui.button(emoji="💧", style=discord.ButtonStyle.secondary, custom_id="tv_drink", row=0)
    async def btn_drink(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("💧 **Cài đặt hoặc Đánh dấu Drink:**", view=TargetActionSubView("drink"), ephemeral=True)

    @discord.ui.button(emoji="😴", style=discord.ButtonStyle.secondary, custom_id="tv_sleep", row=0)
    async def btn_sleep(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("😴 **Cài đặt hoặc Đánh dấu Sleep:**", view=TargetActionSubView("sleep"), ephemeral=True)

    # Row 1: 📚 Study, 💪 Gym, 🔥 Streak, 🔄 Reset
    @discord.ui.button(emoji="📚", style=discord.ButtonStyle.secondary, custom_id="tv_study", row=1)
    async def btn_study(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StudyGymModal("study"))

    @discord.ui.button(emoji="💪", style=discord.ButtonStyle.secondary, custom_id="tv_gym", row=1)
    async def btn_gym(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StudyGymModal("gym"))

    @discord.ui.button(emoji="🔥", style=discord.ButtonStyle.secondary, custom_id="tv_streak", row=1)
    async def btn_streak(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_streak(interaction)

    @discord.ui.button(emoji="🔄", style=discord.ButtonStyle.secondary, custom_id="tv_reset", row=1)
    async def btn_reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_reset(interaction)

    # Row 2: 🖼️ Mascot, 📜 Rule, 🗑️ Delete, 🏁 End
    @discord.ui.button(emoji="🖼️", style=discord.ButtonStyle.secondary, custom_id="tv_add", row=2)
    async def btn_add_mascot(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddMascotModal())

    @discord.ui.button(emoji="📜", style=discord.ButtonStyle.secondary, custom_id="tv_rule", row=2)
    async def btn_rule(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_rule(interaction)

    @discord.ui.button(emoji="🗑️", style=discord.ButtonStyle.secondary, custom_id="tv_delete", row=2)
    async def btn_delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_delete(interaction)

    @discord.ui.button(emoji="🏁", style=discord.ButtonStyle.secondary, custom_id="tv_end", row=2)
    async def btn_end(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_end(interaction)


# ── Style 2: Classic Labeled Colored Buttons View (12 Buttons) ──────────


class ClassicPanelHubView(discord.ui.View):
    """Original colorful labeled buttons panel with Rule button."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Start", emoji="🚀", style=discord.ButtonStyle.success, custom_id="panel_start", row=0)
    async def btn_start(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_start(interaction)

    @discord.ui.button(label="Meal", emoji="🍲", style=discord.ButtonStyle.primary, custom_id="panel_meal", row=0)
    async def btn_meal(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🍲 **Cài đặt hoặc Đánh dấu Meal:**", view=TargetActionSubView("meal"), ephemeral=True)

    @discord.ui.button(label="Drink", emoji="💧", style=discord.ButtonStyle.primary, custom_id="panel_drink", row=0)
    async def btn_drink(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("💧 **Cài đặt hoặc Đánh dấu Drink:**", view=TargetActionSubView("drink"), ephemeral=True)

    @discord.ui.button(label="Sleep", emoji="😴", style=discord.ButtonStyle.primary, custom_id="panel_sleep", row=0)
    async def btn_sleep(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("😴 **Cài đặt hoặc Đánh dấu Sleep:**", view=TargetActionSubView("sleep"), ephemeral=True)

    @discord.ui.button(label="Study", emoji="📚", style=discord.ButtonStyle.primary, custom_id="panel_study", row=1)
    async def btn_study(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StudyGymModal("study"))

    @discord.ui.button(label="Gym", emoji="💪", style=discord.ButtonStyle.primary, custom_id="panel_gym", row=1)
    async def btn_gym(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(StudyGymModal("gym"))

    @discord.ui.button(label="Streak", emoji="🔥", style=discord.ButtonStyle.primary, custom_id="panel_streak", row=1)
    async def btn_streak(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_streak(interaction)

    @discord.ui.button(label="Reset", emoji="🔄", style=discord.ButtonStyle.secondary, custom_id="panel_reset", row=1)
    async def btn_reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_reset(interaction)

    @discord.ui.button(label="Add", emoji="🖼️", style=discord.ButtonStyle.secondary, custom_id="panel_add_mascot", row=2)
    async def btn_add_mascot(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddMascotModal())

    @discord.ui.button(label="Rule", emoji="📜", style=discord.ButtonStyle.secondary, custom_id="panel_rule", row=2)
    async def btn_rule(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_rule(interaction)

    @discord.ui.button(label="Delete", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="panel_delete", row=2)
    async def btn_delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_delete(interaction)

    @discord.ui.button(label="End", emoji="🏁", style=discord.ButtonStyle.danger, custom_id="panel_end", row=2)
    async def btn_end(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_end(interaction)


# ── Cog Definition & Setup Command ─────────────────────────────────────


class PanelHub(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="setup_panel",
        description="Tự động tạo danh mục Mission Category, kênh text, kênh voice và ghim bảng 12 nút",
    )
    async def setup_panel(
        self,
        ctx,
        style: Literal["tempvoice", "classic"] = "tempvoice",
        auto_create_category: bool = True,
    ):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("❌ Chỉ Host mới có quyền tạo bảng điều khiển.", ephemeral=True)

        target_channel = ctx.channel

        if auto_create_category and ctx.guild:
            category_name = "✨ MISSION CATEGORY ✨"
            try:
                cat = discord.utils.get(ctx.guild.categories, name=category_name)
                if not cat:
                    cat = await ctx.guild.create_category(name=category_name)

                text_ch = discord.utils.get(cat.text_channels, name="✨・set-mission")
                if not text_ch:
                    text_ch = await ctx.guild.create_text_channel(name="✨・set-mission", category=cat)

                voice_ch = discord.utils.get(cat.voice_channels, name="➕ Creator Channel")
                if not voice_ch:
                    await ctx.guild.create_voice_channel(name="➕ Creator Channel", category=cat)

                target_channel = text_ch
            except discord.Forbidden:
                return await ctx.reply(
                    "❌ **Bot thiếu quyền tạo Kênh/Danh mục!**\n"
                    "👉 Hãy vào `Server Settings -> Roles -> Role của Bot` và tích quyền **Administrator** hoặc **Manage Channels** nhé!",
                    ephemeral=True,
                )

        if style == "tempvoice":
            embed = discord.Embed(
                title="Mission Interface",
                description=(
                    "This interface can be used to manage your daily missions and streak.\n"
                    "More options are available with `/task` commands.\n\n"
                    "```\n"
                    "🚀 START     🍲 MEAL      💧 DRINK     😴 SLEEP\n"
                    "📚 STUDY     💪 GYM       🔥 STREAK    🔄 RESET\n"
                    "🖼️ MASCOT    📜 RULE      🗑️ DELETE    🏁 END\n"
                    "```\n"
                    "Press the buttons below to use the interface"
                ),
                color=discord.Colour.from_rgb(235, 69, 158),
            )
            view = TempVoicePanelHubView()
        else:
            embed = discord.Embed(
                title="✨ Bảng Điều Khiển Nhiệm Vụ & Thử Thách",
                description=(
                    "Chào mừng bạn đến với hệ thống theo dõi mục tiêu hàng ngày!\n\n"
                    "• 🚀 **Start:** Kích hoạt thử thách hàng ngày\n"
                    "• 🍲/💧/😴 **Meal/Drink/Sleep:** Cài đặt mục tiêu và tích Done\n"
                    "• 📚/💪 **Study/Gym:** Đặt thời gian và vào Creator Channel\n"
                    "• 🔥 **Streak:** Xem lịch chuỗi ngày Duolingo Style\n"
                    "• 🔄 **Reset:** Đặt lại mục tiêu (Giữ nguyên Streak)\n"
                    "• 🖼️ **Add:** Thêm ảnh linh vật (Mascot) cá nhân\n"
                    "• 📜 **Rule:** Xem toàn bộ quy tắc & chức năng\n"
                    "• 🗑️ **Delete:** Bỏ cuộc và xóa trắng dữ liệu\n"
                    "• 🏁 **End:** Host tổng kết thử thách"
                ),
                color=discord.Colour.blurple(),
            )
            embed.set_footer(text="Nhấn các nút bên dưới để thao tác")
            view = ClassicPanelHubView()

        await target_channel.send(embed=embed, view=view)
        if target_channel != ctx.channel:
            await ctx.reply(f"✅ Đã tạo xong danh mục và ghim bảng điều khiển tại {target_channel.mention}!", ephemeral=True)


async def setup(bot):
    await bot.add_cog(PanelHub(bot))
