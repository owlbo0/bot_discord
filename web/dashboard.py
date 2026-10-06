"""Private web dashboard opened from Discord with /db."""
from __future__ import annotations

import base64
import asyncio
import hashlib
import hmac
import json
import os
import re
import time
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import discord
from aiohttp import web
from discord.ext import commands

from config import local_now, settings
from db.database import connection
from utils.streak_board import update_member_streak_board
from utils.streak_helper import evaluate_daily_completion, refresh_user_streak


WEB_DIR = Path(__file__).parent
TEMPLATE_PATH = WEB_DIR / "dashboard.html"


def _secret() -> bytes:
    return os.getenv("DASHBOARD_SECRET", "").encode() or settings.token.encode()


def create_token(user_id: int, lifetime: int = 900) -> str:
    payload = f"{user_id}.{int(time.time()) + lifetime}"
    signature = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    encoded = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    return f"{payload}.{encoded}"


def verify_token(token: str) -> str | None:
    try:
        user_id, expiry, signature = token.split(".", 2)
        payload = f"{int(user_id)}.{int(expiry)}"
        expected = base64.urlsafe_b64encode(
            hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
        ).decode().rstrip("=")
        if int(expiry) < int(time.time()) or not hmac.compare_digest(signature, expected):
            return None
        return user_id
    except (ValueError, TypeError):
        return None


_cached_tunnel_url: str | None = None
_cached_tunnel_time: float = 0.0


def get_dashboard_base_url() -> str:
    """Tự động phát hiện Cloudflare Tunnel đang chạy qua cổng metrics nội bộ."""
    global _cached_tunnel_url, _cached_tunnel_time
    now = time.time()
    if _cached_tunnel_url and (now - _cached_tunnel_time < 15.0):
        return _cached_tunnel_url

    try:
        with urllib.request.urlopen("http://127.0.0.1:20241/metrics", timeout=0.2) as resp:
            content = resp.read().decode("utf-8", "ignore")
            match = re.search(r'userHostname="(https://[a-zA-Z0-9-]+\.trycloudflare\.com)"', content)
            if match:
                _cached_tunnel_url = match.group(1).rstrip("/")
                _cached_tunnel_time = now
                return _cached_tunnel_url
    except Exception:
        pass

    return os.getenv("DASHBOARD_PUBLIC_URL", "http://127.0.0.1:8080").rstrip("/")


def page_url(user_id: int, page: str = "dashboard", token: str | None = None) -> str:
    """Build a short-lived personal URL shared by Discord buttons."""
    allowed = {"dashboard", "guide", "streak", "calendar"}
    page = page if page in allowed else "dashboard"
    base = get_dashboard_base_url()
    return f"{base}/{page}?token={quote(token or create_token(user_id))}"


def create_page_view(user_id: int, *, only: str | None = None) -> discord.ui.View:
    """Create Discord URL buttons that preserve the signed personal identity."""
    labels = (
        ("dashboard", "Dashboard"),
        ("guide", "Hướng dẫn"),
        ("streak", "Streak"),
        ("calendar", "Calendar"),
    )
    token = create_token(user_id)
    view = discord.ui.View(timeout=900)
    for path, label in labels:
        if only and path != only:
            continue
        view.add_item(discord.ui.Button(label=f"Mở {label}", url=page_url(user_id, path, token)))
    return view


def _target_seconds(value: str) -> int:
    value = (value or "").strip().lower()
    try:
        if value.endswith("h"):
            return int(float(value[:-1]) * 3600)
        if value.endswith("m"):
            return int(float(value[:-1]) * 60)
        return int(float(value))
    except ValueError:
        return 0


