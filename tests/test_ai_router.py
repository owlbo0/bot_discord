import asyncio
import json
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

import db.database as database
import utils.ai_router as ai_router
from utils.meal_profile import normalize_item
from web.dashboard import Dashboard, create_token
from web.intake import IntakeAPI


def _make_response(status: int, payload: dict | None = None):
    resp = SimpleNamespace(
        status=status,
        json=AsyncMock(return_value=payload if payload is not None else {}),
    )
    ctx = AsyncMock()
    ctx.__aenter__.return_value = resp
    ctx.__aexit__.return_value = False
    return ctx


def _openai_ok(text: str):
    return _make_response(200, {"choices": [{"message": {"content": text}}]})


def _gemini_ok(text: str):
    return _make_response(
        200,
        {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": text}]}}]},
    )


class AIRouterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "DB_PATH", Path(self.temp.name) / "router.sqlite")
        self.db_patch.start()
        ai_router.reset_router_state()
        db = await database.initialize()
        await db.close()

    async def asyncTearDown(self):
        ai_router.reset_router_state()
        self.db_patch.stop()
        self.temp.cleanup()

    async def test_has_configured_provider_and_no_provider_error(self):
        with patch.dict("os.environ", {"AI_PROVIDERS": "groq,gemini,openrouter,deepseek"}, clear=True):
            self.assertFalse(ai_router.has_configured_provider())
            with self.assertRaises(ai_router.AIError) as ctx:
                await ai_router.complete_text([{"role": "user", "parts": [{"text": "hello"}]}])
            self.assertEqual(ctx.exception.code, "no_provider")

        with patch.dict("os.environ", {"AI_PROVIDERS": "groq,gemini", "GROQ_API_KEY": "g-key"}, clear=True):
            self.assertTrue(ai_router.has_configured_provider())

    async def test_429_500_503_timeout_client_error_auto_fallback_to_next_provider(self):
        cases = [
            ("http_429", _make_response(429)),
            ("http_500", _make_response(500)),
            ("http_503", _make_response(503)),
            ("timeout", asyncio.TimeoutError()),
            ("client_error", aiohttp.ClientError("conn reset")),
            ("malformed_200", _make_response(200, {"choices": []})),
        ]
        for name, first_outcome in cases:
            with self.subTest(case=name):
                ai_router.reset_router_state()
                calls: list[str] = []

                def fake_post(url, *args, **kwargs):
                    calls.append(url)
                    if "groq.com" in url:
                        if isinstance(first_outcome, BaseException):
                            raise first_outcome
                        return first_outcome
                    return _gemini_ok(f"ok-from-gemini-{name}")

                session = SimpleNamespace(post=fake_post)
                with patch.dict(
                    "os.environ",
                    {"AI_PROVIDERS": "groq,gemini,deepseek", "GROQ_API_KEY": "g", "GEMINI_API_KEY": "gem"},
                    clear=True,
                ):
                    out = await ai_router.complete_text(
                        [{"role": "user", "parts": [{"text": "hi"}]}],
                        session=session,
                    )
                self.assertEqual(out, f"ok-from-gemini-{name}")
                self.assertEqual(len(calls), 2)
                self.assertIn("groq.com", calls[0])
                self.assertIn("generativelanguage.googleapis.com", calls[1])

        ai_router.reset_router_state()
        openrouter_calls: list[str] = []

        def fake_post_openai(url, *args, **kwargs):
            openrouter_calls.append(url)
            if "groq.com" in url:
                return _make_response(429)
            return _openai_ok("ok-from-openrouter")

        with patch.dict(
            "os.environ",
            {"AI_PROVIDERS": "groq,openrouter", "GROQ_API_KEY": "g", "OPENROUTER_API_KEY": "or"},
            clear=True,
        ):
            out = await ai_router.complete_text(
                [{"role": "user", "parts": [{"text": "hi"}]}],
                session=SimpleNamespace(post=fake_post_openai),
            )
        self.assertEqual(out, "ok-from-openrouter")
        self.assertEqual(len(openrouter_calls), 2)
        self.assertIn("openrouter.ai", openrouter_calls[1])

    async def test_circuit_breaker_60s_skip_all_open_and_recovery(self):
        fake_now = [1000.0]
        counts = {"groq": 0, "gemini": 0}

        def fake_post(url, *args, **kwargs):
            if "groq.com" in url:
                counts["groq"] += 1
                if fake_now[0] < 1070.0:
                    return _make_response(429)
                return _openai_ok("groq-recovered")
            counts["gemini"] += 1
            return _gemini_ok("gemini-ok")

        session = SimpleNamespace(post=fake_post)
        env = {
            "AI_PROVIDERS": "groq,gemini",
            "GROQ_API_KEY": "g",
            "GEMINI_API_KEY": "gem",
            "AI_CIRCUIT_BREAKER_SECONDS": "60",
        }
        with patch.dict("os.environ", env, clear=True), patch("utils.ai_router._monotonic", side_effect=lambda: fake_now[0]):
            r1 = await ai_router.complete_text([{"role": "user", "parts": [{"text": "1"}]}], session=session)
            self.assertEqual(r1, "gemini-ok")
            self.assertEqual(counts, {"groq": 1, "gemini": 1})

            fake_now[0] = 1010.0
            r2 = await ai_router.complete_text([{"role": "user", "parts": [{"text": "2"}]}], session=session)
            self.assertEqual(r2, "gemini-ok")
            self.assertEqual(counts, {"groq": 1, "gemini": 2})

            fake_now[0] = 1071.0
            r3 = await ai_router.complete_text([{"role": "user", "parts": [{"text": "3"}]}], session=session)
            self.assertEqual(r3, "groq-recovered")
            self.assertEqual(counts, {"groq": 2, "gemini": 2})

        # Single provider all-open test
        ai_router.reset_router_state()
        single_calls = [0]

        def fake_single(url, *args, **kwargs):
            single_calls[0] += 1
            return _make_response(503)

        with patch.dict(
            "os.environ",
            {"AI_PROVIDERS": "groq", "GROQ_API_KEY": "g", "AI_CIRCUIT_BREAKER_SECONDS": "60"},
            clear=True,
        ), patch("utils.ai_router._monotonic", side_effect=lambda: fake_now[0]):
            fake_now[0] = 2000.0
            with self.assertRaises(ai_router.AIError):
                await ai_router.complete_text(
                    [{"role": "user", "parts": [{"text": "x"}]}],
                    session=SimpleNamespace(post=fake_single),
                )
            self.assertEqual(single_calls[0], 1)

            fake_now[0] = 2020.0
            with self.assertRaises(ai_router.AIError) as ctx:
                await ai_router.complete_text(
                    [{"role": "user", "parts": [{"text": "y"}]}],
                    session=SimpleNamespace(post=fake_single),
                )
            self.assertEqual(ctx.exception.code, "circuit_open")
            self.assertEqual(single_calls[0], 1)

    async def test_multimodal_skips_text_only_openai_providers_and_requires_gemini_key(self):
        called_urls: list[str] = []

        def fake_post(url, *args, **kwargs):
            called_urls.append(url)
            return _gemini_ok(json.dumps({"ok": True}))

        parts = [{"text": "meal"}, {"inline_data": {"mime_type": "image/jpeg", "data": "YWJj"}}]
        schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}

        with patch.dict(
            "os.environ",
            {"AI_PROVIDERS": "groq,gemini,deepseek", "GROQ_API_KEY": "g", "GEMINI_API_KEY": "gem", "DEEPSEEK_API_KEY": "ds"},
            clear=True,
        ):
            res = await ai_router.complete_json(
                "Analyze",
                parts,
                schema,
                session=SimpleNamespace(post=fake_post),
            )
        self.assertEqual(res, {"ok": True})
        self.assertEqual(len(called_urls), 1)
        self.assertIn("generativelanguage.googleapis.com", called_urls[0])

        called_urls.clear()
        with patch.dict(
            "os.environ",
            {"AI_PROVIDERS": "groq,gemini,deepseek", "GROQ_API_KEY": "g", "DEEPSEEK_API_KEY": "ds"},
            clear=True,
        ):
            with self.assertRaisesRegex(ai_router.AIError, "GEMINI_API_KEY"):
                await ai_router.complete_json(
                    "Analyze",
                    parts,
                    schema,
                    session=SimpleNamespace(post=fake_post),
                )
        self.assertEqual(called_urls, [])

    async def test_tier0_sqlite_cache_hit_expiry_and_error_resilience(self):
        http_calls = [0]

        def fake_post(url, *args, **kwargs):
            http_calls[0] += 1
            return _openai_ok(f"reply-{http_calls[0]}")

        session = SimpleNamespace(post=fake_post)
        key = ai_router.make_cache_key("ask", ai_router.normalize_cache_query("  What   is  RAG? "))
        with patch.dict("os.environ", {"AI_PROVIDERS": "groq", "GROQ_API_KEY": "g"}, clear=True):
            r1 = await ai_router.complete_text(
                [{"role": "user", "parts": [{"text": "What is RAG?"}]}],
                session=session,
                cache_key=key,
                cache_ttl=120,
            )
            r2 = await ai_router.complete_text(
                [{"role": "user", "parts": [{"text": "What is RAG?"}]}],
                session=session,
                cache_key=key,
                cache_ttl=120,
            )
            self.assertEqual(r1, "reply-1")
            self.assertEqual(r2, "reply-1")
            self.assertEqual(http_calls[0], 1)

            # Force expiry
            async with database.connection() as db:
                await db.execute("UPDATE ai_response_cache SET expires_at = ? WHERE cache_key = ?", (time.time() - 5, key))
                await db.commit()

            r3 = await ai_router.complete_text(
                [{"role": "user", "parts": [{"text": "What is RAG?"}]}],
                session=session,
                cache_key=key,
                cache_ttl=120,
            )
            self.assertEqual(r3, "reply-2")
            self.assertEqual(http_calls[0], 2)

            # Resilience when DB cache fails
            with patch("utils.ai_router.database.connection", side_effect=sqlite3.OperationalError("db locked")):
                r4 = await ai_router.complete_text(
                    [{"role": "user", "parts": [{"text": "What is RAG?"}]}],
                    session=session,
                    cache_key=key,
                    cache_ttl=120,
                )
            self.assertEqual(r4, "reply-3")

    def test_lookup_vn_nutrition_matching_scaling_and_miss(self):
        pho = ai_router.lookup_vn_nutrition("Phở bò", "2 tô")
        self.assertIsNotNone(pho)
        self.assertEqual(pho["calories"], 900.0)
        self.assertEqual(pho["kcal"], 900.0)
        self.assertEqual(pho["source"], "tier0_vn_nutrition")
        normalized = normalize_item(pho)
        self.assertEqual(normalized["calories"], 900.0)

        half_com = ai_router.lookup_vn_nutrition("cơm tấm sườn", "1/2 phần")
        self.assertIsNotNone(half_com)
        self.assertEqual(half_com["calories"], 310.0)

        chicken = ai_router.lookup_vn_nutrition("Ức gà luộc", "200g")
        self.assertIsNotNone(chicken)
        self.assertEqual(chicken["calories"], 330.0)
        self.assertEqual(chicken["protein_g"], 62.0)

        coffee = ai_router.lookup_vn_nutrition("Cà phê sữa đá")
        self.assertIsNotNone(coffee)
        self.assertEqual(coffee["calories"], 155.0)

        self.assertIsNone(ai_router.lookup_vn_nutrition("Món mới", "1 bát"))
        self.assertIsNone(ai_router.lookup_vn_nutrition("Món chưa biết", "1 phần"))
        self.assertIsNone(ai_router.lookup_vn_nutrition("Bánh táo nướng", "1 miếng"))

    async def test_reserve_user_quota_begin_immediate_concurrency_rollback_and_tz(self):
        self.assertTrue(await ai_router.reserve_user_quota("99", "text", limit=2))
        self.assertTrue(await ai_router.reserve_user_quota("99", "text", limit=2))
        self.assertFalse(await ai_router.reserve_user_quota("99", "text", limit=2))

        # Vision quota is independent from text quota
        self.assertTrue(await ai_router.reserve_user_quota("99", "vision", limit=1))
        self.assertFalse(await ai_router.reserve_user_quota("99", "vision", limit=1))

        # Concurrent reservation under limit=5
        results = await asyncio.gather(*(ai_router.reserve_user_quota("100", "text", limit=5) for _ in range(15)))
        self.assertEqual(results.count(True), 5)
        self.assertEqual(results.count(False), 10)
        async with database.connection() as db:
            rows = await db.execute_fetchall("SELECT text_calls FROM ai_user_quota WHERE discord_id='100'")
            self.assertEqual(rows[0]["text_calls"], 5)

        # UTC+7 boundary check: 2026-11-24T18:00:00Z == 2026-11-25T01:00:00+07:00
        vn_dt = datetime(2026, 11, 24, 18, 0, 0, tzinfo=timezone.utc).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
        with patch("utils.ai_router.local_now", return_value=vn_dt):
            self.assertTrue(await ai_router.reserve_user_quota("101", "text", limit=1))
        async with database.connection() as db:
            rows = await db.execute_fetchall("SELECT calendar_date FROM ai_user_quota WHERE discord_id='101'")
            self.assertEqual(rows[0]["calendar_date"], "2026-11-25")

    async def test_per_provider_semaphore_concurrency_and_cross_loop_safety(self):
        in_flight = 0
        max_in_flight = 0

        class SlowCtx:
            async def __aenter__(self_inner):
                nonlocal in_flight, max_in_flight
                in_flight += 1
                max_in_flight = max(max_in_flight, in_flight)
                await asyncio.sleep(0.03)
                in_flight -= 1
                return SimpleNamespace(status=200, json=AsyncMock(return_value={"choices": [{"message": {"content": "ok"}}]}))

            async def __aexit__(self_inner, *args):
                return False

        session = SimpleNamespace(post=lambda *args, **kwargs: SlowCtx())
        with patch.dict(
            "os.environ",
            {"AI_PROVIDERS": "groq", "GROQ_API_KEY": "g", "GROQ_MAX_CONCURRENCY": "2"},
            clear=True,
        ):
            results = await asyncio.gather(
                *(ai_router.complete_text([{"role": "user", "parts": [{"text": str(i)}]}], session=session) for i in range(6))
            )
            self.assertEqual(results, ["ok"] * 6)
            self.assertLessEqual(max_in_flight, 2)

            # Separate event loop in a worker thread must not raise cross-loop RuntimeError
            def run_in_new_loop():
                return asyncio.run(
                    ai_router.complete_text([{"role": "user", "parts": [{"text": "other loop"}]}], session=session)
                )

            loop_res = await asyncio.to_thread(run_in_new_loop)
            self.assertEqual(loop_res, "ok")

    async def test_web_intake_tier0_vn_lookup_and_concurrent_users(self):
        with patch.dict("os.environ", {"DASHBOARD_SECRET": "intake-test-only", "GROQ_API_KEY": "g"}, clear=True):
            async with database.connection() as db:
                await db.execute("INSERT OR IGNORE INTO allowed_users(discord_id, added_by) VALUES('1','0'),('2','0'),('3','0'),('4','0')")
                await db.commit()

            api = IntakeAPI(Dashboard(SimpleNamespace(guilds=[])))
            app = web.Application()
            await api.install(app)
            client = TestClient(TestServer(app))
            await client.start_server()
            try:
                # Tier 0 VN nutrition lookup returns local_db without calling generate_json or consuming quota
                with patch("web.intake.generate_json", AsyncMock()) as gen_mock:
                    resp = await client.post(
                        f"/api/meal/item?token={create_token(1)}",
                        json={"name": "Phở bò", "portion": "1 tô"},
                    )
                    self.assertEqual(resp.status, 200)
                    data = await resp.json()
                    self.assertEqual(data["source"], "local_db")
                    self.assertEqual(data["item"]["calories"], 450.0)
                    gen_mock.assert_not_awaited()

                # 4 concurrent distinct users are NOT blocked by old len(self.plan_pending) >= 3 cap
                entered = asyncio.Event()
                release = asyncio.Event()
                count = 0

                async def slow_gen(*args, **kwargs):
                    nonlocal count
                    count += 1
                    if count >= 4:
                        entered.set()
                    await release.wait()
                    return {"name": "Món mới", "portion": "1 bát", "calories": 150, "protein_g": 5, "carbs_g": 20, "fat_g": 4, "fiber_g": 1}

                with patch("web.intake.generate_json", side_effect=slow_gen):
                    reqs = [
                        asyncio.create_task(
                            client.post(f"/api/meal/item?token={create_token(uid)}", json={"name": "Món mới", "portion": "1 bát"})
                        )
                        for uid in (1, 2, 3, 4)
                    ]
                    await asyncio.wait_for(entered.wait(), timeout=2.0)
                    dup = await client.post(
                        f"/api/meal/item?token={create_token(1)}",
                        json={"name": "Món mới", "portion": "1 bát"},
                    )
                    self.assertEqual(dup.status, 429)
                    release.set()
                    responses = await asyncio.gather(*reqs)
                    self.assertTrue(all(r.status == 200 for r in responses))
            finally:
                await client.close()
