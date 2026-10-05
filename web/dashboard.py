"""Private web dashboard opened from Discord with /db."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import discord
from aiohttp import web
from discord.ext import commands

from config import local_now, settings
from db.database import connection


TEMPLATE_PATH = Path(__file__).with_name("dashboard.html")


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
    matrix = [{"name": labels.get(c, c.capitalize()), "values": [percent(c, d) for d in matrix_dates]} for c in categories]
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


class Dashboard(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.runner: web.AppRunner | None = None

    async def cog_load(self):
        app = web.Application()
        app.router.add_get("/dashboard", self.handle_dashboard)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        port = int(os.getenv("DASHBOARD_PORT", "8080"))
        await web.TCPSite(self.runner, os.getenv("DASHBOARD_HOST", "127.0.0.1"), port).start()

    async def cog_unload(self):
        if self.runner:
            await self.runner.cleanup()

    async def handle_dashboard(self, request: web.Request):
        user_id = verify_token(request.query.get("token", ""))
        if not user_id:
            return web.Response(text="Liên kết đã hết hạn. Hãy dùng /db để lấy liên kết mới.", status=403)
        data = await dashboard_data(user_id)
        encoded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        html = TEMPLATE_PATH.read_text(encoding="utf-8").replace("__DASHBOARD_DATA__", encoded)
        return web.Response(text=html, content_type="text/html")

    @commands.hybrid_command(name="db", description="Mở dashboard cá nhân")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def db(self, ctx: commands.Context):
        base = os.getenv("DASHBOARD_PUBLIC_URL", "http://127.0.0.1:8080").rstrip("/")
        url = f"{base}/dashboard?token={quote(create_token(ctx.author.id))}"
        view = discord.ui.View(timeout=900)
        view.add_item(discord.ui.Button(label="Mở dashboard", url=url))
        await ctx.reply(
            "Dashboard cá nhân của bạn. Liên kết có hiệu lực 15 phút.",
            view=view,
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Dashboard(bot))
