import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from aiohttp.test_utils import TestClient, TestServer

from config import local_now
import db.database as database
import web.notifications as notif_mod
from web.dashboard import Dashboard, create_token


class NotificationsWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_db = database.DB_PATH
        database.DB_PATH = Path(self._tmp.name) / "notif_test.db"
        notif_mod._SCHEMA_READY_DB = ""
        db = await database.initialize()
        await db.close()

        self.dash = Dashboard(SimpleNamespace(guilds=[], get_user=lambda _uid: None))
        app = await self.dash.build_app()
        self.server = TestServer(app)
        self.client = TestClient(self.server)
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        database.DB_PATH = self._old_db
        notif_mod._SCHEMA_READY_DB = ""
        self._tmp.cleanup()

    async def test_notifications_assets_and_auth(self):
        for asset, ctype in (("/notif-widget.css", "text/css"), ("/notif-widget.js", "javascript")):
            res = await self.client.get(asset)
            self.assertEqual(res.status, 200)
            self.assertIn(ctype, res.headers.get("Content-Type", ""))

        unauth = await self.client.get("/api/notifications")
        self.assertEqual(unauth.status, 403)

    async def test_high_signal_filter_dismiss_and_clear(self):
        uid = "101010"
        tok = create_token(int(uid))
        today = local_now().date().isoformat()
        now = int(time.time())

        async with database.connection() as db:
            # High-signal goals & streak
            await db.execute(
                "INSERT INTO daily_target_completion(discord_id, category_name, calendar_date, done, done_at) "
                "VALUES(?, 'study', ?, 1, CURRENT_TIMESTAMP)",
                (uid, today),
            )
            await db.execute(
                "INSERT INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES(?, ?, 1)",
                (uid, today),
            )
            # Legacy already-done note task should NOT backfill as spam
            await db.execute(
                "INSERT INTO note_tasks(discord_id, id, title, done) VALUES(?, 'old1', 'Old legacy task', 1)",
                (uid,),
            )
            # Noisy study_web_sessions should NOT produce notifications
            await db.execute(
                "CREATE TABLE IF NOT EXISTS study_web_sessions ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, discord_id TEXT, started_at INTEGER, last_seen INTEGER, duration_sec INTEGER)"
            )
            await db.execute(
                "INSERT INTO study_web_sessions(discord_id, started_at, last_seen, duration_sec) VALUES(?, ?, ?, 1800)",
                (uid, now - 1800, now),
            )
            await db.commit()

        # Newly created + checked Note task SHOULD create a notification
        task_id = "a" * 32
        add_res = await self.client.post(
            f"/api/note?token={tok}",
            json={"action": "add", "id": task_id, "title": "Ôn bài chương 3", "status": "todo"},
        )
        self.assertEqual(add_res.status, 200)
        chk_res = await self.client.post(
            f"/api/note?token={tok}",
            json={"action": "check", "id": task_id, "done": True},
        )
        self.assertEqual(chk_res.status, 200)

        # Explicit Pomodoro focus completion
        post_res = await self.client.post(
            f"/api/notifications?token={tok}",
            json={
                "kind": "pomo",
                "title": "Hoàn thành chặng tập trung Pomodoro",
                "subtitle": "Tập trung 25 phút · Chặng 1/8",
                "badge": "25 phút",
            },
        )
        self.assertEqual(post_res.status, 200)

        # Fetch filtered feed
        feed = await (await self.client.get(f"/api/notifications?token={tok}")).json()
        titles = [it["title"] for it in feed["items"]]
        self.assertIn("Hoàn thành chặng tập trung Pomodoro", titles)
        self.assertIn("Hoàn thành mục tiêu Study", titles)
        self.assertIn("Chốt trọn 100% mục tiêu trong ngày", titles)
        self.assertIn("Đã xong: Ôn bài chương 3", titles)
        # Ensure noise is excluded
        self.assertNotIn("Đã xong: Old legacy task", titles)
        self.assertFalse(any("Study With Me" in t for t in titles))

        # Mark all read -> unreadCount becomes 0
        read_res = await self.client.post(f"/api/notifications/read?token={tok}", json={})
        self.assertEqual(read_res.status, 200)
        after_read = await (await self.client.get(f"/api/notifications?token={tok}")).json()
        self.assertEqual(after_read["unreadCount"], 0)

        # Dismiss a single derived item (x button)
        goal_item = next(it for it in after_read["items"] if it["id"].startswith("target:"))
        d_res = await self.client.post(
            f"/api/notifications/dismiss?token={tok}",
            json={"id": goal_item["id"]},
        )
        self.assertEqual(d_res.status, 200)
        after_dismiss = await (await self.client.get(f"/api/notifications?token={tok}")).json()
        self.assertNotIn(goal_item["id"], [it["id"] for it in after_dismiss["items"]])

        # Clear all remaining notifications
        c_res = await self.client.post(f"/api/notifications/clear?token={tok}", json={})
        self.assertEqual(c_res.status, 200)
        after_clear = await (await self.client.get(f"/api/notifications?token={tok}")).json()
        self.assertEqual(after_clear["items"], [])
        self.assertEqual(after_clear["unreadCount"], 0)


if __name__ == "__main__":
    unittest.main()
