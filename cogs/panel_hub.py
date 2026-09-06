"""Permanent #set-mission Panel with Multi-Style Support, Auto-Category Creation & Whitelist."""
from __future__ import annotations

import io
import aiohttp
import calendar as _cal
from datetime import date, datetime
import re
from typing import Literal

import discord
from discord.ext import commands

from config import local_now, settings
from db.database import connection, get_setting, set_setting
from utils.stats_card import render_stats_card, format_display_val
from utils.streak_helper import is_user_allowed, refresh_user_streak, evaluate_daily_completion
from cogs.voice_creator import pending_voice_intents, parse_time_to_seconds

CATEGORY_INFO = {
    "meal": {"label": "Meal", "emoji": "🍲", "hint": "VD: 2 (tự hiểu 2 bữa)", "unit": "bữa"},
    "drink": {"label": "Drink", "emoji": "💧", "hint": "VD: 2 (tự hiểu 2 lít)", "unit": "lít"},
    "sleep": {"label": "Sleep", "emoji": "😴", "hint": "VD: 8 (tự hiểu 8h)", "unit": "h"},
    "study": {"label": "Study", "emoji": "📚", "hint": "VD: 4 (tự hiểu 4h) hoặc 30m", "unit": "h"},
    "gym": {"label": "Gym", "emoji": "💪", "hint": "VD: 1 (tự hiểu 1h) hoặc 30m", "unit": "h"},
}


async def _ensure_user(db, author: discord.User | discord.Member):
    await db.execute(
        "INSERT OR IGNORE INTO users(discord_id, username, joined_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP)",
        (str(author.id), author.name),
    )


async def _require_allowed(interaction: discord.Interaction) -> bool:
    async with connection() as db:
        allowed = await is_user_allowed(db, interaction.user.id)
    if not allowed:
        await interaction.response.send_message(
            "⛔ Bạn chưa được Host thêm vào nhóm thử nghiệm. Hãy nhờ Host dùng `/member_add` để tham gia nhé!",
            ephemeral=True,
        )
    return allowed


def _parse_busy_range(value: str, *, allow_empty: bool = False) -> tuple[str | None, str | None]:
    clean = value.strip().lower().replace(" ", "")
    if allow_empty and clean in {"trống", "trong", "free", "none"}:
        return None, None
    match = re.fullmatch(r"(\d{1,2})(?:h|:)(\d{2})?-(\d{1,2})(?:h|:)(\d{2})?", clean)
    if not match:
        raise ValueError("Dùng dạng 09:00-17:00 hoặc 9h-17h")
    sh, sm, eh, em = (int(part or 0) for part in match.groups())
    if sh > 23 or eh > 23 or sm > 59 or em > 59 or (sh, sm) >= (eh, em):
        raise ValueError("Khung giờ bận không hợp lệ (Giờ bắt đầu phải nhỏ hơn giờ kết thúc)")
    return f"{sh:02d}:{sm:02d}", f"{eh:02d}:{em:02d}"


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
        if not await _require_allowed(interaction):
            return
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
        if not await _require_allowed(interaction):
            return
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
            f"👉 Hãy bấm vào kênh voice **`➕ Creator Channel`** bên trái. Bot sẽ tự động tạo phòng **{emoji} {self.cat_key.capitalize()} - {interaction.user.display_name}** và theo dõi đủ `{val}` để tự động hoàn thành cho bạn!",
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
        if not await _require_allowed(interaction):
            return
        url = self.url_input.value.strip()
        uid = str(interaction.user.id)

        if not (url.startswith("http://") or url.startswith("https://")):
            return await interaction.response.send_message("❌ Link ảnh không hợp lệ. Phải bắt đầu bằng http:// hoặc https://", ephemeral=True)

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            await db.execute("UPDATE users SET mascot_url=? WHERE discord_id=?", (url, uid))
            await db.commit()

        await interaction.response.send_message("🖼️ **Đã lưu link ảnh linh vật cá nhân thành công!** Thẻ Streak của bạn sẽ hiển thị linh vật này.", ephemeral=True)


