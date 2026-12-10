import asyncio
import io
import json
import socket
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

import db.database as database
from config import local_now
from utils.calendar_board import community_calendar_data
from utils.intake_ai import (IntakeError, PublicResolver, ics_schedule, normalize_image,
                             nutrition_result, public_url, schedule_result, analyze)
from web.dashboard import Dashboard, create_token
from web.intake import IntakeAPI


def food():
    return {'isFood': True, 'items': [{'name': 'Cơm và trứng', 'portion': '1 phần',
            'calories': 450, 'protein_g': 20, 'carbs_g': 60, 'fat_g': 14}], 'notes': 'Ước tính theo ảnh.'}


def image_bytes():
    output = io.BytesIO()
    Image.new('RGB', (32, 32), '#84c8ad').save(output, 'PNG')
    return output.getvalue()


class IntakeValidationTests(unittest.TestCase):
    def test_nutrition_totals_recomputed_and_unsafe_numbers_rejected(self):
        result = food() | {'totals': {'calories': 1}}
        self.assertEqual(nutrition_result(result)['totals']['calories'], 450)
        for value in (-1, float('nan'), float('inf'), True, '100', None):
            result = food()
            result['items'][0]['calories'] = value
            with self.assertRaises(IntakeError):
                nutrition_result(result)
        with self.assertRaises(IntakeError):
            nutrition_result({'isFood': False, 'items': []})

    def test_image_validation_and_normalization(self):
        data = normalize_image(image_bytes())
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual(image.format, 'JPEG')
            self.assertEqual(dict(image.getexif()), {})
        for content in (b'<svg></svg>', b'not an image', b''):
            with self.assertRaises(IntakeError):
                normalize_image(content)

    def test_schedule_validation_and_deduplication(self):
        event = {'date': '2026-10-16', 'start': '09:00', 'end': '10:00', 'title': 'Đi học'}
        result = schedule_result({'events': [event, event]}, date(2026, 10, 16), date(2026, 10, 20))
        self.assertEqual(len(result['events']), 1)
        for change in ({'start': '25:00'}, {'end': '08:00'}, {'date': '2026-10-15'}, {'title': ''}, {'color': 'red;alert(1)'}):
            with self.assertRaises(IntakeError):
                schedule_result({'events': [event | change]}, date(2026, 10, 16), date(2026, 10, 20))

    def test_google_calendar_conversion_and_url_restrictions(self):
        converted = public_url('https://calendar.google.com/calendar/embed?src=test%40example.com')
        self.assertEqual(converted, 'https://calendar.google.com/calendar/ical/test%40example.com/public/basic.ics')
        for url in ('http://localhost/test', 'file:///tmp/test', 'https://user:pass@example.com', 'https://example.com:8080/x',
                    'https://calendar.google.com/calendar/u/0/r'):
            with self.assertRaises(IntakeError):
                public_url(url)

    def test_ics_timezone_recurrence_exclusion_and_overnight(self):
        content = '\r\n'.join([
            'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Test//EN',
            'BEGIN:VEVENT', 'UID:one', 'DTSTART:20261016T020000Z', 'DTEND:20261016T030000Z',
            'RRULE:FREQ=DAILY;COUNT=3', 'EXDATE:20261017T020000Z', 'SUMMARY:Đi học', 'END:VEVENT',
            'BEGIN:VEVENT', 'UID:two', 'DTSTART;TZID=Asia/Ho_Chi_Minh:20261016T230000',
            'DTEND;TZID=Asia/Ho_Chi_Minh:20261017T010000', 'SUMMARY:Ca tối', 'END:VEVENT', 'END:VCALENDAR'])
        events = ics_schedule(content, date(2026, 10, 16), date(2026, 10, 18))['events']
        school = [e for e in events if e['title'] == 'Đi học']
        self.assertEqual([e['date'] for e in school], ['2026-10-16', '2026-10-18'])
        self.assertEqual(school[0]['start'], '09:00')
        overnight = [e for e in events if e['title'] == 'Ca tối']
        self.assertEqual([(e['date'], e['start'], e['end']) for e in overnight],
                         [('2026-10-16', '23:00', '23:59'), ('2026-10-17', '00:00', '01:00')])

    def test_ics_all_day_uses_exclusive_end_and_no_ai(self):
        content = '\r\n'.join(['BEGIN:VCALENDAR', 'VERSION:2.0', 'BEGIN:VEVENT', 'UID:all-day',
            'DTSTART;VALUE=DATE:20261016', 'DTEND;VALUE=DATE:20261017', 'SUMMARY:Nghỉ', 'END:VEVENT', 'END:VCALENDAR'])
        events = ics_schedule(content, date(2026, 10, 16), date(2026, 10, 20))['events']
        self.assertEqual(len(events), 1)
        self.assertEqual((events[0]['start'], events[0]['end']), ('00:00', '23:59'))


class IntakeAIAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_dns_resolver_rejects_any_private_answer(self):
        resolver = PublicResolver()
        for ips in (['127.0.0.1'], ['169.254.169.254'], ['::1'], ['8.8.8.8', '10.0.0.1']):
            answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443)) for ip in ips]
            with patch.object(asyncio.get_running_loop(), 'getaddrinfo', AsyncMock(return_value=answers)):
                with self.assertRaises(IntakeError):
                    await resolver.resolve('example.com', 443)

    async def test_dns_resolver_returns_pinned_public_addresses(self):
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch.object(asyncio.get_running_loop(), 'getaddrinfo', AsyncMock(return_value=answers)):
            self.assertEqual((await PublicResolver().resolve('example.com', 443))[0]['host'], '8.8.8.8')

    async def test_no_key_does_not_generate_fake_estimate(self):
        with patch.dict('os.environ', {'GEMINI_API_KEY': ''}):
            with self.assertRaisesRegex(IntakeError, 'GEMINI_API_KEY'):
                await analyze('meal', 'image', image_bytes(), '')

    async def test_ai_request_is_structured_and_errors_are_safe(self):
        response = SimpleNamespace(status=200, json=AsyncMock(return_value={
            'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(food())}]}}]}))
        response_context = AsyncMock()
        response_context.__aenter__.return_value = response
        session = SimpleNamespace(post=lambda *args, **kwargs: response_context)
        session_context = AsyncMock()
        session_context.__aenter__.return_value = session
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test-only'}), patch('utils.intake_ai.aiohttp.ClientSession', return_value=session_context):
            result = await analyze('meal', 'image', image_bytes(), '')
            self.assertEqual(result['totals']['calories'], 450)
            response.status = 429
            with self.assertRaisesRegex(IntakeError, 'giới hạn'):
                await analyze('meal', 'image', image_bytes(), '')


class IntakeWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, 'DB_PATH', Path(self.temp.name) / 'intake.sqlite')
        self.db_patch.start()
        self.env_patch = patch.dict('os.environ', {'DASHBOARD_SECRET': 'intake-test-only', 'GEMINI_API_KEY': 'fake-test-key'})
        self.env_patch.start()
        db = await database.initialize()
        await db.execute("INSERT INTO users(discord_id,username,current_streak) VALUES('1','Khoa',3),('2','Lan',2)")
        await db.execute("INSERT INTO user_busy_schedule(discord_id,start_time,end_time) VALUES('1','08:00','09:00')")
        await db.commit()
        await db.close()
        members = [SimpleNamespace(id=i, display_name=name, bot=False) for i, name in ((1, 'Khoa'), (2, 'Lan'))]
        guild = SimpleNamespace(id=90, name='Demo', members=members, get_member=lambda uid: next((m for m in members if m.id == uid), None))
        self.bot = SimpleNamespace(guilds=[guild])
        self.api = IntakeAPI(Dashboard(self.bot))
        app = web.Application(client_max_size=9*1024*1024)
        await self.api.install(app)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.today = local_now().date().isoformat()

    async def asyncTearDown(self):
        await self.client.close()
        self.env_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def url(self, route='', uid=1):
        return f'/api/record{route}?token={create_token(uid)}'

    async def post(self, route, body, uid=1):
        response = await self.client.post(self.url(route, uid), json=body)
        return response.status, await response.json()

    def event(self, **kwargs):
        return {'date': self.today, 'start': '10:00', 'end': '11:00', 'title': 'Đi học', 'reason': 'Nhập từ ảnh', **kwargs}

    async def test_water_and_food_totals_are_private_and_idempotent(self):
        water = {'kind': 'water', 'ml': 250, 'requestId': 'water-test-request-0001', 'userId': '2'}
        self.assertEqual((await self.post('/nutrition', water))[0], 200)
        await self.post('/nutrition', water)
        code, result = await self.post('/nutrition', {'kind': 'drink', 'result': food(), 'requestId': 'drink-test-request-0001'})
        self.assertEqual(code, 200)
        self.assertEqual(result['data']['totals']['calories'], 450)
        self.assertEqual(result['data']['totals']['water_ml'], 250)
        peer = await self.client.get(self.url(uid=2))
        self.assertEqual((await peer.json())['entries'], [])
        async with database.connection() as db:
            self.assertEqual((await db.execute_fetchall("SELECT current_streak FROM users WHERE discord_id='1'"))[0]['current_streak'], 3)
            self.assertEqual(await db.execute_fetchall('SELECT * FROM daily_target_completion'), [])

    async def test_bad_water_food_and_json_do_not_write(self):
        for ml in (-1, 0, True, 5001, '250', 1.5):
            self.assertEqual((await self.post('/nutrition', {'kind': 'water', 'ml': ml, 'requestId': 'water-test-request-0001'}))[0], 400)
        self.assertEqual((await self.post('/nutrition', {'kind': 'meal', 'result': {}, 'requestId': 'food-test-request-0001'}))[0], 400)
        response = await self.client.post(self.url('/nutrition'), data='bad json')
        self.assertEqual(response.status, 400)

    async def test_import_multiple_slots_and_duplicate_is_not_inserted(self):
        events = [self.event(), self.event(start='13:00', end='15:00', title='Đi làm')]
        code, result = await self.post('/schedules', {'events': events, 'userId': '2'})
        self.assertEqual((code, result['saved']), (200, 2))
        self.assertEqual((await self.post('/schedules', {'events': events}))[1]['saved'], 0)
        today = local_now().date()
        board = await community_calendar_data(self.bot, '1', today.year, today.month)
        imports = [e for e in board['events'] if e['source'] == 'imported']
        self.assertEqual(len(imports), 2)
        self.assertTrue(all(e['userId'] == '1' for e in imports))
        self.assertEqual(len({e['id'] for e in imports}), 2)
        self.assertTrue(any(e['source'] == 'recurring' for e in board['events']))

    async def test_schedule_edit_and_delete_cannot_touch_other_owner(self):
        _, result = await self.post('/schedules', {'events': [self.event()]})
        entry_id = result['data']['schedules'][0]['id']
        self.assertEqual((await self.post('/schedules', {'id': entry_id, 'events': [self.event(title='Hack')]}, uid=2))[0], 400)
        self.assertEqual((await self.post('/delete', {'kind': 'schedule', 'id': entry_id}, uid=2))[0], 404)
        code, result = await self.post('/schedules', {'id': entry_id, 'events': [self.event(title='Sửa lịch', color='#123456')]})
        self.assertEqual(code, 200)
        self.assertEqual(result['data']['schedules'][0]['title'], 'Sửa lịch')
        self.assertEqual((await self.post('/delete', {'kind': 'schedule', 'id': entry_id}))[1]['data']['schedules'], [])

    async def test_nutrition_delete_recalculates_and_checks_owner(self):
        _, result = await self.post('/nutrition', {'kind': 'water', 'ml': 500, 'requestId': 'water-test-request-0001'})
        entry_id = result['data']['entries'][0]['id']
        self.assertEqual((await self.post('/delete', {'kind': 'nutrition', 'id': entry_id}, uid=2))[0], 404)
        code, result = await self.post('/delete', {'kind': 'nutrition', 'id': entry_id})
        self.assertEqual((code, result['data']['totals']['water_ml']), (200, 0))

    async def test_expired_token_every_route(self):
        for route in ('', '/nutrition', '/schedules', '/delete', '/analyze', '/gym'):
            path = f'/api/record{route}?token={create_token(1, lifetime=-1)}'
            response = await (self.client.get(path) if not route else self.client.post(path, json={}))
            self.assertEqual(response.status, 403)

    async def test_real_multipart_image_calls_ai_without_saving(self):
        form = FormData()
        form.add_field('kind', 'meal')
        form.add_field('file', image_bytes(), filename='meal.png', content_type='image/png')
        with patch('web.intake.analyze', AsyncMock(return_value=nutrition_result(food()))) as ai:
            response = await self.client.post(self.url('/analyze'), data=form)
            self.assertEqual(response.status, 200)
            self.assertEqual((await response.json())['result']['totals']['calories'], 450)
            self.assertEqual(ai.call_args.args[:2], ('meal', 'image'))
        self.assertEqual((await (await self.client.get(self.url())).json())['entries'], [])

    async def test_link_reads_ics_without_ai_and_rejects_internal_url(self):
        form = FormData(default_to_multipart=True)
        for key, value in {'kind': 'schedule', 'url': 'https://example.com/calendar.ics', 'from': self.today, 'to': self.today}.items():
            form.add_field(key, value)
        expected = {'events': [self.event()], 'notes': 'iCal'}
        with patch('web.intake.fetch_schedule_link', AsyncMock(return_value=('ics', 'ICS'))), patch('web.intake.ics_schedule', return_value=expected), patch('web.intake.analyze', AsyncMock()) as ai:
            response = await self.client.post(self.url('/analyze'), data=form)
            self.assertEqual(response.status, 200)
            ai.assert_not_called()
        from utils.intake_ai import fetch_schedule_link
        with self.assertRaisesRegex(IntakeError, 'nội bộ'):
            await fetch_schedule_link('https://127.0.0.1/private')

    async def test_upload_bad_file_and_per_user_budget(self):
        form = FormData()
        form.add_field('kind', 'meal')
        form.add_field('file', b'not an image', filename='meal.png', content_type='image/png')
        with patch('web.intake.analyze', AsyncMock()) as ai:
            response = await self.client.post(self.url('/analyze'), data=form)
            self.assertEqual(response.status, 400)
            ai.assert_not_called()
        async with database.connection() as db:
            await db.execute('INSERT OR REPLACE INTO intake_ai_usage(discord_id,calendar_date,calls) VALUES(?,?,30)', ('1', self.today))
            await db.commit()
        form = FormData()
        form.add_field('kind', 'meal')
        form.add_field('file', image_bytes(), filename='meal.png', content_type='image/png')
        response = await self.client.post(self.url('/analyze'), data=form)
        self.assertEqual(response.status, 429)

    async def test_private_page_has_new_navigation_and_no_external_user_data(self):
        response = await self.client.get('/record?token='+create_token(1))
        self.assertEqual(response.status, 200)
        page = await response.text()
        self.assertIn('Ghi nhận mỗi ngày', page)
        self.assertNotIn('__DASHBOARD_DATA__', page)
        self.assertNotIn('fake-test-key', page)
        self.assertNotIn('Lan', page)

    async def test_ai_endpoints_enforce_is_user_allowed(self):
        with patch('web.intake.is_user_allowed', AsyncMock(return_value=False)):
            form = FormData()
            form.add_field('kind', 'meal')
            form.add_field('file', image_bytes(), filename='meal.png', content_type='image/png')
            self.assertEqual((await self.client.post(self.url('/analyze'), data=form)).status, 403)
            for path in ('start', 'today', 'item', 'suggest'):
                resp = await self.client.post('/api/meal/' + path + '?token=' + create_token(1), json={})
                self.assertEqual(resp.status, 403)
