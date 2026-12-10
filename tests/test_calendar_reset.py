import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
from cogs.calendar_sync import CalendarSync
from scripts.reset_calendar import reset_calendar


class CalendarResetTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'test.sqlite'
        self.db_patch = patch.object(database, 'DB_PATH', self.path)
        self.db_patch.start()
        db = await database.initialize()
        await db.execute("INSERT INTO users(discord_id,username,current_streak) VALUES('1','Tester',3)")
        await db.execute("INSERT INTO user_targets(discord_id,category_name,target_value) VALUES('1','study','3h')")
        await db.execute("INSERT INTO voice_time_tracking(discord_id,category_name,calendar_date,seconds_spent) VALUES('1','study','2026-10-16',1200)")
        await db.execute("INSERT INTO user_busy_schedule(discord_id,start_time,end_time) VALUES('1','09:00','17:00')")
        await db.execute("INSERT INTO busy_date_overrides(discord_id,busy_date,start_time,end_time) VALUES('1','2026-10-16','13:00','15:00')")
        await db.commit()
        await db.close()

    async def asyncTearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_reset_clears_calendar_preserves_progress_and_creates_recoverable_backup(self):
        result = reset_calendar(self.path, Path(self.temp.name) / 'backups')
        self.assertEqual(result['removed'], {'user_busy_schedule': 1, 'busy_date_overrides': 1})
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM user_busy_schedule').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM busy_date_overrides').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT current_streak FROM users').fetchone()[0], 3)
            self.assertEqual(db.execute('SELECT target_value FROM user_targets').fetchone()[0], '3h')
            self.assertEqual(db.execute('SELECT seconds_spent FROM voice_time_tracking').fetchone()[0], 1200)
        with closing(sqlite3.connect(result['backup'])) as backup:
            self.assertEqual(backup.execute('SELECT COUNT(*) FROM user_busy_schedule').fetchone()[0], 1)
            self.assertEqual(backup.execute('SELECT COUNT(*) FROM busy_date_overrides').fetchone()[0], 1)

    async def test_auto_sync_does_not_restore_old_events_after_reset(self):
        reset_calendar(self.path, Path(self.temp.name) / 'backups')
        cog = SimpleNamespace(sync_events=AsyncMock())
        await CalendarSync.auto_sync_calendar.coro(cog)
        cog.sync_events.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
