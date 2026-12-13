"""SQLite helpers with schema supporting 5 core categories, custom targets, mascot URLs, and voice time tracking."""
from pathlib import Path
from contextlib import asynccontextmanager
import os
import aiosqlite
import re
import unicodedata
from urllib.parse import unquote
from db.growth_schema import GROWTH_SCHEMA
from db.turso_driver import TursoConnection, normalize_turso_url

_env_db_path = os.getenv("DB_PATH", "").strip()
DB_PATH = Path(_env_db_path).expanduser() if _env_db_path else (Path(__file__).resolve().parents[1] / "db.sqlite")
_TURSO_LOGGED = False


def turso_config() -> tuple[str, str]:
    """Return normalized (database_url, auth_token) when Turso Cloud is configured."""
    url = normalize_turso_url(os.getenv("TURSO_DATABASE_URL", ""))
    token = os.getenv("TURSO_AUTH_TOKEN", "").strip()
    if url and token:
        return url, token
    return "", ""

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    discord_id TEXT PRIMARY KEY,
    username TEXT,
    current_streak INTEGER DEFAULT 0,
    max_streak INTEGER DEFAULT 0,
    streak_freeze_available INTEGER DEFAULT 0,
    mascot_url TEXT,
    is_active BOOLEAN DEFAULT 0,
    joined_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    emoji TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_targets (
    discord_id TEXT NOT NULL,
    category_name TEXT NOT NULL,
    target_value TEXT NOT NULL,
    target_date TEXT DEFAULT '',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (discord_id, category_name)
);

CREATE TABLE IF NOT EXISTS daily_target_completion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    category_name TEXT NOT NULL,
    calendar_date DATE NOT NULL,
    done BOOLEAN DEFAULT 0,
    done_at TIMESTAMP,
    UNIQUE(discord_id, category_name, calendar_date)
);

CREATE TABLE IF NOT EXISTS daily_completion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    calendar_date DATE NOT NULL,
    all_tasks_done BOOLEAN,
    UNIQUE(discord_id, calendar_date)
);

CREATE TABLE IF NOT EXISTS voice_time_tracking (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    category_name TEXT NOT NULL,
    calendar_date DATE NOT NULL,
    seconds_spent INTEGER DEFAULT 0,
    target_seconds INTEGER DEFAULT 0,
    UNIQUE(discord_id, category_name, calendar_date)
);

CREATE TABLE IF NOT EXISTS challenge (
    guild_id TEXT PRIMARY KEY DEFAULT '0',
    started_at TIMESTAMP,
    ended_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS allowed_users (
    guild_id TEXT NOT NULL DEFAULT '0',
    discord_id TEXT NOT NULL,
    added_by TEXT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, discord_id)
);

CREATE TABLE IF NOT EXISTS server_settings (
    guild_id TEXT NOT NULL DEFAULT '0',
    setting_key TEXT NOT NULL,
    setting_value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (guild_id, setting_key)
);

