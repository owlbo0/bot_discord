"""Private web dashboard opened from Discord with /db."""
from __future__ import annotations

import base64
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import discord
from aiohttp import web
from discord.ext import commands

from config import local_now
import db.database as database
from db.database import connection, prune_expired_targets
from utils.streak_helper import (
    evaluate_daily_completion,
    is_user_allowed,
    mutual_guild_member_ids,
    refresh_user_streak,
)
from utils.calendar_board import (
    bump_calendar_version,
    community_calendar_data,
    ensure_calendar_privacy_columns,
    get_calendar_version,
)
from utils.ai_router import reset_request_user_ai_config, set_request_user_ai_config
from web.session import IDENTITY, install_sessions
from web.note import install_note
from web.gacha import install_gacha
from web.study_audio import install_study_audio
from web.study_presence import install_study_presence, resolve_user_identity
from web.ai_assistant import install as install_ai_assistant
from web.notepad_api import install_notepad
from web.translate_api import install_translate
from web.notifications import install_notifications


WEB_DIR = Path(__file__).parent
TEMPLATE_PATH = WEB_DIR / "dashboard.html"

_cached_file_secrets: dict[Path, bytes] = {}
_STATIC_FILE_CACHE: dict[Path, tuple[int, str, str]] = {}


def _read_cached_text(path: Path) -> tuple[str, str]:
    """Read a text asset/template from RAM keyed by mtime_ns; zero repeated disk I/O."""
    stat = path.stat()
    mtime_ns = stat.st_mtime_ns
    cached = _STATIC_FILE_CACHE.get(path)
    if cached and cached[0] == mtime_ns:
        return cached[1], cached[2]
    text = path.read_text(encoding="utf-8")
    etag = f'"{mtime_ns:x}-{stat.st_size:x}"'
    _STATIC_FILE_CACHE[path] = (mtime_ns, text, etag)
    return text, etag


def _static_text_response(request: web.Request, filename: str, content_type: str) -> web.Response:
    path = WEB_DIR / filename
    text, etag = _read_cached_text(path)
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-cache",
        "ETag": etag,
    }
    if request.headers.get("If-None-Match") == etag:
        return web.Response(status=304, headers=headers)
    return web.Response(text=text, content_type=content_type, headers=headers)


def _secret_file_path() -> Path:
    return Path(database.DB_PATH).resolve().with_name(".dashboard_secret")


