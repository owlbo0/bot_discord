"""SQLite helpers with schema supporting 5 core categories, custom targets, mascot URLs, and voice time tracking."""
from pathlib import Path
from contextlib import asynccontextmanager
import aiosqlite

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
