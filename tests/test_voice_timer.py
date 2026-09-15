import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
from cogs import voice_creator as voice


class VoiceTimerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, 'DB_PATH', Path(self.temp.name) / 'test.sqlite')
        self.db_patch.start()
        db = await database.initialize()
        for uid in ('1', '2'):
            await db.execute("INSERT INTO user_targets(discord_id,category_name,target_value) VALUES(?, 'study', '3h')", (uid,))
            await db.execute("INSERT INTO user_targets(discord_id,category_name,target_value) VALUES(?, 'gym', '2h')", (uid,))
        await db.commit()
        await db.close()
        self.allow = patch.object(voice, 'is_user_allowed', AsyncMock(return_value=True))
        self.allow.start()
        voice.active_sessions.clear()
        voice.pending_voice_intents.update({i: {'cat_name': 'study'} for i in (1, 2)})
        self.channel = SimpleNamespace(id=10, name='Mission - Test', members=[
            SimpleNamespace(id=i, bot=False, mention=f'<@{i}>') for i in (1, 2)
        ], send=AsyncMock())
        self.guild = SimpleNamespace(id=20, voice_channels=[self.channel], get_channel=lambda _: self.channel)
        self.cog = object.__new__(voice.VoiceCreator)
        self.cog.bot = SimpleNamespace(guilds=[self.guild], get_guild=lambda _: self.guild)

    async def asyncTearDown(self):
        voice.active_sessions.clear()
        voice.pending_voice_intents.clear()
        self.allow.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_shared_room_switch_and_restart(self):
        await self.cog._track_voice_tick()
        voice.active_sessions[10]['members'][1]['activity'] = 'gym'
        for _ in range(4):
            await self.cog._track_voice_tick()
        async with database.connection() as db:
            rows = await db.execute_fetchall('SELECT discord_id, category_name, seconds_spent FROM voice_time_tracking')
        totals = {(r['discord_id'], r['category_name']): r['seconds_spent'] for r in rows}
        self.assertEqual(totals[('1', 'gym')], 120)
        self.assertEqual(totals[('2', 'study')], 150)
        voice.active_sessions.clear()
        await self.cog._track_voice_tick()
        self.assertEqual(voice.active_sessions[10]['members'][1]['activity'], 'gym')
        self.assertEqual(voice.active_sessions[10]['members'][2]['activity'], 'study')

    async def test_rest_is_not_counted(self):
        await self.cog._track_voice_tick()
        voice.active_sessions[10]['members'][1]['is_resting'] = True
        await self.cog._track_voice_tick()
        async with database.connection() as db:
            rows = await db.execute_fetchall("SELECT seconds_spent FROM voice_time_tracking WHERE discord_id='1'")
        self.assertEqual(rows[0]['seconds_spent'], 30)

    async def test_tick_error_does_not_escape_loop(self):
        with patch.object(self.cog, '_track_voice_tick', AsyncMock(side_effect=RuntimeError('test'))):
            with self.assertLogs(voice.__name__, level='ERROR'):
                await voice.VoiceCreator.track_voice_timer.coro(self.cog)


if __name__ == '__main__':
    unittest.main()