def _secret() -> bytes:
    env_secret = os.getenv("DASHBOARD_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    path = _secret_file_path()
    cached = _cached_file_secrets.get(path)
    if cached:
        return cached
    if path.is_file():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            secret_bytes = existing.encode("utf-8")
            _cached_file_secrets[path] = secret_bytes
            return secret_bytes
    generated = secrets.token_urlsafe(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(generated, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    secret_bytes = generated.encode("utf-8")
    _cached_file_secrets[path] = secret_bytes
    return secret_bytes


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
        port = int(os.getenv("DASHBOARD_TUNNEL_METRICS_PORT", "20241"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=0.2) as ready:
            if ready.status != 200:
                raise OSError("Tunnel not ready")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics", timeout=0.2) as resp:
            content = resp.read().decode("utf-8", "ignore")
            match = re.search(r'userHostname="(https://[a-zA-Z0-9-]+\.trycloudflare\.com)"', content)
            if match:
                _cached_tunnel_url = match.group(1).rstrip("/")
                _cached_tunnel_time = now
                return _cached_tunnel_url
    except Exception:
        pass

    local = f'http://127.0.0.1:{os.getenv("PORT") or os.getenv("DASHBOARD_PORT", "8080")}'
    fallback = os.getenv("DASHBOARD_PUBLIC_URL", "").strip().rstrip("/")
    railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip().rstrip("/")
    if railway_domain and (not fallback or "127.0.0.1" in fallback or "localhost" in fallback or ".trycloudflare.com" in fallback):
        return f"https://{railway_domain}"
    if not fallback:
        return local
    return local if re.fullmatch(r"https://[^/]+\.trycloudflare\.com", fallback) else fallback


def page_url(
    user_id: int,
    page: str = "dashboard",
    token: str | None = None,
    *,
    base_url: str | None = None,
) -> str:
    """Build a short-lived personal URL shared by Discord buttons."""
    allowed = {"dashboard", "guide", "streak", "calendar", "record", "meal", "battle-gym", "pet", "gacha", "study", "notepad", "translate"}
    page = page if page in allowed else "dashboard"
    base = base_url if base_url is not None else get_dashboard_base_url()
    return f"{base}/{page}?token={quote(token or create_token(user_id))}"


def create_page_view(
    user_id: int,
    *,
    only: str | None = None,
    base_url: str | None = None,
) -> discord.ui.View:
    """Create Discord URL buttons that preserve the signed personal identity."""
    labels = (
        ("dashboard", "Dashboard"),
        ("streak", "Streak"),
        ("calendar", "Calendar"),
        ("record", "Ghi nhận"),
        ("meal", "Thực đơn"),
        ("guide", "Hướng dẫn"),
    )
    base = base_url if base_url is not None else get_dashboard_base_url()
    token = create_token(user_id)
    view = discord.ui.View(timeout=900)
    for path, label in labels:
        if only and path != only:
            continue
        view.add_item(discord.ui.Button(label=f"Mở {label}", url=page_url(user_id, path, token, base_url=base)))
    return view


async def async_get_dashboard_base_url() -> str:
    now = time.time()
    if _cached_tunnel_url and (now - _cached_tunnel_time < 15.0):
        return _cached_tunnel_url
    return await asyncio.to_thread(get_dashboard_base_url)


async def async_create_page_view(user_id: int, *, only: str | None = None) -> discord.ui.View:
    base = await async_get_dashboard_base_url()
    return create_page_view(user_id, only=only, base_url=base)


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


async def dashboard_data(user_id: str, *, bot=None) -> dict:
    today = local_now().date()
    start = today - timedelta(days=89)
    mutual_ids = mutual_guild_member_ids(bot, user_id)
    async with connection() as db:
        await prune_expired_targets(db, today.isoformat(), user_id)
        await db.commit()
        user_rows = await db.execute_fetchall(
            "SELECT username, current_streak, max_streak, joined_at FROM users WHERE discord_id=?", (user_id,)
        )
        targets_rows = await db.execute_fetchall(
            "SELECT category_name, target_value, COALESCE(target_date, '') AS target_date FROM user_targets WHERE discord_id=?", (user_id,)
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
        all_time_rows = await db.execute_fetchall(
            "SELECT category_name, COALESCE(SUM(seconds_spent), 0) AS total_seconds, "
            "MIN(calendar_date) AS first_date "
            "FROM voice_time_tracking WHERE discord_id=? AND category_name IN ('study', 'gym') "
            "GROUP BY category_name",
            (user_id,),
        )
        if mutual_ids:
            ph = ",".join("?" for _ in mutual_ids)
            rank_rows = await db.execute_fetchall(
                "SELECT u.discord_id, COALESCE(u.current_streak, 0) AS current_streak, "
                "COALESCE(u.max_streak, 0) AS max_streak, "
                "COALESCE(v.total_seconds, 0) AS total_seconds "
                "FROM users u "
                "LEFT JOIN ("
                "  SELECT discord_id, SUM(seconds_spent) AS total_seconds "
                "  FROM voice_time_tracking WHERE category_name IN ('study', 'gym') "
                "  GROUP BY discord_id"
                ") v ON v.discord_id = u.discord_id "
                f"WHERE (u.is_active = 1 AND u.discord_id IN ({ph})) OR u.discord_id = ? "
                "ORDER BY total_seconds DESC, current_streak DESC, max_streak DESC, u.discord_id ASC",
                [*mutual_ids, user_id],
            )
        else:
            rank_rows = await db.execute_fetchall(
                "SELECT u.discord_id, COALESCE(u.current_streak, 0) AS current_streak, "
                "COALESCE(u.max_streak, 0) AS max_streak, "
                "COALESCE(v.total_seconds, 0) AS total_seconds "
                "FROM users u "
                "LEFT JOIN ("
                "  SELECT discord_id, SUM(seconds_spent) AS total_seconds "
                "  FROM voice_time_tracking WHERE category_name IN ('study', 'gym') "
                "  GROUP BY discord_id"
                ") v ON v.discord_id = u.discord_id "
                "WHERE u.is_active = 1 OR u.discord_id = ? "
                "ORDER BY total_seconds DESC, current_streak DESC, max_streak DESC, u.discord_id ASC",
                (user_id,),
            )

    user = dict(user_rows[0]) if user_rows else {}
    targets = {r["category_name"]: r["target_value"] for r in targets_rows}
    voice = {(r["category_name"], str(r["calendar_date"])): int(r["seconds_spent"] or 0) for r in voice_rows}
    daily_targets = {(r["category_name"], str(r["calendar_date"])): int(r["target_seconds"] or 0) for r in voice_rows}
    done = {(r["category_name"], str(r["calendar_date"])) for r in done_rows}
    categories = list(targets)
    dates = [(start + timedelta(days=i)).isoformat() for i in range(90)]

    today_str = today.isoformat()

    def percent(cat: str, day: str) -> int | None:
        if (cat, day) in done:
            return 100
        spent = voice.get((cat, day), 0)
        if not spent:
            return 0
        target = _target_seconds(targets.get(cat, "")) if day == today_str else daily_targets.get((cat, day), 0)
        return min(100, round(spent * 100 / target)) if target > 0 else (0 if day == today_str else None)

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
        {
            "key": c,
            "name": labels.get(c, c.capitalize()),
            "values": [percent(c, d) for d in matrix_dates],
            "seconds": [voice.get((c, d), 0) for d in matrix_dates],
        }
        for c in categories
    ]
    radar = []
    for cat, label in (
        ("study", "Learn"), ("gym", "Gym"), ("meal", "Meal"),
        ("drink", "Drink"), ("sleep", "Sleep"),
    ):
        known = [v for d in matrix_dates if (v := percent(cat, d)) is not None]
        average = round(sum(known) / len(known)) if known else 0
        radar.append({"key": cat, "name": label, "value": average})
    radar.append({
        "key": "streak", "name": "Streak",
        "value": min(100, round(int(user.get("current_streak") or 0) * 100 / 30)),
    })

    local_tz = local_now().tzinfo
    joined_date = today
    raw_joined = str(user.get("joined_at") or "").strip()
    if len(raw_joined) >= 10:
        parsed_joined = None
        if len(raw_joined) >= 19:
            try:
                dt = datetime.fromisoformat(raw_joined.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                parsed_joined = dt.astimezone(local_tz).date()
            except ValueError:
                parsed_joined = None
        if parsed_joined is None:
            try:
                parsed_joined = date.fromisoformat(raw_joined[:10])
            except ValueError:
                parsed_joined = None
        if parsed_joined is not None:
            joined_date = min(joined_date, parsed_joined)
    all_time_sec = {"study": 0, "gym": 0}
    for row in all_time_rows:
        cat = str(row["category_name"] or "")
        if cat in all_time_sec:
            all_time_sec[cat] = int(row["total_seconds"] or 0)
        first_d = str(row["first_date"] or "").strip()
        if len(first_d) >= 10:
            try:
                joined_date = min(joined_date, date.fromisoformat(first_d[:10]))
            except ValueError:
                pass

    joined_str = joined_date.isoformat()
    missed = {}
    for window_days in (7, 30, 90):
        window_past = [d for d in dates[-window_days:] if joined_str <= d < today_str]
        entry: dict[str, int] = {}
        for cat in ("study", "gym"):
            missed_cnt = sum(1 for d in window_past if (cat, d) not in done and (percent(cat, d) or 0) < 100)
            entry[cat] = missed_cnt
            today_pct = 100 if (cat, today_str) in done else int(percent(cat, today_str) or 0)
            if window_past:
                done_days = len(window_past) - missed_cnt + (1 if today_pct >= 100 else 0)
                denom = len(window_past) + (1 if today_pct >= 100 else 0)
                rate = round(done_days * 100 / max(1, denom))
            else:
                rate = today_pct
            entry[f"{cat}Rate"] = rate
        missed[str(window_days)] = entry

    active_days = max(1, (today - joined_date).days + 1)
    total_study_hours = round(all_time_sec["study"] / 3600, 1)
    total_gym_hours = round(all_time_sec["gym"] / 3600, 1)
    avg_hours_per_day = round((all_time_sec["study"] + all_time_sec["gym"]) / 3600 / active_days, 2)
    user_rank = next(
        (idx for idx, row in enumerate(rank_rows, 1) if str(row["discord_id"]) == str(user_id)),
        1,
    )

    return {
        "found": bool(user_rows),
        "username": user.get("username") or f"User {user_id}",
        "streak": int(user.get("current_streak") or 0),
        "maxStreak": int(user.get("max_streak") or 0),
        "today": today_str,
        "joinedDate": joined_str,
        "dates": dates,
        "goals": goals,
        "targetMode": "today" if any(str(r["target_date"] or "").strip() == today_str for r in targets_rows) else "repeat",
        "series": series,
        "categorySeries": category_series,
        "matrixDates": matrix_dates,
        "matrix": matrix,
        "radar": radar,
        "missed": missed,
        "stats": {
            "studyHours": total_study_hours,
            "gymHours": total_gym_hours,
            "avgHoursPerDay": avg_hours_per_day,
            "rank": user_rank,
            "totalUsers": len(rank_rows),
        },
    }


async def streak_data(user_id: str, *, bot=None) -> dict:
    today = local_now().date()
    start = today - timedelta(days=167)
    mutual_ids = mutual_guild_member_ids(bot, user_id)
    async with connection() as db:
        await prune_expired_targets(db, today.isoformat(), user_id)
        await db.commit()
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
        voice_rows = await db.execute_fetchall(
            "SELECT category_name, calendar_date, seconds_spent "
            "FROM voice_time_tracking WHERE discord_id=? AND calendar_date>=?",
            (user_id, start.isoformat()),
        )
        today_rows = await db.execute_fetchall(
            "SELECT category_name FROM daily_target_completion "
            "WHERE discord_id=? AND calendar_date=? AND done=1", (user_id, today.isoformat()),
        )
        if mutual_ids:
            ph = ",".join("?" for _ in mutual_ids)
            leaders = await db.execute_fetchall(
                f"SELECT username, current_streak, max_streak FROM users WHERE is_active=1 AND discord_id IN ({ph}) "
                "ORDER BY current_streak DESC, max_streak DESC LIMIT 10",
                list(mutual_ids),
            )
        else:
            leaders = await db.execute_fetchall(
                "SELECT username, current_streak, max_streak FROM users WHERE is_active=1 "
                "ORDER BY current_streak DESC, max_streak DESC LIMIT 10"
            )
    user = dict(user_rows[0]) if user_rows else {}
    done_counts = {str(r["calendar_date"]): int(r["amount"]) for r in done_rows}
    day_study: dict[str, int] = {}
    day_gym: dict[str, int] = {}
    day_total: dict[str, int] = {}
    for r in voice_rows:
        dkey = str(r["calendar_date"])
        sec = int(r["seconds_spent"] or 0)
        cat = str(r["category_name"] or "")
        day_total[dkey] = day_total.get(dkey, 0) + sec
        if cat == "study":
            day_study[dkey] = day_study.get(dkey, 0) + sec
        elif cat == "gym":
            day_gym[dkey] = day_gym.get(dkey, 0) + sec
    target_count = max(1, len(targets))
    days = []
    for offset in range(168):
        day = (start + timedelta(days=offset)).isoformat()
        amount = done_counts.get(day, 0)
        days.append({
            "date": day,
            "count": amount,
            "percent": min(100, round(amount * 100 / target_count)),
            "totalSeconds": day_total.get(day, 0),
            "studySeconds": day_study.get(day, 0),
            "gymSeconds": day_gym.get(day, 0),
        })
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
            "SELECT start_time, end_time, title, reason, color FROM user_busy_schedule WHERE discord_id=?", (user_id,)
        )
        overrides = await db.execute_fetchall(
            "SELECT busy_date, start_time, end_time, title, reason, color FROM busy_date_overrides "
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

    async def build_app(self) -> web.Application:
        @web.middleware
        async def user_ai_key_middleware(request: web.Request, handler):
            if request.path.startswith("/api/"):
                user_key = request.headers.get("X-User-AI-Key", "").strip()
                if user_key:
                    tok = set_request_user_ai_config(
                        user_key,
                        request.headers.get("X-User-AI-Model", ""),
                        request.headers.get("X-User-AI-Base-Url", ""),
                        request.headers.get("X-User-AI-Provider", ""),
                    )
                    try:
                        return await handler(request)
                    finally:
                        reset_request_user_ai_config(tok)
            return await handler(request)

        app = web.Application(client_max_size=13 * 1024 * 1024, middlewares=[user_ai_key_middleware])
        install_sessions(app, verify_token)
        from web.intake import IntakeAPI
        self.intake = IntakeAPI(self)
        await self.intake.install(app)
        install_note(app,self)
        install_gacha(app,self)
        install_study_audio(app, self)
        install_study_presence(app, self)
        install_ai_assistant(app, self)
        install_notepad(app, self)
        install_translate(app, self)
        install_notifications(app, self)
        for name in ('growth.css','note.css','note.js','ai-widget.css','ai-widget.js','notif-widget.css','notif-widget.js'):
            ctype = 'text/css' if name.endswith('.css') else 'application/javascript'
            async def asset(request, filename=name, content_type=ctype):
                return _static_text_response(request, filename, content_type)
            app.router.add_get('/'+name, asset)
        app.router.add_get("/", self.handle_dashboard)
        app.router.add_get("/demo", self.handle_demo)
        app.router.add_get("/dashboard", self.handle_dashboard)
        app.router.add_get("/guide", self.handle_guide)
        app.router.add_get("/streak", self.handle_streak)
        app.router.add_get("/calendar", self.handle_calendar)
        app.router.add_get("/study", self.handle_study)
        app.router.add_get("/study-catalog.json", self.handle_study_catalog)
        app.router.add_get("/study-player.css", self.handle_study_player_css)
        app.router.add_get("/study-player.js", self.handle_study_player_js)
        app.router.add_get("/ambient/{filename}", self.handle_ambient_audio)
        app.router.add_get("/study-media/{filename}", self.handle_study_media)
        app.router.add_get("/owlbo/{filename}", self.handle_owlbo_asset)
        app.router.add_get("/theme.css", self.handle_theme)
        app.router.add_get("/theme.js", self.handle_theme_js)
        app.router.add_get('/meal-experience.js', self.handle_meal_script)
        app.router.add_get("/api/dashboard", self.api_dashboard)
        app.router.add_get("/api/streak", self.api_streak)
        app.router.add_get("/api/calendar", self.api_calendar)
        app.router.add_get("/api/calendar/community", self.api_community_calendar)
        app.router.add_post("/api/complete", self.api_complete)
        app.router.add_post("/api/targets", self.api_targets)
        app.router.add_post("/api/calendar/recurring", self.api_calendar_recurring)
        app.router.add_post("/api/calendar/override", self.api_calendar_override)
        app.router.add_post("/api/calendar/delete", self.api_calendar_delete)
        return app

    async def cog_load(self):
        app = await self.build_app()
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        port = int(os.getenv("PORT") or os.getenv("DASHBOARD_PORT", "8080"))
        bind_host = os.getenv("DASHBOARD_HOST", "0.0.0.0").strip() or "0.0.0.0"
        if bind_host in ("127.0.0.1", "localhost") and (os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PUBLIC_DOMAIN")):
            bind_host = "0.0.0.0"
        await web.TCPSite(self.runner, bind_host, port).start()

    async def cog_unload(self):
        if self.runner:
            await self.runner.cleanup()

    async def handle_dashboard(self, request: web.Request):
        return await self._render_private(request, "dashboard.html", lambda uid: dashboard_data(uid, bot=self.bot))

    async def handle_guide(self, request: web.Request):
        return await self._render_private(request, "guide.html")

    async def handle_streak(self, request: web.Request):
        return await self._render_private(request, "streak.html", lambda uid: streak_data(uid, bot=self.bot))

    async def handle_calendar(self, request: web.Request):
        return await self._render_private(request, "calendar.html", calendar_data)

    async def handle_study(self, request: web.Request):
        return await self._render_private(request, "study.html")

    async def handle_study_catalog(self, request: web.Request):
        return _static_text_response(request, "study-catalog.json", "application/json")

    async def handle_study_player_css(self, request: web.Request):
        return _static_text_response(request, "study-player.css", "text/css")

    async def handle_study_player_js(self, request: web.Request):
        return _static_text_response(request, "study-player.js", "application/javascript")

    async def handle_ambient_audio(self, request: web.Request):
        filename = request.match_info.get("filename", "")
        if not re.fullmatch(r"[a-z0-9_]+\.(mp3|wav|ogg)", filename):
            return web.Response(status=404)
        target = WEB_DIR / "ambient" / filename
        if not target.is_file():
            return web.Response(status=404)
        return web.FileResponse(
            target,
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=86400"},
        )

    async def handle_study_media(self, request: web.Request):
        filename = request.match_info.get("filename", "")
        if not re.fullmatch(r"[a-z0-9_-]+\.(mp4|webm|jpg|jpeg|png|webp)", filename):
            return web.Response(status=404)
        target = WEB_DIR / "study-media" / filename
        if not target.is_file():
            return web.Response(status=404)
        return web.FileResponse(
            target,
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=86400"},
        )

    async def handle_owlbo_asset(self, request: web.Request):
        filename = request.match_info.get("filename", "")
        if not re.fullmatch(r"[a-z0-9-]+\.png", filename):
            return web.Response(status=404)
        target = WEB_DIR / "owlbo" / filename
        if not target.is_file():
            return web.Response(status=404)
        return web.FileResponse(
            target,
            headers={"Content-Type": "image/png", "X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=604800"},
        )

    async def handle_theme(self, request: web.Request):
        return _static_text_response(request, "theme.css", "text/css")

    async def handle_theme_js(self, request: web.Request):
        return _static_text_response(request, "theme.js", "application/javascript")

    async def handle_meal_script(self, request: web.Request):
        return _static_text_response(request, "meal-experience.js", "application/javascript")

    @staticmethod
    def _request_user(request: web.Request) -> str | None:
        token = request.query.get('token', '')
        return verify_token(token) if token else request.get(IDENTITY)

    @staticmethod
    def _valid_time(value: object) -> str | None:
        try:
            parsed = datetime.strptime(str(value), "%H:%M")
            return parsed.strftime("%H:%M")
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _calendar_metadata(body):
        if not isinstance(body, dict):
            raise ValueError('Dữ liệu lịch không hợp lệ.')
        result = []
        for field, limit, label in (('title', 100, 'Tiêu đề'), ('reason', 1000, 'Lý do')):
            if field not in body:
                result.append(None)  # Older clients changing hours must preserve existing text.
                continue
            value = body[field]
            if not isinstance(value, str) or len(value) > limit:
                raise ValueError(f'{label} phải là văn bản, tối đa {limit} ký tự.')
            value = ' '.join(value.split()) if field == 'title' else value.strip()
            if field == 'title' and not value:
                raise ValueError('Hãy nhập tiêu đề cho lịch.')
            result.append(value)
        return tuple(result)

    @staticmethod
    def _calendar_color(body):
        if 'color' not in body:
            return None
        value = body['color']
        if not isinstance(value, str) or (value and not re.fullmatch(r'#[0-9a-fA-F]{6}', value)):
            raise ValueError('Màu lịch phải có dạng #RRGGBB.')
        return value.lower()

    async def api_dashboard(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await dashboard_data(user_id, bot=self.bot))

    async def api_calendar(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await calendar_data(user_id))

    async def api_community_calendar(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({'error': 'Liên kết hết hạn. Hãy dùng /db trong Discord để mở lại.'}, status=403)
        today = local_now().date()
        try:
            year = int(request.query.get('year', today.year))
            month = int(request.query.get('month', today.month))
            if not 1900 <= year <= 2100 or not 1 <= month <= 12:
                raise ValueError
        except (TypeError, ValueError):
            return web.json_response({'error': 'Tháng hoặc năm không hợp lệ.'}, status=400)
        guild_q = request.query.get('guild') or ''
        etag = f'"cal-{get_calendar_version()}-{user_id}-{guild_q}-{year}-{month}"'
        if request.headers.get('If-None-Match') == etag:
            return web.Response(status=304, headers={'ETag': etag, 'Cache-Control': 'no-cache'})
        try:
            data = await community_calendar_data(self.bot, user_id, year, month, guild_q or None)
        except PermissionError as exc:
            return web.json_response({'error': str(exc)}, status=403)
        return web.json_response(data, headers={'Cache-Control': 'no-cache', 'ETag': etag})

    async def api_streak(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        return web.json_response(await streak_data(user_id, bot=self.bot))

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
                {"error": "Study hoàn thành bằng giờ voice; Gym bằng giờ voice hoặc bằng chứng được AI công nhận ở trang Ghi nhận."},
                status=400,
            )
        done_value = bool(body.get("done", True))
        today_date = local_now().date()
        today = today_date.isoformat()
        async with connection() as db:
            if not await is_user_allowed(db, user_id):
                return web.json_response({"error": "Bạn chưa được phép tham gia challenge."}, status=403)
            await db.execute("BEGIN IMMEDIATE")
            target = await db.execute_fetchall(
                "SELECT 1 FROM user_targets WHERE discord_id=? AND category_name=?",
                (user_id, category),
            )
            if not target:
                await db.rollback()
                return web.json_response({"error": "Bạn chưa thiết lập mục tiêu này"}, status=404)
            await db.execute(
                "INSERT OR REPLACE INTO daily_target_completion"
                "(discord_id, category_name, calendar_date, done, done_at) "
                "VALUES(?,?,?,?,CASE WHEN ?=1 THEN CURRENT_TIMESTAMP ELSE NULL END)",
                (user_id, category, today, 1 if done_value else 0, 1 if done_value else 0),
            )
            await evaluate_daily_completion(db, user_id, today)
            await refresh_user_streak(db, user_id, today_date)
            await db.commit()
        return web.json_response({"ok": True, "done": done_value, "data": await dashboard_data(user_id, bot=self.bot)})

    async def api_targets(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Dữ liệu không hợp lệ"}, status=400)
        if not isinstance(body, dict):
            return web.json_response({"error": "Dữ liệu không hợp lệ"}, status=400)

        updates: dict[str, str] = {}
        for cat in ("study", "gym", "meal", "drink", "sleep"):
            if cat not in body:
                continue
            val = str(body.get(cat) or "").strip()
            if len(val) > 40:
                return web.json_response({"error": f"Giá trị {cat} quá dài."}, status=400)
            if val and cat in ("study", "gym"):
                low = val.lower().replace(",", ".").strip()
                hm = re.fullmatch(r"(\d+)\s*(?:h|giờ|gio|tiếng|tieng)\s*(\d+)\s*(?:m|p|phút|phut)?", low)
                if hm:
                    total_min = int(hm.group(1)) * 60 + int(hm.group(2))
                    val = f"{total_min}m"
                else:
                    h_only = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:h|giờ|gio|tiếng|tieng)", low)
                    m_only = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:m|p|phút|phut)", low)
                    if h_only:
                        val = f"{h_only.group(1)}h"
                    elif m_only:
                        val = f"{m_only.group(1)}m"
                    elif re.fullmatch(r"\d+(?:\.\d+)?", low):
                        num = float(low)
                        val = f"{int(num) if num.is_integer() else num}{'h' if num <= 12 else 'm'}"
                if _target_seconds(val) <= 0:
                    return web.json_response(
                        {"error": f"Mục tiêu {cat.capitalize()} không hợp lệ (ví dụ: 1h, 90m, 1 giờ)."},
                        status=400,
                    )
            updates[cat] = val

        today_date = local_now().date()
        today = today_date.isoformat()
        mode = str(body.get("mode") or "repeat").strip().lower()
        target_date = today if mode == "today" else ""

        async with connection() as db:
            if not await is_user_allowed(db, user_id):
                return web.json_response({"error": "Bạn chưa được phép tham gia challenge."}, status=403)
            await db.execute("BEGIN IMMEDIATE")
            for cat, val in updates.items():
                if val:
                    await db.execute(
                        "INSERT INTO user_targets(discord_id, category_name, target_value, target_date) VALUES(?,?,?,?) "
                        "ON CONFLICT(discord_id, category_name) DO UPDATE SET "
                        "target_value=excluded.target_value, target_date=excluded.target_date, updated_at=CURRENT_TIMESTAMP",
                        (user_id, cat, val, target_date),
                    )
                    if cat in ("study", "gym"):
                        await db.execute(
                            "UPDATE voice_time_tracking SET target_seconds=? "
                            "WHERE discord_id=? AND category_name=? AND calendar_date=?",
                            (_target_seconds(val), user_id, cat, today),
                        )
                else:
                    await db.execute(
                        "DELETE FROM user_targets WHERE discord_id=? AND category_name=?",
                        (user_id, cat),
                    )
            await evaluate_daily_completion(db, user_id, today)
            await refresh_user_streak(db, user_id, today_date)
            await db.commit()
        return web.json_response({"ok": True, "data": await dashboard_data(user_id, bot=self.bot)})

    async def api_calendar_recurring(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        try:
            body = await request.json()
            title, reason = self._calendar_metadata(body)
            color = self._calendar_color(body)
        except (ValueError, web.HTTPBadRequest) as exc:
            return web.json_response({'error': str(exc)}, status=400)
        start = self._valid_time(body.get("start"))
        end = self._valid_time(body.get("end"))
        if not start or not end or start >= end:
            return web.json_response({"error": "Khung giờ không hợp lệ"}, status=400)
        is_public = 1 if body.get("isPublic", True) else 0
        async with connection() as db:
            await ensure_calendar_privacy_columns(db)
            await db.execute(
                "INSERT INTO user_busy_schedule"
                "(discord_id, start_time, end_time, title, reason, color, is_public, updated_at) "
                "VALUES(?,?,?,COALESCE(?,''),COALESCE(?,''),COALESCE(?,''),?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(discord_id) DO UPDATE SET start_time=excluded.start_time, end_time=excluded.end_time, "
                "title=COALESCE(?,user_busy_schedule.title), reason=COALESCE(?,user_busy_schedule.reason), color=COALESCE(?,user_busy_schedule.color), "
                "is_public=excluded.is_public, updated_at=CURRENT_TIMESTAMP",
                (user_id, start, end, title, reason, color, is_public, title, reason, color),
            )
            await db.commit()
        bump_calendar_version()
        return web.json_response({"ok": True, "data": await calendar_data(user_id)})

    async def api_calendar_override(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({"error": "Liên kết đã hết hạn"}, status=403)
        try:
            body = await request.json()
            title, reason = self._calendar_metadata(body)
            color = self._calendar_color(body)
        except (ValueError, web.HTTPBadRequest) as exc:
            return web.json_response({'error': str(exc)}, status=400)
        try:
            busy_date = date.fromisoformat(str(body.get("date", "")))
        except ValueError:
            return web.json_response({"error": "Ngày không hợp lệ"}, status=400)
        if not local_now().date() <= busy_date <= local_now().date() + timedelta(days=180):
            return web.json_response({"error": "Chỉ chỉnh từ hôm nay đến 180 ngày tới"}, status=400)
        whole_day = bool(body.get("wholeDay", False))
        free_day = bool(body.get("freeDay", False))
        if whole_day and free_day:
            return web.json_response({"error": "Hãy chọn bận hoặc rảnh cả ngày."}, status=400)
        start = None if free_day else "00:00" if whole_day else self._valid_time(body.get("start"))
        end = None if free_day else "23:59" if whole_day else self._valid_time(body.get("end"))
        if not (whole_day or free_day) and (not start or not end or start >= end):
            return web.json_response({"error": "Khung giờ không hợp lệ"}, status=400)
        is_public = 1 if body.get("isPublic", True) else 0
        async with connection() as db:
            await ensure_calendar_privacy_columns(db)
            await db.execute(
                "INSERT INTO busy_date_overrides"
                "(discord_id, busy_date, start_time, end_time, title, reason, color, is_public, updated_at) "
                "VALUES(?,?,?,?,COALESCE(?,''),COALESCE(?,''),COALESCE(?,''),?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(discord_id,busy_date) DO UPDATE SET start_time=excluded.start_time, end_time=excluded.end_time, "
                "title=COALESCE(?,busy_date_overrides.title), reason=COALESCE(?,busy_date_overrides.reason), color=COALESCE(?,busy_date_overrides.color), "
                "is_public=excluded.is_public, updated_at=CURRENT_TIMESTAMP",
                (user_id, busy_date.isoformat(), start, end, title, reason, color, is_public, title, reason, color),
            )
            await db.commit()
        bump_calendar_version()
        return web.json_response({"ok": True, "data": await calendar_data(user_id)})

    async def api_calendar_delete(self, request: web.Request):
        user_id = self._request_user(request)
        if not user_id:
            return web.json_response({'error': 'Liên kết đã hết hạn'}, status=403)
        try:
            body = await request.json()
            if not isinstance(body, dict) or body.get('scope') not in ('day', 'recurring'):
                raise ValueError('Hãy chọn xóa một ngày hoặc lịch lặp lại.')
            scope = body['scope']
            selected_day = date.fromisoformat(str(body.get('date', ''))) if scope == 'day' else None
            if selected_day and not 1900 <= selected_day.year <= 2100:
                raise ValueError('Ngày không hợp lệ.')
        except (ValueError, web.HTTPBadRequest) as exc:
            return web.json_response({'error': str(exc)}, status=400)
        async with connection() as db:
            await db.execute('BEGIN IMMEDIATE')
            if scope == 'recurring':
                cursor = await db.execute('DELETE FROM user_busy_schedule WHERE discord_id=?', (user_id,))
                removed = cursor.rowcount > 0
            else:
                day_key = selected_day.isoformat()
                recurring = await db.execute_fetchall('SELECT 1 FROM user_busy_schedule WHERE discord_id=?', (user_id,))
                cursor = await db.execute('DELETE FROM busy_date_overrides WHERE discord_id=? AND busy_date=?', (user_id, day_key))
                removed = cursor.rowcount > 0 or bool(recurring)
                if recurring:
                    # Suppress this day; deleting an override alone would reveal the repeating slot.
                    await db.execute(
                        'INSERT INTO busy_date_overrides(discord_id,busy_date,start_time,end_time) VALUES(?,?,NULL,NULL)',
                        (user_id, day_key),
                    )
            if not removed:
                return web.json_response({'error': 'Không tìm thấy lịch của bạn để xóa.'}, status=404)
            await db.commit()
        bump_calendar_version()
        return web.json_response({'ok': True, 'data': await calendar_data(user_id)})

    async def _render_private(self, request: web.Request, template_name: str, data_loader=None):
        token = request.query.get("token", "")
        user_id = self._request_user(request)
        if not user_id:
            return web.Response(text="Liên kết đã hết hạn. Hãy dùng /db để lấy liên kết mới.", status=403)
        data = await data_loader(user_id) if data_loader else {"today": local_now().date().isoformat()}
        encoded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        html, _ = _read_cached_text(WEB_DIR / template_name)
        if template_name == 'calendar.html':
            cal_import, _ = _read_cached_text(WEB_DIR / 'calendar_import.html')
            html = html.replace('__CALENDAR_IMPORT__', cal_import)
        active = ' class="active" aria-current="page"'
        links = ''.join(
            f'<a{active if template_name == fname else ""} href="/{route}?token=__TOKEN__">{label}</a>'
            for route, fname, label in (
                ('note', 'note.html', 'Note'),
                ('battle-gym', 'battle-gym.html', 'Gacha'),
                ('study', 'study.html', 'Study'),
                ('notepad', 'notepad_page.html', 'Notepad'),
                ('translate', 'translate.html', 'Translate'),
            )
        )
        html = re.sub(r'(<a\b[^>]*href="/guide\?token=__TOKEN__"[^>]*>)', lambda m: links+m[0], html, count=1)
        if not token:
            html = html.replace('</head>','<meta name="xyallia-session" content="active"></head>',1)
        user_ident = await resolve_user_identity(self.bot, user_id)
        user_meta = (
            json.dumps(user_ident, ensure_ascii=False)
            .replace("&", "&amp;")
            .replace('"', "&quot;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        html = html.replace('</head>', f'<meta name="xyallia-user" content="{user_meta}"></head>', 1)
        html = html.replace("__TOKEN__", quote(token)).replace("__DASHBOARD_DATA__", encoded)
        return web.Response(text=html, content_type="text/html", headers={
            'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff',
        })

    @staticmethod
    async def _prune_old_demo_users(db, keep_limit: int = 40) -> None:
        rows = await db.execute_fetchall(
            "SELECT discord_id FROM users WHERE discord_id LIKE '900000%' ORDER BY rowid DESC"
        )
        stale_ids = [str(r["discord_id"]) for r in rows[keep_limit:]]
        if not stale_ids:
            return
        existing_rows = await db.execute_fetchall("SELECT name FROM sqlite_master WHERE type='table'")
        existing = {str(r["name"]) for r in existing_rows}
        per_user_tables = (
            "user_targets", "daily_target_completion", "daily_completion",
            "voice_time_tracking", "user_busy_schedule", "busy_date_overrides",
            "imported_busy_events", "schedule_reminders_sent",
            "user_notifications", "user_notification_state", "user_notification_dismissed",
            "nutrition_entries", "intake_ai_usage", "gym_evidence",
            "saved_meal_plans", "meal_profiles", "daily_meal_plans", "meal_drafts",
            "note_tasks", "note_preferences", "note_docs",
            "note_task_images", "note_task_extra", "note_task_details",
            "study_web_sessions", "dashboard_web_sessions",
            "user_media_history", "user_voice_settings", "ai_user_quota",
            "users",
        )
        placeholders = ",".join("?" for _ in stale_ids)
        for table in per_user_tables:
            if table in existing:
                await db.execute(f"DELETE FROM {table} WHERE discord_id IN ({placeholders})", stale_ids)

    @classmethod
    async def _prune_old_demo_users_bg(cls, keep_limit: int = 40) -> None:
        try:
            async with connection() as db:
                await cls._prune_old_demo_users(db, keep_limit=keep_limit)
                await db.commit()
        except Exception:
            pass

    async def handle_demo(self, request: web.Request):
        today = local_now().date()
        joined = (today - timedelta(days=6)).isoformat()
        demo_uid = f"900000{secrets.randbelow(10**12):012d}"
        targets_seed = (("study", "2h"), ("gym", "45m"), ("meal", "3 bữa"), ("drink", "2L"), ("sleep", "8h"))
        voice_rows: list[tuple[Any, ...]] = []
        daily_rows: list[tuple[Any, ...]] = []
        target_done_rows: list[tuple[Any, ...]] = []
        for offset, study_sec, gym_sec in ((5, 6400, 2700), (4, 7200, 2700), (3, 5400, 1800), (2, 7500, 2800), (1, 7200, 2700), (0, 3900, 1500)):
            d_str = (today - timedelta(days=offset)).isoformat()
            voice_rows.append((demo_uid, "study", d_str, study_sec, 7200))
            voice_rows.append((demo_uid, "gym", d_str, gym_sec, 2700))
            if offset > 0:
                daily_rows.append((demo_uid, d_str))
                for cat in ("study", "gym", "meal", "drink", "sleep"):
                    target_done_rows.append((demo_uid, cat, d_str))

        async with connection() as db:
            await db.execute(
                "INSERT OR IGNORE INTO users(discord_id, username, current_streak, max_streak, streak_freeze_available, is_active, joined_at) "
                "VALUES(?,?,?,?,?,0,?)",
                (demo_uid, "Demo Guest", 5, 12, 1, joined),
            )
            await db.execute(
                "INSERT OR IGNORE INTO user_targets(discord_id, category_name, target_value, target_date) VALUES "
                + ",".join("(?,?,?,'')" for _ in targets_seed),
                [x for cat, val in targets_seed for x in (demo_uid, cat, val)],
            )
            await db.execute(
                "INSERT OR IGNORE INTO voice_time_tracking(discord_id, category_name, calendar_date, seconds_spent, target_seconds) VALUES "
                + ",".join("(?,?,?,?,?)" for _ in voice_rows),
                [x for row in voice_rows for x in row],
            )
            await db.execute(
                "INSERT OR IGNORE INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES "
                + ",".join("(?,?,1)" for _ in daily_rows),
                [x for row in daily_rows for x in row],
            )
            await db.execute(
                "INSERT OR IGNORE INTO daily_target_completion(discord_id, category_name, calendar_date, done) VALUES "
                + ",".join("(?,?,?,1)" for _ in target_done_rows),
                [x for row in target_done_rows for x in row],
            )
            await db.commit()
        asyncio.create_task(self._prune_old_demo_users_bg(keep_limit=40))
        tok = create_token(int(demo_uid), lifetime=3600)
        raise web.HTTPSeeOther(
            f"/dashboard?token={quote(tok)}",
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )

    async def _async_page_view(self, user_id: int, selected: str = "dashboard") -> discord.ui.View:
        return await async_create_page_view(user_id, only="dashboard")

    @commands.hybrid_command(name="db", description="Mở dashboard cá nhân")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def db(self, ctx: commands.Context):
        if ctx.interaction and not ctx.interaction.response.is_done():
            await ctx.defer(ephemeral=True)
        async with connection() as db:
            await db.execute(
                "INSERT INTO users(discord_id, username, joined_at) VALUES(?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(discord_id) DO UPDATE SET username=excluded.username",
                (str(ctx.author.id), ctx.author.name),
            )
            await db.commit()
        await ctx.reply(
            "Không gian web cá nhân. Mở liên kết trong 15 phút; phiên trên trình duyệt tự gia hạn 30 ngày. Chỉ dùng trên thiết bị tin cậy.",
            view=await self._async_page_view(ctx.author.id),
            ephemeral=True,
        )

    @commands.hybrid_command(name="guide", description="Xem hướng dẫn sử dụng bot")
    async def guide(self, ctx: commands.Context):
        embed = discord.Embed(
            title="HƯỚNG DẪN SỬ DỤNG OWL",
            color=discord.Colour(0x2B2D31),
        )
        embed.add_field(
            name="Lệnh chính trên Discord",
            value=(
                "- `/db` — Mở không gian web cá nhân (Dashboard, Streak, Calendar, Ghi nhận, Thực đơn, Note, Study With Me).\n"
                "- `/done` — Hiện 3 nút điều khiển phòng học/tập (Xem thời gian, Tính giờ Study, Tính giờ Gym).\n"
                "- `/streak` — Xem số ngày streak hiện tại và kỷ lục cá nhân.\n"
                "- `/calendar` — Xem lịch bận theo tháng trực tiếp trên Discord.\n"
                "- `/stats` — Xem thẻ tiến độ và biểu đồ hoạt động cá nhân.\n"
                "- `/freeze` — Dùng 1 lượt đóng băng để bảo vệ chuỗi streak.\n"
                "- `/music` — Tìm bài hát, tra lời (LRCLIB), nhận diện tệp mp3/mp4/ogg và đề xuất nhạc theo tâm trạng."
            ),
            inline=False,
        )
        embed.add_field(
            name="Phòng Voice & Web Study",
            value=(
                "- Vào kênh `Creator Channel` để tạo phòng riêng; dùng 3 nút trong phòng hoặc lệnh `/done` để xem thời gian và đổi giữa Study / Gym.\n"
                "- Mở mục **Study** trong `/db` để dùng nhạc nền, âm thanh môi trường, bộ đếm Pomodoro và Ghi chú.\n"
                "- Thời hạn chốt ngày là **23:00** mỗi tối; rời phòng hoặc tắt tiếng (self-deaf) sẽ tạm dừng tính giờ."
            ),
            inline=False,
        )
        await ctx.reply(embed=embed, ephemeral=True)

    @commands.hybrid_command(name="streak", description="Xem chuỗi streak cá nhân")
    async def streak(self, ctx: commands.Context):
        if ctx.interaction and not ctx.interaction.response.is_done():
            await ctx.defer(ephemeral=True)
        uid = str(ctx.author.id)
        async with connection() as db:
            await db.execute(
                "INSERT OR IGNORE INTO users(discord_id, username, joined_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                (uid, ctx.author.name),
            )
            await db.commit()
            u_rows = await db.execute_fetchall(
                "SELECT current_streak, max_streak, streak_freeze_available FROM users WHERE discord_id=?",
                (uid,),
            )
            total_rows = await db.execute_fetchall(
                "SELECT COUNT(*) AS cnt FROM daily_completion WHERE discord_id=? AND all_tasks_done=1",
                (uid,),
            )
        u = dict(u_rows[0]) if u_rows else {}
        curr = int(u.get("current_streak") or 0)
        best = int(u.get("max_streak") or 0)
        freezes = int(u.get("streak_freeze_available") or 0)
        total_done = int(total_rows[0]["cnt"]) if total_rows else 0

        text = (
            f"**Streak của {ctx.author.display_name}**\n"
            f"- Chuỗi hiện tại: **{curr} ngày**\n"
            f"- Kỷ lục cao nhất: **{best} ngày**\n"
            f"- Tổng số ngày hoàn thành: **{total_done} ngày**\n"
            f"- Lượt đóng băng còn lại: **{freezes}**"
        )
        await ctx.reply(text, ephemeral=True)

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
        await ctx.reply(embed=embed, file=file, view=await self._async_page_view(ctx.author.id, "calendar"), ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Dashboard(bot))
