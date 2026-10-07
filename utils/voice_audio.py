"""Audio extraction & TTS synthesis for Discord Voice playback."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import re
import shutil
import tempfile
import urllib.parse
import discord
import edge_tts
import yt_dlp

AUDIO_CACHE_DIR = Path(__file__).resolve().parents[1] / "audio_cache"
AUDIO_CACHE_DIR.mkdir(exist_ok=True)

# Find FFmpeg binary: check project root first, then system PATH
PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_FFMPEG = PROJECT_ROOT / "ffmpeg.exe"
if LOCAL_FFMPEG.exists():
    FFMPEG_PATH = str(LOCAL_FFMPEG)
else:
    FFMPEG_PATH = shutil.which("ffmpeg") or "ffmpeg"

COOKIE_FILE = PROJECT_ROOT / "cookies.txt"

YTDL_BASE_OPTIONS: dict = {
    "format": "bestaudio/best",
    "outtmpl": "%(extractor)s-%(id)s-%(title)s.%(ext)s",
    "restrictfilenames": True,
    "nocheckcertificate": True,
    "ignoreerrors": True,
    "logtostderr": False,
    "quiet": True,
    "no_warnings": True,
    "default_search": "auto",
    "source_address": "0.0.0.0",
    "extractor_args": {
        "youtube": {
            "player_client": ["mweb", "ios", "android"],
        }
    },
}

if COOKIE_FILE.exists():
    YTDL_BASE_OPTIONS["cookiefile"] = str(COOKIE_FILE)
    # When cookies are present, web client works best
    YTDL_BASE_OPTIONS["extractor_args"] = {
        "youtube": {
            "player_client": ["web", "mweb"],
        }
    }
elif os.getenv("YOUTUBE_COOKIES_BROWSER"):
    YTDL_BASE_OPTIONS["cookiesfrombrowser"] = (os.getenv("YOUTUBE_COOKIES_BROWSER"),)
    YTDL_BASE_OPTIONS["extractor_args"] = {
        "youtube": {
            "player_client": ["web", "mweb"],
        }
    }

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn -loglevel error",
}

ytdl_single = yt_dlp.YoutubeDL({**YTDL_BASE_OPTIONS, "noplaylist": True})
ytdl_playlist = yt_dlp.YoutubeDL({**YTDL_BASE_OPTIONS, "extract_flat": "in_playlist"})


class TrackInfo:
    def __init__(self, title: str, query_or_url: str, duration: int = 0, webpage_url: str = ""):
        self.title = title
        self.query_or_url = query_or_url
        self.duration = duration
        self.webpage_url = webpage_url


class YTDLSource(discord.PCMVolumeTransformer):
    """Audio source created via yt-dlp stream."""

    def __init__(self, source: discord.AudioSource, *, data: dict, volume: float = 0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get("title", "Không rõ tiêu đề")
        self.url = data.get("url", "")
        self.duration = data.get("duration", 0)
        self.webpage_url = data.get("webpage_url", "")

    @classmethod
    async def from_query(cls, query: str, *, loop: asyncio.AbstractEventLoop | None = None, volume: float = 0.5) -> "YTDLSource":
        """Extract stream url from YouTube, SoundCloud, or Spotify search term."""
        loop = loop or asyncio.get_event_loop()

        clean_query = query.strip()
        # Handle Spotify track links
        if "spotify.com" in clean_query.lower():
            clean_query = await _extract_spotify_query(clean_query)

        # Handle direct search query (prefix with ytsearch: if not a URL or search keyword)
        if not clean_query.startswith(("http://", "https://", "ytsearch:", "ytsearch1:", "scsearch:")):
            clean_query = f"ytsearch:{clean_query}"

        data = await loop.run_in_executor(None, lambda: ytdl_single.extract_info(clean_query, download=False))
        if not data:
            raise ValueError("Không thể lấy dữ liệu âm thanh từ link hoặc từ khóa này.")

        if "entries" in data:
            if not data["entries"]:
                raise ValueError("Không tìm thấy bài hát nào.")
            data = data["entries"][0]

        source_url = data.get("url")
        if not source_url:
            raise ValueError("Không tìm thấy luồng âm thanh trực tiếp (Direct Audio Stream).")

        return cls(
            discord.FFmpegPCMAudio(source_url, executable=FFMPEG_PATH, **FFMPEG_OPTIONS),
            data=data,
            volume=volume,
        )


async def extract_tracks_from_query(
    query: str,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
    max_playlist_items: int = 50,
) -> tuple[str, list[TrackInfo]]:
    """
    Extract one or multiple tracks (if playlist) from a URL or search query.
    Returns: (playlist_title or song_title, list of TrackInfo)
    """
    loop = loop or asyncio.get_event_loop()
    clean_query = query.strip()

    # Spotify check
    if "spotify.com" in clean_query.lower():
        sp_title, sp_tracks = await _extract_spotify_data(clean_query, loop=loop, max_items=max_playlist_items)
        if sp_tracks:
            return sp_title, sp_tracks

    # Check if query is a playlist URL (contains list= or /playlist? or /sets/)
    is_playlist_url = any(k in clean_query.lower() for k in ("list=", "/playlist", "/sets/"))

    if is_playlist_url:
        limit = 25 if "list=rd" in clean_query.lower() else max_playlist_items
        data = await loop.run_in_executor(
            None,
            lambda: ytdl_playlist.extract_info(clean_query, download=False),
        )
        if data and "entries" in data and data["entries"]:
            pl_title = data.get("title") or "Playlist"
            tracks: list[TrackInfo] = []
            for entry in data["entries"]:
                if not entry:
                    continue
                t_title = entry.get("title") or "Unknown track"
                t_url = entry.get("url") or entry.get("webpage_url") or entry.get("id")
                if t_url and not str(t_url).startswith("http"):
                    t_url = f"https://www.youtube.com/watch?v={t_url}"
                dur = entry.get("duration") or 0
                tracks.append(TrackInfo(title=t_title, query_or_url=t_url, duration=dur, webpage_url=t_url))
                if len(tracks) >= limit:
                    break
            if tracks:
                return pl_title, tracks

    # Single track or normal search
    clean_search = clean_query if clean_query.startswith(("http://", "https://", "ytsearch:", "ytsearch1:", "scsearch:")) else f"ytsearch:{clean_query}"
    data = await loop.run_in_executor(
        None,
        lambda: ytdl_single.extract_info(clean_search, download=False),
    )
    if not data:
        raise ValueError("Không tìm thấy bài hát từ liên kết hoặc từ khóa này.")

    if "entries" in data:
        if not data["entries"]:
            raise ValueError("Không tìm thấy kết quả phù hợp.")
        data = data["entries"][0]

    title = data.get("title") or "Không rõ tiêu đề"
    webpage = data.get("webpage_url") or clean_query
    dur = data.get("duration") or 0
    return title, [TrackInfo(title=title, query_or_url=webpage, duration=dur, webpage_url=webpage)]


async def get_autoplay_recommendations(
    current_title: str,
    current_url: str = "",
    played_history: set[str] | None = None,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
    max_results: int = 5,
) -> list[TrackInfo]:
    """
    Find recommended/similar songs based on current song (YouTube Mix or related search).
    Filters out songs present in played_history to prevent repeating recently played tracks.
    """
    loop = loop or asyncio.get_event_loop()
    played_history = played_history or set()
    recommendations: list[TrackInfo] = []

    # 1. Try extracting YouTube video ID to use YouTube Mix (list=RD{video_id})
    video_id = None
    yt_match = re.search(r"(?:v=|\/|youtu\.be\/)([a-zA-Z0-9_-]{11})", current_url or "")
    if yt_match:
        video_id = yt_match.group(1)

    if video_id:
        mix_url = f"https://www.youtube.com/watch?v={video_id}&list=RD{video_id}"
        try:
            data = await loop.run_in_executor(
                None,
                lambda: ytdl_playlist.extract_info(mix_url, download=False),
            )
            if data and "entries" in data and data["entries"]:
                for entry in data["entries"]:
                    if not entry:
                        continue
                    t_id = entry.get("id") or ""
                    t_title = entry.get("title") or ""
                    t_url = entry.get("url") or entry.get("webpage_url") or t_id
                    if t_url and not str(t_url).startswith("http"):
                        t_url = f"https://www.youtube.com/watch?v={t_url}"
                    dur = entry.get("duration") or 0

                    norm_title = t_title.lower().strip()
                    if t_id and t_id in played_history:
                        continue
                    if t_url and t_url in played_history:
                        continue
                    if norm_title and norm_title in played_history:
                        continue

                    recommendations.append(TrackInfo(title=t_title, query_or_url=t_url, duration=dur, webpage_url=t_url))
                    if len(recommendations) >= max_results:
                        break
        except Exception as e:
            print(f"[Autoplay] YouTube mix extraction error: {e}")

    # 2. Fallback: Search for related songs if mix was empty or failed
    if not recommendations and current_title:
        clean_name = re.sub(r"[\(\[\{].*?[\)\]\}]", "", current_title)
        clean_name = re.sub(r"(official|music video|mv|lyric|lyrics|audio|4k|hd|remix)", "", clean_name, flags=re.IGNORECASE).strip()
        search_query = f"ytsearch10:{clean_name} song"

        try:
            data = await loop.run_in_executor(
                None,
                lambda: ytdl_playlist.extract_info(search_query, download=False),
            )
            if data and "entries" in data and data["entries"]:
                for entry in data["entries"]:
                    if not entry:
                        continue
                    t_id = entry.get("id") or ""
                    t_title = entry.get("title") or ""
                    t_url = entry.get("url") or entry.get("webpage_url") or t_id
                    if t_url and not str(t_url).startswith("http"):
                        t_url = f"https://www.youtube.com/watch?v={t_url}"
                    dur = entry.get("duration") or 0

                    norm_title = t_title.lower().strip()
                    if t_id and t_id in played_history:
                        continue
                    if t_url and t_url in played_history:
                        continue
                    if norm_title and norm_title in played_history:
                        continue

                    recommendations.append(TrackInfo(title=t_title, query_or_url=t_url, duration=dur, webpage_url=t_url))
                    if len(recommendations) >= max_results:
                        break
        except Exception as e:
            print(f"[Autoplay] Search recommendation error: {e}")

    return recommendations


async def _extract_spotify_data(
    url: str,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
    max_items: int = 50,
) -> tuple[str, list[TrackInfo]]:
    """
    Extract song or playlist information from a Spotify URL.
    Returns: (title, list of TrackInfo)
    """
    loop = loop or asyncio.get_event_loop()
    try:
        parsed = urllib.parse.urlparse(url)
        path_parts = [p for p in parsed.path.split("/") if p]
        if path_parts and path_parts[0].startswith("intl-"):
            path_parts = path_parts[1:]

        if len(path_parts) >= 2:
            entity_type = path_parts[0].lower()
            entity_id = path_parts[1].split("?")[0]

            if entity_type == "playlist":
                from spotapi.playlist import PublicPlaylist

                def _fetch_playlist():
                    pl = PublicPlaylist(entity_id)
                    return pl.get_playlist_info(limit=max_items)

                info = await loop.run_in_executor(None, _fetch_playlist)
                v2 = info.get("data", {}).get("playlistV2", {})
                pl_title = v2.get("name") or "Spotify Playlist"
                items = v2.get("content", {}).get("items", [])
                tracks: list[TrackInfo] = []
                for it in items:
                    data = it.get("itemV2", {}).get("data", {})
                    t_name = data.get("name")
                    if not t_name:
                        continue
                    artists = [a.get("profile", {}).get("name") for a in data.get("artists", {}).get("items", [])]
                    art_str = ", ".join(filter(None, artists))
                    search_str = f"{t_name} {art_str}".strip() if art_str else t_name
                    dur = int(data.get("trackDuration", {}).get("totalMilliseconds", 0) / 1000)
                    tracks.append(TrackInfo(title=search_str, query_or_url=f"ytsearch:{search_str}", duration=dur, webpage_url=url))
                    if len(tracks) >= max_items:
                        break
                if tracks:
                    return pl_title, tracks

            elif entity_type == "album":
                from spotapi.album import PublicAlbum

                def _fetch_album():
                    alb = PublicAlbum(entity_id)
                    return alb.get_album_info(limit=max_items)

                info = await loop.run_in_executor(None, _fetch_album)
                u = info.get("data", {}).get("albumUnion", {})
                alb_title = u.get("name") or "Spotify Album"
                items = u.get("tracksV2", {}).get("items", [])
                tracks: list[TrackInfo] = []
                for it in items:
                    t = it.get("track", {})
                    t_name = t.get("name")
                    if not t_name:
                        continue
                    artists = [a.get("profile", {}).get("name") for a in t.get("artists", {}).get("items", [])]
                    art_str = ", ".join(filter(None, artists))
                    search_str = f"{t_name} {art_str}".strip() if art_str else t_name
                    dur = int(t.get("duration", {}).get("totalMilliseconds", 0) / 1000)
                    tracks.append(TrackInfo(title=search_str, query_or_url=f"ytsearch:{search_str}", duration=dur, webpage_url=url))
                    if len(tracks) >= max_items:
                        break
                if tracks:
                    return alb_title, tracks

            elif entity_type == "track":
                # First try oEmbed for speed and reliability
                import aiohttp
                oembed_url = f"https://open.spotify.com/oembed?url=https://open.spotify.com/track/{entity_id}"
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(oembed_url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                            if resp.status == 200:
                                json_data = await resp.json()
                                title = json_data.get("title")
                                if title:
                                    return title, [TrackInfo(title=title, query_or_url=f"ytsearch:{title}", webpage_url=url)]
                except Exception:
                    pass

                # Fallback to spotapi Song
                from spotapi.song import Song

                def _fetch_track():
                    s = Song()
                    return s.get_track_info(entity_id)

                info = await loop.run_in_executor(None, _fetch_track)
                tu = info.get("data", {}).get("trackUnion", {})
                t_name = tu.get("name")
                if t_name:
                    artists = []
                    if tu.get("firstArtist", {}).get("items"):
                        artists.extend([a.get("profile", {}).get("name") for a in tu["firstArtist"]["items"]])
                    if tu.get("otherArtists", {}).get("items"):
                        artists.extend([a.get("profile", {}).get("name") for a in tu["otherArtists"]["items"]])
                    art_str = ", ".join(filter(None, artists))
                    search_str = f"{t_name} {art_str}".strip() if art_str else t_name
                    return search_str, [TrackInfo(title=search_str, query_or_url=f"ytsearch:{search_str}", webpage_url=url)]
    except Exception as e:
        print(f"[Spotify] Extraction error: {e}")

    # Ultimate fallback: return search query using raw url stripped to prevent yt-dlp DRM crash
    fallback_title = "Spotify Music"
    return fallback_title, [TrackInfo(title=fallback_title, query_or_url=f"ytsearch:{url}", webpage_url=url)]


async def _extract_spotify_query(url: str) -> str:
    """Best-effort extraction of song title from Spotify URL for single queries."""
    title, tracks = await _extract_spotify_data(url, max_items=1)
    if tracks:
        return tracks[0].title
    return url


FEMALE_VOICES = {
    "vn": {
        "id": "vi-VN-HoaiMyNeural",
        "name": "Việt Nam",
        "voice_name": "Hoài My",
        "flag": "[VN]",
        "desc": "Trong trẻo, tự nhiên chuẩn MC phát thanh viên",
    },
    "jp": {
        "id": "ja-JP-NanamiNeural",
        "name": "Nhật Bản",
        "voice_name": "Nanami",
        "flag": "[JP]",
        "desc": "Ngọt ngào, đáng yêu, phong cách Anime / Waifu",
    },
    "us": {
        "id": "en-US-AnaNeural",
        "name": "Mỹ (English)",
        "voice_name": "Ana",
        "flag": "[US]",
        "desc": "Dễ thương, trẻ trung, hoạt hình",
    },
    "kr": {
        "id": "ko-KR-SunHiNeural",
        "name": "Hàn Quốc",
        "voice_name": "SunHi",
        "flag": "[KR]",
        "desc": "Dịu dàng, tình cảm, chuẩn phim K-Drama",
    },
    "cn": {
        "id": "zh-CN-XiaoxiaoNeural",
        "name": "Trung Quốc",
        "voice_name": "Xiaoxiao",
        "flag": "[CN]",
        "desc": "Biểu cảm cao, ngọt ngào, truyền cảm",
    },
    "fr": {
        "id": "fr-FR-DeniseNeural",
        "name": "Pháp",
        "voice_name": "Denise",
        "flag": "[FR]",
        "desc": "Thanh lịch, lãng mạn, âm điệu Paris",
    },
    "de": {
        "id": "de-DE-KatjaNeural",
        "name": "Đức",
        "voice_name": "Katja",
        "flag": "[DE]",
        "desc": "Rõ ràng, dứt khoát, âm điệu Đức",
    },
    "ru": {
        "id": "ru-RU-SvetlanaNeural",
        "name": "Nga",
        "voice_name": "Svetlana",
        "flag": "[RU]",
        "desc": "Trầm ấm, dịu dàng Đông Âu",
    },
}

DEFAULT_FEMALE_VOICE = "vi-VN-HoaiMyNeural"


def resolve_female_voice(voice_or_key: str | None) -> str:
    """Chuyển đổi mã quốc gia (vd: 'jp', 'vn') hoặc tên giọng sang Voice ID chuẩn của Edge TTS."""
    if not voice_or_key:
        return DEFAULT_FEMALE_VOICE
    key = voice_or_key.lower().strip()
    if key in FEMALE_VOICES:
        return FEMALE_VOICES[key]["id"]
    for k, v in FEMALE_VOICES.items():
        if key in (v["id"].lower(), v["voice_name"].lower(), v["name"].lower()):
            return v["id"]
    return voice_or_key


def sanitize_tts_text(text: str) -> str:
    """Chuẩn hóa văn bản trước khi đưa vào Edge-TTS để chống lỗi NoAudioReceived."""
    # 1. Chuẩn hóa các dạng cười dính liền (hahaha, HAHAAA, hehehe, kkkk) thành âm tiết có dấu cách
    text = re.sub(r"(?i)\b(ha){2,}[a-z]*\b", "ha ha ha", text)
    text = re.sub(r"(?i)\bha+a{2,}\b", "ha ha ha", text)
    text = re.sub(r"(?i)\b(he){2,}[a-z]*\b", "hê hê hê", text)
    text = re.sub(r"(?i)\b(hu){2,}[a-z]*\b", "hu hu hu", text)
    text = re.sub(r"(?i)\bk{3,}\b", "ha ha", text)

    # 2. Gom các ký tự kéo dài quá 2 lần về mức chuẩn (vd: aloooooo -> aloo, áaaaaa -> áa)
    text = re.sub(r"([a-zA-Z\u00C0-\u1EF9])\1{2,}", r"\1\1", text)

    # 3. Giới hạn 1 từ không lặp liên tiếp quá 3 lần (chống spam 'ha ha ha ha ha ha...')
    words = text.split()
    cleaned_words = []
    prev_word, repeat_count = None, 0
    for w in words:
        w_lower = w.lower()
        if w_lower == prev_word:
            repeat_count += 1
            if repeat_count < 4:
                cleaned_words.append(w)
        else:
            prev_word = w_lower
            repeat_count = 1
            cleaned_words.append(w)
    text = " ".join(cleaned_words)

    # 4. Giới hạn độ dài an toàn tối đa 350 ký tự cho một lượt nói để không bị timeout WebSocket
    if len(text) > 350:
        text = text[:350].rsplit(" ", 1)[0] + "..."

    return text.strip()


async def synthesize_vietnamese_tts(
    text: str,
    voice: str = DEFAULT_FEMALE_VOICE,
    rate: str = "+0%",
) -> str:
    """
    Synthesize text into speech using Microsoft Edge TTS (Female Voices).
    Returns the absolute path to the generated temporary mp3 file.
    """
    real_voice = resolve_female_voice(voice)
    clean_text = text.strip()
    # Remove unsupported SSML/XML tags and markdown formatting that might break TTS
    clean_text = re.sub(r"<[^>]+>", " ", clean_text)
    clean_text = re.sub(r"[*_~`#|]+", " ", clean_text).strip()
    clean_text = sanitize_tts_text(clean_text)

    # Check if text contains actual pronounceable alphanumeric characters
    has_words = bool(re.search(r"[\w\d\u00C0-\u1EF9]", clean_text, re.UNICODE))
    if not has_words:
        clean_text = "Không có nội dung để đọc"

    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".mp3",
        dir=str(AUDIO_CACHE_DIR),
    )
    temp_path = temp_file.name
    temp_file.close()

    # --- Tầng 1: Edge-TTS với retry + exponential backoff (giữ nguyên giọng nữ người dùng chọn) ---
    simple_text = re.sub(r"[^\w\s\u00C0-\u1EF9]", " ", clean_text).strip() or clean_text
    attempts: list[tuple[str, str]] = [
        (clean_text, real_voice),
        (clean_text, real_voice),
        (simple_text, real_voice),
    ]
    if real_voice != DEFAULT_FEMALE_VOICE:
        attempts.append((clean_text, DEFAULT_FEMALE_VOICE))

    last_error: Exception | None = None
    for idx, (attempt_text, attempt_voice) in enumerate(attempts):
        try:
            comm = edge_tts.Communicate(attempt_text, voice=attempt_voice, rate=rate)
            await comm.save(temp_path)
            if os.path.getsize(temp_path) > 0:
                return temp_path
        except Exception as e:
            last_error = e
            print(f"[Xyallia TTS] Edge-TTS attempt {idx + 1} failed: {e}")
            await asyncio.sleep(0.4 * (idx + 1))

    # --- Tầng 2: Google Translate TTS qua HTTP (chạy trong thread để không chặn event loop) ---
    lang = _voice_to_google_lang(real_voice)
    try:
        audio_bytes = await asyncio.to_thread(_google_tts_bytes, clean_text, lang)
        if audio_bytes:
            with open(temp_path, "wb") as f:
                f.write(audio_bytes)
            print("[Xyallia TTS] Edge-TTS kept failing -> used Google TTS fallback.")
            return temp_path
    except Exception as g_err:
        print(f"[Xyallia TTS] Google TTS fallback failed: {g_err}")

    try:
        os.remove(temp_path)
    except OSError:
        pass
    raise last_error or RuntimeError("Không thể tạo giọng nói.")


def _voice_to_google_lang(voice_id: str) -> str:
    """vi-VN-HoaiMyNeural -> 'vi', ja-JP-NanamiNeural -> 'ja', zh-CN-... -> 'zh-CN'."""
    parts = voice_id.split("-")
    if not parts or not parts[0]:
        return "vi"
    if parts[0].lower() == "zh" and len(parts) > 1:
        return f"zh-{parts[1].upper()}"
    return parts[0].lower()


def _google_tts_bytes(text: str, lang: str) -> bytes:
    """Gọi Google Translate TTS (giới hạn ~200 ký tự/lượt), ghép các đoạn MP3 lại."""
    import urllib.request

    chunks: list[str] = []
    current = ""
    for word in text.split():
        if len(current) + len(word) + 1 > 190:
            if current:
                chunks.append(current)
            current = word[:190]
        else:
            current = f"{current} {word}".strip()
    if current:
        chunks.append(current)

    data = b""
    for chunk in chunks:
        url = (
            "https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob"
            f"&tl={urllib.parse.quote(lang)}&q={urllib.parse.quote(chunk)}"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data += resp.read()
    return data


# Alias for generalized TTS synthesis
synthesize_tts = synthesize_vietnamese_tts


def create_local_audio_source(filepath: str, volume: float = 0.9) -> discord.PCMVolumeTransformer:
    """Create a PCM audio source from a local audio file (e.g. TTS mp3)."""
    return discord.PCMVolumeTransformer(
        discord.FFmpegPCMAudio(filepath, executable=FFMPEG_PATH),
        volume=volume,
    )
