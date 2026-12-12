import asyncio
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
import cogs.streak as streak_cog
from config import local_now


def _make_ctx(user_id: int = 1, guild=None):
    author = SimpleNamespace(id=user_id, name=f"user{user_id}", display_name=f"User {user_id}")
    return SimpleNamespace(author=author, guild=guild, reply=AsyncMock())


class StreakConcurrencyAndUiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "DB_PATH", Path(self.temp.name) / "streak.sqlite")
        self.db_patch.start()
        db = await database.initialize()
        await db.close()
        self.allow_patch = patch.object(streak_cog, "is_user_allowed", AsyncMock(return_value=True))
        self.allow_patch.start()
        self.cog = streak_cog.Streak(SimpleNamespace())

    async def asyncTearDown(self):
        self.allow_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_sqlite_connection_pragmas(self):
        async with database.connection() as db:
            journal = (await db.execute_fetchall("PRAGMA journal_mode"))[0][0]
            busy = (await db.execute_fetchall("PRAGMA busy_timeout"))[0][0]
            sync = (await db.execute_fetchall("PRAGMA synchronous"))[0][0]
        self.assertEqual(str(journal).lower(), "wal")
        self.assertGreaterEqual(int(busy), 5000)
        self.assertEqual(int(sync), 1)  # NORMAL = 1

    async def test_concurrent_freeze_prevents_negative_balance_and_unique_error(self):
        async with database.connection() as db:
            await db.execute(
                "INSERT INTO users(discord_id, username, streak_freeze_available, current_streak, max_streak) "
                "VALUES('1', 'user1', 1, 2, 2)"
            )
            await db.commit()

        ctx1 = _make_ctx(1)
        ctx2 = _make_ctx(1)
        await asyncio.gather(
            self.cog.freeze.callback(self.cog, ctx1),
            self.cog.freeze.callback(self.cog, ctx2),
        )

        async with database.connection() as db:
            u_rows = await db.execute_fetchall("SELECT streak_freeze_available FROM users WHERE discord_id='1'")
            dc_rows = await db.execute_fetchall(
                "SELECT all_tasks_done FROM daily_completion WHERE discord_id='1' AND calendar_date=?",
                (local_now().date().isoformat(),),
            )
        self.assertEqual(u_rows[0]["streak_freeze_available"], 0)
        self.assertEqual(len(dc_rows), 1)
        self.assertEqual(dc_rows[0]["all_tasks_done"], 1)

        replies = [ctx1.reply.call_args.args[0], ctx2.reply.call_args.args[0]]
        self.assertEqual(replies.count("Đã thực hiện đóng băng streak thành công."), 1)
        self.assertEqual(
            sum("đã được bảo vệ" in r or "chưa có lượt freeze" in r for r in replies),
            1,
        )

    async def test_freeze_upgrades_partial_completion_without_unique_error(self):
        today_str = local_now().date().isoformat()
        async with database.connection() as db:
            await db.execute(
                "INSERT INTO users(discord_id, username, streak_freeze_available) VALUES('1', 'user1', 1)"
            )
            await db.execute(
                "INSERT INTO daily_completion(discord_id, calendar_date, all_tasks_done) VALUES('1', ?, 0)",
                (today_str,),
            )
            await db.commit()

        ctx = _make_ctx(1)
        await self.cog.freeze.callback(self.cog, ctx)

        async with database.connection() as db:
            u_rows = await db.execute_fetchall("SELECT streak_freeze_available FROM users WHERE discord_id='1'")
            dc_rows = await db.execute_fetchall(
                "SELECT all_tasks_done FROM daily_completion WHERE discord_id='1' AND calendar_date=?",
                (today_str,),
            )
        self.assertEqual(u_rows[0]["streak_freeze_available"], 0)
        self.assertEqual(dc_rows[0]["all_tasks_done"], 1)
        self.assertEqual(ctx.reply.call_args.args[0], "Đã thực hiện đóng băng streak thành công.")

    async def test_done_view_rejects_empty_selection_and_double_click(self):
        async with database.connection() as db:
            await db.execute("INSERT INTO users(discord_id, username) VALUES('1', 'user1')")
            await db.execute("INSERT INTO user_targets(discord_id, category_name, target_value) VALUES('1', 'meal', '2'), ('1', 'drink', '2L')")
            await db.commit()

        view = streak_cog.DoneView(
            [
                {"category_name": "meal", "target_value": "2"},
                {"category_name": "drink", "target_value": "2L"},
            ],
            user_id=1,
        )
        confirm_btn = next(item for item in view.children if getattr(item, "label", "") == "Xác nhận")

        empty_interaction = SimpleNamespace(
            user=SimpleNamespace(id=1),
            guild=None,
            client=SimpleNamespace(),
            response=SimpleNamespace(send_message=AsyncMock(), edit_message=AsyncMock()),
        )
        await view.confirm.callback(empty_interaction)
        empty_interaction.response.send_message.assert_awaited_once()
        self.assertTrue(empty_interaction.response.send_message.call_args.kwargs.get("ephemeral"))
        async with database.connection() as db:
            self.assertEqual(await db.execute_fetchall("SELECT * FROM daily_target_completion"), [])

        view.select._values = ["meal"]
        i1 = SimpleNamespace(
            user=SimpleNamespace(id=1),
            guild=None,
            client=SimpleNamespace(),
            response=SimpleNamespace(send_message=AsyncMock(), edit_message=AsyncMock()),
        )
        i2 = SimpleNamespace(
            user=SimpleNamespace(id=1),
            guild=None,
            client=SimpleNamespace(),
            response=SimpleNamespace(send_message=AsyncMock(), edit_message=AsyncMock()),
        )
        await asyncio.gather(
            view.confirm.callback(i1),
            view.confirm.callback(i2),
        )

        self.assertTrue(confirm_btn.disabled)
        self.assertTrue(view.select.disabled)
        i1.response.edit_message.assert_awaited_once()
        i2.response.send_message.assert_awaited_once()
        async with database.connection() as db:
            rows = await db.execute_fetchall(
                "SELECT category_name, done FROM daily_target_completion WHERE discord_id='1'"
            )
        self.assertEqual([(r["category_name"], r["done"]) for r in rows], [("meal", 1)])


class StreakBoardNonBlockingAndDebounceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "DB_PATH", Path(self.temp.name) / "board.sqlite")
        self.db_patch.start()
        db = await database.initialize()
        await db.execute("INSERT INTO users(discord_id, username) VALUES('1', 'Khoa')")
        await db.commit()
        await db.close()

    async def asyncTearDown(self):
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_build_duolingo_stats_offloads_heatmap_to_worker_thread(self):
        seen_threads = []
        ticks = 0

        def fake_render(**kwargs):
            seen_threads.append(threading.current_thread())
            time.sleep(0.05)
            return io.BytesIO(b"fake-png")

        async def heartbeat():
            nonlocal ticks
            for _ in range(25):
                ticks += 1
                await asyncio.sleep(0.005)

        member = SimpleNamespace(id=1, name="Khoa", display_name="Khoa", display_avatar=None)

        hb = asyncio.create_task(heartbeat())
        with patch.object(streak_cog, "render_github_heatmap", side_effect=fake_render):
            async with database.connection() as db:
                await streak_cog._build_duolingo_stats(db, member)
        await hb

        self.assertEqual(len(seen_threads), 1)
        self.assertTrue(all(t is not threading.main_thread() for t in seen_threads))
        self.assertGreaterEqual(ticks, 3)


if __name__ == "__main__":
    unittest.main()
