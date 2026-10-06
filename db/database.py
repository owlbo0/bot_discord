"""SQLite helpers with schema supporting 5 core categories, custom targets, mascot URLs, and voice time tracking."""
from pathlib import Path
from contextlib import asynccontextmanager
import aiosqlite
import re
import unicodedata
from urllib.parse import unquote

DB_PATH = Path(__file__).resolve().parents[1] / "db.sqlite"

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
    id INTEGER PRIMARY KEY CHECK(id=1),
    started_at TIMESTAMP,
    ended_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS allowed_users (
    discord_id TEXT PRIMARY KEY,
    added_by TEXT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS server_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_busy_schedule (
    discord_id TEXT PRIMARY KEY,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS busy_date_overrides (
    discord_id TEXT NOT NULL,
    busy_date DATE NOT NULL,
    start_time TEXT,
    end_time TEXT,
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


async def connect():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


@asynccontextmanager
async def connection():
    db = await connect()
    try:
        yield db
    finally:
        await db.close()


async def get_setting(db, key: str) -> str | None:
    row = await db.execute_fetchall(
        "SELECT setting_value FROM server_settings WHERE setting_key=?", (key,)
    )
    return row[0]["setting_value"] if row else None


async def set_setting(db, key: str, value: str) -> None:
    await db.execute(
        "INSERT INTO server_settings(setting_key, setting_value, updated_at) "
        "VALUES(?,?,CURRENT_TIMESTAMP) "
        "ON CONFLICT(setting_key) DO UPDATE SET "
        "setting_value=excluded.setting_value, updated_at=CURRENT_TIMESTAMP",
        (key, value),
    )


async def initialize():
    """Create tables, run migrations, and seed default categories."""
    db = await connect()
    await db.executescript(SCHEMA)

    # Safe migrations for existing users table columns
    try:
        await db.execute("ALTER TABLE users ADD COLUMN mascot_url TEXT")
    except Exception:
        pass
    try:
        await db.execute("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 0")
    except Exception:
        pass

    for name, emoji in DEFAULT_CATEGORIES:
        await db.execute(
            "INSERT OR IGNORE INTO categories(name, emoji) VALUES(?, ?)",
            (name, emoji),
        )
    await db.commit()
    return db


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

