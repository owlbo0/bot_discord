"""Permanent #set-mission Panel with 3-Row Logical Button Layout, Dynamic Status Color & Whitelist."""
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
from utils.stats_card import build_streak_embed, render_calendar_grid, format_display_val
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
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn các nút **Meal, Drink, Study, Gym, Sleep** để cài đặt mục tiêu trước khi Start nhé!",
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
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn **Meal, Drink, Study, Gym, Sleep** để cài đặt mục tiêu trước nhé!",
                ephemeral=True,
            )

        user_targets = {r["category_name"]: r["target_value"] for r in target_rows}

        comp_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1",
            (uid, today.isoformat()),
        )
        today_done_cats = {r["category_name"] for r in comp_rows}
        today_completions = {k: (k in today_done_cats) for k in user_targets}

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

    # Build rich Embed (no text in image, avoiding tofu Unicode error completely)
    embed = build_streak_embed(
        member=interaction.user,
        user_targets=user_targets,
        today_completions=today_completions,
        current_streak=curr_streak,
        max_streak=max_streak,
        mascot_url=mascot_url,
    )

    # Render clean vector calendar grid image (contains only ASCII numbers & weekdays)
    cal_buf = render_calendar_grid(
        year=today.year,
        month=today.month,
        day_statuses=day_statuses,
        today_day=today.day,
    )
    file = discord.File(cal_buf, filename="calendar.png")

    await interaction.followup.send(embed=embed, file=file, ephemeral=True)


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
        name="🚀 Start (Hàng 1 — Hành động chính)",
        value="Kích hoạt tham gia thử thách. Nhận thông báo mục tiêu lúc **06:00 sáng** và tổng kết lúc **23:00 đêm** mỗi ngày.",
        inline=False,
    )
    embed.add_field(
        name="📚 Study & 💪 Gym (Hàng 1 — Phòng Voice Tự Động)",
        value="Đặt thời gian học/tập -> Bấm vào kênh voice **`➕ Creator Channel`**. Bot tự động tạo phòng riêng và tích lũy thời gian.",
        inline=False,
    )
    embed.add_field(
        name="🍲 Meal, 💧 Drink, 😴 Sleep & 🔥 Streak (Hàng 2 — Log sinh hoạt)",
        value="• Nhập số lượng và bấm **Đánh dấu Done** khi hoàn thành.\n• Bấm **Streak** để xem bảng theo dõi tiến độ và lịch chuỗi ngày (Duolingo style).",
        inline=False,
    )
    embed.add_field(
        name="⚙️ Quản trị (Hàng 3 — Chỉ Host/Maintainer)",
        value="• 🔄 **Reset**: Đặt lại mục tiêu (giữ nguyên streak)\n• 🖼️ **Add**: Thêm linh vật cá nhân\n• 🗑️ **Delete**: Xóa dữ liệu và bỏ cuộc\n• 🏁 **End**: Kết thúc và tổng kết thử thách toàn server",
        inline=False,
    )
    embed.add_field(
        name="🌙 Quy tắc hoàn thành muộn (Late Completion)",
        value="Vào phòng học trước 23:00 được phép học qua nửa đêm (tối đa **5 lần/challenge**).",
        inline=False,
    )
    embed.set_footer(text="Mọi thao tác cá nhân đều được phản hồi riêng tư chỉ bạn nhìn thấy.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


async def handle_end(interaction: discord.Interaction):
    if interaction.user.id not in (settings.host_id, settings.maintainer_id):
        return await interaction.response.send_message("❌ Chỉ Host hoặc Maintainer mới có quyền kết thúc thử thách.", ephemeral=True)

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


# ── Embed Helper with Dynamic Status Color ─────────────────────────────


def build_dashboard_embed(is_running: bool) -> discord.Embed:
    """
    Build dashboard embed with dynamic status color:
    - 0x57F287 (Green) when challenge is currently running.
    - 0x99AAB5 (Grey) when challenge has not started yet.
    """
    color = 0x57F287 if is_running else 0x99AAB5
    status_badge = "🟢 **Đang hoạt động**" if is_running else "⚪ **Chưa bắt đầu**"

    embed = discord.Embed(
        title="✨ Bảng Điều Khiển Nhiệm Vụ & Thử Thách",
        description=(
            f"Trạng thái: {status_badge}\n\n"
            "Chào mừng bạn đến với hệ thống theo dõi mục tiêu hàng ngày!\n\n"
            "**🚀 Hàng 1 — Hành động chính:**\n"
            "• **Start**: Kích hoạt tham gia thử thách hàng ngày\n"
            "• **Study / Gym**: Cài đặt giờ và vào `➕ Creator Channel` để đếm giờ tự động\n\n"
            "**📋 Hàng 2 — Log sinh hoạt & Tiến độ:**\n"
            "• **Meal / Drink / Sleep**: Cài đặt mục tiêu và tích Done\n"
            "• **Streak**: Xem thẻ tiến độ và lịch tháng Duolingo Style\n\n"
            "**⚙️ Hàng 3 — Quản trị (Chỉ Host/Maintainer):**\n"
            "• **Reset**: Đặt lại mục tiêu (Giữ nguyên Streak)\n"
            "• **Add**: Cài đặt ảnh linh vật (Mascot) cá nhân\n"
            "• **Rule**: Xem toàn bộ quy tắc & hướng dẫn\n"
            "• **Delete**: Bỏ cuộc và xóa trắng dữ liệu\n"
            "• **End**: Host tổng kết và chốt kết quả thử thách\n\n"
            "*Nhấn các nút bên dưới để thao tác.*"
        ),
        color=color,
        timestamp=local_now(),
    )
    embed.set_footer(text="Hệ thống tự động chốt ngày lúc 23:00 (giờ Việt Nam).")
    return embed


# ── The Primary 3-Row Logical Dashboard Panel View ─────────────────────


class DashboardPanelView(discord.ui.View):
    """
    Logical 3-Row Button Panel:
    - Row 0 (Hành động chính): Start (Success), Study (Primary), Gym (Primary)
    - Row 1 (Log sinh hoạt): Meal (Primary), Drink (Primary), Sleep (Primary), Streak (Primary)
    - Row 2 (Quản trị): Reset (Secondary), Add (Secondary), Rule (Secondary), Delete (Danger), End (Danger)
    Non-admin users do not see Row 2 buttons.
    """

    def __init__(self, is_admin: bool = False):
        super().__init__(timeout=None)
        self.is_admin = is_admin
        if not is_admin:
            for item in list(self.children):
                if getattr(item, "row", None) == 2:
                    self.remove_item(item)

    # ── Hàng 1 (row=0) — Hành động chính ──
    @discord.ui.button(label="Start", emoji="🚀", style=discord.ButtonStyle.success, custom_id="panel_start", row=0)
    async def btn_start(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_start(interaction)

    @discord.ui.button(label="Study", emoji="📚", style=discord.ButtonStyle.primary, custom_id="panel_study", row=0)
    async def btn_study(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_modal(StudyGymModal("study"))

    @discord.ui.button(label="Gym", emoji="💪", style=discord.ButtonStyle.primary, custom_id="panel_gym", row=0)
    async def btn_gym(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_modal(StudyGymModal("gym"))

    # ── Hàng 2 (row=1) — Log sinh hoạt & Tiến độ ──
    @discord.ui.button(label="Meal", emoji="🍲", style=discord.ButtonStyle.primary, custom_id="panel_meal", row=1)
    async def btn_meal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_message("🍲 **Cài đặt hoặc Đánh dấu Meal:**", view=TargetActionSubView("meal"), ephemeral=True)

    @discord.ui.button(label="Drink", emoji="💧", style=discord.ButtonStyle.primary, custom_id="panel_drink", row=1)
    async def btn_drink(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_message("💧 **Cài đặt hoặc Đánh dấu Drink:**", view=TargetActionSubView("drink"), ephemeral=True)

    @discord.ui.button(label="Sleep", emoji="😴", style=discord.ButtonStyle.primary, custom_id="panel_sleep", row=1)
    async def btn_sleep(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await _require_allowed(interaction):
            return
        await interaction.response.send_message("😴 **Cài đặt hoặc Đánh dấu Sleep:**", view=TargetActionSubView("sleep"), ephemeral=True)

    @discord.ui.button(label="Streak", emoji="🔥", style=discord.ButtonStyle.primary, custom_id="panel_streak", row=1)
    async def btn_streak(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_streak(interaction)

    # ── Hàng 3 (row=2) — Quản trị (chỉ Host/Maintainer) ──
    @discord.ui.button(label="Reset", emoji="🔄", style=discord.ButtonStyle.secondary, custom_id="panel_reset", row=2)
    async def btn_reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (settings.host_id, settings.maintainer_id):
            return await interaction.response.send_message("⛔ Chỉ Host hoặc Maintainer mới có quyền Reset.", ephemeral=True)
        await handle_reset(interaction)

    @discord.ui.button(label="Add", emoji="🖼️", style=discord.ButtonStyle.secondary, custom_id="panel_add_mascot", row=2)
    async def btn_add_mascot(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (settings.host_id, settings.maintainer_id):
            return await interaction.response.send_message("⛔ Chỉ Host hoặc Maintainer mới có quyền này.", ephemeral=True)
        await interaction.response.send_modal(AddMascotModal())

    @discord.ui.button(label="Rule", emoji="📜", style=discord.ButtonStyle.secondary, custom_id="panel_rule", row=2)
    async def btn_rule(self, interaction: discord.Interaction, button: discord.ui.Button):
        await handle_rule(interaction)

    @discord.ui.button(label="Delete", emoji="🗑️", style=discord.ButtonStyle.danger, custom_id="panel_delete", row=2)
    async def btn_delete(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (settings.host_id, settings.maintainer_id):
            return await interaction.response.send_message("⛔ Chỉ Host hoặc Maintainer mới có quyền Delete.", ephemeral=True)
        await handle_delete(interaction)

    @discord.ui.button(label="End", emoji="🏁", style=discord.ButtonStyle.danger, custom_id="panel_end", row=2)
    async def btn_end(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (settings.host_id, settings.maintainer_id):
            return await interaction.response.send_message("⛔ Chỉ Host hoặc Maintainer mới có quyền kết thúc thử thách.", ephemeral=True)
        await handle_end(interaction)


# ── Cog Definition & Slash Commands ────────────────────────────────────


class PanelHub(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="setup_panel", description="Host tạo khu vực thử thách và bảng điều khiển 3 hàng")
    async def setup_panel(self, ctx, auto_create_category: bool = True):
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
            return await ctx.reply("❌ Chỉ Host hoặc Maintainer mới có quyền tạo bảng điều khiển.", ephemeral=True)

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

            ch_row = await db.execute_fetchall("SELECT started_at, ended_at FROM challenge WHERE id=1")
            is_running = bool(ch_row and ch_row[0]["started_at"] and not ch_row[0]["ended_at"])

        embed = build_dashboard_embed(is_running=is_running)
        # Server-wide public panel displays full 3 rows (host/maintainer permissions enforced on row 2)
        view = DashboardPanelView(is_admin=True)

        await target_channel.send(embed=embed, view=view)
        if target_channel != ctx.channel:
            await ctx.reply(f"✅ Đã tạo bảng điều khiển tại {target_channel.mention}.", ephemeral=True)

    @commands.hybrid_command(name="panel", description="Mở Bảng điều khiển thử thách cá nhân")
    async def panel(self, ctx):
        is_admin = ctx.author.id in (settings.host_id, settings.maintainer_id)
        async with connection() as db:
            ch_row = await db.execute_fetchall("SELECT started_at, ended_at FROM challenge WHERE id=1")
            is_running = bool(ch_row and ch_row[0]["started_at"] and not ch_row[0]["ended_at"])

        embed = build_dashboard_embed(is_running=is_running)
        view = DashboardPanelView(is_admin=is_admin)
        await ctx.reply(embed=embed, view=view, ephemeral=True)

    @commands.hybrid_command(name="member_add", description="Host thêm người vào nhóm thử nghiệm (Whitelist)")
    async def member_add(self, ctx, member: discord.Member):
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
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
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
            return await ctx.reply("❌ Chỉ Host mới có quyền quản lý thành viên.", ephemeral=True)
        async with connection() as db:
            await db.execute("DELETE FROM allowed_users WHERE discord_id=?", (str(member.id),))
            await db.commit()
        await ctx.reply(f"✅ Đã xóa {member.mention} khỏi nhóm thử nghiệm.", ephemeral=True)

    @commands.hybrid_command(name="member_list", description="Xem danh sách thành viên trong nhóm thử nghiệm")
    async def member_list(self, ctx):
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
            return await ctx.reply("❌ Chỉ Host mới có quyền xem danh sách này.", ephemeral=True)
        async with connection() as db:
            rows = await db.execute_fetchall("SELECT discord_id, added_at FROM allowed_users")
        if not rows:
            return await ctx.reply("Chưa có thành viên nào trong danh sách thử nghiệm (ngoài Host).", ephemeral=True)

        lines = [f"• <@{r['discord_id']}> (Thêm lúc: {r['added_at'][:10]})" for r in rows]
        await ctx.reply("**👥 Thành viên nhóm thử nghiệm:**\n" + "\n".join(lines), ephemeral=True)

    @commands.hybrid_command(name="challenge_start", description="Host bắt đầu một challenge mới")
    async def challenge_start(self, ctx):
        if ctx.author.id not in (settings.host_id, settings.maintainer_id):
            return await ctx.reply("❌ Chỉ Host mới có quyền bắt đầu challenge mới.", ephemeral=True)
        async with connection() as db:
            await db.execute(
                "INSERT INTO challenge(id, started_at, ended_at) VALUES(1,?,NULL) "
                "ON CONFLICT(id) DO UPDATE SET started_at=excluded.started_at, ended_at=NULL",
                (local_now().isoformat(),),
            )
            await db.execute("UPDATE users SET current_streak=0, is_active=0")
            await db.commit()
        await ctx.reply("🚀 Đã bắt đầu Challenge mới! Các thành viên hãy bấm **Start** trên bảng điều khiển.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(PanelHub(bot))
