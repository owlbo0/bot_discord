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

YTDL_FORMAT_OPTIONS = {
    "format": "bestaudio/best",
    "outtmpl": "%(extractor)s-%(id)s-%(title)s.%(ext)s",
    "restrictfilenames": True,
    "noplaylist": True,
    "nocheckcertificate": True,
    "ignoreerrors": False,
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

ytdl = yt_dlp.YoutubeDL(YTDL_FORMAT_OPTIONS)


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
        # Handle Spotify links: convert to YouTube search query
        if "spotify.com" in clean_query.lower():
            clean_query = await _extract_spotify_query(clean_query)

        # Handle direct search query (prefix with ytsearch: if not a direct URL)
        if not clean_query.startswith(("http://", "https://")):
            clean_query = f"ytsearch:{clean_query}"

        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(clean_query, download=False))
        if "entries" in data:
            # take first item from a search playlist
            data = data["entries"][0]

        source_url = data["url"]
        return cls(
            discord.FFmpegPCMAudio(source_url, executable=FFMPEG_PATH, **FFMPEG_OPTIONS),
            data=data,
            volume=volume,
        )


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