async def dashboard_data(user_id: str) -> dict:
    today = local_now().date()
    start = today - timedelta(days=89)
    async with connection() as db:
        user_rows = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak FROM users WHERE discord_id=?", (user_id,)
        )
        targets_rows = await db.execute_fetchall(
            "SELECT category_name, target_value FROM user_targets WHERE discord_id=?", (user_id,)
        )
        voice_rows = await db.execute_fetchall(
            "SELECT category_name, calendar_date, seconds_spent, target_seconds "
            "FROM voice_time_tracking WHERE discord_id=? AND calendar_date>=?",
            (user_id, start.isoformat()),
        )
        done_rows = await db.execute_fetchall(
            "SELECT category_name, calendar_date FROM daily_target_completion "
            "WHERE discord_id=? AND done=1 AND calendar_date>=?",
            (user_id, start.isoformat()),
        )

    user = dict(user_rows[0]) if user_rows else {}
    targets = {r["category_name"]: r["target_value"] for r in targets_rows}
    voice = {(r["category_name"], str(r["calendar_date"])): int(r["seconds_spent"] or 0) for r in voice_rows}
    done = {(r["category_name"], str(r["calendar_date"])) for r in done_rows}
    categories = list(targets)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(90)]

    def percent(cat: str, day: str) -> int:
        if (cat, day) in done:
            return 100
        spent = voice.get((cat, day), 0)
        target = _target_seconds(targets.get(cat, ""))
        return min(100, round(spent * 100 / target)) if target else 0

    today_str = today.isoformat()
    labels = {
        "study": "Học tập", "gym": "Tập luyện", "drink": "Uống nước",
        "meal": "Bữa ăn", "sleep": "Giấc ngủ",
    }
    colors = {
        "study": "#f4ca64", "gym": "#84c8ad", "drink": "#80b8e8",
        "meal": "#f3a676", "sleep": "#d99ac5",
    }
    goals = [
        {
            "key": c, "name": labels.get(c, c.capitalize()), "target": targets[c],
            "progress": percent(c, today_str), "color": colors.get(c, "#b8b0e8"),
            "metric": "Thời gian tích lũy" if c in ("study", "gym") else "Ngày hoàn thành",
            "doneToday": (c, today_str) in done,
        }
        for c in categories
    ]
    series = {
        cat: [round(voice.get((cat, day), 0) / 3600, 2) for day in dates]
        for cat in ("study", "gym") if cat in targets
    }
    category_series = {
        cat: [percent(cat, day) for day in dates]
        for cat in categories
    }
    matrix_dates = dates[-30:]
    matrix = [
        {"name": labels.get(c, c.capitalize()), "values": [percent(c, d) for d in matrix_dates]}
        for c in categories
    ]
    radar = []
    for cat, label in (
        ("study", "Learn"), ("gym", "Gym"), ("meal", "Meal"),
        ("drink", "Drink"), ("sleep", "Sleep"),
    ):
        average = round(sum(percent(cat, d) for d in matrix_dates) / max(1, len(matrix_dates)))
        radar.append({"key": cat, "name": label, "value": average})
    radar.append({
        "key": "streak", "name": "Streak",
        "value": min(100, round(int(user.get("current_streak") or 0) * 100 / 30)),
    })
    return {
        "found": bool(user_rows),
        "username": user.get("username") or f"User {user_id}",
        "streak": int(user.get("current_streak") or 0),
        "maxStreak": int(user.get("max_streak") or 0),
        "today": today_str,
        "dates": dates,
        "goals": goals,
        "series": series,
        "categorySeries": category_series,
        "matrixDates": matrix_dates,
        "matrix": matrix,
        "radar": radar,
    }


async def streak_data(user_id: str) -> dict:
    today = local_now().date()
    start = today - timedelta(days=167)
    async with connection() as db:
        user_rows = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak, streak_freeze_available "
            "FROM users WHERE discord_id=?", (user_id,),
        )
        targets = await db.execute_fetchall(
            "SELECT category_name, target_value FROM user_targets WHERE discord_id=?", (user_id,)
        )
        done_rows = await db.execute_fetchall(
            "SELECT calendar_date, COUNT(DISTINCT category_name) AS amount "
            "FROM daily_target_completion WHERE discord_id=? AND done=1 AND calendar_date>=? "
            "GROUP BY calendar_date", (user_id, start.isoformat()),
        )
        today_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion "
            "WHERE discord_id=? AND calendar_date=? AND done=1", (user_id, today.isoformat()),
        )
        leaders = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak FROM users WHERE is_active=1 "
            "ORDER BY current_streak DESC, max_streak DESC LIMIT 10"
        )
    user = dict(user_rows[0]) if user_rows else {}
    done_counts = {str(r["calendar_date"]): int(r["amount"]) for r in done_rows}
    target_count = max(1, len(targets))
    days = []
    for offset in range(168):
        day = (start + timedelta(days=offset)).isoformat()
        amount = done_counts.get(day, 0)
        days.append({"date": day, "count": amount, "percent": min(100, round(amount * 100 / target_count))})
    return {
        "username": user.get("username") or f"User {user_id}",
        "today": today.isoformat(),
        "streak": int(user.get("current_streak") or 0),
        "maxStreak": int(user.get("max_streak") or 0),
        "freeze": int(user.get("streak_freeze_available") or 0),
        "targetCount": len(targets),
        "todayDone": len(today_rows),
        "days": days,
        "leaderboard": [dict(row) for row in leaders],
    }