class BusyTimeModal(discord.ui.Modal):
    def __init__(self, *, one_day: bool):
        super().__init__(title="Time: thay đổi một ngày" if one_day else "Time: thay đổi tất cả")
        self.one_day = one_day
        if one_day:
            self.day_input = discord.ui.TextInput(
                label="Ngày áp dụng (YYYY-MM-DD)",
                placeholder=local_now().date().isoformat(),
                required=True,
                max_length=10,
            )
            self.add_item(self.day_input)
        self.range_input = discord.ui.TextInput(
            label="Khung giờ bận" if not one_day else "Khung giờ bận ngày này",
            placeholder="09:00-17:00" if not one_day else "09:00-17:00, hoặc gõ 'trống' nếu rảnh cả ngày",
            required=True,
            max_length=20,
        )
        self.add_item(self.range_input)

    async def on_submit(self, interaction: discord.Interaction):
        if not await _require_allowed(interaction):
            return
        try:
            start, end = _parse_busy_range(
                self.range_input.value, allow_empty=self.one_day
            )
            override_date = (
                date.fromisoformat(self.day_input.value.strip()) if self.one_day else None
            )
        except ValueError as exc:
            await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
            return

        uid = str(interaction.user.id)
        async with connection() as db:
            if self.one_day:
                await db.execute(
                    "INSERT INTO busy_date_overrides(discord_id, busy_date, start_time, end_time, updated_at) "
                    "VALUES(?,?,?,?,CURRENT_TIMESTAMP) "
                    "ON CONFLICT(discord_id, busy_date) DO UPDATE SET "
                    "start_time=excluded.start_time, end_time=excluded.end_time, updated_at=CURRENT_TIMESTAMP",
                    (uid, override_date.isoformat(), start, end),
                )
            else:
                await db.execute(
                    "INSERT INTO user_busy_schedule(discord_id, start_time, end_time, updated_at) "
                    "VALUES(?,?,?,CURRENT_TIMESTAMP) "
                    "ON CONFLICT(discord_id) DO UPDATE SET "
                    "start_time=excluded.start_time, end_time=excluded.end_time, updated_at=CURRENT_TIMESTAMP",
                    (uid, start, end),
                )
            await db.commit()

        scope = override_date.strftime("%d/%m/%Y") if override_date else "mọi ngày"
        value = "cả ngày rảnh" if start is None else f"bận {start}–{end}"
        await interaction.response.send_message(
            f"✅ Đã lưu lịch bận cho **{scope}**: {value}.", ephemeral=True
        )


class TimeSettingsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

    @discord.ui.button(label="Thay đổi tất cả", emoji="🔁", style=discord.ButtonStyle.primary)
    async def all_days(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_modal(BusyTimeModal(one_day=False))

    @discord.ui.button(label="Thay đổi một ngày", emoji="📅", style=discord.ButtonStyle.secondary)
    async def one_day(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_modal(BusyTimeModal(one_day=True))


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
        if not await _require_allowed(interaction):
            return
        uid = str(interaction.user.id)
        today_str = local_now().date().isoformat()

        async with connection() as db:
            await _ensure_user(db, interaction.user)
            t_row = await db.execute_fetchall(
                "SELECT target_value FROM user_targets WHERE discord_id=? AND category_name=?",
                (uid, self.cat_key),
            )
            if not t_row:
                return await interaction.response.send_message(
                    "⚠️ Bạn chưa cài đặt mục tiêu cho mục này. Hãy bấm **Set Mục tiêu** trước nhé!",
                    ephemeral=True,
                )

            await db.execute(
                "INSERT OR REPLACE INTO daily_target_completion(discord_id, category_name, calendar_date, done, done_at) "
                "VALUES(?,?,?,1,CURRENT_TIMESTAMP)",
                (uid, self.cat_key, today_str),
            )
            await evaluate_daily_completion(db, uid, today_str)
            await db.commit()

        await interaction.response.send_message(
            f"✅ Đã ghi nhận hoàn thành **{self.cfg['label']}** ({t_row[0]['target_value']}) hôm nay!",
            ephemeral=True,
        )


class TargetSettingsView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)

    async def _open_target(self, interaction: discord.Interaction, cat_key: str):
        if not await _require_allowed(interaction):
            return
        if cat_key in {"study", "gym"}:
            await interaction.response.send_modal(StudyGymModal(cat_key))
        else:
            await interaction.response.send_message(
                f"{CATEGORY_INFO[cat_key]['emoji']} **Cài đặt hoặc hoàn thành {CATEGORY_INFO[cat_key]['label']}:**",
                view=TargetActionSubView(cat_key),
                ephemeral=True,
            )

    @discord.ui.button(label="Meal", emoji="🍲", style=discord.ButtonStyle.secondary, row=0)
    async def meal(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_target(interaction, "meal")

    @discord.ui.button(label="Drink", emoji="💧", style=discord.ButtonStyle.secondary, row=0)
    async def drink(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_target(interaction, "drink")

    @discord.ui.button(label="Sleep", emoji="😴", style=discord.ButtonStyle.secondary, row=0)
    async def sleep(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_target(interaction, "sleep")

    @discord.ui.button(label="Study", emoji="📚", style=discord.ButtonStyle.primary, row=1)
    async def study(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_target(interaction, "study")

    @discord.ui.button(label="Gym", emoji="💪", style=discord.ButtonStyle.primary, row=1)
    async def gym(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_target(interaction, "gym")


# ── Action Handlers ───────────────────────────────────────────────────


async def handle_start(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    uid = str(interaction.user.id)
    async with connection() as db:
        await _ensure_user(db, interaction.user)
        targets = await db.execute_fetchall("SELECT 1 FROM user_targets WHERE discord_id=?", (uid,))
        if not targets:
            return await interaction.response.send_message(
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn nút **Mục tiêu** (Meal, Drink, Study, Gym, Sleep) để cài đặt mục tiêu trước khi Start nhé!",
                ephemeral=True,
            )
        await db.execute("UPDATE users SET is_active=1 WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message(
        "🚀 **Bạn đã kích hoạt tham gia thử thách thành công!**\n"
        "• Hệ thống sẽ tự động gửi thông báo mục tiêu vào **06:00 sáng** hàng ngày.\n"
        "• Tự động tổng kết kết quả vào **23:00 đêm** tại kênh này.\n"
        "• Nếu có giờ rảnh, bot sẽ nhắc bạn vào phòng học/tập cứ mỗi 1 tiếng.",
        ephemeral=True,
    )


async def handle_targets(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    await interaction.response.send_message(
        "🎯 **Mục tiêu hôm nay**\nChọn mục bạn muốn cài đặt hoặc đánh dấu hoàn thành:",
        view=TargetSettingsView(),
        ephemeral=True,
    )


async def handle_time(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    uid = str(interaction.user.id)
    today = local_now().date().isoformat()
    async with connection() as db:
        normal = await db.execute_fetchall(
            "SELECT start_time, end_time FROM user_busy_schedule WHERE discord_id=?", (uid,)
        )
        override = await db.execute_fetchall(
            "SELECT start_time, end_time FROM busy_date_overrides WHERE discord_id=? AND busy_date=?",
            (uid, today),
        )
    default_text = f"bận {normal[0]['start_time']}–{normal[0]['end_time']}" if normal else "chưa đặt (mặc định là rảnh)"
    if override:
        row = override[0]
        today_text = "cả ngày rảnh" if row["start_time"] is None else f"bận {row['start_time']}–{row['end_time']}"
    else:
        today_text = "dùng lịch mặc định"
    await interaction.response.send_message(
        f"🕒 **Cài đặt khung giờ (Time)**\n• Lịch bận lặp mỗi ngày: **{default_text}**\n• Lịch hôm nay ({today}): **{today_text}**\n\n"
        "`Thay đổi tất cả` áp dụng lặp mọi ngày; `Thay đổi một ngày` chỉ áp dụng riêng cho ngày đã chọn.",
        view=TimeSettingsView(),
        ephemeral=True,
    )


async def handle_streak(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    await interaction.response.defer(ephemeral=True)
    uid = str(interaction.user.id)
    today = local_now().date()

    async with connection() as db:
        await _ensure_user(db, interaction.user)
        target_rows = await db.execute_fetchall("SELECT category_name, target_value FROM user_targets WHERE discord_id=?", (uid,))
        if not target_rows:
            return await interaction.followup.send(
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn **Mục tiêu** để cài đặt mục tiêu trước nhé!",
                ephemeral=True,
            )

        user_targets = {r["category_name"]: r["target_value"] for r in target_rows}

        comp_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1",
            (uid, today.isoformat()),
        )
        today_done_cats = {r["category_name"] for r in comp_rows}
        today_completions = {k: (k in today_done_cats) for k in user_targets}

        # Refresh streak from db
        curr_streak = await refresh_user_streak(db, uid, today)
        user_row = await db.execute_fetchall("SELECT max_streak, mascot_url FROM users WHERE discord_id=?", (uid,))
        max_streak = user_row[0]["max_streak"] if user_row else curr_streak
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
    if not await _require_allowed(interaction):
        return
    uid = str(interaction.user.id)
    async with connection() as db:
        await _ensure_user(db, interaction.user)
        await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message("🔄 **Đã đặt lại toàn bộ mục tiêu của bạn.** (Chuỗi Streak vẫn được giữ nguyên!)", ephemeral=True)


async def handle_delete(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    uid = str(interaction.user.id)
    async with connection() as db:
        await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM daily_target_completion WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM daily_completion WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM voice_time_tracking WHERE discord_id=?", (uid,))
        await db.execute("UPDATE users SET current_streak=0, max_streak=0, is_active=0, mascot_url=NULL WHERE discord_id=?", (uid,))
        await db.commit()

    await interaction.response.send_message("🗑️ **Đã bỏ cuộc & xóa sạch toàn bộ mục tiêu/streak của bạn về 0.**", ephemeral=True)


async def handle_rule(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📜 QUY TẮC & HƯỚNG DẪN THỬ THÁCH",
        description="Hệ thống rèn luyện thói quen và duy trì chuỗi Streak mỗi ngày!",
        color=discord.Colour.gold(),
        timestamp=local_now(),
    )
    embed.add_field(
        name="🚀 Bắt đầu",
        value="Kích hoạt tham gia thử thách. Nhận thông báo mục tiêu lúc **06:00 sáng** và tổng kết lúc **23:00 đêm** mỗi ngày.",
        inline=False,
    )
    embed.add_field(
        name="🎯 Mục tiêu (5 Mục)",
        value="• 🍲 **Meal** / 💧 **Drink** / 😴 **Sleep**: Nhập số lượng và bấm **Đánh dấu Done** khi hoàn thành.\n• 📚 **Study** / 💪 **Gym**: Vào kênh voice **`➕ Creator Channel`** để bot đếm giờ tự động.",
        inline=False,
    )
    embed.add_field(
        name="🕒 Time (Lịch bận/rảnh)",
        value="Cài đặt khung giờ bận (ví dụ `09:00-17:00`). Bot sẽ **nhắc bạn 1 tiếng/lần** vào khung giờ rảnh nếu bạn chưa hoàn thành Study/Gym.",
        inline=False,
    )
    embed.add_field(
        name="🔥 Streak (Chuỗi ngày)",
        value="• Bạn chỉ cần hoàn thành các mục bạn đã cài đặt.\n• **23:00 là mốc chốt ngày**: Thiếu 1 mục đã chọn thì mất chuỗi.\n• 🌙 **Vào room trước 23:00**: Được phép học tiếp qua nửa đêm (tối đa **5 lần/challenge**)!",
        inline=False,
    )
    embed.set_footer(text="Mọi tương tác đều được phản hồi riêng tư chỉ bạn nhìn thấy.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


async def handle_end(interaction: discord.Interaction):
    if interaction.user.id != settings.host_id:
        return await interaction.response.send_message("❌ Chỉ Host mới có quyền bấm End kết thúc thử thách.", ephemeral=True)

    await interaction.response.defer()
    async with connection() as db:
        await db.execute(
            "UPDATE challenge SET ended_at=? WHERE id=1", (local_now().isoformat(),)
        )
        await db.commit()
        users = await db.execute_fetchall("SELECT discord_id, username, current_streak, max_streak FROM users WHERE is_active=1 ORDER BY current_streak DESC")

    embed = discord.Embed(
        title="🏁 Báo Cáo Tổng Hợp Thử Thách",
        description="Thử thách đã chính thức kết thúc! Dưới đây là bảng vàng thành tích:",
        color=discord.Colour.gold(),
        timestamp=local_now(),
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


# ── View 1: HabitPanelView (Clean, Native Discord UI) ──────────────────


class HabitPanelView(discord.ui.View):
    """Clean persistent entry panel (Row 0: core workflow, Row 1: helpers & host)."""

    def __init__(self):
        super().__init__(timeout=None)

    # Row 0: Workflow chính
    @discord.ui.button(label="Bắt đầu", emoji="🚀", style=discord.ButtonStyle.success, custom_id="habit_start", row=0)
    async def start(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_start(interaction)

    @discord.ui.button(label="Mục tiêu", emoji="🎯", style=discord.ButtonStyle.primary, custom_id="habit_targets", row=0)
    async def targets(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_targets(interaction)

    @discord.ui.button(label="Time", emoji="🕒", style=discord.ButtonStyle.primary, custom_id="habit_time", row=0)
    async def time(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_time(interaction)

    @discord.ui.button(label="Tiến độ", emoji="📊", style=discord.ButtonStyle.secondary, custom_id="habit_progress", row=0)
    async def progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_streak(interaction)

    @discord.ui.button(label="Rời thử thách", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="habit_leave", row=0)
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_delete(interaction)

    # Row 1: Tiện ích & Linh vật
    @discord.ui.button(label="Quy tắc", emoji="📜", style=discord.ButtonStyle.secondary, custom_id="habit_rule", row=1)
    async def rule(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_rule(interaction)

    @discord.ui.button(label="Linh vật", emoji="🖼️", style=discord.ButtonStyle.secondary, custom_id="habit_mascot", row=1)
    async def mascot(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddMascotModal())

    @discord.ui.button(label="Reset mục tiêu", emoji="🔄", style=discord.ButtonStyle.secondary, custom_id="habit_reset", row=1)
    async def reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_reset(interaction)


# ── View 2: TempVoice Dark Icon-Grid Panel View (12 Buttons) ──────────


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


# ── View 3: Classic Labeled Colored Buttons View (12 Buttons) ──────────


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


# ── Cog Definition & Slash Commands ────────────────────────────────────


class PanelHub(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="setup_panel", description="Host tạo khu vực thử thách và bảng điều khiển")
    async def setup_panel(
        self,
        ctx,
        style: Literal["habit", "tempvoice", "classic"] = "habit",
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
                    voice_ch = await ctx.guild.create_voice_channel(name="➕ Creator Channel", category=cat)

                target_channel = text_ch
            except discord.Forbidden:
                return await ctx.reply(
                    "❌ **Bot thiếu quyền tạo Kênh/Danh mục!**\n"
                    "👉 Hãy vào `Server Settings -> Roles` và cấp cho bot quyền **Manage Channels** nhé!",
                    ephemeral=True,
                )

        async with connection() as db:
            await set_setting(db, "mission_channel_id", str(target_channel.id))
            if ctx.guild and auto_create_category:
                await set_setting(db, "creator_channel_id", str(voice_ch.id))
            await db.execute(
                "INSERT OR IGNORE INTO challenge(id, started_at, ended_at) VALUES(1,?,NULL)",
                (local_now().isoformat(),),
            )
            await db.commit()

        embed = discord.Embed(
            title="✨ BẢNG ĐIỀU KHIỂN THỬ THÁCH HẰNG NGÀY",
            description=(
                "Chào mừng bạn đến với khu vực rèn luyện thói quen!\n\n"
                "1. Nhấn **🚀 Bắt đầu** để kích hoạt theo dõi thử thách.\n"
                "2. Nhấn **🎯 Mục tiêu** để cài đặt các mục (Meal, Drink, Sleep, Study, Gym).\n"
                "3. Nhấn **🕒 Time** để bot biết khung giờ rảnh và nhắc nhở hợp lý.\n"
                "4. Tham gia **`➕ Creator Channel`** để học/tập Study & Gym tính giờ tự động.\n\n"
                "💡 *Ngày chỉ hoàn thành khi bạn làm đủ các mục đã cài đặt. Chốt ngày lúc 23:00!*"
            ),
            color=discord.Colour.blurple(),
        )
        embed.set_footer(text="Hệ thống tự động chốt ngày lúc 23:00 (Giờ Việt Nam).")

        view: discord.ui.View
        if style == "tempvoice":
            view = TempVoicePanelHubView()
        elif style == "classic":
            view = ClassicPanelHubView()
        else:
            view = HabitPanelView()

        await target_channel.send(embed=embed, view=view)
        if target_channel != ctx.channel:
            await ctx.reply(f"✅ Đã tạo bảng điều khiển ({style}) tại {target_channel.mention}.", ephemeral=True)

    @commands.hybrid_command(name="member_add", description="Host thêm người vào nhóm thử nghiệm (Whitelist)")
    async def member_add(self, ctx, member: discord.Member):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("❌ Chỉ Host mới có quyền quản lý thành viên.", ephemeral=True)
        async with connection() as db:
            await db.execute(
                "INSERT OR IGNORE INTO allowed_users(discord_id, added_by) VALUES(?,?)",
                (str(member.id), str(ctx.author.id)),
            )
            await db.commit()
        await ctx.reply(f"✅ Đã thêm {member.mention} vào nhóm thử nghiệm thành công.", ephemeral=True)

    @commands.hybrid_command(name="member_remove", description="Host xóa người khỏi nhóm thử nghiệm")
    async def member_remove(self, ctx, member: discord.Member):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("❌ Chỉ Host mới có quyền quản lý thành viên.", ephemeral=True)
        async with connection() as db:
            await db.execute("DELETE FROM allowed_users WHERE discord_id=?", (str(member.id),))
            await db.commit()
        await ctx.reply(f"✅ Đã xóa {member.mention} khỏi nhóm thử nghiệm.", ephemeral=True)

    @commands.hybrid_command(name="member_list", description="Xem danh sách thành viên trong nhóm thử nghiệm")
    async def member_list(self, ctx):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("❌ Chỉ Host mới có quyền xem danh sách này.", ephemeral=True)
        async with connection() as db:
            rows = await db.execute_fetchall("SELECT discord_id, added_at FROM allowed_users")
        if not rows:
            return await ctx.reply("Chưa có thành viên nào trong danh sách thử nghiệm (ngoài Host).", ephemeral=True)

        lines = [f"• <@{r['discord_id']}> (Thêm lúc: {r['added_at'][:10]})" for r in rows]
        await ctx.reply("**👥 Thành viên nhóm thử nghiệm:**\n" + "\n".join(lines), ephemeral=True)

    @commands.hybrid_command(name="challenge_start", description="Host bắt đầu một challenge mới")
    async def challenge_start(self, ctx):
        if ctx.author.id != settings.host_id:
            return await ctx.reply("❌ Chỉ Host mới có quyền bắt đầu challenge mới.", ephemeral=True)
        async with connection() as db:
            await db.execute(
                "INSERT INTO challenge(id, started_at, ended_at) VALUES(1,?,NULL) "
                "ON CONFLICT(id) DO UPDATE SET started_at=excluded.started_at, ended_at=NULL",
                (local_now().isoformat(),),
            )
            await db.execute("UPDATE users SET current_streak=0, is_active=0")
            await db.commit()
        await ctx.reply("🚀 Đã bắt đầu Challenge mới! Các thành viên hãy bấm **Bắt đầu** trên bảng điều khiển.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(PanelHub(bot))
