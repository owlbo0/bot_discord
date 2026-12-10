"""Additive web extension schema. No existing records are rewritten."""

GROWTH_SCHEMA = """
CREATE TABLE IF NOT EXISTS dashboard_web_sessions (
    token_hash TEXT PRIMARY KEY,
    discord_id TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS dashboard_web_sessions_expiry ON dashboard_web_sessions(expires_at);
CREATE TABLE IF NOT EXISTS battle_rooms (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    exercise TEXT NOT NULL,
    rule_version INTEGER NOT NULL,
    seconds INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    starts_at INTEGER,
    ends_at INTEGER,
    state TEXT NOT NULL,
    winner_id TEXT,
    ended_reason TEXT
);
CREATE TABLE IF NOT EXISTS battle_players (
    room_id TEXT NOT NULL REFERENCES battle_rooms(id),
    discord_id TEXT NOT NULL,
    ready_at INTEGER,
    reps INTEGER,
    gym_credit INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (room_id, discord_id)
);
CREATE INDEX IF NOT EXISTS battle_players_owner ON battle_players(discord_id);
CREATE TABLE IF NOT EXISTS note_tasks (
    discord_id TEXT NOT NULL,
    id TEXT NOT NULL,
    title TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(discord_id,id)
);
CREATE TABLE IF NOT EXISTS note_preferences (
    discord_id TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS note_task_images (
    discord_id TEXT NOT NULL,
    id TEXT NOT NULL,
    kind TEXT NOT NULL,
    image BLOB NOT NULL,
    PRIMARY KEY(discord_id,id,kind)
);
CREATE TABLE IF NOT EXISTS note_task_extra (
    discord_id TEXT NOT NULL,
    id TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY(discord_id,id)
);
CREATE TABLE IF NOT EXISTS note_task_details (
    discord_id TEXT NOT NULL,
    id TEXT NOT NULL,
    status TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    due_date TEXT NOT NULL,
    task_type TEXT NOT NULL,
    details TEXT NOT NULL,
    PRIMARY KEY(discord_id,id)
);
"""
