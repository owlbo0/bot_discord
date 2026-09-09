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

YTDL_BASE_OPTIONS = {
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

        # Handle direct search query (prefix with ytsearch: if not a direct URL)
        if not clean_query.startswith(("http://", "https://")):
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
        title = await _extract_spotify_query(clean_query)
        return title, [TrackInfo(title=title, query_or_url=title)]

    # Check if query is a playlist URL (contains list= or /playlist? or /sets/)
    is_playlist_url = any(k in clean_query.lower() for k in ("list=", "/playlist", "/sets/"))

    if is_playlist_url:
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
                t_title = entry.get("title") or "Bài hát không tên"
                t_url = entry.get("url") or entry.get("webpage_url") or entry.get("id")
                if t_url and not str(t_url).startswith("http"):
                    t_url = f"https://www.youtube.com/watch?v={t_url}"
                dur = entry.get("duration") or 0
                tracks.append(TrackInfo(title=t_title, query_or_url=t_url, duration=dur, webpage_url=t_url))
                if len(tracks) >= max_playlist_items:
                    break
            if tracks:
                return pl_title, tracks

    # Single track or normal search
    clean_search = clean_query if clean_query.startswith(("http://", "https://")) else f"ytsearch:{clean_query}"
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


async def _extract_spotify_query(url: str) -> str:
    """Best-effort extraction of song title from Spotify URL."""
    try:
        parsed = urllib.parse.urlparse(url)
        path_parts = [p for p in parsed.path.split("/") if p]
        if len(path_parts) >= 2 and path_parts[0] == "track":
            track_id = path_parts[1].split("?")[0]
            # Use public oEmbed to get title without requiring Spotify API keys
            import aiohttp
            oembed_url = f"https://open.spotify.com/oembed?url=https://open.spotify.com/track/{track_id}"
            async with aiohttp.ClientSession() as session:
                async with session.get(oembed_url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status == 200:
                        json_data = await resp.json()
                        title = json_data.get("title")
                        if title:
                            return title
    except Exception:
        pass
    # Fallback to general query
    return url


async def synthesize_vietnamese_tts(
    text: str,
    voice: str = "vi-VN-HoaiMyNeural",
    rate: str = "+0%",
) -> str:
    """
    Synthesize text into speech using Microsoft Edge TTS (Vietnamese).
    Returns the absolute path to the generated temporary mp3 file.
    """
    clean_text = text.strip()
    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".mp3",
        dir=str(AUDIO_CACHE_DIR),
    )
    temp_path = temp_file.name
    temp_file.close()

    comm = edge_tts.Communicate(clean_text, voice=voice, rate=rate)
    await comm.save(temp_path)
    return temp_path


def create_local_audio_source(filepath: str, volume: float = 0.9) -> discord.PCMVolumeTransformer:
    """Create a PCM audio source from a local audio file (e.g. TTS mp3)."""
    return discord.PCMVolumeTransformer(
        discord.FFmpegPCMAudio(filepath, executable=FFMPEG_PATH),
        volume=volume,
    )
