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
        secondary = {"title": "Ngày Mai Là Tương Lai - Obito", "uploader": "Music Channel", "duration": 171}
        slowed = {"title": "Ngày Mai Là Tương Lai - Obito (Slow)", "uploader": "Music Channel", "duration": 229}
        self.assertGreater(
            study_audio._score_audio_candidate(secondary, "NGÀY MAI LÀ TƯƠNG LAI", "RAP VIỆT, Obito", 171),
            study_audio._score_audio_candidate(slowed, "NGÀY MAI LÀ TƯƠNG LAI", "RAP VIỆT, Obito", 171),
        )
        self.assertGreater(
            study_audio._score_audio_candidate(secondary, "NGÀY MAI LÀ TƯƠNG LAI", "RAP VIỆT, Obito", 171),
            100.0,
        )

    def test_strict_artist_matching_rejects_wrong_artist_for_generic_lofi_title(self):
        wrong_artist = {"title": "Toffee Creme", "uploader": "Other Random Producer", "duration": 160}
        right_artist = {"title": "Toffee Creme", "uploader": "lilibu - Topic", "duration": 160}
        self.assertEqual(
            study_audio._score_audio_candidate(wrong_artist, "Toffee Creme", "lilibu", 160),
            -200.0,
        )
        self.assertGreater(
            study_audio._score_audio_candidate(right_artist, "Toffee Creme", "lilibu", 160),
            150.0,
        )

    def test_youtube_bot_check_on_candidate1_tries_candidate2_and_skips_drm(self):
        class FakeYoutubeDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def extract_info(self, target, download=False):
                if target.startswith("ytsearch"):
                    return {
                        "entries": [
                            {"id": "11111111111", "title": "Toffee Creme", "uploader": "lilibu", "duration": 160},
                            {"id": "22222222222", "title": "Toffee Creme", "uploader": "lilibu - Topic", "duration": 160},
                        ]
                    }
                if "11111111111" in target:
                    raise RuntimeError("ERROR: [youtube] 11111111111: Sign in to confirm you're not a bot.")
                if "22222222222" in target:
                    return {
                        "id": "22222222222",
                        "title": "Toffee Creme",
                        "uploader": "lilibu - Topic",
                        "duration": 160,
                        "webpage_url": "https://www.youtube.com/watch?v=22222222222",
                        "formats": [
                            {"url": "https://rr.example/topic.webm", "acodec": "opus", "vcodec": "none", "protocol": "https", "ext": "webm", "abr": 128}
                        ],
                    }
                if target.startswith("scsearch5:"):
                    return {
                        "entries": [
                            {"id": "1", "url": "https://api.soundcloud.com/tracks/1", "title": "Coffee Break", "uploader": "BeatMaker", "duration": 150},
                            {"id": "2", "url": "https://api.soundcloud.com/tracks/2", "title": "Coffee Break", "uploader": "BeatMaker", "duration": 150},
                            {"id": "3", "url": "https://api.soundcloud.com/tracks/3", "title": "Coffee Break", "uploader": "BeatMaker", "duration": 150},
                        ]
                    }
                if target.endswith("/1") or target.endswith("/2"):
                    raise RuntimeError("ERROR: [soundcloud] 1: This video is DRM protected")
                if target.endswith("/3"):
                    return {
                        "id": "3",
                        "title": "Coffee Break",
                        "uploader": "BeatMaker",
                        "duration": 150,
                        "webpage_url": "https://soundcloud.com/beatmaker/coffee-break",
                        "formats": [
                            {"url": "https://cf-media.sndcdn.com/3.mp3", "acodec": "mp3", "vcodec": "none", "protocol": "https", "ext": "mp3", "abr": 128}
                        ],
                    }
                return {}

        with patch("yt_dlp.YoutubeDL", FakeYoutubeDL):
            yt_info = study_audio._extract_ytdlp_sync("Toffee Creme lilibu", expected_title="Toffee Creme", expected_artist="lilibu", expected_duration=160)
            self.assertFalse(yt_info["isSoundCloud"])
            self.assertEqual(yt_info["streamUrl"], "https://rr.example/topic.webm")

            sc_info = study_audio._extract_ytdlp_sync("sc: Coffee Break BeatMaker", expected_title="Coffee Break", expected_artist="BeatMaker", expected_duration=150)
            self.assertTrue(sc_info["isSoundCloud"])
            self.assertEqual(sc_info["streamUrl"], "https://cf-media.sndcdn.com/3.mp3")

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
            if mode == "seg_expired":
                return web.Response(status=403, text="Expired segment")
            if mode == "seg_fresh":
                return web.Response(body=b"FRESHSEG", content_type="audio/mp4")
            if mode == "sc.m3u8":
                return web.Response(text="#EXTM3U\n#EXTINF:10,\nhttps://127.0.0.1/seg0.aac\n", content_type="application/vnd.apple.mpegurl")
            if mode == "sc_fresh.m3u8":
                fresh_seg_url = str(self.up_client.make_url("/seg_fresh"))
                return web.Response(text=f"#EXTM3U\n#EXTINF:10,\n{fresh_seg_url}\n", content_type="application/vnd.apple.mpegurl")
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

    async def test_cold_stream_prefixed_sid_source_fallback_and_retry_refresh(self):
        tok = create_token(1)
        sc_url = "https://soundcloud.com/artist/track-two"
        sc_sid = study_audio._stream_id_for(f"sc:{sc_url}")
        sp_sid = study_audio._stream_id_for("sp:spotify:track:abc:Track Two Artist")
        study_audio._STREAM_CACHE.pop(sc_sid, None)
        study_audio._STREAM_CACHE.pop(sp_sid, None)
        audio_url = str(self.up_client.make_url("/fresh.mp3"))
        expired_url = str(self.up_client.make_url("/expired"))

        call_log: list[str] = []

        async def _fake_extract(query, **_kwargs):
            call_log.append(str(query))
            if "dead-source" in str(query):
                raise ValueError("unavailable")
            return {
                "title": "Track Two",
                "artist": "Artist",
                "cover": "",
                "duration": 190,
                "sourceUrl": sc_url,
                "streamUrl": audio_url,
                "headers": {},
                "ext": "mp3",
                "isHls": False,
            }

        with patch.object(study_audio, "_extract_ytdlp", side_effect=_fake_extract), patch.object(
            study_audio, "_is_safe_public_url", return_value=True
        ):
            r_sc = await self.web.get(f"/api/study/stream/{sc_sid}?source={sc_url}&token={tok}")
            self.assertEqual(r_sc.status, 200)
            self.assertEqual(await r_sc.read(), b"AUDIOBYTES")
            self.assertIn(sc_sid, study_audio._STREAM_CACHE)

            r_sp = await self.web.get(
                f"/api/study/stream/{sp_sid}?source=https://youtube.com/watch?v=dead-source&q=Track+Two+Artist&title=Track+Two&artist=Artist&dur=190&token={tok}"
            )
            self.assertEqual(r_sp.status, 200)
            self.assertEqual(await r_sp.read(), b"AUDIOBYTES")
            self.assertIn(sp_sid, study_audio._STREAM_CACHE)

            study_audio._STREAM_CACHE[sp_sid]["streamUrl"] = expired_url
            study_audio._STREAM_CACHE[sp_sid]["created_at"] -= 10.0
            r_retry = await self.web.get(f"/api/study/stream/{sp_sid}?q=Track+Two+Artist&retry=1&token={tok}")
            self.assertEqual(r_retry.status, 200)
            self.assertEqual(await r_retry.read(), b"AUDIOBYTES")

    async def test_hls_segment_refreshes_expired_403_segment(self):
        tok = create_token(1)
        sid = "fedcba9876543210"
        expired_seg_url = str(self.up_client.make_url("/seg_expired"))
        fresh_m3u8_url = str(self.up_client.make_url("/sc_fresh.m3u8"))
        study_audio._STREAM_CACHE[sid] = {
            "streamUrl": fresh_m3u8_url,
            "sourceUrl": "https://soundcloud.com/artist/hls-track",
            "headers": {},
            "contentType": "application/vnd.apple.mpegurl",
            "isHls": True,
            "segments": [expired_seg_url],
            "created_at": 1.0,
        }

        async def _fake_extract(_query, **_kwargs):
            return {
                "title": "HLS Track",
                "artist": "Artist",
                "cover": "",
                "duration": 180,
                "sourceUrl": "https://soundcloud.com/artist/hls-track",
                "streamUrl": fresh_m3u8_url,
                "headers": {},
                "ext": "m3u8",
                "isHls": True,
            }

        with patch.object(study_audio, "_extract_ytdlp", side_effect=_fake_extract):
            seg_resp = await self.web.get(f"/api/study/hls-seg/{sid}?idx=0&token={tok}")
            self.assertEqual(seg_resp.status, 200)
            self.assertEqual(await seg_resp.read(), b"FRESHSEG")
            self.assertEqual(self.upstream_hits, ["seg_expired", "sc_fresh.m3u8", "seg_fresh"])

    async def test_resolve_youtube_playlist_expands_tracks(self):
        class FakeYoutubeDL:
            def __init__(self, opts):
                self.opts = opts

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def extract_info(self, target, download=False):
                return {
                    "title": "My Chill Mix",
                    "entries": [
                        {"id": "abcdefghijk", "title": "First Song", "channel": "Ch1", "duration": 200},
                        {"id": "12345678901", "title": "Second Song", "channel": "Ch2", "duration": 210},
                        {"id": "zzzzzzzzzzz", "title": "[Deleted video]", "channel": "Ch3", "duration": 0},
                    ],
                }

        async def _fake_extract(query, **_kwargs):
            return {
                "title": "First Song",
                "artist": "Ch1",
                "cover": "",
                "duration": 200,
                "sourceUrl": str(query),
                "streamUrl": "https://cdn.example/first.mp3",
                "headers": {},
                "ext": "mp3",
                "isHls": False,
            }

        with patch("yt_dlp.YoutubeDL", FakeYoutubeDL), patch.object(
            study_audio, "_extract_ytdlp", side_effect=_fake_extract
        ):
            name, tracks = await study_audio.resolve_youtube_playlist_url("https://www.youtube.com/playlist?list=PL12345")
            self.assertEqual(name, "My Chill Mix")
            self.assertEqual(len(tracks), 2)
            self.assertEqual(tracks[0]["id"], f"custom-{study_audio._stream_id_for('yt:abcdefghijk')}")
            self.assertEqual(tracks[1]["id"], f"custom-{study_audio._stream_id_for('yt:12345678901')}")
            self.assertIn("q=", tracks[1]["audioUrl"])


if __name__ == "__main__":
    unittest.main()
