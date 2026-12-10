import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import db.database as database
import utils.ai_router as ai_router
from cogs.ai_analyst import AIAnalyst, AnalystError, format_web_data, message_chunks


class AnalystTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "DB_PATH", Path(self.temp.name) / "analyst.sqlite")
        self.db_patch.start()
        ai_router.reset_router_state()
        db = await database.initialize()
        await db.close()

    async def asyncTearDown(self):
        ai_router.reset_router_state()
        self.db_patch.stop()
        self.temp.cleanup()

    def _make_ctx(self, uid: int = 3):
        ctx = MagicMock()
        ctx.guild.id, ctx.channel.id, ctx.author.id = 1, 2, uid
        ctx.defer = AsyncMock()
        ctx.send = AsyncMock()
        return ctx

    def test_format_web_data_citations_and_empty(self):
        self.assertEqual(format_web_data([]), ("", []))
        context, sources = format_web_data([
            {"title": "Tin *AI*", "url": "https://example.com/news", "body": "Tóm tắt"},
        ])
        self.assertIn("[1] Tiêu đề: Tin *AI*", context)
        self.assertIn("Tóm tắt", context)
        self.assertEqual(len(sources), 1)
        self.assertIn("<https://example.com/news>", sources[0])
        self.assertIn(r"\*AI\*", sources[0])

    def test_message_limits(self):
        chunks = list(message_chunks("x" * 5000))
        self.assertTrue(all(len(c) <= 1900 for c in chunks))
        self.assertEqual("".join(chunks), "x" * 5000)

    async def test_history_isolated_by_user_and_reset(self):
        cog = AIAnalyst(None)
        ctx = self._make_ctx(3)
        with patch("cogs.ai_analyst.ask_gemini", AsyncMock(return_value="Answer")) as api:
            await cog.respond(ctx, "first")
            await cog.respond(ctx, "followup")
            self.assertEqual(len(api.call_args.args[2]), 2)
            ctx.author.id = 4
            await cog.respond(ctx, "other user")
            self.assertEqual(api.call_args.args[2], [])
            ctx.author.id = 3
            await cog.respond(ctx, "reset", reset=True)
            self.assertEqual(api.call_args.args[2], [])

    async def test_concurrent_different_users_not_blocked_by_old_cap_3(self):
        cog = AIAnalyst(None)
        entered = asyncio.Event()
        release = asyncio.Event()
        in_flight = 0
        max_in_flight = 0

        async def slow_ask(session, question, history, web_context="", mode="ask"):
            nonlocal in_flight, max_in_flight
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
            if in_flight >= 4:
                entered.set()
            await release.wait()
            in_flight -= 1
            return f"Reply to {question}"

        with patch("cogs.ai_analyst.ask_gemini", side_effect=slow_ask):
            tasks = [
                asyncio.create_task(cog.respond(self._make_ctx(uid), f"q-{uid}"))
                for uid in (10, 11, 12, 13)
            ]
            await asyncio.wait_for(entered.wait(), timeout=2.0)
            self.assertEqual(max_in_flight, 4)

            dup_ctx = self._make_ctx(10)
            await cog.respond(dup_ctx, "duplicate from 10")
            dup_ctx.send.assert_awaited_once()
            self.assertTrue(dup_ctx.send.call_args.kwargs.get("ephemeral"))

            release.set()
            await asyncio.gather(*tasks)

    async def test_tier0_cache_skips_ask_gemini_and_search_on_repeat(self):
        cog = AIAnalyst(None)
        search_mock = AsyncMock(return_value=[{"title": "News", "url": "https://example.com", "body": "Body"}])
        ask_mock = AsyncMock(return_value="Bản tin tóm tắt")
        with patch("cogs.ai_analyst.search_web_async", search_mock), patch("cogs.ai_analyst.ask_gemini", ask_mock):
            ctx1 = self._make_ctx(21)
            await cog.respond(ctx1, "AI   News  Today", need_search=True, mode="news")
            self.assertEqual(search_mock.await_count, 1)
            self.assertEqual(ask_mock.await_count, 1)
            self.assertIn("Nguồn tham khảo", ctx1.send.call_args.args[0])

            ctx2 = self._make_ctx(22)
            await cog.respond(ctx2, "ai news today", need_search=True, mode="news")
            self.assertEqual(search_mock.await_count, 1)
            self.assertEqual(ask_mock.await_count, 1)
            self.assertIn("Bản tin tóm tắt", ctx2.send.call_args.args[0])
            self.assertIn("Nguồn tham khảo", ctx2.send.call_args.args[0])

            ctx3 = self._make_ctx(23)
            await cog.respond(ctx3, "Giải thích asyncio là gì?")
            ctx4 = self._make_ctx(24)
            await cog.respond(ctx4, "giải thích asyncio là gì?")
            self.assertEqual(ask_mock.await_count, 2)

    async def test_daily_quota_blocks_ask_and_news(self):
        cog = AIAnalyst(None)
        ask_mock = AsyncMock(return_value="OK")
        with patch.dict("os.environ", {"AI_TEXT_DAILY_LIMIT": "2"}), patch("cogs.ai_analyst.ask_gemini", ask_mock), patch(
            "cogs.ai_analyst.search_web_async", AsyncMock(return_value=[])
        ):
            await cog.respond(self._make_ctx(31), "cau 1")
            await cog.respond(self._make_ctx(31), "tin 2", need_search=True, mode="news")
            self.assertEqual(ask_mock.await_count, 2)

            blocked_ctx = self._make_ctx(31)
            await cog.respond(blocked_ctx, "cau 3")
            self.assertEqual(ask_mock.await_count, 2)
            self.assertIn("giới hạn", blocked_ctx.send.call_args.args[0])
