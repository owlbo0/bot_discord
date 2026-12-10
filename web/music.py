"""Music Discovery Cog for Xyallia:
- Track search (Deezer + iTunes public APIs, zero API key required)
- Lyrics cross-check & identification (LRCLIB public API + AI fallback)
- Audio file identification (.mp3, .mp4, .ogg, .wav, .m4a, .webm via FFmpeg + AudD API)
- Mood-based track recommendations (AI Router + Deezer/iTunes verification)
- Shared server music library (add / delete / list)
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlsplit

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

from config import local_now
from db.database import connection
from utils.ai_router import complete_json, complete_text

logger = logging.getLogger(__name__)

ALLOWED_AUDIO_EXTS = {".mp3", ".mp4", ".ogg", ".wav", ".m4a", ".webm", ".flac", ".aac"}
MAX_AUDIO_BYTES = 25 * 1024 * 1024
HTTP_TIMEOUT = aiohttp.ClientTimeout(total=12)
AUDD_TIMEOUT = aiohttp.ClientTimeout(total=22)


def _norm_key(title: str, artist: str) -> str:
    s = f"{title} {artist}".lower()
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s)
    s = re.sub(r"[^a-z0-9\u00c0-\u024f\u1e00-\u1eff]+", " ", s).strip()
    return s


def format_duration(seconds: int | float | None) -> str:
    sec = max(0, int(seconds or 0))
    if not sec:
        return "--:--"
    m, s = divmod(sec, 60)
    return f"{m}:{s:02d}"


def build_platform_links(title: str, artist: str, *, spotify_url: str = "", youtube_url: str = "", deezer_url: str = "") -> dict[str, str]:
    q = quote_plus(f"{title} {artist}".strip())
    return {
        "youtube": youtube_url or f"https://www.youtube.com/results?search_query={q}",
        "spotify": spotify_url or f"https://open.spotify.com/search/{q}",
        "deezer": deezer_url or "",
    }


async def _fetch_json(session: aiohttp.ClientSession, url: str, params: dict[str, Any] | None = None) -> Any:
    try:
        async with session.get(url, params=params, headers={"User-Agent": "XyalliaMusicDiscovery/1.0"}) as resp:
            if resp.status != 200:
                return None
            return await resp.json(content_type=None)
    except Exception as exc:
        logger.debug("Music API fetch failed for %s: %s", url, exc)
        return None


async def search_deezer(session: aiohttp.ClientSession, query: str, limit: int = 6) -> list[dict[str, Any]]:
    data = await _fetch_json(session, "https://api.deezer.com/search", {"q": query, "limit": limit})
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        artist_obj = row.get("artist") if isinstance(row.get("artist"), dict) else {}
        album_obj = row.get("album") if isinstance(row.get("album"), dict) else {}
        artist = str(artist_obj.get("name") or "").strip()
        if not title or not artist:
            continue
        cover = str(album_obj.get("cover_big") or album_obj.get("cover_medium") or album_obj.get("cover") or "")
        links = build_platform_links(title, artist, deezer_url=str(row.get("link") or ""))
        out.append({
            "title": title,
            "artist": artist,
            "album": str(album_obj.get("title") or "").strip(),
            "durationSec": int(row.get("duration") or 0),
            "cover": cover,
            "previewUrl": str(row.get("preview") or ""),
            "youtubeUrl": links["youtube"],
            "spotifyUrl": links["spotify"],
            "deezerUrl": links["deezer"],
            "source": "Deezer",
        })
    return out


async def search_itunes(session: aiohttp.ClientSession, query: str, limit: int = 6) -> list[dict[str, Any]]:
    data = await _fetch_json(
        session,
        "https://itunes.apple.com/search",
        {"term": query, "media": "music", "entity": "song", "limit": limit},
    )
    items = data.get("results") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out: list[dict[str, Any]] = []
    for row in items:
        if not isinstance(row, dict):
            continue
        title = str(row.get("trackName") or "").strip()
        artist = str(row.get("artistName") or "").strip()
        if not title or not artist:
            continue
        cover = str(row.get("artworkUrl100") or "").replace("100x100bb", "500x500bb")
        links = build_platform_links(title, artist)
        out.append({
            "title": title,
            "artist": artist,
            "album": str(row.get("collectionName") or "").strip(),
            "durationSec": int((row.get("trackTimeMillis") or 0) // 1000),
            "cover": cover,
            "previewUrl": str(row.get("previewUrl") or ""),
            "youtubeUrl": links["youtube"],
            "spotifyUrl": links["spotify"],
            "deezerUrl": "",
            "source": "iTunes",
        })
    return out


async def search_tracks(query: str, limit: int = 6, session: aiohttp.ClientSession | None = None) -> list[dict[str, Any]]:
    clean_q = str(query or "").strip()
    if not clean_q:
        return []

    async def _run(sess: aiohttp.ClientSession) -> list[dict[str, Any]]:
        dz, it = await asyncio.gather(
            search_deezer(sess, clean_q, limit=limit),
            search_itunes(sess, clean_q, limit=limit),
        )
        merged: list[dict[str, Any]] = []
        seen: set[str] = set()
        for track in (*dz, *it):
            key = _norm_key(track["title"], track["artist"])
            if not key or key in seen:
                continue
            seen.add(key)
            merged.append(track)
            if len(merged) >= limit:
                break
        return merged

    if session is not None:
        return await _run(session)
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as own:
        return await _run(own)


async def search_lyrics_lrclib(
    query: str,
    *,
    artist: str = "",
    limit: int = 5,
    session: aiohttp.ClientSession | None = None,
) -> list[dict[str, Any]]:
    clean_q = str(query or "").strip()
    if not clean_q:
        return []
    params: dict[str, Any] = {"q": f"{clean_q} {artist}".strip()}

    async def _run(sess: aiohttp.ClientSession) -> list[dict[str, Any]]:
        data = await _fetch_json(sess, "https://lrclib.net/api/search", params)
        if not isinstance(data, list):
            return []
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in data:
            if not isinstance(row, dict):
                continue
            title = str(row.get("trackName") or row.get("name") or "").strip()
            art = str(row.get("artistName") or "").strip()
            if not title or not art:
                continue
            key = _norm_key(title, art)
            if key in seen:
                continue
            seen.add(key)
            plain = str(row.get("plainLyrics") or "").strip()
            if not plain and row.get("syncedLyrics"):
                plain = re.sub(r"\[\d+:\d+(?:\.\d+)?\]\s*", "", str(row["syncedLyrics"])).strip()
            out.append({
                "title": title,
                "artist": art,
                "album": str(row.get("albumName") or "").strip(),
                "durationSec": int(row.get("duration") or 0),
                "plainLyrics": plain,
            })
            if len(out) >= limit:
                break
        return out

    if session is not None:
        return await _run(session)
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as own:
        return await _run(own)


def _fold_text(value: str) -> str:
    s = unicodedata.normalize("NFKD", str(value or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("đ", "d")
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def _lyric_match_score(plain_lyrics: str, query: str) -> float:
    text = str(plain_lyrics or "").strip()
    q_fold = _fold_text(query)
    if not text or not q_fold:
        return 0.0
    t_fold = _fold_text(text)
    if not t_fold:
        return 0.0
    if q_fold in t_fold:
        return 120.0
    q_words = [w for w in q_fold.split() if len(w) >= 2]
    if not q_words:
        q_words = q_fold.split()
    if not q_words:
        return 0.0

    best_line_score = 0.0
    for raw_ln in text.splitlines():
        ln_fold = _fold_text(raw_ln)
        if not ln_fold:
            continue
        if q_fold in ln_fold:
            return 120.0
        ln_tokens = set(ln_fold.split())
        hits = sum(1 for w in q_words if w in ln_tokens)
        ratio = hits / len(q_words)
        bigrams = sum(
            1 for i in range(len(q_words) - 1)
            if f"{q_words[i]} {q_words[i + 1]}" in ln_fold
        )
        line_score = ratio * 65.0 + bigrams * 12.0
        if line_score > best_line_score:
            best_line_score = line_score

    t_tokens = set(t_fold.split())
    overall_ratio = sum(1 for w in q_words if w in t_tokens) / len(q_words)
    overall_bigrams = sum(
        1 for i in range(len(q_words) - 1)
        if f"{q_words[i]} {q_words[i + 1]}" in t_fold
    )
    if best_line_score >= 42.0:
        return best_line_score
    if overall_ratio >= 0.75 and (len(q_words) <= 2 or overall_bigrams >= 1):
        return overall_ratio * 50.0 + overall_bigrams * 8.0
    return 0.0


def extract_lyric_snippet(plain_lyrics: str, query: str, max_len: int = 240) -> str:
    text = str(plain_lyrics or "").strip()
    if not text:
        return ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    q_fold = _fold_text(query)
    q_words = [w for w in q_fold.split() if len(w) >= 2] or q_fold.split()
    best_idx = -1
    best_score = 0.0
    for idx, ln in enumerate(lines):
        ln_fold = _fold_text(ln)
        if not ln_fold:
            continue
        if q_fold and q_fold in ln_fold:
            best_idx = idx
            best_score = 100.0
            break
        ln_tokens = set(ln_fold.split())
        hits = sum(1 for w in q_words if w in ln_tokens)
        bigrams = sum(
            1 for i in range(len(q_words) - 1)
            if f"{q_words[i]} {q_words[i + 1]}" in ln_fold
        )
        score = hits * 2.0 + bigrams * 4.0
        if score > best_score:
            best_score = score
            best_idx = idx
    if best_idx < 0 or best_score < 2.0:
        return ""
    window = lines[max(0, best_idx - 1): min(len(lines), best_idx + 3)]
    snippet = "\n".join(window)
    return snippet[:max_len] + ("…" if len(snippet) > max_len else "")


_YT_NOISE_RE = re.compile(
    r"(?i)[\(\[\|【][^)\]\|\】]*(?:official|mv|m/v|music\s*video|lyrics?|vietsub|engsub|pinyin|"
    r"full\s*hd|4k|audio|visualizer|karaoke|ost|nhạc\s*phim|live|cover|remix|speed\s*up|slowed)[^)\]\|\】]*[\)\]\|】]?"
)
_YT_TRAILING_TAG_RE = re.compile(
    r"(?i)\s*[-|•·/]+\s*(?:official\s*(?:mv|music\s*video|video|audio)?|lyrics?\s*video|lyrics?|vietsub|full\s*hd|hd|4k).*$"
)
_LYRIC_AI_SCHEMA = {
    "type": "object",
    "properties": {
        "songs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "artist": {"type": "string"},
                    "matched_line": {"type": "string"},
                },
                "required": ["title", "artist", "matched_line"],
            },
        }
    },
    "required": ["songs"],
}


def _parse_youtube_song_entry(entry: dict[str, Any]) -> dict[str, Any] | None:
    raw_title = str(entry.get("title") or "").strip()
    if not raw_title:
        return None
    uploader = str(entry.get("uploader") or entry.get("channel") or "").strip()
    cleaned = _YT_NOISE_RE.sub(" ", raw_title)
    cleaned = _YT_TRAILING_TAG_RE.sub("", cleaned)
    cleaned = re.sub(r"(?i)\b(?:lyrics?|vietsub|official\s*mv|official\s*audio|full\s*hd)\b", " ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -|•·:/")
    if not cleaned:
        cleaned = raw_title

    parts = [p.strip(" -|•·:/") for p in re.split(r"\s+[-–—|]\s+", cleaned, maxsplit=1) if p.strip(" -|•·:/")]
    title = cleaned
    artist = uploader
    if len(parts) == 2:
        left, right = parts
        up_fold = _fold_text(uploader)
        if up_fold and up_fold in _fold_text(left):
            artist, title = left, right
        elif up_fold and up_fold in _fold_text(right):
            title, artist = left, right
        elif len(left.split()) <= 3 and len(right.split()) > len(left.split()):
            artist, title = left, right
        else:
            title, artist = left, right

    vid = str(entry.get("id") or "").strip()
    yt_url = f"https://www.youtube.com/watch?v={vid}" if vid else ""
    cover = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else ""
    dur = int(entry.get("duration") or 0)
    return {
        "title": title[:120],
        "artist": (artist or "YouTube")[:80],
        "rawTitle": raw_title[:160],
        "youtubeUrl": yt_url,
        "cover": cover,
        "durationSec": dur,
    }


def _search_youtube_lyrics_sync(query: str, limit: int = 6) -> list[dict[str, Any]]:
    try:
        import yt_dlp
    except ImportError:
        return []
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{limit}:{query} lyrics", download=False)
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for entry in (info or {}).get("entries") or []:
        if not isinstance(entry, dict):
            continue
        parsed = _parse_youtube_song_entry(entry)
        if parsed:
            out.append(parsed)
    return out


async def _identify_lyrics_ai(lyrics: str, user_id: str | int) -> list[dict[str, str]]:
    try:
        raw = await complete_json(
            "Identify real songs that contain the given lyric snippet (which may have typos or missing Vietnamese diacritics). "
            "Prioritize the most famous original song first. Never invent songs. Output up to 4 real songs matching the schema.",
            [{"text": f"Lyric snippet: {lyrics}"}],
            _LYRIC_AI_SCHEMA,
            user_id=user_id,
        )
        if not isinstance(raw, dict):
            return []
        out: list[dict[str, str]] = []
        for s in (raw.get("songs") or [])[:4]:
            if isinstance(s, dict) and s.get("title") and s.get("artist"):
                out.append({
                    "title": str(s["title"]).strip()[:120],
                    "artist": str(s["artist"]).strip()[:80],
                    "matched_line": str(s.get("matched_line") or "").strip()[:180],
                })
        return out
    except Exception:
        return []


def _titles_overlap(a: str, b: str) -> bool:
    fa, fb = _fold_text(a), _fold_text(b)
    if not fa or not fb:
        return False
    if fa in fb or fb in fa:
        return True
    ta = {w for w in fa.split() if len(w) >= 2}
    tb = {w for w in fb.split() if len(w) >= 2}
    if not ta or not tb:
        return False
    return len(ta & tb) / min(len(ta), len(tb)) >= 0.6


async def identify_tracks_by_lyrics(
    lyrics: str,
    user_id: str | int,
    *,
    limit: int = 5,
) -> list[dict[str, Any]]:
    clean_q = str(lyrics or "").strip()
    if not clean_q:
        return []

    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as sess:
        yt_hits, ai_hits, lrc_direct = await asyncio.gather(
            asyncio.to_thread(_search_youtube_lyrics_sync, clean_q, 6),
            _identify_lyrics_ai(clean_q, user_id),
            search_lyrics_lrclib(clean_q, limit=6, session=sess),
            return_exceptions=True,
        )
        yt_hits = yt_hits if isinstance(yt_hits, list) else []
        ai_hits = ai_hits if isinstance(ai_hits, list) else []
        lrc_direct = lrc_direct if isinstance(lrc_direct, list) else []

        # Merge & count consensus across YouTube (Google lyric index), AI, and lyric-verified LRCLIB.
        pool: dict[str, dict[str, Any]] = {}

        def _add_candidate(title: str, artist: str, *, yt_rank: int | None = None, from_ai: bool = False, lrc_hit: dict | None = None, yt_meta: dict | None = None):
            norm_t = _fold_text(title)
            if not norm_t:
                return
            existing_key = None
            for k, entry in pool.items():
                if _titles_overlap(entry["title"], title) or (
                    _titles_overlap(entry["title"], artist) and _titles_overlap(entry["artist"], title)
                ):
                    existing_key = k
                    break
            key = existing_key or norm_t
            if key not in pool:
                pool[key] = {
                    "title": title,
                    "artist": artist,
                    "ytCount": 0,
                    "bestYtRank": 99,
                    "fromAi": False,
                    "lrcHit": None,
                    "ytMeta": None,
                }
            rec = pool[key]
            if yt_rank is not None:
                rec["ytCount"] += 1
                if yt_rank < rec["bestYtRank"]:
                    rec["bestYtRank"] = yt_rank
                    rec["ytMeta"] = yt_meta
                    if not rec["fromAi"]:
                        rec["title"] = title
                        rec["artist"] = artist
            if from_ai:
                rec["fromAi"] = True
                if rec["ytCount"] == 0:
                    rec["title"] = title
                    rec["artist"] = artist
                elif not rec["artist"] or rec["artist"] == "YouTube":
                    rec["artist"] = artist
            if lrc_hit is not None:
                if rec["lrcHit"] is None or _lyric_match_score(lrc_hit.get("plainLyrics", ""), clean_q) > _lyric_match_score(rec["lrcHit"].get("plainLyrics", ""), clean_q):
                    rec["lrcHit"] = lrc_hit

        for idx, y in enumerate(yt_hits):
            _add_candidate(y["title"], y["artist"], yt_rank=idx, yt_meta=y)
        for a in ai_hits:
            _add_candidate(a["title"], a["artist"], from_ai=True)
        for h in lrc_direct:
            if _lyric_match_score(h.get("plainLyrics", ""), clean_q) >= 42.0:
                _add_candidate(h["title"], h["artist"], lrc_hit=h)

        if not pool:
            return []

        ordered = sorted(
            pool.values(),
            key=lambda c: (
                1 if c["lrcHit"] else 0,
                c["ytCount"],
                1 if c["fromAi"] else 0,
                -c["bestYtRank"],
            ),
            reverse=True,
        )[:6]

        async def _enrich_one(cand: dict[str, Any]) -> tuple[float, dict[str, Any]]:
            q_meta = f"{cand['title']} {cand['artist']}".strip()
            meta_task = search_tracks(q_meta, limit=2, session=sess)
            lrc_task = (
                asyncio.sleep(0, result=[cand["lrcHit"]])
                if cand["lrcHit"] is not None
                else search_lyrics_lrclib(cand["title"], artist=cand["artist"], limit=2, session=sess)
            )
            meta_res, lrc_res = await asyncio.gather(meta_task, lrc_task, return_exceptions=True)
            meta_list = meta_res if isinstance(meta_res, list) else []
            lrc_list = lrc_res if isinstance(lrc_res, list) else []

            matched_meta = None
            for m in meta_list:
                if _titles_overlap(m.get("title", ""), cand["title"]) or _titles_overlap(m.get("title", ""), cand["artist"]):
                    matched_meta = m
                    break

            yt_meta = cand.get("ytMeta") or {}
            if matched_meta:
                track = dict(matched_meta)
                if yt_meta.get("youtubeUrl"):
                    track["youtubeUrl"] = yt_meta["youtubeUrl"]
            else:
                links = build_platform_links(
                    cand["title"],
                    cand["artist"],
                    youtube_url=yt_meta.get("youtubeUrl", ""),
                )
                track = {
                    "title": cand["title"],
                    "artist": cand["artist"],
                    "album": "",
                    "durationSec": yt_meta.get("durationSec", 0),
                    "cover": yt_meta.get("cover", ""),
                    "previewUrl": "",
                    "youtubeUrl": links["youtube"],
                    "spotifyUrl": links["spotify"],
                    "deezerUrl": "",
                    "source": "YouTube" if yt_meta else "AI",
                }

            best_lrc = None
            best_lrc_score = 0.0
            for lh in lrc_list:
                if not isinstance(lh, dict):
                    continue
                if not (_titles_overlap(lh.get("title", ""), track["title"]) or _titles_overlap(lh.get("title", ""), cand["title"])):
                    continue
                sc = _lyric_match_score(lh.get("plainLyrics", ""), clean_q)
                if sc > best_lrc_score or best_lrc is None:
                    best_lrc = lh
                    best_lrc_score = sc

            plain = best_lrc.get("plainLyrics", "") if best_lrc else ""
            snippet = extract_lyric_snippet(plain, clean_q) if best_lrc_score >= 42.0 else ""
            if plain:
                track["plainLyrics"] = plain
            if snippet:
                track["lyricSnippet"] = snippet

            sources = []
            if best_lrc_score >= 42.0:
                sources.append("LRCLIB")
            if cand["ytCount"] > 0:
                sources.append("YouTube")
            if cand["fromAi"] and not sources:
                sources.append("AI")
            track["source"] = " + ".join(sources) or track.get("source", "YouTube")

            total_score = best_lrc_score
            if cand["ytCount"] > 0:
                total_score += 55.0 + min(cand["ytCount"], 4) * 20.0 + max(0, 5 - cand["bestYtRank"]) * 5.0
            if cand["fromAi"]:
                total_score += 20.0 if (cand["ytCount"] > 0 or best_lrc_score >= 42.0) else 5.0
            if _fold_text(track["title"]) in _fold_text(clean_q) or _fold_text(clean_q) in _fold_text(track["title"]):
                total_score += 25.0
            return total_score, track

        enriched = await asyncio.gather(*(_enrich_one(c) for c in ordered), return_exceptions=True)
        scored: list[tuple[float, dict[str, Any]]] = []
        seen_keys: set[str] = set()
        for item in enriched:
            if isinstance(item, Exception):
                continue
            sc, trk = item
            k = tuple(sorted((_fold_text(trk["title"]), _fold_text(trk["artist"]))))
            if k in seen_keys:
                continue
            seen_keys.add(k)
            scored.append((sc, trk))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [trk for sc, trk in scored if sc >= 25.0][:limit] or [trk for _, trk in scored[:limit]]


async def extract_audio_clip_ffmpeg(raw_bytes: bytes, ext: str = ".mp3") -> bytes:
    """Trim uploaded mp3/mp4/ogg/wav/m4a into a compact 12s mono MP3 clip for fast API recognition."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return raw_bytes
    safe_ext = ext if ext.startswith(".") and ext.lower() in ALLOWED_AUDIO_EXTS else ".bin"
    with tempfile.TemporaryDirectory() as tmp:
        in_path = Path(tmp) / f"input{safe_ext}"
        in_path.write_bytes(raw_bytes)
        proc = await asyncio.create_subprocess_exec(
            ffmpeg_bin,
            "-y",
            "-i", str(in_path),
            "-t", "12",
            "-vn",
            "-ac", "1",
            "-ar", "22050",
            "-b:a", "64k",
            "-f", "mp3",
            "pipe:1",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15)
        if proc.returncode == 0 and stdout:
            return stdout
    return raw_bytes


