import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import db.database as database
import music_bot
from web import music as music_mod


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def json(self, content_type=None):
        return self._payload


class _FakeSession:
    def __init__(self, post_payload=None):
        self._post_payload = post_payload

    def post(self, url, data=None):
        return _FakeResponse(self._post_payload)


class MusicDiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_tracks_merges_and_deduplicates_deezer_and_itunes(self):
        async def fake_fetch_json(session, url, params=None):
            if "deezer.com" in url:
                return {
                    "data": [
                        {
                            "title": "Nơi Này Có Anh",
                            "artist": {"name": "Sơn Tùng M-TP"},
                            "album": {"title": "m-tp M-TP", "cover_big": "https://img/dz.jpg"},
                            "duration": 260,
                            "preview": "https://preview/dz.mp3",
                            "link": "https://deezer.com/track/1",
                        }
                    ]
                }
            if "itunes.apple.com" in url:
                return {
                    "results": [
                        {
                            "trackName": "Nơi Này Có Anh (Official)",
                            "artistName": "Sơn Tùng M-TP",
                            "collectionName": "Single",
                            "trackTimeMillis": 260000,
                            "artworkUrl100": "https://img/100x100bb.jpg",
                            "previewUrl": "https://preview/it.m4a",
                        },
                        {
                            "trackName": "Lạc Trôi",
                            "artistName": "Sơn Tùng M-TP",
                            "collectionName": "Single",
                            "trackTimeMillis": 233000,
                            "artworkUrl100": "https://img/100x100bb.jpg",
                            "previewUrl": "https://preview/lt.m4a",
                        },
                    ]
                }
            return None

        with patch.object(music_mod, "_fetch_json", side_effect=fake_fetch_json):
            tracks = await music_mod.search_tracks("Sơn Tùng", limit=5, session=object())

        self.assertEqual(len(tracks), 2)
        self.assertEqual(tracks[0]["title"], "Nơi Này Có Anh")
        self.assertEqual(tracks[0]["source"], "Deezer")
        self.assertEqual(tracks[1]["title"], "Lạc Trôi")
        self.assertEqual(tracks[1]["source"], "iTunes")
        self.assertIn("500x500bb", tracks[1]["cover"])

    async def test_search_lyrics_lrclib_and_snippet_extraction(self):
        lrclib_payload = [
            {
                "trackName": "Waiting For You",
                "artistName": "MONO",
                "albumName": "22",
                "duration": 265,
                "plainLyrics": "Rằng người là ánh nắng\nChiều tà dịu êm trôi qua\nMột mình anh lang thang phố vắng\nNgóng trông em về đây",
            }
        ]
        with patch.object(music_mod, "_fetch_json", new=AsyncMock(return_value=lrclib_payload)):
            hits = await music_mod.search_lyrics_lrclib("lang thang phố vắng", session=object())

        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["title"], "Waiting For You")
        snippet = music_mod.extract_lyric_snippet(hits[0]["plainLyrics"], "lang thang phố vắng")
        self.assertIn("lang thang phố vắng", snippet)

    async def test_identify_audio_audd_success_and_quota_error(self):
        ok_payload = {
            "status": "success",
            "result": {
                "title": "See Tình",
                "artist": "Hoàng Thùy Linh",
                "album": "LINK",
                "spotify": {
                    "duration_ms": 185000,
                    "preview_url": "https://preview/seetinh.mp3",
                    "external_urls": {"spotify": "https://open.spotify.com/track/xyz"},
                    "album": {"images": [{"url": "https://img/seetinh.jpg"}]},
                },
            },
        }
        track, err = await music_mod.identify_audio_audd(
            b"fake-mp3-bytes",
            api_token="real-token",
            session=_FakeSession(ok_payload),
        )
        self.assertEqual(err, "")
        self.assertIsNotNone(track)
        self.assertEqual(track["title"], "See Tình")
        self.assertEqual(track["spotifyUrl"], "https://open.spotify.com/track/xyz")

        quota_payload = {
            "status": "error",
            "error": {"error_code": 901, "error_message": "No api_token passed"},
        }
        track2, err2 = await music_mod.identify_audio_audd(
            b"fake-mp3-bytes",
            api_token="",
            session=_FakeSession(quota_payload),
        )
        self.assertIsNone(track2)
        self.assertIn("AUDD_API_TOKEN", err2)

    async def test_recommend_tracks_by_mood_filters_hallucinated_songs(self):
        fake_ai_reply = (
            '[{"title": "Real Song", "artist": "Real Artist", "reason": "Hợp đêm mưa"},'
            '{"title": "Fake Song", "artist": "Ghost", "reason": "Không tồn tại"}]'
        )

        async def fake_search_tracks(query, limit=6, session=None):
            if "Real Song" in query:
                return [{
                    "title": "Real Song",
                    "artist": "Real Artist",
                    "album": "Rainy",
                    "durationSec": 210,
                    "cover": "",
                    "previewUrl": "",
                    "youtubeUrl": "https://youtube.com",
                    "spotifyUrl": "https://spotify.com",
                    "deezerUrl": "",
                    "source": "Deezer",
                }]
            return []

        with patch.object(music_mod, "complete_text", new=AsyncMock(return_value=fake_ai_reply)), \
             patch.object(music_mod, "search_tracks", side_effect=fake_search_tracks):
            results = await music_mod.recommend_tracks_by_mood("đêm mưa", user_id=123, limit=5)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Real Song")
        self.assertEqual(results[0]["reason"], "Hợp đêm mưa")

    async def test_music_library_add_with_custom_title_list_and_delete(self):
        old_db_path = database.DB_PATH
        with tempfile.TemporaryDirectory() as tmp:
            database.DB_PATH = str(Path(tmp) / "test_music.db")
            try:
                cog = music_mod.MusicDiscovery()
                sent: list[tuple[tuple, dict]] = []

                async def fake_send(*args, **kwargs):
                    sent.append((args, kwargs))

                ctx = SimpleNamespace(
                    defer=AsyncMock(),
                    send=fake_send,
                    guild=SimpleNamespace(id=999),
                    author=SimpleNamespace(id=42, display_name="Khoa"),
                    message=None,
                )

                await cog.music.callback(
                    cog,
                    ctx,
                    query="Lofi Study Mix",
                    add="https://open.spotify.com/track/abc123",
                )
                self.assertIn("Đã thêm vào kho nhạc server", sent[-1][0][0])

                await cog.music.callback(cog, ctx)
                emb = sent[-1][1]["embed"]
                self.assertIn("Lofi Study Mix", emb.description)

                await cog.music.callback(cog, ctx, delete="1")
                self.assertIn("Đã xoá mục", sent[-1][0][0])
            finally:
                database.DB_PATH = old_db_path

    def test_voice_music_bot_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ENABLE_VOICE_MUSIC_BOT", None)
            self.assertFalse(music_bot._voice_music_enabled())


if __name__ == "__main__":
    unittest.main()
