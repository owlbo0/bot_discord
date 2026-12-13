import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import aiosqlite
import discord

import db.database as database
from cogs.reminder_scheduler import ReminderScheduler
from utils.streak_helper import is_guild_participant, mutual_guild_member_ids
from web.dashboard import dashboard_data, streak_data


class MultiGuildIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "multi_guild.sqlite"
        self.db_patch = patch.object(database, "DB_PATH", self.db_path)
        self.db_patch.start()

    async def asyncTearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_legacy_single_server_migration_preserves_data(self):
        async with aiosqlite.connect(self.db_path) as raw:
            await raw.executescript(
                """
                CREATE TABLE server_settings (
                    setting_key TEXT PRIMARY KEY,
                    setting_value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE allowed_users (
                    discord_id TEXT PRIMARY KEY,
                    added_by TEXT NOT NULL,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE challenge (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    started_at TIMESTAMP,
                    ended_at TIMESTAMP
                );
                INSERT INTO server_settings(setting_key, setting_value) VALUES('calendar_ics_url', 'https://legacy.example/cal.ics');
                INSERT INTO allowed_users(discord_id, added_by) VALUES('101', '101');
                INSERT INTO challenge(id, started_at, ended_at) VALUES(1, '2026-12-01T00:00:00', NULL);
                """
            )
            await raw.commit()

        db = await database.initialize()
        try:
            legacy_url = await database.get_setting(db, "calendar_ics_url", 0)
            self.assertEqual(legacy_url, "https://legacy.example/cal.ics")
            self.assertIsNone(await database.get_setting(db, "calendar_ics_url", 999))
            self.assertTrue(await is_guild_participant(db, 111, "101"))

            ch_rows = await db.execute_fetchall("SELECT guild_id, started_at FROM challenge")
            self.assertEqual(len(ch_rows), 1)
            self.assertEqual(ch_rows[0]["guild_id"], "0")
            self.assertEqual(ch_rows[0]["started_at"], "2026-12-01T00:00:00")
        finally:
            await db.close()

    async def test_settings_and_participants_isolated_by_guild(self):
        db = await database.initialize()
        try:
            await database.set_setting(db, "calendar_ics_url", "https://server-a.example/a.ics", 111)
            await database.set_setting(db, "calendar_ics_url", "https://server-b.example/b.ics", 222)
            await database.set_setting(db, "deadline_muted_server", "1", 222)
            await db.execute("INSERT INTO allowed_users(guild_id, discord_id, added_by) VALUES('111', '1', '1')")
            await db.commit()

            self.assertEqual(await database.get_setting(db, "calendar_ics_url", 111), "https://server-a.example/a.ics")
            self.assertEqual(await database.get_setting(db, "calendar_ics_url", 222), "https://server-b.example/b.ics")
            self.assertIsNone(await database.get_setting(db, "deadline_muted_server", 111))
            self.assertEqual(await database.get_setting(db, "deadline_muted_server", 222), "1")

            self.assertTrue(await is_guild_participant(db, 111, "1"))
            self.assertFalse(await is_guild_participant(db, 222, "1"))
        finally:
            await db.close()

    async def test_dashboard_and_streak_leaderboard_scoped_to_mutual_guilds(self):
        db = await database.initialize()
        try:
            await db.execute(
                "INSERT INTO users(discord_id, username, current_streak, max_streak, is_active) "
                "VALUES('1', 'Alice', 5, 5, 1), ('2', 'Bob', 10, 10, 1), ('3', 'Stranger', 99, 99, 1)"
            )
            await db.execute("INSERT INTO voice_time_tracking(discord_id, category_name, calendar_date, seconds_spent) VALUES('2', 'study', '2026-12-13', 3600)")
            await db.execute("INSERT INTO voice_time_tracking(discord_id, category_name, calendar_date, seconds_spent) VALUES('3', 'study', '2026-12-13', 99999)")
            await db.commit()
        finally:
            await db.close()

        m1 = SimpleNamespace(id=1, bot=False)
        m2 = SimpleNamespace(id=2, bot=False)
        m3 = SimpleNamespace(id=3, bot=False)
        guild_a = SimpleNamespace(id=111, members=[m1, m2], get_member=lambda uid: {1: m1, 2: m2}.get(uid))
        guild_b = SimpleNamespace(id=222, members=[m3], get_member=lambda uid: {3: m3}.get(uid))
        bot = SimpleNamespace(guilds=[guild_a, guild_b])

        self.assertEqual(mutual_guild_member_ids(bot, "1"), {"1", "2"})

        dash = await dashboard_data("1", bot=bot)
        self.assertEqual(dash["stats"]["totalUsers"], 2)
        self.assertEqual(dash["stats"]["rank"], 2)

        dash_bob = await dashboard_data("2", bot=bot)
        self.assertEqual(dash_bob["stats"]["totalUsers"], 2)
        self.assertEqual(dash_bob["stats"]["rank"], 1)

        streak = await streak_data("1", bot=bot)
        self.assertEqual([row["username"] for row in streak["leaderboard"]], ["Bob", "Alice"])

    async def test_night_recap_isolates_deadline_channels_and_mute_per_guild(self):
        db = await database.initialize()
        try:
            await db.execute(
                "INSERT INTO users(discord_id, username, current_streak, max_streak, is_active) "
                "VALUES('1', 'Alice', 3, 3, 1), ('2', 'Bob', 4, 4, 1)"
            )
            await db.execute("INSERT INTO user_targets(discord_id, category_name, target_value) VALUES('1', 'study', '1h'), ('2', 'study', '1h')")
            await db.execute("INSERT INTO allowed_users(guild_id, discord_id, added_by) VALUES('111', '1', '1'), ('222', '2', '2')")
            await database.set_setting(db, "deadline_muted_server", "1", 222)
            await db.commit()
        finally:
            await db.close()

        ch_a = SimpleNamespace(send=AsyncMock())
        ch_b = SimpleNamespace(send=AsyncMock())
        m1 = SimpleNamespace(id=1, bot=False)
        m2 = SimpleNamespace(id=2, bot=False)
        guild_a = SimpleNamespace(id=111, members=[m1], get_member=lambda uid: {1: m1}.get(uid), voice_channels=[])
        guild_b = SimpleNamespace(id=222, members=[m2], get_member=lambda uid: {2: m2}.get(uid), voice_channels=[])
        bot = SimpleNamespace(guilds=[guild_a, guild_b])

        sched = ReminderScheduler.__new__(ReminderScheduler)
        sched.bot = bot
        sched.last_free_reminded = {}
        sched._get_target_channel = AsyncMock(side_effect=lambda g: ch_a if g.id == 111 else ch_b)

        await sched.night_recap()

        ch_a.send.assert_awaited_once()
        ch_b.send.assert_not_awaited()
        sent_embed = ch_a.send.await_args.kwargs["embed"]
        self.assertIn("<@1>", sent_embed.description)
        self.assertNotIn("<@2>", sent_embed.description)
