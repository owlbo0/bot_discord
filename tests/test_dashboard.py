import asyncio
import base64
import hashlib
import hmac
import os
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
import web.dashboard as dash_mod
from web.dashboard import (
    async_create_page_view,
    async_get_dashboard_base_url,
    create_page_view,
    create_token,
    get_dashboard_base_url,
    page_url,
    verify_token,
)


class DashboardTokenTests(unittest.TestCase):
    def test_guide_is_last_on_every_web_page(self):
        root = Path(__file__).resolve().parents[1] / 'web'
        expected = ['dashboard', 'streak', 'calendar', 'record', 'meal', 'guide']
        for page in expected:
            with self.subTest(page=page):
                html = (root / f'{page}.html').read_text(encoding='utf-8')
                nav = re.search(r'<nav class="nav">(.*?)</nav>', html, re.S).group(1)
                self.assertEqual(re.findall(r'href="/(\w+)\?token=', nav), expected)

    def test_token_round_trip(self):
        with patch.dict("os.environ", {"DASHBOARD_SECRET": "test-secret"}):
            self.assertEqual(verify_token(create_token(123)), "123")

    def test_expired_and_modified_tokens_are_rejected(self):
        with patch.dict("os.environ", {"DASHBOARD_SECRET": "test-secret"}):
            self.assertIsNone(verify_token(create_token(123, lifetime=-1)))
            valid = create_token(123)
            changed = valid[:-1] + ("a" if valid[-1] != "a" else "b")
            self.assertIsNone(verify_token(changed))

    def test_page_url_fallback(self):
        import web.dashboard as dash_mod
        dash_mod._cached_tunnel_url = None
        dash_mod._cached_tunnel_time = 0.0

        with patch("urllib.request.urlopen", side_effect=OSError("connection refused")):
            with patch.dict("os.environ", {"DASHBOARD_PUBLIC_URL": "https://custom.domain.com"}):
                self.assertEqual(get_dashboard_base_url(), "https://custom.domain.com")
                url = page_url(123, "calendar")
                self.assertTrue(url.startswith("https://custom.domain.com/calendar?token="))

    def test_page_url_supports_study(self):
        with patch("urllib.request.urlopen", side_effect=OSError("connection refused")), patch.dict(
            "os.environ", {"DASHBOARD_PUBLIC_URL": "https://study.domain.com", "DASHBOARD_SECRET": "test-secret"}
        ):
            dash_mod._cached_tunnel_url = None
            dash_mod._cached_tunnel_time = 0.0
            url = page_url(123, "study")
            self.assertTrue(url.startswith("https://study.domain.com/study?token="))

    def test_secret_never_falls_back_to_discord_token_or_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_db = Path(tmp) / "dash.sqlite"
            with patch.object(database, "DB_PATH", temp_db), patch.dict(
                "os.environ", {"DASHBOARD_SECRET": "", "DISCORD_TOKEN": "bot-token-should-not-be-used"}
            ):
                dash_mod._cached_file_secrets.clear()
                token = create_token(123)
                self.assertEqual(verify_token(token), "123")

                payload = f"123.{int(time.time()) + 900}"
                for bad_key in (b"bot-token-should-not-be-used", b""):
                    sig = base64.urlsafe_b64encode(
                        hmac.new(bad_key, payload.encode(), hashlib.sha256).digest()
                    ).decode().rstrip("=")
                    self.assertIsNone(verify_token(f"{payload}.{sig}"))

    def test_generated_secret_persists_without_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_db = Path(tmp) / "dash.sqlite"
            with patch.object(database, "DB_PATH", temp_db), patch.dict("os.environ", {"DASHBOARD_SECRET": ""}):
                dash_mod._cached_file_secrets.clear()
                token = create_token(123)
                secret_file = temp_db.resolve().with_name(".dashboard_secret")
                self.assertTrue(secret_file.is_file())
                dash_mod._cached_file_secrets.clear()
                self.assertEqual(verify_token(token), "123")


class DashboardNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def test_discord_buttons_match_web_order(self):
        with patch('web.dashboard.get_dashboard_base_url', return_value='https://example.com'), patch.dict(
            'os.environ', {'DASHBOARD_SECRET': 'navigation-test'}
        ):
            view = create_page_view(123)
            self.assertEqual([button.label for button in view.children],
                             ['Mở Dashboard', 'Mở Streak', 'Mở Calendar', 'Mở Ghi nhận', 'Mở Thực đơn', 'Mở Hướng dẫn'])

    async def test_async_dashboard_base_url_does_not_block_event_loop(self):
        dash_mod._cached_tunnel_url = None
        dash_mod._cached_tunnel_time = 0.0
        probe_threads = []
        ticks = 0

        def slow_probe(*args, **kwargs):
            probe_threads.append(threading.current_thread())
            time.sleep(0.05)
            raise OSError("no tunnel")

        async def heartbeat():
            nonlocal ticks
            for _ in range(10):
                ticks += 1
                await asyncio.sleep(0.005)

        with patch("urllib.request.urlopen", side_effect=slow_probe), patch.dict(
            "os.environ", {"DASHBOARD_PUBLIC_URL": "https://async.domain.com", "DASHBOARD_SECRET": "async-test"}
        ):
            hb = asyncio.create_task(heartbeat())
            base = await async_get_dashboard_base_url()
            view = await async_create_page_view(123, only="dashboard")
            await hb

        self.assertEqual(base, "https://async.domain.com")
        self.assertTrue(any(t is not threading.main_thread() for t in probe_threads))
        self.assertGreaterEqual(ticks, 3)
        self.assertEqual(len(view.children), 1)

    async def test_api_complete_enforces_is_user_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp_db = Path(tmp) / "complete.sqlite"
            with patch.object(database, "DB_PATH", temp_db), patch.dict(
                "os.environ", {"DASHBOARD_SECRET": "complete-test"}
            ):
                db = await database.initialize()
                await db.execute("INSERT INTO user_targets(discord_id, category_name, target_value) VALUES('1', 'drink', '2L')")
                await db.commit()
                await db.close()
                dash = dash_mod.Dashboard(SimpleNamespace(guilds=[]))
                request = SimpleNamespace(
                    query={"token": create_token(1)},
                    json=AsyncMock(return_value={"category": "drink", "done": True}),
                )
                with patch("web.dashboard.is_user_allowed", AsyncMock(return_value=False)):
                    response = await dash.api_complete(request)
                self.assertEqual(response.status, 403)

    async def test_missed_days_counted_from_join_date_across_windows(self):
        from datetime import datetime, timedelta, timezone
        from config import local_now

        today = local_now().date()
        join_day = today - timedelta(days=2)
        # Simulate joining at 01:00 UTC+7 on join_day (= 18:00 UTC previous calendar day)
        utc_join = datetime(join_day.year, join_day.month, join_day.day, 1, 0, 0, tzinfo=local_now().tzinfo).astimezone(timezone.utc)
        utc_join_str = utc_join.strftime("%Y-%m-%d %H:%M:%S")

        with tempfile.TemporaryDirectory() as tmp:
            temp_db = Path(tmp) / "missed.db"
            with patch.object(database, "DB_PATH", temp_db):
                db = await database.initialize()
                await db.execute(
                    "INSERT INTO users(discord_id, username, joined_at) VALUES('42', 'newbie', ?)",
                    (utc_join_str,),
                )
                await db.execute(
                    "INSERT INTO user_targets(discord_id, category_name, target_value) VALUES('42', 'study', '1h')"
                )
                # Completed study on join_day, skipped yesterday
                await db.execute(
                    "INSERT INTO daily_target_completion(discord_id, category_name, calendar_date, done) VALUES('42', 'study', ?, 1)",
                    (join_day.isoformat(),),
                )
                await db.commit()
                await db.close()

                data = await dash_mod.dashboard_data("42")
                self.assertEqual(data["joinedDate"], join_day.isoformat())
                self.assertEqual(data["missed"]["7"]["study"], 1)
                self.assertEqual(data["missed"]["30"]["study"], 1)
                self.assertEqual(data["missed"]["90"]["study"], 1)