CREATE TABLE IF NOT EXISTS user_busy_schedule (
    discord_id TEXT PRIMARY KEY,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS busy_date_overrides (
    discord_id TEXT NOT NULL,
    busy_date DATE NOT NULL,
    start_time TEXT,
    end_time TEXT,
    title TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (discord_id, busy_date)
);

CREATE TABLE IF NOT EXISTS voice_sessions (
    discord_id TEXT NOT NULL,
    category_name TEXT NOT NULL,
    session_date DATE NOT NULL,
    channel_id TEXT,
    is_active BOOLEAN DEFAULT 0,
    started_at TIMESTAMP NOT NULL,
    last_active_at TIMESTAMP,
    PRIMARY KEY (discord_id, category_name)
);

CREATE TABLE IF NOT EXISTS late_completions (
    discord_id TEXT NOT NULL,
    calendar_date DATE NOT NULL,
    completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (discord_id, calendar_date)
);

CREATE TABLE IF NOT EXISTS user_streak_cards (
    discord_id TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_media_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    media_type TEXT NOT NULL,
    media_id TEXT NOT NULL,
    seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(discord_id, media_type, media_id)
);

CREATE TABLE IF NOT EXISTS user_voice_settings (
    discord_id TEXT PRIMARY KEY,
    voice_key TEXT NOT NULL DEFAULT 'vn',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS curated_resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    image_url TEXT,
    description TEXT,
    domain TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

DEFAULT_CATEGORIES = [
    ("meal", "\U0001f372"),    # 🍲
    ("drink", "\U0001f4a7"),   # 💧
    ("gym", "\U0001f4aa"),     # 💪
    ("study", "\U0001f4da"),   # 📚
    ("sleep", "\U0001f634"),   # 😴
]

# Additive storage for web imports. Existing habits, schedules and streaks are untouched.
INTAKE_SCHEMA = """
CREATE TABLE IF NOT EXISTS imported_busy_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    busy_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    title TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    color TEXT NOT NULL DEFAULT '#bad8ef',
    UNIQUE(discord_id,busy_date,start_time,end_time,title)
);
CREATE TABLE IF NOT EXISTS schedule_reminders_sent (
    reminder_key TEXT PRIMARY KEY,
    discord_id TEXT NOT NULL,
    event_date TEXT NOT NULL,
    sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS nutrition_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    calendar_date TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('meal','drink','water')),
    title TEXT NOT NULL,
    calories REAL NOT NULL DEFAULT 0,
    protein_g REAL NOT NULL DEFAULT 0,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    water_ml INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL DEFAULT '{}',
    request_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(discord_id,request_id)
);
CREATE INDEX IF NOT EXISTS nutrition_user_day ON nutrition_entries(discord_id,calendar_date);
CREATE TABLE IF NOT EXISTS intake_ai_usage (
    discord_id TEXT NOT NULL,
    calendar_date TEXT NOT NULL,
    calls INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(discord_id,calendar_date)
);
CREATE TABLE IF NOT EXISTS gym_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    calendar_date TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    media_type TEXT NOT NULL,
    accepted INTEGER NOT NULL CHECK(accepted IN (0,1)),
    result_json TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    target_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(discord_id,file_hash)
);
CREATE INDEX IF NOT EXISTS gym_evidence_user_day ON gym_evidence(discord_id,calendar_date);
CREATE TABLE IF NOT EXISTS saved_meal_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    plan_name TEXT NOT NULL,
    target_calories REAL NOT NULL,
    protein_g REAL DEFAULT 0,
    carbs_g REAL DEFAULT 0,
    fat_g REAL DEFAULT 0,
    fiber_g REAL DEFAULT 0,
    meals_json TEXT NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_saved_meal_user ON saved_meal_plans(discord_id);
CREATE TABLE IF NOT EXISTS meal_profiles (
    discord_id TEXT PRIMARY KEY,
    profile_json TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS daily_meal_plans (
    discord_id TEXT NOT NULL,
    calendar_date TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    profile_revision INTEGER NOT NULL,
    saved_plan_id INTEGER,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(discord_id,calendar_date)
);
CREATE TABLE IF NOT EXISTS meal_drafts (
    discord_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    state TEXT NOT NULL,
    plan_json TEXT,
    profile_revision INTEGER,
    error TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

AI_SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_response_cache (
    cache_key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_response_cache_expires ON ai_response_cache(expires_at);
CREATE TABLE IF NOT EXISTS ai_user_quota (
    discord_id TEXT NOT NULL,
    calendar_date TEXT NOT NULL,
    text_calls INTEGER NOT NULL DEFAULT 0,
    vision_calls INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(discord_id, calendar_date)
);
"""
SCHEMA += INTAKE_SCHEMA + GROWTH_SCHEMA + AI_SCHEMA


_WAL_INITIALIZED_PATHS: set[str] = set()


async def connect():
    global _TURSO_LOGGED
    turso_url, turso_token = turso_config()
    if turso_url and turso_token:
        if not _TURSO_LOGGED:
            print(f"[DB] Using Turso Cloud SQLite ({turso_url})")
            _TURSO_LOGGED = True
        return TursoConnection(turso_url, turso_token)

    db_path = Path(DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_key = str(db_path)
    db = await aiosqlite.connect(db_path, timeout=10.0)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA busy_timeout=10000")
    if db_key not in _WAL_INITIALIZED_PATHS:
        await db.execute("PRAGMA journal_mode=WAL")
        _WAL_INITIALIZED_PATHS.add(db_key)
    await db.execute("PRAGMA synchronous=NORMAL")
    await db.execute("PRAGMA temp_store=MEMORY")
    return db


@asynccontextmanager
async def connection():
    db = await connect()
    try:
        yield db
    finally:
        await db.close()


def normalize_guild_id(guild_id: str | int | None) -> str:
    if guild_id in (None, "", 0, "0"):
        return "0"
    return str(guild_id).strip() or "0"


async def get_setting(
    db,
    key: str,
    guild_id: str | int | None = None,
    *,
    fallback_global: bool = False,
) -> str | None:
    gid = normalize_guild_id(guild_id)
    row = await db.execute_fetchall(
        "SELECT setting_value FROM server_settings WHERE guild_id=? AND setting_key=?",
        (gid, key),
    )
    if row:
        return row[0]["setting_value"]
    if fallback_global and gid != "0":
        row = await db.execute_fetchall(
            "SELECT setting_value FROM server_settings WHERE guild_id='0' AND setting_key=?",
            (key,),
        )
        if row:
            return row[0]["setting_value"]
    return None


async def set_setting(
    db,
    key: str,
    value: str,
    guild_id: str | int | None = None,
) -> None:
    gid = normalize_guild_id(guild_id)
    await db.execute(
        "INSERT INTO server_settings(guild_id, setting_key, setting_value, updated_at) "
        "VALUES(?,?,?,CURRENT_TIMESTAMP) "
        "ON CONFLICT(guild_id, setting_key) DO UPDATE SET "
        "setting_value=excluded.setting_value, updated_at=CURRENT_TIMESTAMP",
        (gid, key, value),
    )


async def _migrate_multi_guild(db) -> None:
    """Safely upgrade legacy single-server tables to guild-scoped primary keys without data loss."""
    ss_cols = {row["name"] for row in await db.execute_fetchall("PRAGMA table_info(server_settings)")}
    if "guild_id" not in ss_cols:
        await db.executescript(
            """
            CREATE TABLE server_settings_v2 (
                guild_id TEXT NOT NULL DEFAULT '0',
                setting_key TEXT NOT NULL,
                setting_value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (guild_id, setting_key)
            );
            INSERT OR IGNORE INTO server_settings_v2(guild_id, setting_key, setting_value, updated_at)
            SELECT '0', setting_key, setting_value, updated_at FROM server_settings;
            DROP TABLE server_settings;
            ALTER TABLE server_settings_v2 RENAME TO server_settings;
            """
        )

    au_cols = {row["name"] for row in await db.execute_fetchall("PRAGMA table_info(allowed_users)")}
    if "guild_id" not in au_cols:
        await db.executescript(
            """
            CREATE TABLE allowed_users_v2 (
                guild_id TEXT NOT NULL DEFAULT '0',
                discord_id TEXT NOT NULL,
                added_by TEXT NOT NULL,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (guild_id, discord_id)
            );
            INSERT OR IGNORE INTO allowed_users_v2(guild_id, discord_id, added_by, added_at)
            SELECT '0', discord_id, added_by, added_at FROM allowed_users;
            DROP TABLE allowed_users;
            ALTER TABLE allowed_users_v2 RENAME TO allowed_users;
            """
        )

    ch_cols = {row["name"] for row in await db.execute_fetchall("PRAGMA table_info(challenge)")}
    if "guild_id" not in ch_cols:
        await db.executescript(
            """
            CREATE TABLE challenge_v2 (
                guild_id TEXT PRIMARY KEY DEFAULT '0',
                started_at TIMESTAMP,
                ended_at TIMESTAMP
            );
            INSERT OR IGNORE INTO challenge_v2(guild_id, started_at, ended_at)
            SELECT '0', started_at, ended_at FROM challenge;
            DROP TABLE challenge;
            ALTER TABLE challenge_v2 RENAME TO challenge;
            """
        )


async def initialize():
    """Create tables, run migrations, and seed default categories."""
    db = await connect()
    await db.executescript(SCHEMA)
    await _migrate_multi_guild(db)
    await ensure_calendar_metadata(db)

    # Safe migrations for existing users table columns
    try:
        await db.execute("ALTER TABLE users ADD COLUMN mascot_url TEXT")
    except Exception:
        pass
    try:
        await db.execute("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 0")
    except Exception:
        pass
    try:
        await db.execute("ALTER TABLE user_targets ADD COLUMN target_date TEXT DEFAULT ''")
    except Exception:
        pass

    for name, emoji in DEFAULT_CATEGORIES:
        await db.execute(
            "INSERT OR IGNORE INTO categories(name, emoji) VALUES(?, ?)",
            (name, emoji),
        )
    await db.commit()
    return db


async def prune_expired_targets(db, today_str: str, discord_id: str | None = None) -> None:
    """Remove one-day ('Chỉ hôm nay') targets from previous days while preserving repeating ones."""
    if discord_id is not None:
        await db.execute(
            "DELETE FROM user_targets WHERE discord_id=? AND target_date IS NOT NULL AND target_date!='' AND target_date<?",
            (str(discord_id), today_str),
        )
    else:
        await db.execute(
            "DELETE FROM user_targets WHERE target_date IS NOT NULL AND target_date!='' AND target_date<?",
            (today_str,),
        )


async def ensure_calendar_metadata(db):
    """Add optional Calendar text without modifying existing schedules or habit data."""
    for table in ('user_busy_schedule', 'busy_date_overrides'):
        columns = {row['name'] for row in await db.execute_fetchall(f'PRAGMA table_info({table})')}
        for column in ('title', 'reason', 'color'):
            if column not in columns:
                await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")


async def get_user_seen_media(discord_id: str, media_type: str) -> set[str]:
    """Lấy danh sách các media_id mà user đã từng xem/đọc."""
    async with connection() as db:
        rows = await db.execute_fetchall(
            "SELECT media_id FROM user_media_history WHERE discord_id = ? AND media_type = ?",
            (str(discord_id), media_type)
        )
        return {str(r["media_id"]) for r in rows}


async def record_user_seen_media(discord_id: str, media_type: str, media_id: str) -> None:
    """Ghi nhận media_id vào lịch sử của user để tránh đề xuất trùng lặp."""
    async with connection() as db:
        await db.execute(
            "INSERT OR REPLACE INTO user_media_history (discord_id, media_type, media_id, seen_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            (str(discord_id), media_type, str(media_id))
        )
        await db.commit()


async def get_user_voice(discord_id: str | int) -> str:
    """Lấy mã quốc gia/giọng đọc nữ mà user đã cài đặt (mặc định 'vn')."""
    async with connection() as db:
        rows = await db.execute_fetchall(
            "SELECT voice_key FROM user_voice_settings WHERE discord_id = ?",
            (str(discord_id),)
        )
        return rows[0]["voice_key"] if rows else "vn"


async def set_user_voice(discord_id: str | int, voice_key: str) -> None:
    """Lưu cài đặt giọng đọc nữ của user."""
    async with connection() as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO user_voice_settings (discord_id, voice_key, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            """,
            (str(discord_id), voice_key)
        )
        await db.commit()


async def add_curated_resource(
    guild_id: str | int,
    user_id: str | int,
    kind: str,
    title: str,
    url: str,
    image_url: str | None = None,
    description: str | None = None,
    domain: str = "",
) -> int:
    """Thêm tài nguyên uy tín do thành viên đóng góp vào kho của server."""
    async with connection() as db:
        cursor = await db.execute(
            """
            INSERT OR REPLACE INTO curated_resources (guild_id, user_id, kind, title, url, image_url, description, domain, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (str(guild_id), str(user_id), kind, title, url, image_url, description, domain),
        )
        await db.commit()
        return cursor.lastrowid


async def get_curated_resources(guild_id: str | int | None, kind: str, limit: int = 10, offset: int = 0) -> list[dict]:
    """Lấy danh sách các tài nguyên đã lưu trong kho của server."""
    async with connection() as db:
        if guild_id:
            rows = await db.execute_fetchall(
                """
                SELECT * FROM curated_resources
                WHERE (guild_id = ? OR guild_id = '0') AND kind = ?
                ORDER BY id DESC LIMIT ? OFFSET ?
                """,
                (str(guild_id), kind, limit, offset),
            )
        else:
            rows = await db.execute_fetchall(
                """
                SELECT * FROM curated_resources
                WHERE kind = ?
                ORDER BY id DESC LIMIT ? OFFSET ?
                """,
                (kind, limit, offset),
            )
        return [dict(r) for r in rows]


def normalize_resource_search(value: str) -> str:
    value = unicodedata.normalize('NFKD', unquote(value or '').casefold())
    value = ''.join(c for c in value if not unicodedata.combining(c)).replace('đ', 'd')
    return re.sub(r'[^\w]+', ' ', value).strip()


async def search_curated_resources(guild_id: str | int | None, kind: str, query: str, limit: int = 5) -> list[dict]:
    """Tìm kiếm tài nguyên trong kho của server theo từ khóa."""
    normalized_query = normalize_resource_search(query)
    if not normalized_query:
        return []
    pattern = f"%{normalized_query}%"
    async with connection() as db:
        if getattr(db, "is_remote", False):
            if guild_id:
                candidates = await db.execute_fetchall(
                    "SELECT * FROM curated_resources WHERE (guild_id = ? OR guild_id = '0') AND kind = ? ORDER BY id DESC LIMIT 200",
                    (str(guild_id), kind),
                )
            else:
                candidates = await db.execute_fetchall(
                    "SELECT * FROM curated_resources WHERE kind = ? ORDER BY id DESC LIMIT 200",
                    (kind,),
                )
            matched: list[dict] = []
            for row in candidates:
                item = dict(row)
                haystacks = (item.get("title", ""), item.get("description", ""), item.get("domain", ""), item.get("url", ""))
                if any(normalized_query in normalize_resource_search(val) for val in haystacks):
                    matched.append(item)
                    if len(matched) >= limit:
                        break
            return matched

        await db.create_function('resource_search', 1, normalize_resource_search)
        if guild_id:
            rows = await db.execute_fetchall(
                """
                SELECT * FROM curated_resources
                WHERE (guild_id = ? OR guild_id = '0') AND kind = ? AND (resource_search(title) LIKE ? OR resource_search(description) LIKE ? OR resource_search(domain) LIKE ? OR resource_search(url) LIKE ?)
                ORDER BY id DESC LIMIT ?
                """,
                (str(guild_id), kind, pattern, pattern, pattern, pattern, limit),
            )
        else:
            rows = await db.execute_fetchall(
                """
                SELECT * FROM curated_resources
                WHERE kind = ? AND (resource_search(title) LIKE ? OR resource_search(description) LIKE ? OR resource_search(domain) LIKE ? OR resource_search(url) LIKE ?)
                ORDER BY id DESC LIMIT ?
                """,
                (kind, pattern, pattern, pattern, pattern, limit),
            )
        return [dict(r) for r in rows]


async def delete_curated_resource_by_id(resource_id: int, guild_id: str | int | None = None) -> bool:
    """Xóa tài nguyên khỏi kho server theo ID."""
    async with connection() as db:
        if guild_id:
            cursor = await db.execute(
                "DELETE FROM curated_resources WHERE id = ? AND (guild_id = ? OR guild_id = '0')",
                (resource_id, str(guild_id)),
            )
        else:
            cursor = await db.execute(
                "DELETE FROM curated_resources WHERE id = ?",
                (resource_id,),
            )
        await db.commit()
        return cursor.rowcount > 0


async def delete_curated_resource_by_url(url: str, guild_id: str | int | None = None) -> bool:
    """Xóa tài nguyên khỏi kho server theo URL."""
    async with connection() as db:
        clean_url = url.strip()
        if guild_id:
            cursor = await db.execute(
                "DELETE FROM curated_resources WHERE (url = ? OR url LIKE ?) AND (guild_id = ? OR guild_id = '0')",
                (clean_url, f"%{clean_url}%", str(guild_id)),
            )
        else:
            cursor = await db.execute(
                "DELETE FROM curated_resources WHERE (url = ? OR url LIKE ?)",
                (clean_url, f"%{clean_url}%"),
            )
        await db.commit()
        return cursor.rowcount > 0

