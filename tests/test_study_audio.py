import base64
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from tests import test_intake as fixtures
from web import study_audio
from web.dashboard import Dashboard, create_token


class StudyAudioUnitTests(unittest.TestCase):
    def test_cookie_file_path_supports_b64_and_raw_env(self):
        sample = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\tabc\n"
        encoded = base64.b64encode(sample.encode("utf-8")).decode("ascii")
        old_cache = study_audio._COOKIE_TEMP_CACHE
        try:
            study_audio._COOKIE_TEMP_CACHE = ("", "")
            with patch.dict(os.environ, {"YOUTUBE_COOKIES_FILE": "", "YOUTUBE_COOKIES_B64": encoded, "YOUTUBE_COOKIES": ""}):
                p = study_audio._cookie_file_path()
                self.assertTrue(p and os.path.isfile(p))
                self.assertIn("SAPISID", Path(p).read_text(encoding="utf-8"))

            study_audio._COOKIE_TEMP_CACHE = ("", "")
            escaped = sample.replace("\n", "\\n")
            with patch.dict(os.environ, {"YOUTUBE_COOKIES_FILE": "", "YOUTUBE_COOKIES_B64": "", "YOUTUBE_COOKIES": escaped}):
                p2 = study_audio._cookie_file_path()
                self.assertTrue(p2 and os.path.isfile(p2))
                self.assertIn(".youtube.com", Path(p2).read_text(encoding="utf-8"))
        finally:
            study_audio._COOKIE_TEMP_CACHE = old_cache

    def test_score_candidate_rejects_30s_preview_and_folds_accents(self):
        preview = {"title": "NGÀY MAI LÀ TƯƠNG LAI (feat. Obito)", "uploader": "RAP VIỆT", "duration": 30}
        full = {"title": "24K.RIGHT - KHOA CHAN (Feat. MASON NGUYEN)", "uploader": "DefJam Recordings", "duration": 316}
        self.assertLess(
            study_audio._score_audio_candidate(preview, "NGÀY MAI LÀ TƯƠNG LAI", "RAP VIỆT, Obito", 171),
            10.0,
        )
        self.assertGreater(
            study_audio._score_audio_candidate(full, "Khóa Chân", "24k.Right, Mason Nguyễn, Nam Cocain", 327),
            100.0,
        )

    def test_extract_falls_back_to_soundcloud_when_youtube_hits_bot_check(self):
        class FakeYoutubeDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def extract_info(self, target, download=False):
                if target.startswith("ytsearch"):
                    return {"entries": [{"id": "IYQ0yM6Cce4", "title": "24K.RIGHT - KHÓA CHÂN", "uploader": "24kRight", "duration": 335}]}
                if "youtube.com/watch" in target:
                    raise RuntimeError("ERROR: [youtube] IYQ0yM6Cce4: Sign in to confirm you're not a bot.")
                if target.startswith("scsearch5:"):
                    return {
                        "entries": [
                            {
                                "url": "https://api.soundcloud.com/tracks/1898919153",
                                "title": "24K.RIGHT - KHÓA CHÂN",
                                "uploader": "DefJam Recordings",
                                "duration": 316,
                            }
                        ]
                    }
                if "api.soundcloud.com" in target:
                    return {
                        "id": "1898919153",
                        "title": "24K.RIGHT - KHÓA CHÂN",
                        "uploader": "DefJam Recordings",
                        "duration": 316,
                        "webpage_url": "https://soundcloud.com/defjam/khoa-chan",
                        "formats": [
                            {"url": "https://cf-media.sndcdn.com/khoa-chan.mp3", "acodec": "mp3", "vcodec": "none", "protocol": "https", "ext": "mp3", "abr": 128}
                        ],
                    }
                return {}

        with patch("yt_dlp.YoutubeDL", FakeYoutubeDL):
            info = study_audio._extract_ytdlp_sync(
                "Khóa Chân 24k.Right, Mason Nguyen",
                expected_title="Khóa Chân",
                expected_artist="24k.Right, Mason Nguyen",
                expected_duration=327,
            )
            self.assertTrue(info["isSoundCloud"])
            self.assertEqual(info["streamUrl"], "https://cf-media.sndcdn.com/khoa-chan.mp3")

            with patch.object(study_audio, "_fetch_youtube_oembed_title", return_value=("Khóa Chân", "24kRight")):
                direct_info = study_audio._extract_ytdlp_sync("https://www.youtube.com/watch?v=IYQ0yM6Cce4")
                self.assertTrue(direct_info["isSoundCloud"])
                self.assertEqual(direct_info["streamUrl"], "https://cf-media.sndcdn.com/khoa-chan.mp3")


class StudyAudioStreamHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await fixtures.IntakeWebTests.asyncSetUp(self)
        self.addAsyncCleanup(fixtures.IntakeWebTests.asyncTearDown, self)
        self.dash = Dashboard(SimpleNamespace(guilds=[]))
        self.dash._sync_streak_cards = AsyncMock()
        app = await self.dash.build_app()
        self.web = TestClient(TestServer(app))
        await self.web.start_server()
        self.addAsyncCleanup(self.web.close)

        self.upstream_hits: list[str] = []

        async def _upstream_handler(request: web.Request) -> web.Response:
            mode = request.match_info["mode"]
            self.upstream_hits.append(mode)
            if mode == "expired":
                return web.Response(status=403, text="Forbidden")
            if mode == "sc.m3u8":
                return web.Response(text="#EXTM3U\n#EXTINF:10,\nhttps://127.0.0.1/seg0.aac\n", content_type="application/vnd.apple.mpegurl")
            return web.Response(body=b"AUDIOBYTES", content_type="audio/mpeg")

        up_app = web.Application()
        up_app.router.add_get("/{mode}", _upstream_handler)
        self.up_client = TestClient(TestServer(up_app))
        await self.up_client.start_server()
        self.addAsyncCleanup(self.up_client.close)

    async def test_prewarm_uses_stream_id_and_stream_refreshes_403_to_hls(self):
        tok = create_token(1)
        sid = "0123456789abcdef"
        study_audio._STREAM_CACHE.pop(sid, None)
        expired_url = str(self.up_client.make_url("/expired"))
        hls_url = str(self.up_client.make_url("/sc.m3u8"))

        calls = {"yt": 0}

        async def _fake_extract(query, **_kwargs):
            if "youtube.com" in str(query):
                calls["yt"] += 1
                if calls["yt"] > 1:
                    raise ValueError("Sign in to confirm you're not a bot")
                return {
                    "title": "Test Song",
                    "artist": "Artist",
                    "cover": "",
                    "duration": 180,
                    "sourceUrl": "https://www.youtube.com/watch?v=abcdefghijk",
                    "streamUrl": expired_url,
                    "headers": {},
                    "ext": "m4a",
                    "isHls": False,
                }
            return {
                "title": "Test Song",
                "artist": "Artist",
                "cover": "",
                "duration": 180,
                "sourceUrl": "https://soundcloud.com/artist/test-song",
                "streamUrl": hls_url,
                "headers": {},
                "ext": "m3u8",
                "isHls": True,
            }

        with patch.object(study_audio, "_extract_ytdlp", side_effect=_fake_extract), patch.object(
            study_audio, "_is_safe_public_url", return_value=True
        ):
            pw = await self.web.post(
                f"/api/study/prewarm?token={tok}",
                json={
                    "streamId": sid,
                    "sourceUrl": "https://www.youtube.com/watch?v=abcdefghijk",
                    "searchQuery": "Test Song Artist",
                    "title": "Test Song",
                    "artist": "Artist",
                    "duration": 180,
                },
            )
            self.assertEqual(pw.status, 200)
            self.assertIn(sid, study_audio._STREAM_CACHE)

            # First stream hits expired 403 upstream, then falls back cleanly to search_q -> SoundCloud HLS
            st = await self.web.get(f"/api/study/stream/{sid}?q=Test+Song+Artist&title=Test+Song&artist=Artist&dur=180&token={tok}")
            self.assertEqual(st.status, 200)
            body = await st.text()
            self.assertIn("/api/study/hls-seg/0123456789abcdef?idx=0", body)
            self.assertEqual(self.upstream_hits, ["expired", "sc.m3u8"])


if __name__ == "__main__":
    unittest.main()
