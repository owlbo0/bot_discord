"""Study room live presence (Web heartbeat + Discord Voice) and recent study sessions."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from aiohttp import web

from db.database import connection

_ACTIVE_WEB_PRESENCE: dict[str, dict[str, Any]] = {}
_ONLINE_TTL_SEC = 45
_SESSION_MERGE_GAP_SEC = 30 * 60
_SCHEMA_READY_DB = ""
_IDENT_DB_CACHE: dict[tuple[str, str], tuple[str, float]] = {}
_IDENT_CACHE_TTL_SEC = 60.0


async def _ensure_schema() -> None:
    global _SCHEMA_READY_DB
    import db.database as _db_mod
    cur_db = str(getattr(_db_mod, "DB_PATH", ""))
    if _SCHEMA_READY_DB == cur_db:
        return
    async with connection() as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS study_web_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id TEXT NOT NULL,
                started_at INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                duration_sec INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_study_web_sessions_last ON study_web_sessions(last_seen DESC)"
        )
        await db.commit()
    _SCHEMA_READY_DB = cur_db


def _bot_member_profile(bot, discord_id: str) -> dict[str, str]:
    try:
        uid_int = int(discord_id)
    except (TypeError, ValueError):
        return {"username": str(discord_id), "displayName": str(discord_id), "avatarUrl": ""}

    for guild in getattr(bot, "guilds", []) or []:
        member = guild.get_member(uid_int)
        if member is not None:
            avatar = ""
            try:
                avatar = str(member.display_avatar.replace(size=64).url)
            except Exception:
                try:
                    avatar = str(member.display_avatar.url)
                except Exception:
                    avatar = ""
            uname = getattr(member, "name", "") or str(discord_id)
            dname = getattr(member, "display_name", "") or uname
            return {"username": uname, "displayName": dname, "avatarUrl": avatar}

    user_obj = bot.get_user(uid_int) if hasattr(bot, "get_user") else None
    if user_obj is not None:
        avatar = ""
        try:
            avatar = str(user_obj.display_avatar.replace(size=64).url)
        except Exception:
            pass
        uname = getattr(user_obj, "name", "") or str(discord_id)
        dname = getattr(user_obj, "display_name", "") or uname
        return {"username": uname, "displayName": dname, "avatarUrl": avatar}

    return {"username": "", "displayName": "", "avatarUrl": ""}


async def resolve_user_identity(bot, discord_id: str, allow_placeholder: bool = True) -> dict[str, str] | None:
    uid = str(discord_id)
    prof = _bot_member_profile(bot, uid)
    if not prof["username"]:
        import db.database as _db_mod
        cache_key = (str(getattr(_db_mod, "DB_PATH", "")), uid)
        now_mono = time.monotonic()
        cached = _IDENT_DB_CACHE.get(cache_key)
        if cached and cached[1] > now_mono:
            if cached[0]:
                prof["username"] = cached[0]
                prof["displayName"] = cached[0]
        else:
            uname = ""
            async with connection() as db:
                rows = await db.execute_fetchall(
                    "SELECT username FROM users WHERE discord_id=?",
                    (uid,),
                )
                if rows and rows[0]["username"]:
                    raw = str(rows[0]["username"]).strip()
                    if raw and not raw.startswith("user_"):
                        uname = raw
            if len(_IDENT_DB_CACHE) > 512:
                _IDENT_DB_CACHE.clear()
            _IDENT_DB_CACHE[cache_key] = (uname, now_mono + _IDENT_CACHE_TTL_SEC)
            if uname:
                prof["username"] = uname
                prof["displayName"] = uname
    if not prof["username"]:
        if not allow_placeholder:
            return None
        prof["username"] = f"user_{uid[-4:]}"
        prof["displayName"] = prof["username"]
    return {
        "id": uid,
        "username": prof["username"],
        "displayName": prof["displayName"] or prof["username"],
        "avatarUrl": prof["avatarUrl"],
    }


def _parse_ts(val: Any) -> int:
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val or "").strip()
    if not s:
        return 0
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            dt = datetime.strptime(s[:26], fmt).replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return int(dt.timestamp())
    except ValueError:
        return 0


def _collect_discord_voice_online(bot, now: int) -> dict[str, dict[str, Any]]:
    online: dict[str, dict[str, Any]] = {}
    for guild in getattr(bot, "guilds", []) or []:
        for channel in getattr(guild, "voice_channels", []) or []:
            for member in getattr(channel, "members", []) or []:
                if getattr(member, "bot", False):
                    continue
                uid = str(member.id)
                avatar = ""
                try:
                    avatar = str(member.display_avatar.replace(size=64).url)
                except Exception:
                    pass
                online[uid] = {
                    "discordId": uid,
                    "username": getattr(member, "name", uid),
                    "displayName": getattr(member, "display_name", getattr(member, "name", uid)),
                    "avatarUrl": avatar,
                    "source": f"Voice · {getattr(channel, 'name', 'Study')}",
                    "startedAt": now,
                    "elapsedMin": 1,
                }
    return online


async def get_study_community(bot, viewer_id: str) -> dict[str, Any]:
    await _ensure_schema()
    now = int(time.time())

    # Prune stale web presence
    stale = [k for k, v in _ACTIVE_WEB_PRESENCE.items() if now - int(v.get("last_seen", 0)) > _ONLINE_TTL_SEC]
    for k in stale:
        _ACTIVE_WEB_PRESENCE.pop(k, None)

    online_map = _collect_discord_voice_online(bot, now)

    for uid, entry in list(_ACTIVE_WEB_PRESENCE.items()):
        started = int(entry.get("started_at", now))
        tracked_sec = int(entry.get("duration_sec", max(0, now - started)))
        elapsed_min = max(1, tracked_sec // 60)
        if uid in online_map:
            online_map[uid]["source"] = "Web + " + online_map[uid]["source"]
            online_map[uid]["elapsedMin"] = max(online_map[uid]["elapsedMin"], elapsed_min)
        else:
            ident = await resolve_user_identity(bot, uid, allow_placeholder=False)
            if not ident:
                continue
            online_map[uid] = {
                "discordId": uid,
                "username": ident["username"],
                "displayName": ident["displayName"],
                "avatarUrl": ident["avatarUrl"],
                "source": "Study Web",
                "startedAt": started,
                "elapsedMin": elapsed_min,
            }

    online_list = sorted(
        online_map.values(),
        key=lambda item: (0 if item["discordId"] == str(viewer_id) else 1, -item["elapsedMin"], item["username"].lower()),
    )

    # Recent sessions: combine study_web_sessions + voice_sessions
    recent_raw: list[dict[str, Any]] = []
    async with connection() as db:
        web_rows = await db.execute_fetchall(
            """
            SELECT discord_id, started_at, last_seen, duration_sec
            FROM study_web_sessions
            WHERE duration_sec >= 60
            ORDER BY last_seen DESC
            LIMIT 100
            """
        )
        for r in web_rows:
            last_seen = int(r["last_seen"] or 0)
            # Skip currently active live session (already shown in "Đang học chung")
            if now - last_seen <= _ONLINE_TTL_SEC:
                continue
            dur_min = max(1, int(round(int(r["duration_sec"] or 0) / 60)))
            recent_raw.append(
                {
                    "discordId": str(r["discord_id"]),
                    "durationMin": dur_min,
                    "endedAt": last_seen,
                    "agoSec": max(0, now - last_seen),
                    "source": "Study Web",
                }
            )

        voice_rows = await db.execute_fetchall(
            """
            SELECT vs.discord_id, vs.session_date, vs.last_active_at, vt.seconds_spent
            FROM voice_sessions vs
            JOIN voice_time_tracking vt
              ON vt.discord_id = vs.discord_id
             AND vt.category_name = vs.category_name
             AND vt.calendar_date = vs.session_date
            WHERE vs.category_name = 'study'
              AND vt.seconds_spent >= 60
            ORDER BY COALESCE(vs.last_active_at, vs.started_at) DESC
            LIMIT 100
            """
        )
        for r in voice_rows:
            en = _parse_ts(r["last_active_at"])
            if en <= 0:
                continue
            dur_sec = max(60, int(r["seconds_spent"] or 0))
            recent_raw.append(
                {
                    "discordId": str(r["discord_id"]),
                    "durationMin": max(1, int(round(dur_sec / 60))),
                    "endedAt": en,
                    "agoSec": max(0, now - en),
                    "source": "Discord Voice",
                }
            )

    recent_raw.sort(key=lambda x: x["endedAt"], reverse=True)

    # Deduplicate to 1 latest completed session per member and skip unknown/placeholder users
    seen_users: set[str] = set()
    recent_list: list[dict[str, Any]] = []
    profile_cache: dict[str, dict[str, str] | None] = {}

    for item in recent_raw:
        uid = item["discordId"]
        if uid in seen_users:
            continue
        if uid not in profile_cache:
            profile_cache[uid] = await resolve_user_identity(bot, uid, allow_placeholder=False)
        ident = profile_cache[uid]
        if not ident:
            continue
        seen_users.add(uid)
        recent_list.append(
            {
                "discordId": uid,
                "username": ident["username"],
                "displayName": ident["displayName"],
                "avatarUrl": ident["avatarUrl"],
                "durationMin": item["durationMin"],
                "agoSec": item["agoSec"],
                "source": item["source"],
            }
        )
        if len(recent_list) >= 120:
            break

    return {
        "online": online_list,
        "recent": recent_list,
        "serverTime": now,
    }


async def record_web_heartbeat(uid: str, scene_id: str = "") -> None:
    await _ensure_schema()
    now = int(time.time())
    dur = 0
    started_at = now

    async with connection() as db:
        rows = await db.execute_fetchall(
            "SELECT id, started_at, last_seen, duration_sec FROM study_web_sessions WHERE discord_id=? ORDER BY last_seen DESC LIMIT 1",
            (uid,),
        )
        if rows and now - int(rows[0]["last_seen"] or 0) <= _SESSION_MERGE_GAP_SEC:
            row_id = int(rows[0]["id"])
            started_at = int(rows[0]["started_at"] or now)
            prev_last = int(rows[0]["last_seen"] or now)
            prev_dur = int(rows[0]["duration_sec"] or 0)
            # Only accumulate real active heartbeat delta (never idle/closed-tab gap)
            delta = max(0, min(now - prev_last, _ONLINE_TTL_SEC))
            dur = prev_dur + delta
            await db.execute(
                "UPDATE study_web_sessions SET last_seen=?, duration_sec=? WHERE id=?",
                (now, dur, row_id),
            )
        else:
            await db.execute(
                "INSERT INTO study_web_sessions(discord_id, started_at, last_seen, duration_sec) VALUES(?,?,?,0)",
                (uid, now, now),
            )
        await db.commit()

    _ACTIVE_WEB_PRESENCE[uid] = {
        "started_at": started_at,
        "last_seen": now,
        "duration_sec": dur,
        "scene_id": scene_id,
    }


def install_study_presence(app: web.Application, dashboard) -> None:
    async def handle_heartbeat(request: web.Request) -> web.Response:
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Unauthorized"}, status=403)
        scene_id = ""
        try:
            body = await request.json()
            if isinstance(body, dict):
                scene_id = str(body.get("sceneId") or "")[:64]
        except Exception:
            pass
        await record_web_heartbeat(str(uid), scene_id)
        data = await get_study_community(dashboard.bot, str(uid))
        return web.json_response({"ok": True, **data}, headers={"Cache-Control": "no-store"})

    async def handle_community(request: web.Request) -> web.Response:
        uid = dashboard._request_user(request)
        if not uid:
            return web.json_response({"error": "Unauthorized"}, status=403)
        data = await get_study_community(dashboard.bot, str(uid))
        return web.json_response({"ok": True, **data}, headers={"Cache-Control": "no-store"})

    app.router.add_post("/api/study/heartbeat", handle_heartbeat)
    app.router.add_get("/api/study/community", handle_community)
