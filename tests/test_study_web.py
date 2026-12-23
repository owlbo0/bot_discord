import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiohttp.test_utils import TestClient, TestServer

from tests import test_intake as fixtures
from web.dashboard import Dashboard, create_token

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"


class StudyWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await fixtures.IntakeWebTests.asyncSetUp(self)
        self.addAsyncCleanup(fixtures.IntakeWebTests.asyncTearDown, self)
        self.dash = Dashboard(SimpleNamespace(guilds=[]))
        self.dash._sync_streak_cards = AsyncMock()
        app = await self.dash.build_app()
        self.web = TestClient(TestServer(app))
        await self.web.start_server()
        self.addAsyncCleanup(self.web.close)

    async def test_study_requires_auth(self):
        res = await self.web.get("/study")
        self.assertEqual(res.status, 403)

    async def test_study_token_exchanges_cookie_and_renders_active_nav(self):
        token = create_token(1)
        redirect = await self.web.get(f"/study?token={token}", allow_redirects=False)
        self.assertEqual(redirect.status, 303)
        self.assertEqual(redirect.headers["Location"], "/study")
        self.assertIn("xyallia_web=", redirect.headers["Set-Cookie"])
        self.assertIn("HttpOnly", redirect.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", redirect.headers["Set-Cookie"])

        res = await self.web.get("/study")
        self.assertEqual(res.status, 200)
        self.assertEqual(res.content_type, "text/html")
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("Cache-Control"), "no-store")
        self.assertEqual(res.headers.get("Referrer-Policy"), "no-referrer")

        html = await res.text()
        self.assertIn('<meta name="xyallia-session" content="active">', html)

        nav_match = re.search(r'<nav class="nav">(.*?)</nav>', html, re.S)
        self.assertIsNotNone(nav_match)
        nav_html = nav_match.group(1)
        slugs = re.findall(r'href="/([\w-]+)\?token=', nav_html)
        self.assertEqual(
            slugs,
            ["dashboard", "streak", "calendar", "record", "meal", "note", "battle-gym", "study", "notepad", "translate", "guide"],
        )
        self.assertEqual(slugs[-1], "guide")
        self.assertIn('<a class="active" aria-current="page" href="/study?token=">Study</a>', nav_html)
        self.assertNotIn('class="active" aria-current="page" href="/guide', nav_html)

        np_res = await self.web.get("/notepad")
        self.assertEqual(np_res.status, 200)
        np_html = await np_res.text()
        self.assertIn('<a class="active" aria-current="page" href="/notepad?token=">Notepad</a>', np_html)
        self.assertIn('src="/notepad/studio?embed=1"', np_html)

        studio_res = await self.web.get("/notepad/studio")
        self.assertEqual(studio_res.status, 200)
        self.assertIn('id="staticCanvas"', await studio_res.text())

        tr_res = await self.web.get("/translate")
        self.assertEqual(tr_res.status, 200)
        tr_html = await tr_res.text()
        self.assertIn('<a class="active" aria-current="page" href="/translate?token=">Translate</a>', tr_html)
        self.assertIn('id="pdfOrigCanvas"', tr_html)

        tr_js = await self.web.get("/translate.js")
        self.assertEqual(tr_js.status, 200)
        self.assertIn("extractPageBlocks", await tr_js.text())

        dash_res = await self.web.get("/dashboard")
        self.assertEqual(dash_res.status, 200)
        dash_html = await dash_res.text()
        dash_nav = re.search(r'<nav class="nav">(.*?)</nav>', dash_html, re.S).group(1)
        dash_slugs = re.findall(r'href="/([\w-]+)\?token=', dash_nav)
        self.assertIn("study", dash_slugs)
        self.assertEqual(dash_slugs[-1], "guide")

    def test_study_html_static_nav_invariant(self):
        html = (WEB_ROOT / "study.html").read_text(encoding="utf-8")
        nav = re.search(r'<nav class="nav">(.*?)</nav>', html, re.S).group(1)
        self.assertEqual(
            re.findall(r'href="/(\w+)\?token=', nav),
            ["dashboard", "streak", "calendar", "record", "meal", "guide"],
        )
        self.assertNotIn('class="active"', nav)
        for ref in ("/theme.css", "/growth.css", "/study-player.css", "/theme.js", "/study-player.js"):
            self.assertIn(ref, html)
        self.assertIn("visibilitychange", html)
        self.assertIn('muted loop playsinline preload="metadata"', html)

    async def test_study_catalog_json_schema_and_headers(self):
        res = await self.web.get("/study-catalog.json")
        self.assertEqual(res.status, 200)
        self.assertEqual(res.content_type, "application/json")
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")

        data = json.loads(await res.text())
        self.assertGreaterEqual(len(data["tracks"]), 6)
        self.assertEqual(len(data["scenes"]), 1)
        self.assertEqual(data["scenes"][0]["artist"], "MrBones03")
        self.assertEqual(data["scenes"][0]["videoUrl"], "/study-media/cozy-cabin-rainy-day.mp4")
        video_res = await self.web.get("/study-media/cozy-cabin-rainy-day.mp4")
        self.assertEqual(video_res.status, 200)
        self.assertEqual(video_res.content_type, "video/mp4")
        ambient_ids = [a["id"] for a in data["ambients"]]
        self.assertTrue({"rain", "cafe", "pages_keys", "cat_purring"} <= set(ambient_ids))
        self.assertEqual(len(ambient_ids), 24)

        required = {"id", "title", "artist", "cover", "audioUrl", "license", "credit"}
        for section in ("tracks", "scenes", "ambients"):
            seen_ids = set()
            for item in data[section]:
                self.assertTrue(required.issubset(item.keys()))
                self.assertNotIn(item["id"], seen_ids)
                seen_ids.add(item["id"])
                for key in required - {"audioUrl"}:
                    self.assertIsInstance(item[key], str)
                    self.assertTrue(item[key].strip(), f"{section}.{item['id']}.{key} empty")
                self.assertIsInstance(item["audioUrl"], str)
                self.assertTrue(item["cover"].startswith("data:image/svg+xml"))

    async def test_study_player_assets_headers_and_content(self):
        js_res = await self.web.get("/study-player.js")
        self.assertEqual(js_res.status, 200)
        self.assertEqual(js_res.content_type, "application/javascript")
        self.assertEqual(js_res.headers.get("X-Content-Type-Options"), "nosniff")
        js_text = await js_res.text()
        self.assertIn("XyalliaStudyPlayer", js_text)
        self.assertIn("clearCustomTracks", js_text)
        self.assertIn("xy-sp-queue-clear", js_text)
        self.assertIn("hlsFallbackTriedGen", js_text)
        self.assertIn("startHlsAudio", js_text)
        self.assertIn("ownerTabId", js_text)

        css_res = await self.web.get("/study-player.css")
        self.assertEqual(css_res.status, 200)
        self.assertEqual(css_res.content_type, "text/css")
        self.assertEqual(css_res.headers.get("X-Content-Type-Options"), "nosniff")
        css_text = await css_res.text()
        self.assertIn(".xy-study-player", css_text)
        self.assertIn(".xy-sp-queue-clear", css_text)

    async def test_study_presence_deduplicates_recent_and_hides_active_session(self):
        import time
        from db.database import connection
        from web import study_presence as sp

        sp._ACTIVE_WEB_PRESENCE.clear()
        await sp._ensure_schema()
        now = int(time.time())
        async with connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO users(discord_id, username) VALUES(?, ?)",
                ("108", "khoa_108"),
            )
            # Active session right now (should NOT appear in recent)
            await db.execute(
                "INSERT INTO study_web_sessions(discord_id, started_at, last_seen, duration_sec) VALUES(?,?,?,?)",
                ("108", now - 180, now - 5, 180),
            )
            # Two older completed sessions (should collapse to 1 latest card per user)
            await db.execute(
                "INSERT INTO study_web_sessions(discord_id, started_at, last_seen, duration_sec) VALUES(?,?,?,?)",
                ("108", now - 2400, now - 1320, 1020),
            )
            await db.execute(
                "INSERT INTO study_web_sessions(discord_id, started_at, last_seen, duration_sec) VALUES(?,?,?,?)",
                ("108", now - 6000, now - 3000, 2940),
            )
            await db.commit()

        data = await sp.get_study_community(self.dash.bot, "108")
        recent_for_108 = [item for item in data["recent"] if item["discordId"] == "108"]
        self.assertEqual(len(recent_for_108), 1)
        self.assertEqual(recent_for_108[0]["durationMin"], 17)
        self.assertGreater(recent_for_108[0]["agoSec"], 45)

    async def test_translate_pdf_blocks_preserves_ids_and_terms(self):
        from unittest.mock import patch

        token = create_token(1)
        await self.web.get(f"/translate?token={token}", allow_redirects=False)

        fake_ai = AsyncMock(
            return_value={
                "translations": [
                    {"id": "p4_b0", "text": "26 Phân tích lỗi trên tập huấn luyện"},
                    {"id": "p4_b1", "text": "27 Kiến trúc Transformer và hàm kernel"},
                ],
                "preservedTerms": ["Transformer", "kernel"],
            }
        )
        with patch("web.translate_api.complete_json", fake_ai), patch(
            "web.translate_api._ensure_ai_available", return_value=True
        ):
            res = await self.web.post(
                "/api/translate/pdf-blocks",
                json={
                    "pageNum": 4,
                    "docTitle": "ML_Yearning.pdf",
                    "sourceLang": "en",
                    "targetLang": "vi",
                    "domain": "ai_ml",
                    "keepTerms": True,
                    "blocks": [
                        {"id": "p4_b0", "kind": "toc", "text": "26 Error analysis on the training set"},
                        {"id": "p4_b1", "kind": "toc", "text": "27 Transformer architecture and kernel functions"},
                    ],
                },
                headers={"Origin": f"http://127.0.0.1:{self.web.port}"},
            )
            self.assertEqual(res.status, 200)
            payload = await res.json()
            self.assertTrue(payload["ok"])
            self.assertEqual(len(payload["translations"]), 2)
            self.assertEqual(payload["translations"][0]["id"], "p4_b0")
            self.assertIn("Transformer", payload["translations"][1]["text"])
            self.assertIn("kernel", payload["preservedTerms"])
