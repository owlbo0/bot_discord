"""High-signal user completion notifications (daily goals, streak, Pomodoro, newly completed Note tasks)
with per-item dismiss (x) and clear-all support.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from aiohttp import web

from config import local_now, settings
from db.database import connection

logger = logging.getLogger(__name__)

_SCHEMA_READY_DB = ""
MAX_VISIBLE_NOTIFICATIONS = 10
LOOKBACK_DAYS = 3

CATEGORY_LABELS = {
    "study": "Study",
    "gym": "Gym",
    "read": "Đọc sách",
    "podcast": "Podcast",
    "sleep": "Ngủ sớm",
    "meditate": "Thiền",
    "water": "Uống nước",
}


async def _ensure_schema() -> None:
    global _SCHEMA_READY_DB
    import db.database as _db_mod

    cur_db = str(getattr(_db_mod, "DB_PATH", ""))
    if _SCHEMA_READY_DB == cur_db:
        return
    async with connection() as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'done',
                title TEXT NOT NULL,
                subtitle TEXT NOT NULL DEFAULT '',
                badge TEXT NOT NULL DEFAULT 'Đã xong',
                created_at INTEGER NOT NULL
            )
            """
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_user_notifications_uid ON user_notifications(discord_id, created_at DESC)"
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_notification_state (
                discord_id TEXT PRIMARY KEY,
                last_read_at INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_notification_dismissed (
                discord_id TEXT NOT NULL,
                notif_id TEXT NOT NULL,
                dismissed_at INTEGER NOT NULL,
                PRIMARY KEY (discord_id, notif_id)
            )
            """
        )
        await db.commit()
    _SCHEMA_READY_DB = cur_db


def _parse_ts(raw: Any, fallback_date: str = "") -> int:
    if isinstance(raw, (int, float)) and raw > 0:
        return int(raw)
    text = str(raw or "").strip()
    if text:
        try:
            iso = text.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                # SQLite CURRENT_TIMESTAMP is UTC
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            pass
    if fallback_date:
        try:
            d = datetime.fromisoformat(str(fallback_date)[:10])
            today = local_now().date()
            if d.date() >= today:
                today_start = local_now().replace(hour=0, minute=0, second=0, microsecond=0)
                return int(today_start.timestamp())
            d = d.replace(hour=23, minute=59, second=0, tzinfo=settings.timezone)
            return int(d.timestamp())
        except ValueError:
            pass
    today_start = local_now().replace(hour=0, minute=0, second=0, microsecond=0)
    return int(today_start.timestamp())


def _format_local_time(ts: int) -> str:
    try:
        dt = datetime.fromtimestamp(ts, settings.timezone)
        now = local_now()
        if dt.date() == now.date():
            return f"Hôm nay, {dt.strftime('%H:%M')}"
        if (now.date() - dt.date()).days == 1:
            return f"Hôm qua, {dt.strftime('%H:%M')}"
        return dt.strftime("%d/%m/%Y · %H:%M")
    except Exception:
        return ""


async def _safe_fetchall(db, sql: str, params: tuple[Any, ...]) -> list[Any]:
    try:
        return list(await db.execute_fetchall(sql, params))
    except Exception:
        return []


async def collect_user_notifications(discord_id: str, limit: int = MAX_VISIBLE_NOTIFICATIONS) -> dict[str, Any]:
    await _ensure_schema()
    uid = str(discord_id)
    now_local = local_now()
    cutoff_date = (now_local.date() - timedelta(days=LOOKBACK_DAYS - 1)).isoformat()
    cutoff_ts = int(
        (now_local - timedelta(days=LOOKBACK_DAYS)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    )
    items: list[dict[str, Any]] = []

    async with connection() as db:
        state_rows = await _safe_fetchall(
            db,
            "SELECT last_read_at FROM user_notification_state WHERE discord_id=?",
            (uid,),
        )
        last_read_at = int(state_rows[0]["last_read_at"]) if state_rows else 0

        dismissed_rows = await _safe_fetchall(
            db,
            "SELECT notif_id FROM user_notification_dismissed WHERE discord_id=?",
            (uid,),
        )
        dismissed_ids = {str(r["notif_id"]) for r in dismissed_rows}

        # 1. Explicit intentional completion events (Pomodoro focus done, newly ticked Note task)
        custom_rows = await _safe_fetchall(
            db,
            "SELECT id, kind, title, subtitle, badge, created_at "
            "FROM user_notifications WHERE discord_id=? AND created_at>=? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (uid, cutoff_ts, limit * 2),
        )
        for r in custom_rows:
            nid = f"custom:{r['id']}"
            if nid in dismissed_ids:
                continue
            items.append({
                "id": nid,
                "kind": str(r["kind"] or "done"),
                "title": str(r["title"] or "").strip(),
                "subtitle": str(r["subtitle"] or "").strip(),
                "badge": str(r["badge"] or "Đã xong"),
                "ts": int(r["created_at"] or 0),
            })

        # 2. Completed daily targets (Study / Gym / Read / ...) within last 3 days
        target_rows = await _safe_fetchall(
            db,
            "SELECT id, category_name, calendar_date, done_at "
            "FROM daily_target_completion WHERE discord_id=? AND done=1 AND calendar_date>=? "
            "ORDER BY calendar_date DESC, id DESC LIMIT ?",
            (uid, cutoff_date, limit * 2),
        )
        for r in target_rows:
            nid = f"target:{r['id']}"
            if nid in dismissed_ids:
                continue
            cat = str(r["category_name"] or "").strip().lower()
            label = CATEGORY_LABELS.get(cat, cat.capitalize() or "Mục tiêu")
            ts = _parse_ts(r["done_at"], str(r["calendar_date"] or ""))
            items.append({
                "id": nid,
                "kind": "goal",
                "title": f"Hoàn thành mục tiêu {label}",
                "subtitle": f"Ngày {r['calendar_date']}",
                "badge": "Mục tiêu",
                "ts": ts,
            })

        # 3. Full day completion / streak milestone within last 3 days
        day_rows = await _safe_fetchall(
            db,
            "SELECT id, calendar_date FROM daily_completion "
            "WHERE discord_id=? AND all_tasks_done=1 AND calendar_date>=? "
            "ORDER BY calendar_date DESC, id DESC LIMIT ?",
            (uid, cutoff_date, limit),
        )
        for r in day_rows:
            nid = f"day:{r['id']}"
            if nid in dismissed_ids:
                continue
            ts = _parse_ts("", str(r["calendar_date"] or ""))
            items.append({
                "id": nid,
                "kind": "streak",
                "title": "Chốt trọn 100% mục tiêu trong ngày",
                "subtitle": f"Đã cộng chuỗi streak · {r['calendar_date']}",
                "badge": "Streak",
                "ts": ts,
            })

    items.sort(key=lambda x: x["ts"], reverse=True)
    trimmed = items[:limit]
    today_str = now_local.date().isoformat()
    unread = 0
    for it in trimmed:
        is_unread = it["ts"] > last_read_at
        if is_unread:
            unread += 1
        it["unread"] = is_unread
        it["timeLabel"] = _format_local_time(it["ts"])
        try:
            it["isToday"] = datetime.fromtimestamp(it["ts"], settings.timezone).date().isoformat() == today_str
        except Exception:
            it["isToday"] = False

    return {
        "items": trimmed,
        "unreadCount": unread,
        "lastReadAt": last_read_at,
    }


async def add_user_notification(
    discord_id: str,
    *,
    title: str,
    subtitle: str = "",
    kind: str = "done",
    badge: str = "Đã xong",
) -> dict[str, Any]:
    await _ensure_schema()
    clean_title = " ".join(str(title or "").split())[:120]
    if not clean_title:
        raise ValueError("Thiếu tiêu đề thông báo.")
    clean_sub = " ".join(str(subtitle or "").split())[:180]
    clean_kind = str(kind or "done").strip().lower()[:24]
    if clean_kind not in ("done", "goal", "streak", "note", "study", "pomo", "record"):
        clean_kind = "done"
    clean_badge = " ".join(str(badge or "Đã xong").split())[:24] or "Đã xong"
    now_ts = int(time.time())

    async with connection() as db:
        cur = await db.execute(
            "INSERT INTO user_notifications(discord_id, kind, title, subtitle, badge, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (str(discord_id), clean_kind, clean_title, clean_sub, clean_badge, now_ts),
        )
        new_id = cur.lastrowid
        await db.commit()

    return {
        "id": f"custom:{new_id}",
        "kind": clean_kind,
        "title": clean_title,
        "subtitle": clean_sub,
        "badge": clean_badge,
        "ts": now_ts,
        "unread": True,
        "isToday": True,
        "timeLabel": _format_local_time(now_ts),
    }


async def mark_all_read(discord_id: str, read_ts: int | None = None) -> int:
    await _ensure_schema()
    ts = int(read_ts if read_ts is not None else time.time())
    async with connection() as db:
        await db.execute(
            "INSERT INTO user_notification_state(discord_id, last_read_at) VALUES(?, ?) "
            "ON CONFLICT(discord_id) DO UPDATE SET last_read_at=MAX(last_read_at, excluded.last_read_at)",
            (str(discord_id), ts),
        )
        await db.commit()
    return ts


async def dismiss_notification(discord_id: str, notif_id: str) -> bool:
    await _ensure_schema()
    uid = str(discord_id)
    nid = str(notif_id or "").strip()[:80]
    if not nid:
        return False
    now_ts = int(time.time())
    async with connection() as db:
        if nid.startswith("custom:"):
            raw_id = nid.split(":", 1)[1]
            if raw_id.isdigit():
                await db.execute(
                    "DELETE FROM user_notifications WHERE id=? AND discord_id=?",
                    (int(raw_id), uid),
                )
        await db.execute(
            "INSERT OR REPLACE INTO user_notification_dismissed(discord_id, notif_id, dismissed_at) "
            "VALUES(?, ?, ?)",
            (uid, nid, now_ts),
        )
        await db.commit()
    return True


async def clear_all_notifications(discord_id: str) -> int:
    await _ensure_schema()
    uid = str(discord_id)
    current = await collect_user_notifications(uid, limit=100)
    now_ts = int(time.time())
    async with connection() as db:
        await db.execute("DELETE FROM user_notifications WHERE discord_id=?", (uid,))
        derived_ids = [
            (uid, str(it["id"]), now_ts)
            for it in current["items"]
            if not str(it["id"]).startswith("custom:")
        ]
        if derived_ids:
            await db.executemany(
                "INSERT OR REPLACE INTO user_notification_dismissed(discord_id, notif_id, dismissed_at) "
                "VALUES(?, ?, ?)",
                derived_ids,
            )
        await db.execute(
            "INSERT INTO user_notification_state(discord_id, last_read_at) VALUES(?, ?) "
            "ON CONFLICT(discord_id) DO UPDATE SET last_read_at=MAX(last_read_at, excluded.last_read_at)",
            (uid, now_ts),
        )
        await db.commit()
    return len(current["items"])


def install_notifications(app: web.Application, dashboard) -> None:
    async def api_get(request: web.Request):
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Phiên đã hết hạn."}, status=403)
        data = await collect_user_notifications(uid)
        return web.json_response(data, headers={"Cache-Control": "no-store"})

    async def api_post(request: web.Request):
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Phiên đã hết hạn."}, status=403)
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("Dữ liệu không hợp lệ.")
            item = await add_user_notification(
                uid,
                title=str(body.get("title") or ""),
                subtitle=str(body.get("subtitle") or ""),
                kind=str(body.get("kind") or "done"),
                badge=str(body.get("badge") or "Đã xong"),
            )
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        return web.json_response({"item": item}, headers={"Cache-Control": "no-store"})

    async def api_read(request: web.Request):
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Phiên đã hết hạn."}, status=403)
        ts = await mark_all_read(uid)
        return web.json_response({"ok": True, "lastReadAt": ts}, headers={"Cache-Control": "no-store"})

    async def api_dismiss(request: web.Request):
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Phiên đã hết hạn."}, status=403)
        try:
            body = await request.json()
            notif_id = str(body.get("id") or "") if isinstance(body, dict) else ""
        except Exception:
            notif_id = ""
        if not notif_id:
            return web.json_response({"error": "Thiếu mã thông báo."}, status=400)
        await dismiss_notification(uid, notif_id)
        return web.json_response({"ok": True}, headers={"Cache-Control": "no-store"})

    async def api_clear(request: web.Request):
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Phiên đã hết hạn."}, status=403)
        removed = await clear_all_notifications(uid)
        return web.json_response({"ok": True, "removed": removed}, headers={"Cache-Control": "no-store"})

    app.router.add_get("/api/notifications", api_get)
    app.router.add_post("/api/notifications", api_post)
    app.router.add_post("/api/notifications/read", api_read)
    app.router.add_post("/api/notifications/dismiss", api_dismiss)
    app.router.add_post("/api/notifications/clear", api_clear)
