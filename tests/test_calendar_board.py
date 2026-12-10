import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
from config import local_now
from utils.calendar_board import CalendarEntry, community_calendar_data, guild_calendar_entries, month_entries
from web.dashboard import Dashboard, create_token


class CalendarEntriesTests(unittest.TestCase):
    def test_override_and_free_day_replace_recurring(self):
        recurring = [
            {'discord_id': '1', 'start_time': '09:15', 'end_time': '17:45'},
            {'discord_id': '2', 'start_time': '10:00', 'end_time': '12:00'},
            {'discord_id': '999', 'start_time': '08:00', 'end_time': '20:00'},
        ]
        overrides = [
            {'discord_id': '1', 'busy_date': '2026-10-16', 'start_time': '13:20', 'end_time': '14:50'},
            {'discord_id': '2', 'busy_date': '2026-10-16', 'start_time': None, 'end_time': None},
        ]
        entries = month_entries(2026, 10, {'1': 'Khoa', '2': 'Lan'}, recurring, overrides)
        self.assertEqual(len(entries[15]), 2)
        self.assertEqual(entries[16], [CalendarEntry('1', 'Khoa', '13:20', '14:50', 'override')])
        self.assertTrue(all(e.user_id != '999' for day in entries.values() for e in day))
        self.assertEqual(entries[15][0].color, entries[16][0].color)


class WebCalendarTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, 'DB_PATH', Path(self.temp.name) / 'calendar.sqlite')
        self.db_patch.start()
        self.secret_patch = patch.dict('os.environ', {'DASHBOARD_SECRET': 'calendar-test'})
        self.secret_patch.start()
        db = await database.initialize()
        await db.executemany(
            'INSERT INTO user_busy_schedule(discord_id,start_time,end_time) VALUES(?,?,?)',
            [('1', '09:15', '17:45'), ('2', '13:00', '15:00'), ('999', '08:00', '19:00')],
        )
        await db.commit()
        await db.close()
        members = [SimpleNamespace(id=i, display_name=name, bot=False) for i, name in ((1, 'Khoa'), (2, 'Lan'))]
        self.guild = SimpleNamespace(id=90, name='Demo', members=members, get_member=lambda uid: next((m for m in members if m.id == uid), None))
        outsider = SimpleNamespace(id=999, display_name='Other server', bot=False)
        other = SimpleNamespace(id=91, name='Private server', members=[outsider], get_member=lambda uid: outsider if uid == 999 else None)
        self.bot = SimpleNamespace(guilds=[self.guild, other])
        self.dashboard = Dashboard(self.bot)

    async def asyncTearDown(self):
        self.secret_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def request(self, body=None, **query):
        return SimpleNamespace(query={'token': create_token(1), **query}, json=AsyncMock(return_value=body))

    async def test_member_names_times_and_owner_editability(self):
        data = await community_calendar_data(self.bot, '1', 2026, 10)
        self.assertEqual(data['guilds'], [{'id': '90', 'name': 'Demo'}])
        own = next(e for e in data['events'] if e['userId'] == '1')
        other = next(e for e in data['events'] if e['userId'] == '2')
        self.assertEqual((own['name'], own['timeLabel']), ('Khoa', '09:15–17:45'))
        self.assertTrue(own['editable'])
        self.assertFalse(other['editable'])
        self.assertFalse(any(e['userId'] == '999' for e in data['events']))

    async def test_cannot_read_other_server_or_use_expired_link(self):
        denied = await self.dashboard.api_community_calendar(self.request(guild='91'))
        self.assertEqual(denied.status, 403)
        expired = self.request(token=create_token(1, lifetime=-1))
        self.assertEqual((await self.dashboard.api_community_calendar(expired)).status, 403)
        invalid = await self.dashboard.api_community_calendar(self.request(year='2026', month='13'))
        self.assertEqual(invalid.status, 400)

    async def test_selected_month_and_no_shared_server(self):
        response = await self.dashboard.api_community_calendar(self.request(year='2026', month='2'))
        data = json.loads(response.text)
        self.assertEqual(response.status, 200)
        self.assertEqual(len([e for e in data['events'] if e['userId'] == '1']), 28)
        self.assertTrue(all(e['date'].startswith('2026-02') for e in data['events']))
        empty = await community_calendar_data(SimpleNamespace(guilds=[]), '1', 2026, 2)
        self.assertEqual(empty['events'], [])

    async def test_web_full_day_then_free_day_updates_calendar(self):
        today = local_now().date()
        response = await self.dashboard.api_calendar_override(self.request({'date': today.isoformat(), 'wholeDay': True}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild, today.year, today.month)
        self.assertEqual(next(e for e in entries[today.day] if e.user_id == '1').time_label, 'Cả ngày')
        response = await self.dashboard.api_calendar_override(self.request({'date': today.isoformat(), 'freeDay': True}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild, today.year, today.month)
        self.assertFalse(any(e.user_id == '1' for e in entries[today.day]))

    async def test_save_uses_signed_owner_even_when_body_names_another_user(self):
        response = await self.dashboard.api_calendar_recurring(self.request({'userId': '2', 'start': '07:25', 'end': '08:40'}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild, 2026, 10)
        self.assertEqual(next(e for e in entries[1] if e.user_id == '1').time_label, '07:25–08:40')
        self.assertEqual(next(e for e in entries[1] if e.user_id == '2').time_label, '13:00–15:00')

    async def test_title_reason_saved_edited_and_preserved_by_hours_only_update(self):
        body = {'start': '08:00', 'end': '11:30', 'title': 'Đi học', 'reason': 'Thi giữa kỳ\nKhông nhận cuộc gọi.'}
        response = await self.dashboard.api_calendar_recurring(self.request(body))
        self.assertEqual(response.status, 200)
        await self.dashboard.api_calendar_recurring(self.request({'start': '09:00', 'end': '12:00'}))
        today = local_now().date()
        data = await community_calendar_data(self.bot, '1', today.year, today.month)
        event = next(e for e in data['events'] if e['userId'] == '1')
        self.assertEqual((event['title'], event['reason']), ('Đi học', body['reason']))
        self.assertEqual(event['start'], '09:00')
        override = {'date': today.isoformat(), 'start': '13:00', 'end': '15:00', 'title': 'Tập gym', 'reason': 'Tập chân'}
        self.assertEqual((await self.dashboard.api_calendar_override(self.request(override))).status, 200)
        override.update(title='Nghỉ ngơi', reason='')
        self.assertEqual((await self.dashboard.api_calendar_override(self.request(override))).status, 200)
        data = await community_calendar_data(self.bot, '1', today.year, today.month)
        event = next(e for e in data['events'] if e['id'] == f'1:{today.isoformat()}')
        self.assertEqual((event['title'], event['reason']), ('Nghỉ ngơi', ''))
        self.assertTrue(event['editable'])

    async def test_metadata_rejects_invalid_text_without_changing_schedule(self):
        for metadata in ({'title': ' '}, {'title': 'x'*101}, {'reason': 'x'*1001}, {'title': None}, {'reason': []}):
            response = await self.dashboard.api_calendar_recurring(self.request({'start':'07:00','end':'08:00',**metadata}))
            self.assertEqual(response.status, 400, metadata.keys())
        entries = await guild_calendar_entries(self.guild, 2026, 10)
        self.assertEqual(next(e for e in entries[1] if e.user_id == '1').start_time, '09:15')

    async def test_metadata_migration_preserves_legacy_records_and_is_repeatable(self):
        legacy = Path(self.temp.name) / 'legacy.sqlite'
        with patch.object(database, 'DB_PATH', legacy):
            db = await database.connect()
            try:
                await db.executescript(
                    'CREATE TABLE user_busy_schedule(discord_id TEXT PRIMARY KEY,start_time TEXT,end_time TEXT);'
                    'CREATE TABLE busy_date_overrides(discord_id TEXT,busy_date TEXT,start_time TEXT,end_time TEXT);'
                    "INSERT INTO user_busy_schedule VALUES('1','09:15','17:45');"
                )
                await database.ensure_calendar_metadata(db)
                await database.ensure_calendar_metadata(db)
                rows = await db.execute_fetchall('SELECT * FROM user_busy_schedule')
                self.assertEqual(dict(rows[0]), {'discord_id':'1','start_time':'09:15','end_time':'17:45','title':'','reason':'','color':''})
            finally:
                await db.close()

    async def test_custom_color_is_saved_for_both_types_and_preserved_by_older_clients(self):
        response = await self.dashboard.api_calendar_recurring(self.request({'start':'08:00','end':'10:00','color':'#123AbC'}))
        self.assertEqual(response.status, 200)
        await self.dashboard.api_calendar_recurring(self.request({'start':'09:00','end':'11:00'}))
        data = await community_calendar_data(self.bot, '1', 2026, 10)
        self.assertEqual(next(e for e in data['events'] if e['userId']=='1')['color'], '#123abc')
        today = local_now().date()
        response = await self.dashboard.api_calendar_override(self.request({'date':today.isoformat(),'start':'13:00','end':'14:00','color':'#112233'}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild, today.year, today.month)
        self.assertEqual(next(e for e in entries[today.day] if e.user_id=='1').color, '#112233')

    async def test_invalid_color_is_rejected(self):
        for color in ('red', '#fff', '#112233;display:none', None, []):
            response = await self.dashboard.api_calendar_recurring(self.request({'start':'08:00','end':'10:00','color':color}))
            self.assertEqual(response.status, 400)

    async def test_delete_day_suppresses_recurring_and_only_affects_signed_owner(self):
        today = local_now().date()
        body = {'date':today.isoformat(),'start':'13:00','end':'14:00','title':'Gym'}
        await self.dashboard.api_calendar_override(self.request(body))
        response = await self.dashboard.api_calendar_delete(self.request({'scope':'day','date':today.isoformat(),'userId':'2'}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild, today.year, today.month)
        self.assertFalse(any(e.user_id=='1' for e in entries[today.day]))
        self.assertTrue(any(e.user_id=='2' for e in entries[today.day]))
        other_day = 1 if today.day!=1 else 2
        self.assertTrue(any(e.user_id=='1' for e in entries[other_day]))
        async with database.connection() as db:
            self.assertEqual(len(await db.execute_fetchall('SELECT * FROM user_busy_schedule WHERE discord_id=?',('1',))),1)

    async def test_delete_recurring_keeps_separate_dates_and_other_members(self):
        today = local_now().date()
        await self.dashboard.api_calendar_override(self.request({'date':today.isoformat(),'start':'13:00','end':'14:00','title':'Gym'}))
        response = await self.dashboard.api_calendar_delete(self.request({'scope':'recurring','userId':'2'}))
        self.assertEqual(response.status, 200)
        entries = await guild_calendar_entries(self.guild,today.year,today.month)
        own = [e for rows in entries.values() for e in rows if e.user_id=='1']
        self.assertEqual(len(own),1)
        self.assertEqual(own[0].title,'Gym')
        self.assertTrue(any(e.user_id=='2' for e in entries[1]))

    async def test_delete_standalone_day_and_expired_delete(self):
        today = local_now().date()
        await self.dashboard.api_calendar_delete(self.request({'scope':'recurring'}))
        await self.dashboard.api_calendar_override(self.request({'date':today.isoformat(),'start':'13:00','end':'14:00'}))
        expired = self.request({'scope':'day','date':today.isoformat()},token=create_token(1,lifetime=-1))
        self.assertEqual((await self.dashboard.api_calendar_delete(expired)).status,403)
        self.assertEqual((await self.dashboard.api_calendar_delete(self.request({'scope':'all'}))).status,400)
        response = await self.dashboard.api_calendar_delete(self.request({'scope':'day','date':today.isoformat()}))
        self.assertEqual(response.status,200)
        async with database.connection() as db:
            self.assertEqual(await db.execute_fetchall('SELECT * FROM busy_date_overrides WHERE discord_id=?',('1',)),[])


if __name__ == '__main__':
    unittest.main()
