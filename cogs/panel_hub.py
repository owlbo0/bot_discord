"""Permanent #set-mission Panel with Dank Memer 2-Column Layout, Unicode Progress Bars & Whitelist."""
from __future__ import annotations

import asyncio
import io
import logging
import os
import aiohttp
import calendar as _cal
from datetime import date, datetime
import re
import time
from typing import Literal

import discord
from discord.ext import commands

from config import local_now, settings
from db.database import connection, get_setting, set_setting
from utils.stats_card import (
    build_streak_embed,
    format_display_val,
    generate_progress_bar,
)
from utils.streak_helper import (
    ensure_user_record,
    is_guild_participant,
    is_server_admin,
    is_user_allowed,
    refresh_user_streak,
    evaluate_daily_completion,
)
from utils.channel_resolver import resolve_channel
from utils.interface_renderer import render_tempvoice_interface_image, get_guide_panel_image
from utils.github_heatmap_renderer import render_github_heatmap
from cogs.voice_creator import pending_voice_intents, parse_time_to_seconds
from web.dashboard import async_create_page_view
from utils.calendar_image import render_month_calendar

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

        creator_channel = None
        if interaction.guild:
            async with connection() as db:
                creator_id = await get_setting(db, "creator_channel_id", interaction.guild.id)
            if creator_id:
                creator_channel = interaction.guild.get_channel(int(creator_id))

        creator_link = creator_channel.mention if creator_channel else "➕ Creator Channel"
        await interaction.response.send_message(
            f"**Đã thiết lập mục tiêu {self.cat_key.capitalize()}**: `{val}`\n\n"
            f"Hãy bấm vào {creator_link} bên trái. Bot sẽ tự động tạo phòng và theo dõi tích luỹ `{val}` cho bạn!\n"
            f"*(Trong phòng voice, bạn có thể bấm nút để đổi qua lại giữa Study và Gym bất cứ lúc nào!)*",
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

        await interaction.response.send_message("🖼️ **Đã lưu link ảnh linh vật cá nhân thành công!** Thẻ Streak và Panel của bạn sẽ hiển thị linh vật này ở góc phải.", ephemeral=True)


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

    @discord.ui.button(label="Cài đặt mục tiêu", style=discord.ButtonStyle.primary)
    async def set_target(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(SetTargetModal(self.cat_key))

    @discord.ui.button(label="Xác nhận hoàn thành", style=discord.ButtonStyle.success)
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
                    "Bạn chưa cài đặt mục tiêu cho mục này. Hãy bấm Cài đặt mục tiêu trước nhé!",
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
            f"Đã ghi nhận hoàn thành **{self.cfg['label']}** ({t_row[0]['target_value']}) hôm nay!",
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
        "**Bạn đã kích hoạt tham gia thử thách thành công!**\n\n"
        "• Nhận thông báo mục tiêu vào **06:00 sáng** hàng ngày.\n"
        "• Tự động tổng kết kết quả vào **23:00 đêm** tại kênh này.\n"
        "• Nếu có giờ rảnh, bot sẽ nhắc bạn vào phòng học/tập cứ mỗi 1 tiếng.",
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
        user_targets = await db.execute_fetchall(
            "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
            (uid,),
        )
        if not user_targets:
            return await interaction.followup.send(
                "tui không biết có dữ liệu này ;-;\n👉 Hãy nhấn **Meal, Drink, Study, Gym, Sleep** để cài đặt mục tiêu trước nhé!",
                ephemeral=True,
            )
        user_targets_dict = {r["category_name"]: r["target_value"] for r in user_targets}

        today_completions_rows = await db.execute_fetchall(
            "SELECT category_name, done FROM daily_target_completion WHERE discord_id=? AND calendar_date=?",
            (uid, today.isoformat()),
        )
        today_done_map = {r["category_name"]: bool(r["done"]) for r in today_completions_rows}
        today_completions = {k: today_done_map.get(k, False) for k in user_targets_dict}

        history_rows = await db.execute_fetchall(
            "SELECT calendar_date, COUNT(*) as done_count "
            "FROM daily_target_completion "
            "WHERE discord_id=? AND done=1 "
            "GROUP BY calendar_date",
            (uid,),
        )
        curr_streak = await refresh_user_streak(db, uid, today)
        user_row = await db.execute_fetchall("SELECT max_streak FROM users WHERE discord_id=?", (uid,))
        max_streak = user_row[0]["max_streak"] if user_row else curr_streak
        mascot_url = await get_setting(db, "mascot_avatar_url")

    daily_scores = {r["calendar_date"]: r["done_count"] for r in history_rows}
    mascot_url = mascot_url or (
        str(interaction.client.user.display_avatar.url) if interaction.client.user else None
    )

    buf = await asyncio.to_thread(
        render_github_heatmap,
        username=interaction.user.display_name,
        daily_done_counts=daily_scores,
        current_streak=curr_streak,
        max_streak=max_streak,
        num_weeks=24,
        today=today,
    )
    file = discord.File(buf, filename="github_heatmap.png")

    embed = build_streak_embed(
        member=interaction.user,
        user_targets=user_targets_dict,
        today_completions=today_completions,
        current_streak=curr_streak,
        max_streak=max_streak,
        mascot_url=mascot_url,
    )
    embed.title = "STREAK CÁ NHÂN · 24 TUẦN"
    embed.color = discord.Colour(0x151515)
    embed.set_image(url="attachment://github_heatmap.png")
    embed.set_footer(text="UTC+7 · Dữ liệu đồng bộ với dashboard cá nhân")

    await interaction.followup.send(
        embed=embed,
        file=file,
        view=await async_create_page_view(interaction.user.id, only="streak"),
        ephemeral=True,
    )


async def handle_calendar(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    await interaction.response.defer(ephemeral=True)
    today = local_now().date()
    uid = str(interaction.user.id)
    async with connection() as db:
        recurring_rows = await db.execute_fetchall(
            "SELECT start_time, end_time FROM user_busy_schedule WHERE discord_id=?",
            (uid,),
        )
        overrides = await db.execute_fetchall(
            "SELECT busy_date, start_time, end_time FROM busy_date_overrides WHERE discord_id=?",
            (uid,)
        )
    busy_dates = {}
    for r in overrides:
        try:
            b_date = date.fromisoformat(r["busy_date"])
            if b_date.year == today.year and b_date.month == today.month:
                sh = int(r["start_time"].split(":")[0]) if r["start_time"] else 0
                eh = int(r["end_time"].split(":")[0]) if r["end_time"] else 23
                busy_dates.setdefault(b_date.day, []).append((sh, eh))
        except Exception:
            pass

    buf = render_month_calendar(today.year, today.month, busy_dates=busy_dates, today=today)
    cal_filename = f"calendar_{today.year}_{today.month}_{int(time.time())}.png"
    file = discord.File(buf, filename=cal_filename)
    recurring = recurring_rows[0] if recurring_rows else None
    recurring_text = (
        f"{recurring['start_time']}–{recurring['end_time']} mỗi ngày"
        if recurring else "Chưa thiết lập"
    )
    embed = discord.Embed(
        title=f"CALENDAR CÁ NHÂN · THÁNG {today.month}/{today.year}",
        description=(
            f"**{interaction.user.display_name}** · UTC+7\n"
            "Các dấu màu trên lịch là những ngày có lịch bận riêng."
        ),
        color=discord.Colour(0x151515),
    )
    embed.add_field(name="Khung giờ bận lặp lại", value=recurring_text, inline=False)
    embed.add_field(name="Thay đổi riêng trong tháng", value=f"{len(busy_dates)} ngày", inline=False)
    embed.set_image(url=f"attachment://{cal_filename}")
    embed.set_footer(text="UTC+7 · Dữ liệu đồng bộ với dashboard cá nhân")
    await interaction.followup.send(
        embed=embed,
        file=file,
        view=await async_create_page_view(interaction.user.id, only="calendar"),
        ephemeral=True,
    )


async def handle_reset(interaction: discord.Interaction):
    if not await _require_allowed(interaction):
        return
    uid = str(interaction.user.id)
    today_str = local_now().date().isoformat()
    async with connection() as db:
        await _ensure_user(db, interaction.user)
        await db.execute("DELETE FROM user_targets WHERE discord_id=?", (uid,))
        await db.execute("DELETE FROM voice_time_tracking WHERE discord_id=? AND calendar_date=?", (uid, today_str))
        await db.execute("DELETE FROM daily_target_completion WHERE discord_id=? AND calendar_date=?", (uid, today_str))
        await db.commit()

    await interaction.response.send_message(
        "🔄 **Đã đặt lại toàn bộ mục tiêu & tiến độ hôm nay của bạn.**\n"
        "(Chuỗi Streak các ngày trước vẫn được giữ nguyên! Bạn có thể thiết lập lại mục tiêu và bắt đầu rèn luyện từ đầu.)",
        ephemeral=True,
    )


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
    """Detailed popup guide explaining all buttons and rules."""
    embed = discord.Embed(
        title="HƯỚNG DẪN · BẢNG ĐIỀU KHIỂN",
        description=f"**{interaction.user.display_name}** · Hệ thống thói quen UTC+7",
        color=discord.Colour(0x151515),
        timestamp=local_now(),
    )
    embed.add_field(
        name="Hàng 1: Start • Study • Gym • Meal • Drink",
        value=(
            "• **Start**: Kích hoạt theo dõi thử thách cá nhân và khởi tạo thẻ đóng góp.\n"
            "• **Study / Gym**: Nhập thời gian dự kiến (VD: `4h`, `30m`) rồi vào phòng voice Creator Channel để bot tự động tạo phòng riêng và tích lũy thời gian.\n"
            "• **Meal / Drink**: Nhập số lượng bữa ăn hoặc lượng nước uống trong ngày và bấm xác nhận hoàn thành."
        ),
        inline=False,
    )
    embed.add_field(
        name="Hàng 2: Sleep • Streak • Calendar • Rules • Reset",
        value=(
            "• **Sleep**: Cài đặt thời lượng giấc ngủ mục tiêu và xác nhận hoàn thành mỗi ngày.\n"
            "• **Streak**: Xem thẻ đóng góp cá nhân và chuỗi ngày rèn luyện liên tục.\n"
            "• **Calendar**: Xem lịch tháng và quản lý các khung giờ bận cá nhân.\n"
            "• **Rules**: Xem lại toàn bộ thông tin hướng dẫn và quy tắc này.\n"
            "• **Reset**: Thiết lập lại mục tiêu cá nhân khi cần điều chỉnh kế hoạch."
        ),
        inline=False,
    )
    embed.add_field(
        name="Phòng Thoại Rèn Luyện (Voice & Pomodoro)",
        value=(
            "• **Tạo phòng tự động**: Vào kênh Creator Channel, bot sẽ tự tạo phòng riêng và bắt đầu tính giờ rèn luyện.\n"
            "• **Tính giờ độc lập**: Mỗi thành viên trong phòng đều được tích lũy thời gian riêng theo mục tiêu Study hoặc Gym.\n"
            "• **Điều khiển linh hoạt**: Sử dụng 3 nút bấm trong phòng voice (Xem thời gian, Tính giờ Study, Tính giờ Gym) để kiểm tra tiến độ hoặc chuyển đổi mục tiêu bất cứ lúc nào.\n"
            "• **Chốt mục tiêu & Pomodoro**: Dùng lệnh `/done` để xác nhận hoàn thành mục tiêu và chuyển mục tiêu tiếp theo; dùng bộ đếm **Pomodoro** trên web `/study` nếu muốn chia nhịp học/nghỉ cá nhân.\n"
            "• **Đồng bộ tự động**: Thời gian tự động lưu mỗi 30 giây. Khi đạt đủ chỉ tiêu, hệ thống sẽ tự động ghi nhận hoàn thành mục tiêu trong ngày."
        ),
        inline=False,
    )
    embed.add_field(
        name="Hệ Thống Các Kênh Rèn Luyện & Giải Trí",
        value=(
            "• **#huong-dan**: Bảng điều khiển TempVoice Interface, hướng dẫn và quy tắc.\n"
            "• **#streak**: Bảng vàng thẻ đóng góp GitHub Heatmap của các thành viên.\n"
            "• **#calender**: Lịch tháng tổng hợp và lịch bận của các thành viên.\n"
            "• **#deadline**: Nơi thông báo tổng kết ngày 23:00 và nhắc nhở nhiệm vụ.\n"
            "• **#music**: Kênh chia sẻ playlist và nhạc tập trung.\n"
            "• **#movie**: Tìm kiếm phim, trailer và đề xuất điện ảnh.\n"
            "• **#manga**: Khám phá truyện tranh, đọc chương mới và đề xuất manga.\n"
            "• **#book**: Tìm kiếm sách, ebook từ Open Library."
        ),
        inline=False,
    )
    embed.add_field(
        name="Quy Tắc Chốt Ngày & Chuỗi Streak",
        value=(
            "• **Thời hạn chốt ngày**: Đúng 23:00 mỗi đêm. Hoàn thành đủ 5 mục tiêu để đạt mức xanh đậm nhất (Level 4).\n"
            "• **Duy trì chuỗi**: Nếu thiếu bất kỳ mục tiêu nào khi chốt ngày, chuỗi ngày liên tục sẽ bị ngắt về 0.\n"
            "• **Học tập qua nửa đêm**: Nếu đã tham gia phòng voice trước 23:00, phiên học tiếp tục được tính giờ qua đêm để hoàn thành mục tiêu (tối đa 5 lần mỗi thử thách)."
        ),
        inline=False,
    )
    embed.set_footer(text="Mọi thao tác cá nhân là phản hồi riêng tư · Dữ liệu đồng bộ với web")
    await interaction.response.send_message(
        embed=embed,
        view=await async_create_page_view(interaction.user.id, only="guide"),
        ephemeral=True,
    )


async def handle_end(interaction: discord.Interaction):
    if not is_server_admin(interaction.user):
        return await interaction.response.send_message("❌ Chỉ Chủ server hoặc Quản trị viên mới có quyền kết thúc thử thách.", ephemeral=True)

    await interaction.response.defer()
    gid = str(interaction.guild.id) if interaction.guild else "0"
    async with connection() as db:
        await db.execute(
            "INSERT INTO challenge(guild_id, started_at, ended_at) VALUES(?,?,?) "
            "ON CONFLICT(guild_id) DO UPDATE SET ended_at=excluded.ended_at",
            (gid, local_now().isoformat(), local_now().isoformat()),
        )
        await db.commit()
        users = await db.execute_fetchall(
            "SELECT discord_id, username, current_streak, max_streak FROM users WHERE is_active=1 ORDER BY current_streak DESC"
        )
        if interaction.guild:
            filtered = []
            for u in users:
                uid = str(u["discord_id"])
                if interaction.guild.get_member(int(uid)) is not None and await is_guild_participant(db, gid, uid):
                    filtered.append(u)
            users = filtered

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


# ── Sleek 2-Column Dank Memer Style Dashboard Embed ───────────────────


async def build_dashboard_embed(
    db,
    is_running: bool,
    user: discord.Member | discord.User | None = None,
) -> discord.Embed:
    """
    Build a clean, spacious Dank Memer style 2-column Dashboard Embed:
    - Status badge & concise 1-2 line intro (no long bullet lists).
    - Left Column (inline=True): Today's target checklist + progress bar.
    - Right Column (inline=True): Streak & Voice completion bars.
    - Top-right thumbnail: Custom mascot or avatar (like Dank Memer fish).
    - Dynamic color: 0x57F287 (running) / 0x99AAB5 (not started).
    """
    color = 0x151515
    status_badge = "🟢 **Đang hoạt động**" if is_running else "⚪ **Chưa bắt đầu**"

    embed = discord.Embed(
        title="DASHBOARD CÁ NHÂN" if user else "DASHBOARD NHIỆM VỤ & THỬ THÁCH",
        description=(
            f"**Trạng thái:** {status_badge}\n\n"
            "Không gian rèn luyện thói quen và duy trì chuỗi Streak mỗi ngày.\n"
            "Hoàn thành các mục tiêu bên dưới trước **23:00** để giữ chuỗi!"
        ),
        color=color,
        timestamp=local_now(),
    )

    mascot_url = None

    if user and db:
        uid = str(user.id)
        today_str = local_now().date().isoformat()

        # 1. Fetch user targets
        t_rows = await db.execute_fetchall(
            "SELECT category_name, target_value FROM user_targets WHERE discord_id=?",
            (uid,),
        )
        user_targets = {r["category_name"]: r["target_value"] for r in t_rows}

        # 2. Fetch completions today
        c_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion WHERE discord_id=? AND calendar_date=? AND done=1",
            (uid, today_str),
        )
        done_cats = {r["category_name"] for r in c_rows}

        # 3. Fetch streak & mascot
        u_row = await db.execute_fetchall(
            "SELECT current_streak, max_streak, mascot_url FROM users WHERE discord_id=?",
            (uid,),
        )
        curr_streak = u_row[0]["current_streak"] if u_row else 0
        max_streak = u_row[0]["max_streak"] if u_row else curr_streak
        mascot_url = u_row[0]["mascot_url"] if u_row else None

        # 4. Fetch voice time spent today
        v_rows = await db.execute_fetchall(
            "SELECT category_name, seconds_spent, target_seconds FROM voice_time_tracking WHERE discord_id=? AND calendar_date=?",
            (uid, today_str),
        )
        voice_data = {r["category_name"]: (r["seconds_spent"], r["target_seconds"]) for r in v_rows}

        total_targets = len(user_targets)
        done_targets = len([c for c in user_targets if c in done_cats])

        # ── Column 1 (Left): Today's Progress Checklist ──
        col1_lines = []
        if total_targets > 0:
            bar_all = generate_progress_bar(done_targets, total_targets, length=8)
            col1_lines.append(f"**Tổng quan:** `{done_targets}/{total_targets}` xong\n{bar_all}\n")

            habit_items = []
            for cat in ("meal", "drink", "sleep"):
                if cat in user_targets:
                    is_done = cat in done_cats
                    icon = "✅" if is_done else "⭕"
                    disp = format_display_val(cat, user_targets[cat])
                    habit_items.append(f"{icon} **{cat.capitalize()}** ({disp})")
            if habit_items:
                col1_lines.extend(habit_items)
            else:
                col1_lines.append("*Chưa chọn mục sinh hoạt.*")
        else:
            col1_lines.append("*Chưa cài đặt mục tiêu nào.*\n*Nhấn các nút bên dưới để chọn.*")

        embed.add_field(
            name="🎯 TIẾN ĐỘ HÔM NAY",
            value="\n".join(col1_lines),
            inline=True,
        )

        # ── Column 2 (Right): Streak & Voice Tracking ──
        col2_lines = []
        cycle_streak = curr_streak % 7 if (curr_streak % 7 != 0) else (7 if curr_streak > 0 else 0)
        streak_bar = generate_progress_bar(cycle_streak, 7, length=8)
        col2_lines.append(f"🔥 **Chuỗi:** `{curr_streak} ngày` (Max: `{max_streak}`)\n{streak_bar}\n")

        voice_items = []
        for cat in ("study", "gym"):
            if cat in user_targets:
                spent, tgt = voice_data.get(cat, (0, 3600))
                is_done = cat in done_cats
                status_icon = "✅" if is_done else "⏳"
                v_bar = generate_progress_bar(tgt if is_done else spent, tgt, length=6)
                voice_items.append(f"{status_icon} **{cat.capitalize()}:** {v_bar}")
        if voice_items:
            col2_lines.extend(voice_items)
        else:
            col2_lines.append("*Chưa chọn Study / Gym.*")

        embed.add_field(
            name="🔥 CHUỖI RÈN LUYỆN",
            value="\n".join(col2_lines),
            inline=True,
        )

    else:
        # Default public channel server view
        col1_lines = [
            "**5 Mục tiêu theo dõi:**",
            "• 🍲 **Meal** • 💧 **Drink** • 😴 **Sleep**",
            "• 📚 **Study** • 💪 **Gym** (Voice)\n",
            "**Tiến độ chuẩn:**",
            f"{generate_progress_bar(100, 100, length=8)}",
        ]
        embed.add_field(
            name="🎯 HỆ THỐNG MỤC TIÊU",
            value="\n".join(col1_lines),
            inline=True,
        )

        col2_lines = [
            "**Quy tắc duy trì chuỗi:**",
            "• Chốt ngày lúc **23:00** hàng đêm",
            "• Vào room trước 23:00: tính bù tối đa **5 lần**\n",
            "**Duy trì kỷ lục:**",
            f"{generate_progress_bar(7, 7, length=8)}",
        ]
        embed.add_field(
            name="🔥 QUY TẮC STREAK",
            value="\n".join(col2_lines),
            inline=True,
        )

    # ── Corner Thumbnail (Custom Mascot or Avatar) ──
    if mascot_url and (mascot_url.startswith("http://") or mascot_url.startswith("https://")):
        embed.set_thumbnail(url=mascot_url)
    elif user and user.display_avatar:
        embed.set_thumbnail(url=user.display_avatar.url)

    embed.set_footer(text="💡 Nhấn 'Rule' để xem chi tiết hướng dẫn • Chốt ngày lúc 23:00")
    return embed


# ── The Primary 3-Row Logical Dashboard Panel View ─────────────────────


def build_tempvoice_interface_embed() -> tuple[discord.Embed, discord.File | None]:
    """Build the clean 2-action interface embed for #huong-dan."""
    embed = discord.Embed(
        title="OWL · BẢNG ĐIỀU KHIỂN",
        description=(
            "• Bấm **Tham gia** để đăng ký giữ Streak chung cùng mọi người.\n"
            "• Bấm **Mở web cá nhân** (hoặc dùng `/db`) để mở Dashboard, Streak, Calendar, Study và Gacha.\n"
            "• Dùng `/done` để đánh dấu nhanh mục tiêu và `/leave` nếu muốn rời bảng Streak."
        ),
        color=discord.Colour(0xED4245),
    )
    return embed, None


class DashboardPanelView(discord.ui.View):
    """Minimal 2-button persistent panel: [Mở web cá nhân] [Tham gia]."""

    def __init__(self, is_admin: bool = False):
        super().__init__(timeout=None)
        self.is_admin = is_admin

    @discord.ui.button(label="Mở web cá nhân", style=discord.ButtonStyle.primary, custom_id="panel_open_web", row=0)
    async def btn_open_web(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with connection() as db:
            await db.execute(
                "INSERT INTO users(discord_id, username, joined_at) VALUES(?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(discord_id) DO UPDATE SET username=excluded.username",
                (str(interaction.user.id), interaction.user.name),
            )
            await db.commit()
        view = await async_create_page_view(interaction.user.id, only="dashboard")
        await interaction.followup.send("Link cá nhân có 15 phút để mở. Đừng chia sẻ link này.", view=view, ephemeral=True)

    @discord.ui.button(label="Tham gia", style=discord.ButtonStyle.success, custom_id="panel_join", row=0)
    async def btn_join(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True, thinking=True)
        uid = str(interaction.user.id)
        gid = str(interaction.guild.id) if interaction.guild else "0"
        async with connection() as db:
            already = await db.execute_fetchall(
                "SELECT 1 FROM allowed_users WHERE guild_id=? AND discord_id=?",
                (gid, uid),
            )
            if already:
                return await interaction.followup.send(
                    "Bạn đã tham gia bảng giữ Streak chung rồi. Nếu muốn rời, hãy dùng `/leave`.",
                    ephemeral=True,
                )
            await ensure_user_record(db, interaction.user)
            await db.execute(
                "INSERT OR IGNORE INTO allowed_users(guild_id, discord_id, added_by) VALUES(?,?,?)",
                (gid, uid, uid),
            )
            await db.execute("UPDATE users SET is_active=1 WHERE discord_id=?", (uid,))
            await db.commit()
        await interaction.followup.send(
            "Bạn đã tham gia bảng giữ Streak chung! Bấm **Mở web cá nhân** hoặc dùng `/db` để theo dõi tiến độ mỗi ngày.",
            ephemeral=True,
        )


# ── Cog Definition & Slash Commands ────────────────────────────────────


class PanelHub(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._panel_checked = False

    @commands.Cog.listener()
    async def on_ready(self):
        if self._panel_checked:
            return
        self._panel_checked = True

        def panel_buttons(message):
            if message.author.id != self.bot.user.id:
                return set()
            return {getattr(item, "custom_id", None) for row in message.components for item in getattr(row, "children", ())}

        for guild in self.bot.guilds:
            async with connection() as db:
                channel_id = await get_setting(db, "channel_huongdan_id", guild.id) or await get_setting(db, "mission_channel_id", guild.id)
                message_id = await get_setting(db, "panel_message_id", guild.id)
            channel = guild.get_channel(int(channel_id)) if channel_id and channel_id.isdecimal() else None
            if not isinstance(channel, discord.TextChannel):
                channel = await resolve_channel(guild, "huongdan", bot=self.bot)
            if not isinstance(channel, discord.TextChannel):
                continue

            try:
                message = None
                if message_id and message_id.isdecimal():
                    try:
                        message = await channel.fetch_message(int(message_id))
                    except discord.NotFound:
                        pass
                if not message or not ({"panel_open_web", "panel_join"} <= panel_buttons(message)):
                    message = next((m for m in [m async for m in channel.history(limit=50)]
                                    if ({"panel_start", "panel_reset"} <= panel_buttons(m)) or ("panel_open_web" in panel_buttons(m))), None)
                if message and panel_buttons(message) != {"panel_open_web", "panel_join"}:
                    embed, _ = build_tempvoice_interface_embed()
                    await message.edit(embed=embed, attachments=[], view=DashboardPanelView(is_admin=True))
            except discord.HTTPException:
                logging.getLogger(__name__).warning("Không thể cập nhật nút mở web trên panel Discord (%s).", guild.id)

    @commands.hybrid_command(name="setup", aliases=["setup_panel"], description="Tạo hệ thống kênh Owl và bảng điều khiển tại #huong-dan")
    async def setup_panel(self, ctx, auto_create_all_channels: bool = True):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền chạy `/setup`.", ephemeral=True)

        guild = ctx.guild
        if not guild:
            return await ctx.reply("Lệnh này chỉ chạy trong Server.", ephemeral=True)

        await ctx.defer(ephemeral=True)

        created_channels: dict[str, discord.TextChannel] = {}
        if auto_create_all_channels:
            if guild.me and not guild.me.guild_permissions.manage_channels:
                return await ctx.send(
                    "❌ Bot thiếu quyền **Manage Channels (Quản lý kênh)** hoặc **Administrator** nên không tạo được danh mục `✨ HABIT & MISSION ✨`. Hãy cấp quyền cho role của bot rồi chạy lại `/setup`.",
                    ephemeral=True,
                )
            cat_name = "✨ HABIT & MISSION ✨"
            category = discord.utils.get(guild.categories, name=cat_name)
            if not category:
                try:
                    category = await guild.create_category(name=cat_name)
                except Exception as e:
                    print(f"[SetupCategory] Error: {e}")
                    return await ctx.send(
                        f"❌ Không thể tạo danh mục `{cat_name}` (`{e}`). Hãy kiểm tra quyền **Manage Channels** của bot.",
                        ephemeral=True,
                    )

            enable_entertainment = os.getenv("ENABLE_ENTERTAINMENT_COGS", "1").strip().lower() in (
                "1", "true", "yes", "on",
            )
            required_channels = [
                ("huongdan", "🧭・huong-dan"),
                ("calendar", "📅・calendar"),
                ("deadline", "🚨・deadline"),
            ]
            if enable_entertainment:
                required_channels.extend([
                    ("music", "🎵・music"),
                    ("movie", "🎬・movie"),
                    ("manga", "📖・manga"),
                    ("book", "📚・book"),
                ])

            huongdan_overwrites = {
                guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False, add_reactions=False),
            }
            if guild.me:
                huongdan_overwrites[guild.me] = discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, embed_links=True
                )
            host_member = guild.get_member(settings.host_id) if settings.host_id else None
            if host_member:
                huongdan_overwrites[host_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            if isinstance(ctx.author, discord.Member):
                huongdan_overwrites[ctx.author] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

            for p_key, ch_name in required_channels:
                target_ch = None
                if category:
                    target_ch = discord.utils.get(category.text_channels, name=ch_name)

                if not target_ch:
                    try:
                        if p_key == "huongdan":
                            try:
                                target_ch = await guild.create_text_channel(
                                    name=ch_name, category=category, overwrites=huongdan_overwrites
                                )
                            except discord.Forbidden:
                                target_ch = await guild.create_text_channel(name=ch_name, category=category)
                        else:
                            target_ch = await guild.create_text_channel(name=ch_name, category=category)
                    except Exception as e:
                        print(f"[SetupChannels] Error creating {ch_name}: {e}")
                elif p_key == "huongdan":
                    try:
                        await target_ch.edit(overwrites=huongdan_overwrites)
                    except Exception as e:
                        print(f"[SetupChannels] Error locking {ch_name}: {e}")

                if target_ch:
                    created_channels[p_key] = target_ch
                    async with connection() as db:
                        await set_setting(db, f"channel_{p_key}_id", str(target_ch.id), guild.id)
                        await db.commit()

            voice_ch = None
            if category:
                voice_ch = discord.utils.get(category.voice_channels, name="➕ Creator Channel")
            if not voice_ch and category:
                try:
                    voice_ch = await guild.create_voice_channel(name="➕ Creator Channel", category=category)
                except Exception:
                    pass
            if voice_ch:
                async with connection() as db:
                    await set_setting(db, "creator_channel_id", str(voice_ch.id), guild.id)
                    await db.commit()

        # Target is specifically #huong-dan inside ✨ HABIT & MISSION ✨ (never leak to ctx.channel)
        target_channel = (
            created_channels.get("huongdan")
            or await resolve_channel(guild, "huongdan", bot=self.bot)
        )
        if not target_channel:
            return await ctx.send(
                "❌ Không tìm thấy hoặc chưa tạo được kênh `#🧭・huong-dan` trong `✨ HABIT & MISSION ✨`. Hãy kiểm tra quyền bot và chạy lại `/setup`.",
                ephemeral=True,
            )

        async with connection() as db:
            await set_setting(db, "mission_channel_id", str(target_channel.id), guild.id)
            await set_setting(db, "channel_huongdan_id", str(target_channel.id), guild.id)
            await db.execute(
                "INSERT OR IGNORE INTO challenge(guild_id, started_at, ended_at) VALUES(?,?,NULL)",
                (str(guild.id), local_now().isoformat()),
            )
            await db.commit()

        embed, file = build_tempvoice_interface_embed()
        view = DashboardPanelView(is_admin=True)

        # 1. Purge any older bot panel messages in target_channel to eliminate duplicates
        try:
            await target_channel.purge(limit=15, check=lambda m: m.author.id == self.bot.user.id)
        except Exception as e:
            print(f"[SetupPanel] Purge huongdan error: {e}")

        send_kwargs: dict[str, Any] = {"embed": embed, "view": view}
        if file is not None:
            send_kwargs["file"] = file
        new_msg = await target_channel.send(**send_kwargs)
        async with connection() as db:
            await set_setting(db, "panel_message_id", str(new_msg.id), guild.id)
            await db.commit()

        await ctx.send("Đã thực hiện thiết lập hệ thống kênh thành công.", ephemeral=True)

    @commands.hybrid_command(name="join", description="Tham gia giữ Streak cùng mọi người trong server")
    async def join_streak(self, ctx, member: discord.Member | None = None):
        target = member or ctx.author
        if member and member.id != ctx.author.id and not is_server_admin(ctx.author):
            return await ctx.reply("Bạn chỉ có thể tự dùng `/join` cho chính mình (Admin mới thêm hộ người khác).", ephemeral=True)
        await ctx.defer(ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            await ensure_user_record(db, target)
            await db.execute(
                "INSERT OR IGNORE INTO allowed_users(guild_id, discord_id, added_by) VALUES(?,?,?)",
                (gid, str(target.id), str(ctx.author.id)),
            )
            await db.execute("UPDATE users SET is_active=1 WHERE discord_id=?", (str(target.id),))
            await db.commit()
        if target.id == ctx.author.id:
            await ctx.send("Bạn đã tham gia bảng giữ Streak chung! Dùng `/db` để mở web theo dõi tiến độ mỗi ngày.", ephemeral=True)
        else:
            await ctx.send(f"Đã thêm **{target.display_name}** vào bảng giữ Streak chung.", ephemeral=True)

    @commands.hybrid_command(name="leave", description="Rời khỏi bảng giữ Streak chung của server")
    async def leave_streak(self, ctx):
        await ctx.defer(ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            await db.execute(
                "DELETE FROM allowed_users WHERE discord_id=? AND guild_id IN (?, '0')",
                (str(ctx.author.id), gid),
            )
            await db.commit()
        await ctx.send("Bạn đã rời khỏi bảng giữ Streak chung. Khi nào muốn quay lại chỉ cần gõ `/join`.", ephemeral=True)

    @commands.command(name="panel", description="Mở Bảng điều khiển thử thách cá nhân")
    async def panel(self, ctx):
        is_admin = is_server_admin(ctx.author)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            ch_row = await db.execute_fetchall(
                "SELECT started_at, ended_at FROM challenge WHERE guild_id IN (?, '0') "
                "ORDER BY CASE WHEN guild_id=? THEN 0 ELSE 1 END LIMIT 1",
                (gid, gid),
            )
            is_running = bool(ch_row and ch_row[0]["started_at"] and not ch_row[0]["ended_at"])
            embed = await build_dashboard_embed(db, is_running=is_running, user=ctx.author)

        view = DashboardPanelView(is_admin=is_admin)
        await ctx.reply(embed=embed, view=view, ephemeral=True)

    @commands.command(name="rule", description="Xem toàn bộ quy tắc & hướng dẫn chức năng các nút")
    async def rule(self, ctx):
        if ctx.interaction:
            await handle_rule(ctx.interaction)
        else:
            embed = discord.Embed(
                title="QUY TẮC & HƯỚNG DẪN BẢNG ĐIỀU KHIỂN",
                description="Tất cả hướng dẫn và quy tắc đều được cập nhật tại nút Rules trong phòng huong-dan.",
                color=discord.Colour(0xED4245),
            )
            await ctx.reply(embed=embed, ephemeral=True)

    @commands.command(name="member_add", description="Admin thêm người vào bảng giữ Streak")
    async def member_add(self, ctx, member: discord.Member):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền thực hiện thao tác này.", ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            await ensure_user_record(db, member)
            await db.execute(
                "INSERT OR IGNORE INTO allowed_users(guild_id, discord_id, added_by) VALUES(?,?,?)",
                (gid, str(member.id), str(ctx.author.id)),
            )
            await db.commit()

        await ctx.reply(f"Đã thực hiện thêm {member.display_name} vào danh sách thành công.", ephemeral=True)

    @commands.command(name="member_remove", description="Admin xóa người khỏi bảng giữ Streak")
    async def member_remove(self, ctx, member: discord.Member):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền thực hiện thao tác này.", ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            await db.execute(
                "DELETE FROM allowed_users WHERE discord_id=? AND guild_id IN (?, '0')",
                (str(member.id), gid),
            )
            await db.commit()

        await ctx.reply(f"Đã thực hiện xóa {member.display_name} khỏi danh sách thành công.", ephemeral=True)

    @commands.command(name="member_list", description="Xem danh sách thành viên đang tham gia giữ Streak")
    async def member_list(self, ctx):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền xem danh sách này.", ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            rows = await db.execute_fetchall(
                "SELECT discord_id, MIN(added_at) AS added_at FROM allowed_users "
                "WHERE guild_id IN (?, '0') GROUP BY discord_id",
                (gid,),
            )
        if ctx.guild:
            rows = [r for r in rows if ctx.guild.get_member(int(r["discord_id"])) is not None]
        if not rows:
            return await ctx.reply("Chưa có thành viên nào trong danh sách tham gia ở server này.", ephemeral=True)

        lines = [f"- <@{r['discord_id']}> ({str(r['added_at'])[:10]})" for r in rows]
        await ctx.reply("Danh sách thành viên tham gia giữ Streak:\n" + "\n".join(lines), ephemeral=True)

    @commands.command(name="challenge_start", description="Admin bắt đầu một challenge mới")
    async def challenge_start(self, ctx):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền bắt đầu challenge mới.", ephemeral=True)
        gid = str(ctx.guild.id) if ctx.guild else "0"
        async with connection() as db:
            await db.execute(
                "INSERT INTO challenge(guild_id, started_at, ended_at) VALUES(?,?,NULL) "
                "ON CONFLICT(guild_id) DO UPDATE SET started_at=excluded.started_at, ended_at=NULL",
                (gid, local_now().isoformat()),
            )
            if ctx.guild:
                member_ids = [str(m.id) for m in ctx.guild.members if not m.bot]
                if member_ids:
                    ph = ",".join("?" for _ in member_ids)
                    await db.execute(
                        f"UPDATE users SET current_streak=0, is_active=0 WHERE discord_id IN ({ph})",
                        member_ids,
                    )
            else:
                await db.execute("UPDATE users SET current_streak=0, is_active=0")
            await db.commit()
        await ctx.reply("Đã thực hiện bắt đầu thử thách mới thành công.", ephemeral=True)

    @commands.command(name="reset_data", description="Admin xóa dữ liệu tích luỹ hôm nay hoặc toàn bộ để kiểm thử sạch sẽ")
    async def reset_data(
        self,
        ctx,
        scope: Literal["today", "all"] = "today",
        target_user: discord.Member | None = None,
    ):
        if not is_server_admin(ctx.author):
            return await ctx.reply("Chỉ Chủ server hoặc Quản trị viên mới có quyền dùng lệnh này.", ephemeral=True)

        today_str = local_now().date().isoformat()
        target_uid = str(target_user.id) if target_user else None

        async with connection() as db:
            guild_member_ids = [str(m.id) for m in ctx.guild.members if not m.bot] if ctx.guild else []
            if scope == "today":
                if target_uid:
                    await db.execute("DELETE FROM voice_time_tracking WHERE discord_id=? AND calendar_date=?", (target_uid, today_str))
                    await db.execute("DELETE FROM daily_target_completion WHERE discord_id=? AND calendar_date=?", (target_uid, today_str))
                    await db.execute("DELETE FROM user_targets WHERE discord_id=?", (target_uid,))
                elif guild_member_ids:
                    ph = ",".join("?" for _ in guild_member_ids)
                    await db.execute(f"DELETE FROM voice_time_tracking WHERE calendar_date=? AND discord_id IN ({ph})", [today_str, *guild_member_ids])
                    await db.execute(f"DELETE FROM daily_target_completion WHERE calendar_date=? AND discord_id IN ({ph})", [today_str, *guild_member_ids])
                    await db.execute(f"DELETE FROM user_targets WHERE discord_id IN ({ph})", guild_member_ids)
                elif not ctx.guild:
                    await db.execute("DELETE FROM voice_time_tracking WHERE calendar_date=?", (today_str,))
                    await db.execute("DELETE FROM daily_target_completion WHERE calendar_date=?", (today_str,))
                    await db.execute("DELETE FROM user_targets")
            else:  # all
                if target_uid:
                    await db.execute("DELETE FROM voice_time_tracking WHERE discord_id=?", (target_uid,))
                    await db.execute("DELETE FROM daily_target_completion WHERE discord_id=?", (target_uid,))
                    await db.execute("DELETE FROM daily_completion WHERE discord_id=?", (target_uid,))
                    await db.execute("DELETE FROM user_targets WHERE discord_id=?", (target_uid,))
                    await db.execute("UPDATE users SET current_streak=0, max_streak=0, is_active=0 WHERE discord_id=?", (target_uid,))
                elif guild_member_ids:
                    ph = ",".join("?" for _ in guild_member_ids)
                    await db.execute(f"DELETE FROM voice_time_tracking WHERE discord_id IN ({ph})", guild_member_ids)
                    await db.execute(f"DELETE FROM daily_target_completion WHERE discord_id IN ({ph})", guild_member_ids)
                    await db.execute(f"DELETE FROM daily_completion WHERE discord_id IN ({ph})", guild_member_ids)
                    await db.execute(f"DELETE FROM user_targets WHERE discord_id IN ({ph})", guild_member_ids)
                    await db.execute(f"UPDATE users SET current_streak=0, max_streak=0, is_active=0 WHERE discord_id IN ({ph})", guild_member_ids)
                elif not ctx.guild:
                    await db.execute("DELETE FROM voice_time_tracking")
                    await db.execute("DELETE FROM daily_target_completion")
                    await db.execute("DELETE FROM daily_completion")
                    await db.execute("DELETE FROM user_targets")
                    await db.execute("UPDATE users SET current_streak=0, max_streak=0, is_active=0")

            await db.commit()

        await ctx.reply("Đã thực hiện đặt lại dữ liệu thành công.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(PanelHub(bot))
