import os
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import AioHTTPTestCase

import web.ai_assistant as ai_assistant


class _DummyOwner:
    def _request_user(self, request):
        return 123456789


class AiAssistantDemoTests(AioHTTPTestCase):
    async def get_application(self):
        app = web.Application()
        ai_assistant.install(app, _DummyOwner())
        return app

    def setUp(self):
        super().setUp()
        ai_assistant._DEMO_QUOTA_USAGE.clear()

    async def test_demo_status_and_quota_exhaustion(self):
        with patch.dict(os.environ, {}, clear=True):
            r = await self.client.get("/api/ai/demo-status")
            self.assertEqual(r.status, 200)
            data = await r.json()
            self.assertFalse(data["available"])

        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "AIzaDemoTestKey", "DEMO_AI_DAILY_LIMIT": "2"},
            clear=True,
        ):
            r = await self.client.get("/api/ai/demo-status")
            data = await r.json()
            self.assertTrue(data["available"])
            self.assertEqual(data["remaining"], 2)
            self.assertEqual(data["limit"], 2)

            mock_completion = AsyncMock(
                return_value=(
                    "Xin chào!",
                    "gemini",
                    "gemini-flash-lite-latest",
                    {"promptTokens": 10, "completionTokens": 5, "totalTokens": 15},
                    {},
                )
            )
            with patch.object(ai_assistant, "_run_user_completion", mock_completion):
                for expected_rem in (1, 0):
                    resp = await self.client.post(
                        "/api/ai/chat",
                        json={"messages": [{"role": "user", "content": "Hi"}]},
                    )
                    self.assertEqual(resp.status, 200)
                    body = await resp.json()
                    self.assertTrue(body["demoMode"])
                    self.assertEqual(body["demoRemaining"], expected_rem)
                    self.assertEqual(body["reply"], "Xin chào!")

                resp3 = await self.client.post(
                    "/api/ai/chat",
                    json={"messages": [{"role": "user", "content": "Hi again"}]},
                )
                self.assertEqual(resp3.status, 429)
                body3 = await resp3.json()
                self.assertTrue(body3["demoExhausted"])

    async def test_demo_fallback_to_groq_when_gemini_fails(self):
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "AIzaBad", "GROQ_API_KEY": "gsk_good", "DEMO_AI_DAILY_LIMIT": "5"},
            clear=True,
        ):
            async def fake_completion(prov_name, *args, **kwargs):
                if prov_name == "gemini":
                    raise RuntimeError("rate limited")
                return ("OK from Groq", "groq", "llama-3.3-70b-versatile", {"promptTokens": 5, "completionTokens": 3, "totalTokens": 8}, {})

            with patch.object(ai_assistant, "_run_user_completion", side_effect=fake_completion):
                resp = await self.client.post(
                    "/api/ai/chat",
                    json={"messages": [{"role": "user", "content": "Test fallback"}]},
                )
                self.assertEqual(resp.status, 200)
                body = await resp.json()
                self.assertEqual(body["provider"], "groq")
                self.assertEqual(body["reply"], "OK from Groq")
                self.assertEqual(body["demoRemaining"], 4)


if __name__ == "__main__":
    unittest.main()