async def identify_audio_audd(
    clip_bytes: bytes,
    *,
    filename: str = "clip.mp3",
    api_token: str | None = None,
    session: aiohttp.ClientSession | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """Identify an audio snippet via AudD API. Returns (track_dict_or_None, error_message)."""
    token = (api_token if api_token is not None else os.getenv("AUDD_API_TOKEN", "")).strip() or "test"

    async def _run(sess: aiohttp.ClientSession) -> tuple[dict[str, Any] | None, str]:
        form = aiohttp.FormData()
        form.add_field("api_token", token)
        form.add_field("return", "spotify,apple_music")
        form.add_field("file", clip_bytes, filename=filename, content_type="audio/mpeg")
        try:
            async with sess.post("https://api.audd.io/", data=form) as resp:
                data = await resp.json(content_type=None)
        except Exception as exc:
            logger.warning("AudD identify request failed: %s", exc)
            return None, "Không kết nối được tới máy chủ nhận diện âm thanh (AudD). Hãy thử lại sau."

        if not isinstance(data, dict):
            return None, "Phản hồi nhận diện âm thanh không hợp lệ."
        if data.get("status") != "success":
            err_obj = data.get("error") if isinstance(data.get("error"), dict) else {}
            err_code = err_obj.get("error_code")
            if err_code in (900, 901) or token == "test":
                return None, "API nhận diện âm thanh AudD đã hết lượt thử miễn phí hoặc cần cấu hình `AUDD_API_TOKEN` trong file `.env`."
            return None, f"Lỗi API nhận diện âm thanh: {err_obj.get('error_message') or 'không xác định'}."

        res = data.get("result")
        if not isinstance(res, dict) or not res.get("title"):
            return None, "Không nhận diện được bài hát từ đoạn âm thanh này (hãy thử đoạn rõ nhạc/lời 5–12 giây)."

        title = str(res.get("title") or "").strip()
        artist = str(res.get("artist") or "").strip()
        album = str(res.get("album") or "").strip()
        sp = res.get("spotify") if isinstance(res.get("spotify"), dict) else {}
        sp_urls = sp.get("external_urls") if isinstance(sp.get("external_urls"), dict) else {}
        sp_album = sp.get("album") if isinstance(sp.get("album"), dict) else {}
        sp_imgs = sp_album.get("images") if isinstance(sp_album.get("images"), list) else []
        cover = str(sp_imgs[0].get("url") or "") if sp_imgs and isinstance(sp_imgs[0], dict) else ""
        links = build_platform_links(title, artist, spotify_url=str(sp_urls.get("spotify") or ""))
        return {
            "title": title,
            "artist": artist,
            "album": album,
            "durationSec": int((sp.get("duration_ms") or 0) // 1000),
            "cover": cover,
            "previewUrl": str(sp.get("preview_url") or ""),
            "youtubeUrl": links["youtube"],
            "spotifyUrl": links["spotify"],
            "deezerUrl": "",
            "source": "AudD Audio ID",
        }, ""

    if session is not None:
        return await _run(session)
    async with aiohttp.ClientSession(timeout=AUDD_TIMEOUT) as own:
        return await _run(own)


def _extract_json_array(raw_text: str) -> list[dict[str, str]]:
    text = str(raw_text or "").strip()
    m = re.search(r"\[[\s\S]*\]", text)
    if not m:
        return []
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    out: list[dict[str, str]] = []
    for item in parsed:
        if isinstance(item, dict) and item.get("title") and item.get("artist"):
            out.append({
                "title": str(item["title"]).strip(),
                "artist": str(item["artist"]).strip(),
                "reason": str(item.get("reason") or "").strip(),
            })
    return out


async def recommend_tracks_by_mood(mood: str, user_id: str | int, limit: int = 5) -> list[dict[str, Any]]:
    """Ask AI Router for mood-matched tracks, then verify every track on Deezer/iTunes to prevent hallucinations."""
    prompt = (
        f"Đề xuất đúng 6 bài hát có thật phù hợp với tâm trạng/hoàn cảnh: \"{mood}\". "
        "Ưu tiên kết hợp nhạc Việt và nhạc quốc tế nổi tiếng, dễ tìm. "
        "Chỉ trả về đúng 1 mảng JSON hợp lệ (không thêm chữ giải thích bên ngoài), mỗi phần tử có dạng: "
        "[{\"title\": \"Tên bài hát\", \"artist\": \"Tên ca sĩ\", \"reason\": \"1 câu ngắn giải thích vì sao hợp tâm trạng\"}]"
    )
    candidates: list[dict[str, str]] = []
    try:
        raw_reply = await complete_text(
            messages=[{"role": "user", "content": prompt}],
            mode="music_mood",
            user_id=user_id,
            system_prompt="Bạn là chuyên gia tuyển chọn âm nhạc. Chỉ gợi ý các bài hát có thật và trả về JSON thuần.",
            cache_key=f"music_mood:{mood.strip().lower()}",
            cache_ttl=3600,
            temperature=0.7,
            max_tokens=2400,
            timeout_seconds=25.0,
        )
        candidates = _extract_json_array(raw_reply)
    except Exception as exc:
        logger.warning("AI mood recommendation failed, falling back to direct search: %s", exc)

    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as sess:
        if not candidates:
            return await search_tracks(mood, limit=limit, session=sess)

        tasks = [search_tracks(f"{c['title']} {c['artist']}", limit=2, session=sess) for c in candidates[:6]]
        found_lists = await asyncio.gather(*tasks, return_exceptions=True)

        verified: list[dict[str, Any]] = []
        seen: set[str] = set()
        for cand, found in zip(candidates[:6], found_lists):
            if isinstance(found, Exception) or not found:
                continue
            track = dict(found[0])
            key = _norm_key(track["title"], track["artist"])
            if key in seen:
                continue
            seen.add(key)
            if cand.get("reason"):
                track["reason"] = cand["reason"]
            verified.append(track)
            if len(verified) >= limit:
                break

        if not verified:
            return await search_tracks(mood, limit=limit, session=sess)
        return verified


async def _ensure_music_library_table(db) -> None:
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS music_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            url TEXT NOT NULL,
            title TEXT NOT NULL,
            added_by TEXT NOT NULL,
            added_at TEXT NOT NULL
        )
        """
    )


def build_track_embed(
    track: dict[str, Any],
    *,
    header: str = "Thông tin bài hát",
    index: int = 0,
    total: int = 1,
) -> discord.Embed:
    embed = discord.Embed(
        title=f"{track['title']} — {track['artist']}",
        color=discord.Colour(0x2B2D31),
    )
    lines = []
    if track.get("album"):
        lines.append(f"Album: **{track['album']}**")
    if track.get("durationSec"):
        lines.append(f"Thời lượng: **{format_duration(track['durationSec'])}**")
    if track.get("reason"):
        lines.append(f"Hợp tâm trạng: {track['reason']}")
    if track.get("lyricSnippet"):
        lines.append(f"\nĐoạn lời khớp:\n>>> {track['lyricSnippet']}")
    lines.append(f"\nPhát qua Jockie: `m!p {track['title']} - {track['artist']}`")
    embed.description = "\n".join(lines)
    if track.get("cover"):
        embed.set_thumbnail(url=track["cover"])
    footer = header
    if total > 1:
        footer += f" · {index + 1}/{total}"
    if track.get("source"):
        footer += f" · {track['source']}"
    embed.set_footer(text=footer)
    return embed


class MusicResultView(discord.ui.View):
    """Interactive pagination + Lyrics (LRCLIB) + Spotify/YouTube links (zero decorative icons)."""

    def __init__(self, tracks: list[dict[str, Any]], user_id: int, header: str = "Kết quả tìm kiếm"):
        super().__init__(timeout=300)
        self.tracks = tracks
        self.user_id = user_id
        self.header = header
        self.index = 0
        self._rebuild_items()

    def current_embed(self) -> discord.Embed:
        return build_track_embed(self.tracks[self.index], header=self.header, index=self.index, total=len(self.tracks))

    def _rebuild_items(self) -> None:
        self.clear_items()
        track = self.tracks[self.index]

        if len(self.tracks) > 1:
            prev_btn = discord.ui.Button(label="Trước", style=discord.ButtonStyle.secondary, row=0)
            prev_btn.callback = self._on_prev
            self.add_item(prev_btn)

            idx_btn = discord.ui.Button(
                label=f"{self.index + 1} / {len(self.tracks)}",
                style=discord.ButtonStyle.secondary,
                disabled=True,
                row=0,
            )
            self.add_item(idx_btn)

            next_btn = discord.ui.Button(label="Sau", style=discord.ButtonStyle.secondary, row=0)
            next_btn.callback = self._on_next
            self.add_item(next_btn)

        lyrics_btn = discord.ui.Button(label="Xem lời bài hát", style=discord.ButtonStyle.primary, row=0)
        lyrics_btn.callback = self._on_lyrics
        self.add_item(lyrics_btn)

        if track.get("youtubeUrl"):
            self.add_item(discord.ui.Button(label="YouTube", style=discord.ButtonStyle.link, url=track["youtubeUrl"], row=1))
        if track.get("spotifyUrl"):
            self.add_item(discord.ui.Button(label="Spotify", style=discord.ButtonStyle.link, url=track["spotifyUrl"], row=1))
        if track.get("previewUrl"):
            self.add_item(discord.ui.Button(label="Nghe thử 30s", style=discord.ButtonStyle.link, url=track["previewUrl"], row=1))

    async def _on_prev(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bảng này thuộc về người đã gọi lệnh.", ephemeral=True)
        self.index = (self.index - 1) % len(self.tracks)
        self._rebuild_items()
        await interaction.response.edit_message(embed=self.current_embed(), view=self)

    async def _on_next(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bảng này thuộc về người đã gọi lệnh.", ephemeral=True)
        self.index = (self.index + 1) % len(self.tracks)
        self._rebuild_items()
        await interaction.response.edit_message(embed=self.current_embed(), view=self)

    async def _on_lyrics(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        track = self.tracks[self.index]
        plain = track.get("plainLyrics") or ""
        if not plain:
            hits = await search_lyrics_lrclib(track["title"], artist=track["artist"], limit=3)
            for h in hits:
                if h.get("plainLyrics"):
                    plain = h["plainLyrics"]
                    track["plainLyrics"] = plain
                    break
        if not plain:
            return await interaction.followup.send(
                f"Chưa tìm thấy lời cho **{track['title']} — {track['artist']}** trên LRCLIB.",
                ephemeral=True,
            )
        trimmed = plain[:3800] + ("\n… (đã rút gọn)" if len(plain) > 3800 else "")
        emb = discord.Embed(
            title=f"Lời bài hát: {track['title']} — {track['artist']}",
            description=trimmed,
            color=discord.Colour(0x2B2D31),
        )
        emb.set_footer(text="Nguồn lời bài hát: LRCLIB")
        await interaction.followup.send(embed=emb, ephemeral=True)


class MusicDiscovery(commands.Cog):
    @commands.hybrid_command(
        name="music",
        aliases=["song", "nhac"],
        description="Tìm bài hát, nhận diện từ lời (LRCLIB) hoặc file mp3/mp4/ogg, đề xuất theo tâm trạng",
    )
    @app_commands.describe(
        query="Tên bài hát, ca sĩ cần tìm",
        mood="Tâm trạng / hoàn cảnh muốn đề xuất nhạc (VD: đêm mưa, tập trung, gym, suy...)",
        lyrics="Đoạn lời bài hát nhớ mang máng để tra cứu LRCLIB",
        audio="Đính kèm tệp âm thanh/video (.mp3, .mp4, .ogg, .wav, .m4a) để nhận diện bài hát",
        add="Link bài hát muốn lưu vào kho nhạc chung của server",
        delete="Số thứ tự (1, 2, 3...) hoặc link để xoá khỏi kho nhạc server",
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def music(
        self,
        ctx: commands.Context,
        query: str | None = None,
        mood: str | None = None,
        lyrics: str | None = None,
        audio: discord.Attachment | None = None,
        add: str | None = None,
        delete: str | None = None,
    ):
        await ctx.defer()

        # Also support prefix attachment if invoked with `!music` + attached file
        if audio is None and getattr(ctx, "message", None) and ctx.message.attachments:
            audio = ctx.message.attachments[0]

        # 1. Audio File Recognition (MP3 / MP4 / OGG / WAV / M4A via FFmpeg + AudD API)
        if audio is not None:
            ext = Path(audio.filename or "").suffix.lower()
            if ext not in ALLOWED_AUDIO_EXTS:
                return await ctx.send(
                    "Định dạng chưa hỗ trợ. Hãy đính kèm tệp `.mp3`, `.mp4`, `.ogg`, `.wav`, `.m4a`, hoặc `.webm`."
                )
            if audio.size and audio.size > MAX_AUDIO_BYTES:
                return await ctx.send("Tệp vượt quá 25 MB. Hãy cắt đoạn ngắn hơn rồi gửi lại.")
            raw = await audio.read()
            clip = await extract_audio_clip_ffmpeg(raw, ext=ext)
            matched, err = await identify_audio_audd(clip, filename="clip.mp3")
            if err or not matched:
                return await ctx.send(err or "Không nhận diện được bài hát từ tệp này.")
            # Enrich with Deezer/iTunes cover & preview if missing
            if not matched.get("cover") or not matched.get("previewUrl"):
                extra = await search_tracks(f"{matched['title']} {matched['artist']}", limit=1)
                if extra:
                    matched["cover"] = matched["cover"] or extra[0].get("cover", "")
                    matched["previewUrl"] = matched["previewUrl"] or extra[0].get("previewUrl", "")
                    matched["durationSec"] = matched["durationSec"] or extra[0].get("durationSec", 0)
            view = MusicResultView([matched], ctx.author.id, header="Nhận diện từ tệp âm thanh")
            return await ctx.send(embed=view.current_embed(), view=view)

        # 2. Lyrics Identification (YouTube full-text index + AI + LRCLIB cross-check)
        if lyrics and lyrics.strip():
            tracks = await identify_tracks_by_lyrics(lyrics.strip(), ctx.author.id, limit=5)
            if not tracks:
                return await ctx.send(
                    f"Không tìm thấy bài hát khớp với đoạn lời `{lyrics.strip()[:80]}`. Hãy thử một câu lời khác rõ hơn."
                )
            view = MusicResultView(tracks, ctx.author.id, header="Nhận diện từ lời bài hát")
            return await ctx.send(embed=view.current_embed(), view=view)

        # 3. Mood Recommendation (AI Router + Deezer/iTunes verification)
        if mood and mood.strip():
            tracks = await recommend_tracks_by_mood(mood.strip(), ctx.author.id, limit=5)
            if not tracks:
                return await ctx.send(f"Chưa tìm được bài hát phù hợp với tâm trạng `{mood.strip()}`.")
            view = MusicResultView(tracks, ctx.author.id, header=f"Đề xuất theo tâm trạng: {mood.strip()[:40]}")
            return await ctx.send(embed=view.current_embed(), view=view)

        # 4. Server Shared Music Library write operations (add / delete)
        if (add and add.strip()) or (delete and delete.strip()):
            gid = str(ctx.guild.id) if ctx.guild else f"dm:{ctx.author.id}"
            async with connection() as db:
                await _ensure_music_library_table(db)
                if add and add.strip():
                    raw_url = add.strip()
                    parsed = urlsplit(raw_url)
                    if parsed.scheme not in ("http", "https") or not parsed.hostname:
                        return await ctx.send("Hãy nhập đường link hợp lệ (bắt đầu bằng `https://`).")
                    title = (query or parsed.hostname + parsed.path[:40]).strip()[:120]
                    await db.execute(
                        "INSERT INTO music_library(guild_id, url, title, added_by, added_at) VALUES(?,?,?,?,?)",
                        (gid, raw_url[:500], title, ctx.author.display_name, local_now().isoformat(timespec="minutes")),
                    )
                    await db.commit()
                    return await ctx.send(f"Đã thêm vào kho nhạc server: {raw_url}")

                rows = await db.execute_fetchall(
                    "SELECT id, url, title, added_by FROM music_library WHERE guild_id=? ORDER BY id ASC",
                    (gid,),
                )
                target = delete.strip() if delete else ""
                del_id = None
                if target.isdigit():
                    idx = int(target) - 1
                    if 0 <= idx < len(rows):
                        del_id = rows[idx]["id"]
                else:
                    for r in rows:
                        if r["url"] == target:
                            del_id = r["id"]
                            break
                if del_id is None:
                    return await ctx.send("Không tìm thấy mục cần xoá trong kho nhạc server.")
                await db.execute("DELETE FROM music_library WHERE id=? AND guild_id=?", (del_id, gid))
                await db.commit()
                return await ctx.send("Đã xoá mục khỏi kho nhạc server.")

        # 5. Direct Track Search (Deezer + iTunes)
        if query and query.strip():
            tracks = await search_tracks(query.strip(), limit=6)
            if not tracks:
                return await ctx.send(f"Không tìm thấy bài hát nào khớp với `{query.strip()}`.")
            view = MusicResultView(tracks, ctx.author.id, header="Tìm kiếm bài hát")
            return await ctx.send(embed=view.current_embed(), view=view)

        # 6. Server Shared Music Library listing
        gid = str(ctx.guild.id) if ctx.guild else f"dm:{ctx.author.id}"
        async with connection() as db:
            await _ensure_music_library_table(db)
            rows = await db.execute_fetchall(
                "SELECT id, url, title, added_by FROM music_library WHERE guild_id=? ORDER BY id ASC",
                (gid,),
            )

        if not rows:
            embed = discord.Embed(
                title="Kho nhạc & Khám phá âm nhạc",
                description=(
                    "Chưa có bài nào trong kho nhạc server.\n\n"
                    "Cách dùng `/music`:\n"
                    "- `/music query:<tên bài>` — Tìm bài hát, ảnh bìa, lời bài hát & link Spotify/YouTube.\n"
                    "- `/music mood:<tâm trạng>` — Đề xuất bài hát theo tâm trạng (VD: `đêm mưa`, `tập trung`, `gym`).\n"
                    "- `/music lyrics:<câu hát>` — Nhận diện bài hát từ đoạn lời qua LRCLIB.\n"
                    "- `/music audio:<tệp mp3/mp4/ogg>` — Nhận diện bài hát từ tệp âm thanh/video.\n"
                    "- `/music add:<link>` — Lưu bài hát vào kho chung của server."
                ),
                color=discord.Colour(0x2B2D31),
            )
            return await ctx.send(embed=embed)

        lines = [f"{i}. [{r['title']}]({r['url']}) — *{r['added_by']}*" for i, r in enumerate(rows[:25], 1)]
        embed = discord.Embed(
            title=f"Kho nhạc server ({len(rows)})",
            description="\n".join(lines),
            color=discord.Colour(0x2B2D31),
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(MusicDiscovery())