async def calendar_data(user_id: str) -> dict:
    today = local_now().date()
    end = today + timedelta(days=180)
    async with connection() as db:
        user_rows = await db.execute_fetchall(
            "SELECT username FROM users WHERE discord_id=?", (user_id,)
        )
        recurring = await db.execute_fetchall(
            "SELECT start_time, end_time FROM user_busy_schedule WHERE discord_id=?", (user_id,)
        )
        overrides = await db.execute_fetchall(
            "SELECT busy_date, start_time, end_time FROM busy_date_overrides "
            "WHERE discord_id=? AND busy_date BETWEEN ? AND ? ORDER BY busy_date",
            (user_id, today.isoformat(), end.isoformat()),
        )
    return {
        "username": user_rows[0]["username"] if user_rows else f"User {user_id}",
        "today": today.isoformat(),
        "recurring": dict(recurring[0]) if recurring else None,
        "overrides": [dict(row) | {"busy_date": str(row["busy_date"])} for row in overrides],
    }


class Dashboard(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.runner: web.AppRunner | None = None

    async def cog_load(self):
        app = web.Application()
        app.router.add_get("/dashboard", self.handle_dashboard)
        app.router.add_get("/guide", self.handle_guide)
        app.router.add_get("/streak", self.handle_streak)
        app.router.add_get("/calendar", self.handle_calendar)
        app.router.add_get("/theme.css", self.handle_theme)
        app.router.add_get("/api/dashboard", self.api_dashboard)
        app.router.add_get("/api/streak", self.api_streak)
        app.router.add_get("/api/calendar", self.api_calendar)
        app.router.add_post("/api/complete", self.api_complete)
        app.router.add_post("/api/calendar/recurring", self.api_calendar_recurring)
        app.router.add_post("/api/calendar/override", self.api_calendar_override)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        port = int(os.getenv("DASHBOARD_PORT", "8080"))
        await web.TCPSite(self.runner, os.getenv("DASHBOARD_HOST", "0.0.0.0"), port).start()

    async def cog_unload(self):
        if self.runner:
            await self.runner.cleanup()

    async def handle_dashboard(self, request: web.Request):
        return await self._render_private(request, "dashboard.html", dashboard_data)

    async def handle_guide(self, request: web.Request):
        return await self._render_private(request, "guide.html")

    async def handle_streak(self, request: web.Request):
        return await self._render_private(request, "streak.html", streak_data)

    async def handle_calendar(self, request: web.Request):
        return await self._render_private(request, "calendar.html", calendar_data)

    async def handle_theme(self, request: web.Request):
        return web.Response(text=(WEB_DIR / "theme.css").read_text(encoding="utf-8"), content_type="text/css")

    @staticmethod
    def _request_user(request: web.Request) -> str | None:
        return verify_token(request.query.get("token", ""))

    @staticmethod
    def _valid_time(value: object) -> str | None:
        try:
            parsed = datetime.strptime(str(value), "%H:%M")
            return parsed.strftime("%H:%M")
        except (TypeError, ValueError):
            return None

    async def api_dashboard(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await dashboard_data(user_id))

    async def api_calendar(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await calendar_data(user_id))

    async def api_streak(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await streak_data(user_id))

    async def api_complete(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        try:
            body = await request.json()
        except (json.JSONDecodeError, web.HTTPBadRequest):
            return web.json_response({"error": "Dữ liệu không hợp lệ"}, status=400)
        category = str(body.get("category", "")).lower()
        if category not in {"meal", "drink", "sleep"}:
            return web.json_response(
                {"error": "Study/Gym chỉ được hoàn thành bằng thời gian trong phòng voice"},
                status=400,
            )
        done_value = bool(body.get("done", True))
        today = local_now().date().isoformat()
        async with connection() as db:
            target = await db.execute_fetchall(
                "SELECT 1 FROM user_targets WHERE discord_id=? AND category_name=?",
                (user_id, category),
            )
            if not target:
                return web.json_response({"error": "Bạn chưa thiết lập mục tiêu này"}, status=404)
            await db.execute(
                "INSERT OR REPLACE INTO daily_target_completion"
                "(discord_id, category_name, calendar_date, done, done_at) "
                "VALUES(?,?,?,?,CASE WHEN ?=1 THEN CURRENT_TIMESTAMP ELSE NULL END)",
                (user_id, category, today, 1 if done_value else 0, 1 if done_value else 0),
            )
            await evaluate_daily_completion(db, user_id, today)
            await refresh_user_streak(db, user_id, local_now().date())
            await db.commit()
        asyncio.create_task(self._sync_streak_cards(user_id))
        return web.json_response({"ok": True, "done": done_value, "data": await dashboard_data(user_id)})

    async def api_calendar_recurring(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        body = await request.json()
        start = self._valid_time(body.get("start"))
        end = self._valid_time(body.get("end"))
        if not start or not end or start >= end:
            return web.json_response({"error": "Khung giờ không hợp lệ"}, status=400)
        async with connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO user_busy_schedule"
                "(discord_id, start_time, end_time, updated_at) VALUES(?,?,?,CURRENT_TIMESTAMP)",
                (user_id, start, end),
            )
            await db.commit()
        return web.json_response({"ok": True, "data": await calendar_data(user_id)})

    async def api_calendar_override(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        body = await request.json()
        try:
            busy_date = date.fromisoformat(str(body.get("date", "")))
        except ValueError:
            return web.json_response({"error": "Ngày không hợp lệ"}, status=400)
        if not local_now().date() <= busy_date <= local_now().date() + timedelta(days=180):
            return web.json_response({"error": "Chỉ chỉnh từ hôm nay đến 180 ngày tới"}, status=400)
        whole_day = bool(body.get("wholeDay", False))
        start = None if whole_day else self._valid_time(body.get("start"))
        end = None if whole_day else self._valid_time(body.get("end"))
        if not whole_day and (not start or not end or start >= end):
            return web.json_response({"error": "Khung giờ không hợp lệ"}, status=400)
        async with connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO busy_date_overrides"
                "(discord_id, busy_date, start_time, end_time, updated_at) "
                "VALUES(?,?,?,?,CURRENT_TIMESTAMP)",
                (user_id, busy_date.isoformat(), start, end),
            )
            await db.commit()
        return web.json_response({"ok": True, "data": await calendar_data(user_id)})

    async def _sync_streak_cards(self, user_id: str):
        for guild in self.bot.guilds:
            if guild.get_member(int(user_id)):
                try:
                    await update_member_streak_board(self.bot, guild, user_id)
                except (discord.HTTPException, discord.Forbidden):
                    pass

    async def _render_private(self, request: web.Request, template_name: str, data_loader=None):
        token = request.query.get("token", "")
        user_id = verify_token(request.query.get("token", ""))
        if not user_id:
            return web.Response(text="Liên kết đã hết hạn. Hãy dùng /db để lấy liên kết mới.", status=403)
        data = await data_loader(user_id) if data_loader else {"today": local_now().date().isoformat()}
        encoded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        html = (WEB_DIR / template_name).read_text(encoding="utf-8")
        html = html.replace("__DASHBOARD_DATA__", encoded).replace("__TOKEN__", quote(token))
        return web.Response(text=html, content_type="text/html")

    def _page_view(self, user_id: int, selected: str = "dashboard") -> discord.ui.View:
        return create_page_view(user_id)

    @commands.hybrid_command(name="db", description="Mở dashboard cá nhân")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def db(self, ctx: commands.Context):
        async with connection() as db:
            await db.execute(
                "INSERT INTO users(discord_id, username, joined_at) VALUES(?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(discord_id) DO UPDATE SET username=excluded.username",
                (str(ctx.author.id), ctx.author.name),
            )
            await db.commit()
        await ctx.reply(
            "Không gian web cá nhân của bạn. Liên kết có hiệu lực 15 phút.",
            view=self._page_view(ctx.author.id),
            ephemeral=True,
        )

    @commands.hybrid_command(name="guide", description="Mở hướng dẫn sử dụng dạng web")
    async def guide(self, ctx: commands.Context):
        await ctx.reply("Hướng dẫn sử dụng.", view=self._page_view(ctx.author.id, "guide"), ephemeral=True)

    @commands.hybrid_command(name="streak", description="Mở lịch streak dạng web")
    async def streak(self, ctx: commands.Context):
        await ctx.reply("Thống kê streak cá nhân.", view=self._page_view(ctx.author.id, "streak"), ephemeral=True)

    @commands.hybrid_command(name="calendar", description="Xem lịch bận cá nhân và đồng bộ Google Calendar")
    async def calendar(self, ctx: commands.Context):
        from utils.calendar_image import render_month_calendar
        today = local_now().date()
        uid = str(ctx.author.id)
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
                from datetime import date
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
                f"**{ctx.author.display_name}** · UTC+7\n"
                "Các dấu màu trên lịch là những ngày có lịch bận riêng."
            ),
            color=discord.Colour(0x151515),
        )
        embed.add_field(name="Khung giờ bận lặp lại", value=recurring_text, inline=False)
        embed.add_field(name="Thay đổi riêng trong tháng", value=f"{len(busy_dates)} ngày", inline=False)
        embed.set_image(url=f"attachment://{cal_filename}")
        embed.set_footer(text="UTC+7 · Dữ liệu đồng bộ với dashboard cá nhân")
        await ctx.reply(embed=embed, file=file, view=self._page_view(ctx.author.id, "calendar"), ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Dashboard(bot))
