"""Jockie-style music resolver and HTTP Range audio stream proxy for Study Mini Player."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import ipaddress
import json
import os
import re
import socket
import tempfile
import time
import unicodedata
import urllib.request
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import aiohttp
from aiohttp import web

_STREAM_CACHE: dict[str, dict[str, Any]] = {}
_RESOLVE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_LYRICS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_INFLIGHT_RESOLVES: dict[str, asyncio.Future[dict[str, Any]]] = {}
_INFLIGHT_STREAMS: dict[str, asyncio.Future[dict[str, Any] | None]] = {}
_STREAM_URL_REFRESH_AGE_SEC = 15 * 60
_YTDLP_SEM = asyncio.Semaphore(4)
_CACHE_TTL_SEC = 5 * 60 * 60
_MAX_CACHE_ENTRIES = 256
_MAX_SPOTIFY_TRACKS = 100
_AUDIO_EXT_RE = re.compile(r"\.(mp3|wav|ogg|m4a|flac|aac|opus)(\?.*)?$", re.IGNORECASE)
_SPOTIFY_URL_RE = re.compile(
    r"https?://open\.spotify\.com/(?:intl-[a-z0-9-]+/)?(track|playlist|album|artist)/([a-zA-Z0-9]+)",
    re.IGNORECASE,
)
_YT_PLAYLIST_URL_RE = re.compile(
    r"^https?://(?:(?:www|m|music)\.)?youtube\.com/playlist\?(?:.*&)?list=([a-zA-Z0-9_-]+)",
    re.IGNORECASE,
)
_SOUNDCLOUD_SHORT_RE = re.compile(
    r"https?://(?:on\.soundcloud\.com|soundcloud\.app\.goo\.gl)/\S+",
    re.IGNORECASE,
)
_SOUNDCLOUD_URL_RE = re.compile(
    r"https?://(?:(?:m|www|api)\.)?soundcloud\.com/\S+",
    re.IGNORECASE,
)
_SC_SEARCH_PREFIX_RE = re.compile(r"^(?:sc|soundcloud)\s*:\s*(.+)$", re.IGNORECASE)
_YT_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{11}$")
_COOKIE_TEMP_CACHE: tuple[str, str] = ("", "")


def _normalize_youtube_url(raw_url: str) -> str:
    """Normalize youtube/youtu.be/music.youtube/shorts/live links into a clean single-video URL
    (strips noisy &list=RD... / &start_radio=1 / &si=... params that stall or break yt-dlp).
    """
    try:
        parsed = urlparse(raw_url)
    except ValueError:
        return raw_url
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        if _YT_ID_RE.fullmatch(vid):
            return f"https://www.youtube.com/watch?v={vid}"
    if host in ("youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        from urllib.parse import parse_qs
        qs = parse_qs(parsed.query)
        vid = (qs.get("v") or [""])[0]
        if _YT_ID_RE.fullmatch(vid):
            return f"https://www.youtube.com/watch?v={vid}"
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v") and _YT_ID_RE.fullmatch(parts[1]):
            return f"https://www.youtube.com/watch?v={parts[1]}"
    return raw_url


def _is_safe_public_url(raw_url: str) -> bool:
    try:
        parsed = urlparse(raw_url)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            return False
        return True
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return False
        except ValueError:
            return False
    return True


def _prune_cache() -> None:
    now = time.time()
    expired = [k for k, v in _STREAM_CACHE.items() if now - v.get("created_at", 0) > _CACHE_TTL_SEC]
    for k in expired:
        _STREAM_CACHE.pop(k, None)
    if len(_STREAM_CACHE) > _MAX_CACHE_ENTRIES:
        oldest = sorted(_STREAM_CACHE.items(), key=lambda kv: kv[1].get("created_at", 0))
        for k, _ in oldest[: len(_STREAM_CACHE) - _MAX_CACHE_ENTRIES]:
            _STREAM_CACHE.pop(k, None)
    expired_res = [k for k, (ts, _) in _RESOLVE_CACHE.items() if now - ts > _CACHE_TTL_SEC]
    for k in expired_res:
        _RESOLVE_CACHE.pop(k, None)
    if len(_RESOLVE_CACHE) > _MAX_CACHE_ENTRIES:
        oldest_r = sorted(_RESOLVE_CACHE.items(), key=lambda kv: kv[1][0])
        for k, _ in oldest_r[: len(_RESOLVE_CACHE) - _MAX_CACHE_ENTRIES]:
            _RESOLVE_CACHE.pop(k, None)


def _pick_playable_audio_url(info: dict[str, Any]) -> tuple[str, str, bool]:
    """Choose a direct HTTP progressive audio URL, or fall back to HLS (.m3u8) for SoundCloud."""
    formats = info.get("formats") or []
    progressive_audio = [
        f for f in formats
        if f.get("url")
        and f.get("acodec") not in (None, "none")
        and str(f.get("protocol") or "").startswith("http")
        and "m3u8" not in str(f.get("protocol") or "").lower()
        and ".m3u8" not in str(f.get("url") or "").lower()
    ]
    if progressive_audio:
        # Prefer audio-only streams (vcodec == none), preferring m4a/webm then highest abr
        progressive_audio.sort(
            key=lambda f: (
                1 if f.get("vcodec") in (None, "none") else 0,
                1 if str(f.get("ext") or "").lower() in ("m4a", "mp3", "webm", "ogg", "opus") else 0,
                float(f.get("abr") or f.get("tbr") or 0),
            )
        )
        best = progressive_audio[-1]
        return str(best["url"]), str(best.get("ext") or "m4a"), False

    direct = str(info.get("url") or "")
    if direct and ".m3u8" not in direct.lower() and "m3u8" not in str(info.get("protocol") or "").lower():
        return direct, str(info.get("ext") or "m4a"), False

    hls_audio = [
        f for f in formats
        if f.get("url")
        and (
            "m3u8" in str(f.get("protocol") or "").lower()
            or ".m3u8" in str(f.get("url") or "").lower()
        )
    ]
    if hls_audio:
        hls_audio.sort(
            key=lambda f: (
                1 if f.get("vcodec") in (None, "none") else 0,
                1 if "aac" in str(f.get("format_id") or "").lower() or "mp3" in str(f.get("ext") or "").lower() else 0,
                float(f.get("abr") or f.get("tbr") or 0),
            )
        )
        best_hls = hls_audio[-1]
        return str(best_hls["url"]), "m3u8", True

    if direct:
        return direct, "m3u8", True
    return "", "", False


def _cookie_file_path() -> str:
    global _COOKIE_TEMP_CACHE
    env_path = os.getenv("YOUTUBE_COOKIES_FILE", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    local_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "youtube_cookies.txt")
    if os.path.isfile(local_path):
        return local_path

    raw_b64 = os.getenv("YOUTUBE_COOKIES_B64", "").strip()
    raw_txt = os.getenv("YOUTUBE_COOKIES", "").strip()
    cookie_text = ""
    if raw_b64:
        try:
            cookie_text = base64.b64decode(raw_b64).decode("utf-8", errors="ignore")
        except Exception:
            cookie_text = ""
    elif raw_txt:
        cookie_text = raw_txt.replace("\\r\\n", "\n").replace("\\n", "\n")

    if cookie_text and ("\t" in cookie_text or "youtube.com" in cookie_text.lower()):
        digest = hashlib.sha256(cookie_text.encode("utf-8")).hexdigest()
        cached_digest, cached_path = _COOKIE_TEMP_CACHE
        if cached_digest == digest and cached_path and os.path.isfile(cached_path):
            return cached_path
        tmp_path = os.path.join(tempfile.gettempdir(), "xyallia_youtube_cookies.txt")
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(cookie_text.replace("\r\n", "\n"))
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
        _COOKIE_TEMP_CACHE = (digest, tmp_path)
        return tmp_path
    return ""


_NON_MUSIC_RE = re.compile(
    r"\b(reaction|podcast|interview|tutorial|explained|vlog|episode|full movie|"
    r"trailer|review|audiobook|gameplay|shorts|unboxing|lesson|news|highlight)\b",
    re.IGNORECASE,
)
_ALTERED_AUDIO_RE = re.compile(
    r"\b(slowed|speed\s*up|sped\s*up|nightcore|8d\s*audio|bass\s*boost(?:ed)?|slow\s*ver(?:sion)?|remix|rmx)\b|\(\s*slow\s*\)",
    re.IGNORECASE,
)
_GENERIC_ARTISTS = frozenset({
    "youtube", "spotify", "soundcloud", "custom", "unknown", "various artists", "va", "v.a",
})
_GENERIC_TITLE_TOKENS = frozenset({
    "lofi", "chill", "beats", "music", "remix", "rmx", "audio", "official",
    "song", "mix", "ver", "version", "slow", "night", "rain", "love", "sleep",
    "study", "beat", "type", "instrumental", "cover", "live", "edit",
})


def _fold_accents(text: str) -> str:
    norm = unicodedata.normalize("NFD", (text or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")


def _norm_tokens(text: str) -> list[str]:
    cleaned = re.sub(r"[^\w\s]", " ", _fold_accents(text).lower())
    return [t for t in cleaned.split() if len(t) >= 2]


def _score_audio_candidate(
    entry: dict[str, Any],
    expected_title: str = "",
    expected_artist: str = "",
    expected_duration: int = 0,
) -> float:
    cand_title = str(entry.get("title") or "").strip()
    cand_uploader = str(entry.get("uploader") or entry.get("channel") or "").strip()
    cand_text = _fold_accents(f"{cand_title} {cand_uploader}").lower()
    cand_title_low = _fold_accents(cand_title).lower()
    cand_dur = int(entry.get("duration") or 0)

    score = 0.0
    title_tokens = _norm_tokens(expected_title)
    title_ratio = 0.0
    if title_tokens:
        matched_title = sum(1 for tok in title_tokens if tok in cand_title_low)
        title_ratio = matched_title / len(title_tokens)
        if title_ratio >= 0.99:
            score += 55.0
        elif title_ratio >= 0.5:
            score += 25.0 * title_ratio
        else:
            score -= 60.0

    exp_artist_low = _fold_accents(expected_artist).strip().lower()
    artist_tokens = _norm_tokens(expected_artist) if exp_artist_low not in _GENERIC_ARTISTS else []
    if artist_tokens:
        artist_parts = [a.strip() for a in expected_artist.split(",") if a.strip()]
        primary_tokens = _norm_tokens(artist_parts[0]) if artist_parts else []
        matched_artist = sum(1 for tok in artist_tokens if tok in cand_text)
        aratio = matched_artist / len(artist_tokens)
        compact_cand = re.sub(r"[^a-z0-9]+", "", cand_text)
        primary_ok = bool(primary_tokens) and all(tok in cand_text for tok in primary_tokens)
        if not primary_ok and artist_parts:
            compact_primary = re.sub(r"[^a-z0-9]+", "", _fold_accents(artist_parts[0]).lower())
            if len(compact_primary) >= 4 and compact_primary in compact_cand:
                primary_ok = True
        any_secondary_ok = any(
            (
                ((sec_toks := _norm_tokens(part)) and all(tok in cand_text for tok in sec_toks))
                or (
                    len(sec_compact := re.sub(r"[^a-z0-9]+", "", _fold_accents(part).lower())) >= 4
                    and sec_compact in compact_cand
                )
            )
            for part in artist_parts[1:]
        )
        any_artist_tok_match = any(len(tok) >= 3 and tok in cand_text for tok in artist_tokens)
        if not (primary_ok or any_secondary_ok or aratio >= 0.4 or any_artist_tok_match):
            distinctive_title_tokens = [t for t in title_tokens if t not in _GENERIC_TITLE_TOKENS]
            tight_dur_match = expected_duration > 0 and cand_dur > 0 and abs(cand_dur - expected_duration) <= 6
            if not (len(distinctive_title_tokens) >= 3 and title_ratio >= 0.99 and tight_dur_match):
                return -200.0
        if aratio >= 0.99 or primary_ok:
            score += 65.0
        elif any_secondary_ok:
            score += 55.0
        elif aratio >= 0.5:
            score += 30.0 * aratio
        else:
            score -= 40.0
        if " - topic" in cand_uploader.lower() and (aratio >= 0.5 or primary_ok or any_secondary_ok):
            score += 30.0

    if any(kw in cand_title_low for kw in ("official audio", "audio", "lyric", "topic")):
        score += 8.0

    if _NON_MUSIC_RE.search(cand_title) and not _NON_MUSIC_RE.search(expected_title or ""):
        score -= 80.0
    if _ALTERED_AUDIO_RE.search(cand_title) and not _ALTERED_AUDIO_RE.search(expected_title or ""):
        score -= 35.0

    if expected_duration > 0 and cand_dur > 0:
        diff = abs(cand_dur - expected_duration)
        if cand_dur < 20 or (expected_duration >= 60 and cand_dur <= 35) or cand_dur > max(int(expected_duration * 2.2), expected_duration + 180):
            score -= 140.0
        elif diff <= 15:
            score += 45.0
        elif diff <= 35:
            score += 20.0
        elif diff > 90:
            score -= 35.0
    return score


def _is_yt_bot_error(exc: Exception | str) -> bool:
    msg = str(exc or "").lower()
    return any(
        tok in msg
        for tok in (
            "sign in to confirm",
            "not a bot",
            "confirm your age",
            "use --cookies",
            "http error 429",
            "too many requests",
        )
    )


def _fetch_youtube_oembed_title(yt_url: str) -> tuple[str, str]:
    oembed_url = f"https://www.youtube.com/oembed?url={quote(yt_url, safe='')}&format=json"
    req = urllib.request.Request(oembed_url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8", "ignore"))
        if isinstance(data, dict):
            return str(data.get("title") or "").strip(), str(data.get("author_name") or "").strip()
    except Exception:
        pass
    return "", ""


def _build_ytdlp_base_opts() -> dict[str, Any]:
    opts: dict[str, Any] = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
        "socket_timeout": 8,
        "retries": 0,
        "cachedir": False,
    }
    cookie_path = _cookie_file_path()
    if cookie_path:
        opts["cookiefile"] = cookie_path
    return opts


def _try_extract_ytdlp_candidates(
    candidate_urls: list[str],
    attempts: list[dict[str, Any]],
    is_url: bool,
) -> tuple[dict[str, Any] | None, Exception | None, bool]:
    import yt_dlp

    last_err: Exception | None = None
    hit_bot_block = False
    for target in candidate_urls[:5]:
        for opts in attempts:
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    item = ydl.extract_info(target, download=False)
                if not item:
                    continue
                if "entries" in item:
                    entries = [e for e in (item.get("entries") or []) if e]
                    if not entries:
                        break
                    item = entries[0]
                if item.get("is_live"):
                    if is_url:
                        raise ValueError(
                            "Link này là livestream trực tiếp nên Mini Player không phát luồng âm thanh được."
                        )
                    break
                stream_url, ext, is_hls = _pick_playable_audio_url(item)
                if stream_url:
                    item["_resolved_stream_url"] = stream_url
                    item["_resolved_ext"] = ext
                    item["_resolved_hls"] = is_hls
                    return item, None, False
            except ValueError:
                raise
            except Exception as exc:
                last_err = exc
                msg = str(exc).lower()
                if "drm protected" in msg:
                    break
                if _is_yt_bot_error(msg):
                    hit_bot_block = True
                    continue
                if "video is not available" in msg or "private video" in msg or "unavailable" in msg:
                    break
                if is_url and "live stream" in msg:
                    raise ValueError(
                        "Link này là livestream hoặc bản ghi livestream chưa hỗ trợ phát nhạc trực tiếp."
                    ) from exc
    return None, last_err, hit_bot_block


def _collect_flat_candidates(
    prefix: str,
    search_queries: list[str],
    flat_opts: dict[str, Any],
    expected_title: str,
    expected_artist: str,
    expected_duration: int,
    has_expected: bool,
) -> list[str]:
    import yt_dlp

    scored: dict[str, tuple[float, str]] = {}
    for sq in search_queries:
        try:
            with yt_dlp.YoutubeDL(flat_opts) as ydl:
                flat = ydl.extract_info(f"{prefix}{sq}", download=False)
            for entry in (flat or {}).get("entries") or []:
                if not isinstance(entry, dict) or entry.get("live_status") == "is_live":
                    continue
                vid = str(entry.get("id") or "").strip()
                u = str(entry.get("url") or "").strip()
                if prefix.startswith("ytsearch") and _YT_ID_RE.fullmatch(vid):
                    u = f"https://www.youtube.com/watch?v={vid}"
                if not u:
                    continue
                sc = _score_audio_candidate(entry, expected_title, expected_artist, expected_duration) if has_expected else 0.0
                prev = scored.get(u)
                if prev is None or sc > prev[0]:
                    scored[u] = (sc, u)
        except Exception:
            continue
        if has_expected and any(sc >= 60.0 for sc, _ in scored.values()):
            break
        if not has_expected and scored:
            break

    if has_expected:
        ranked = sorted(scored.values(), key=lambda x: x[0], reverse=True)
        min_accept = 10.0 if expected_artist else -10.0
        return [u for sc, u in ranked if sc >= min_accept]
    return [u for _, u in scored.values()]


def _extract_ytdlp_sync(
    query: str,
    expected_title: str = "",
    expected_artist: str = "",
    expected_duration: int = 0,
) -> dict[str, Any]:
    is_url = query.startswith(("http://", "https://"))
    sc_search_match = None if is_url else _SC_SEARCH_PREFIX_RE.match(query.strip())
    is_sc_source = bool(sc_search_match or (is_url and _SOUNDCLOUD_URL_RE.match(query)))
    clean_query = _normalize_youtube_url(query) if is_url else (
        sc_search_match.group(1).strip() if sc_search_match else query.strip()
    )
    has_expected = bool(expected_title or expected_artist)
    search_prefix = "scsearch5:" if sc_search_match else ("ytsearch5:" if has_expected else "ytsearch3:")

    flat_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "socket_timeout": 8,
        "cachedir": False,
    }
    cookie_path = _cookie_file_path()
    if cookie_path:
        flat_opts["cookiefile"] = cookie_path

    candidate_urls: list[str] = []
    if is_url:
        candidate_urls = [clean_query]
    else:
        search_queries = [clean_query]
        if expected_title and expected_artist:
            topic_q = f"{expected_title} {expected_artist} topic".strip()
            if topic_q.lower() != clean_query.lower():
                search_queries.insert(0, topic_q)
        stripped = re.sub(r"\s+audio$", "", clean_query, flags=re.IGNORECASE).strip()
        if stripped and stripped.lower() != clean_query.lower() and stripped not in search_queries:
            search_queries.append(stripped)
        candidate_urls = _collect_flat_candidates(
            search_prefix,
            search_queries,
            flat_opts,
            expected_title,
            expected_artist,
            expected_duration,
            has_expected,
        )

    base_opts = _build_ytdlp_base_opts()
    attempts: list[dict[str, Any]] = (
        [base_opts]
        if is_sc_source
        else [
            base_opts,
            {**base_opts, "extractor_args": {"youtube": {"player_client": ["android"]}}},
        ]
    )

    info: dict[str, Any] | None = None
    last_err: Exception | None = None
    hit_bot_block = False
    if candidate_urls:
        info, last_err, hit_bot_block = _try_extract_ytdlp_candidates(candidate_urls, attempts, is_url=is_url)

    # Fallback to SoundCloud when YouTube finds no match or blocks the server IP with bot verification.
    if info is None and not is_sc_source:
        sc_exp_title = expected_title
        sc_exp_artist = expected_artist
        sc_queries: list[str] = []
        seen_sc_q: set[str] = set()

        def _add_sc_q(raw_q: str) -> None:
            q_clean = raw_q.strip()
            q_low = q_clean.lower()
            if q_clean and q_low not in seen_sc_q:
                seen_sc_q.add(q_low)
                sc_queries.append(q_clean)

        if is_url:
            if "youtube.com" in clean_query.lower() or "youtu.be" in clean_query.lower():
                yt_title, yt_author = _fetch_youtube_oembed_title(clean_query)
                if yt_title:
                    if yt_author and _fold_accents(yt_author).strip().lower() not in _GENERIC_ARTISTS:
                        _add_sc_q(f"{yt_title} {yt_author}")
                    else:
                        _add_sc_q(yt_title)
                    sc_exp_title = sc_exp_title or yt_title
                    sc_exp_artist = sc_exp_artist or yt_author
        else:
            exp_artist_low = _fold_accents(expected_artist).strip().lower()
            has_real_artist = bool(exp_artist_low and exp_artist_low not in _GENERIC_ARTISTS)
            artist_parts = [a.strip() for a in expected_artist.split(",") if a.strip()] if has_real_artist else []
            if expected_title and artist_parts:
                for artist_part in artist_parts[:2]:
                    _add_sc_q(f"{expected_title} {artist_part}")
            _add_sc_q(clean_query)
            if expected_title and not has_real_artist:
                _add_sc_q(expected_title)

        if sc_queries:
            sc_candidates = _collect_flat_candidates(
                "scsearch5:",
                sc_queries,
                flat_opts,
                sc_exp_title,
                sc_exp_artist,
                expected_duration,
                bool(sc_exp_title or sc_exp_artist),
            )
            if sc_candidates:
                sc_info, sc_err, _ = _try_extract_ytdlp_candidates(sc_candidates, [base_opts], is_url=False)
                if sc_info:
                    info = sc_info
                    is_sc_source = True
                elif sc_err and not last_err:
                    last_err = sc_err

    if not info:
        if hit_bot_block:
            raise ValueError(
                "YouTube đang chặn IP máy chủ (bot-check) và không có bản thay thế trên SoundCloud. Hãy dán link SoundCloud, dùng `sc: tên bài`, hoặc cấu hình YOUTUBE_COOKIES_B64."
            ) from last_err
        if last_err:
            raise ValueError("Không lấy được luồng nhạc từ nguồn này (riêng tư, bị giới hạn hoặc đang lỗi). Hãy thử link khác hoặc nhập tên bài hát.") from last_err
        if has_expected:
            raise ValueError("Không tìm thấy đúng bản nhạc khớp tên và nghệ sĩ.")
        raise ValueError("Không tìm thấy kết quả nhạc phù hợp.")

    stream_url = info["_resolved_stream_url"]
    duration = info.get("duration")
    try:
        duration_sec = max(1, int(round(float(duration)))) if duration else 180
    except (TypeError, ValueError):
        duration_sec = 180

    title = str(info.get("title") or "Custom Track").strip()[:120]
    default_artist = "SoundCloud" if is_sc_source else "YouTube"
    artist = str(info.get("artist") or info.get("uploader") or info.get("channel") or default_artist).strip()[:80]
    cover = str(info.get("thumbnail") or "").strip()
    source_url = str(info.get("webpage_url") or (clean_query if is_url else "")).strip()
    headers = info.get("http_headers") if isinstance(info.get("http_headers"), dict) else {}

    return {
        "title": title,
        "artist": artist,
        "cover": cover,
        "duration": duration_sec,
        "sourceUrl": source_url,
        "streamUrl": stream_url,
        "headers": headers,
        "ext": str(info.get("_resolved_ext") or info.get("ext") or "m4a"),
        "isHls": bool(info.get("_resolved_hls")),
        "isSoundCloud": bool(is_sc_source or "soundcloud.com" in source_url.lower() or "soundcloud.cloud" in stream_url.lower()),
        "scTrackId": str(info.get("id") or "") if is_sc_source else "",
    }


async def _extract_ytdlp(
    query: str,
    expected_title: str = "",
    expected_artist: str = "",
    expected_duration: int = 0,
) -> dict[str, Any]:
    async with _YTDLP_SEM:
        return await asyncio.wait_for(
            asyncio.to_thread(_extract_ytdlp_sync, query, expected_title, expected_artist, expected_duration),
            timeout=25.0,
        )


def _stream_id_for(source_key: str) -> str:
    return hashlib.sha256(source_key.encode("utf-8")).hexdigest()[:16]


def _upgrade_spotify_cover_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    # Spotify CDN uses ab67616d0000b273 (640x640), 1e02 (300x300), 4851 (64x64)
    return re.sub(
        r"(https?://i\.scdn\.co/image/ab67616d0000)(?:4851|1e02)([a-f0-9]+)",
        r"\1b273\2",
        raw,
        flags=re.IGNORECASE,
    )


def _extract_spotify_cover(entity: dict[str, Any]) -> str:
    for path in (
        ("coverArt", "sources"),
        ("visualIdentity", "image"),
    ):
        cur: Any = entity
        for key in path:
            cur = cur.get(key) if isinstance(cur, dict) else None
        if isinstance(cur, list) and cur:
            candidates = [item for item in cur if isinstance(item, dict) and item.get("url")]
            if candidates:
                best = max(
                    candidates,
                    key=lambda item: int(item.get("maxWidth") or item.get("width") or 0),
                )
                return _upgrade_spotify_cover_url(str(best["url"]))
    return ""


def _fetch_spotify_embed_sync(kind: str, spotify_id: str) -> tuple[str, list[dict[str, Any]]]:
    embed_url = f"https://open.spotify.com/embed/{kind}/{spotify_id}"
    req = urllib.request.Request(
        embed_url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        html = resp.read().decode("utf-8", "ignore")

    m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Không đọc được thông tin từ link Spotify này (có thể playlist đang ở chế độ riêng tư).")
    data = json.loads(m.group(1))
    entity = (
        data.get("props", {})
        .get("pageProps", {})
        .get("state", {})
        .get("data", {})
        .get("entity", {})
    )
    if not isinstance(entity, dict) or not entity:
        raise ValueError("Link Spotify không tồn tại hoặc đang ở chế độ riêng tư.")

    entity_name = str(entity.get("name") or entity.get("title") or "Spotify").strip()
    cover = _extract_spotify_cover(entity)
    items: list[dict[str, Any]] = []

    if kind == "track":
        artists = [
            str(a.get("name") or "").strip()
            for a in (entity.get("artists") or [])
            if isinstance(a, dict) and a.get("name")
        ]
        artist_str = ", ".join(artists) or str(entity.get("subtitle") or "Spotify").replace("\xa0", " ").strip()
        dur_ms = entity.get("duration") or 180000
        dur_sec = max(1, int(round(float(dur_ms) / 1000.0)))
        items.append(
            {
                "uri": str(entity.get("uri") or f"spotify:track:{spotify_id}"),
                "title": entity_name[:120],
                "artist": artist_str[:80],
                "cover": cover,
                "duration": dur_sec,
            }
        )
    else:
        raw_list = entity.get("trackList") or []
        for entry in raw_list[:_MAX_SPOTIFY_TRACKS]:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or "").replace("\xa0", " ").strip()
            if not title:
                continue
            artist_str = str(entry.get("subtitle") or entity_name).replace("\xa0", " ").strip()
            dur_ms = entry.get("duration") or 180000
            try:
                dur_sec = max(1, int(round(float(dur_ms) / 1000.0)))
            except (TypeError, ValueError):
                dur_sec = 180
            items.append(
                {
                    "uri": str(entry.get("uri") or f"spotify:{kind}:{spotify_id}:{len(items)}"),
                    "title": title[:120],
                    "artist": artist_str[:80],
                    "cover": cover,
                    "duration": dur_sec,
                }
            )

    if not items:
        raise ValueError("Playlist/Album/Nghệ sĩ Spotify này không có bài hát công khai nào.")
    return entity_name, items


def _cache_resolved_info(sid: str, info: dict[str, Any]) -> None:
    ext = info["ext"].lower()
    ctype = {
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
        "mp4": "audio/mp4",
        "webm": "audio/webm",
        "opus": "audio/ogg",
        "ogg": "audio/ogg",
        "wav": "audio/wav",
        "m3u8": "application/vnd.apple.mpegurl",
    }.get(ext, "audio/mp4")
    _STREAM_CACHE[sid] = {
        "streamUrl": info["streamUrl"],
        "sourceUrl": info["sourceUrl"],
        "headers": info["headers"],
        "contentType": ctype,
        "isHls": bool(info.get("isHls") or ext == "m3u8"),
        "segments": [],
        "created_at": time.time(),
    }


async def _fetch_spotify_track_covers(raw_items: list[dict[str, Any]]) -> dict[int, str]:
    sem = asyncio.Semaphore(12)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    timeout = aiohttp.ClientTimeout(total=10, sock_connect=3, sock_read=4)
    results: dict[int, str] = {}

    async def _one(session: aiohttp.ClientSession, idx: int, uri: str) -> None:
        if not uri.startswith("spotify:track:"):
            return
        tid = uri.split(":", 2)[-1].strip()
        if not tid:
            return
        oembed_url = f"https://open.spotify.com/oembed?url=https://open.spotify.com/track/{tid}"
        try:
            async with sem:
                async with session.get(oembed_url, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json(content_type=None)
                        thumb = _upgrade_spotify_cover_url(data.get("thumbnail_url") if isinstance(data, dict) else "")
                        if thumb:
                            results[idx] = thumb
        except Exception:
            return

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            await asyncio.gather(
                *(_one(session, idx, str(item.get("uri") or "")) for idx, item in enumerate(raw_items)),
                return_exceptions=True,
            )
    except Exception:
        pass
    return results


async def resolve_spotify_url(kind: str, spotify_id: str) -> tuple[str, list[dict[str, Any]]]:
    playlist_name, raw_items = await asyncio.to_thread(_fetch_spotify_embed_sync, kind, spotify_id)
    tracks: list[dict[str, Any]] = []
    for item in raw_items:
        search_q = f"{item['title']} {item['artist']}".strip()
        sid = _stream_id_for(f"sp:{item['uri']}:{search_q}")
        uri_str = str(item.get("uri") or "")
        sp_share = (
            f"https://open.spotify.com/track/{uri_str.split(':', 2)[-1]}"
            if uri_str.startswith("spotify:track:")
            else ""
        )
        tracks.append(
            {
                "id": f"custom-{sid}",
                "title": item["title"],
                "artist": item["artist"],
                "cover": item["cover"],
                "audioUrl": (
                    f"/api/study/stream/{sid}?q={quote(search_q)}"
                    f"&title={quote(item['title'])}&artist={quote(item['artist'])}&dur={int(item['duration'] or 0)}"
                ),
                "sourceUrl": "",
                "shareUrl": sp_share,
                "searchQuery": search_q,
                "duration": item["duration"],
                "license": "Spotify",
                "credit": f"Spotify · {playlist_name}" if kind != "track" else f"Spotify · {item['artist']}",
                "mood": "custom",
                "fallbackColor": "#1db954",
                "isCustom": True,
            }
        )

    # Pre-warm first playable track (trying up to 3 tracks so one obscure song doesn't fail the whole playlist)
    # and fetch per-track Spotify covers in parallel.
    async def _warm_first() -> tuple[int, dict[str, Any] | None]:
        for idx in range(min(3, len(tracks))):
            try:
                t = tracks[idx]
                info = await _extract_ytdlp(
                    t["searchQuery"],
                    expected_title=t.get("title", ""),
                    expected_artist=t.get("artist", ""),
                    expected_duration=int(t.get("duration") or 0),
                )
                return idx, info
            except Exception:
                continue
        return -1, None

    (warmed_idx, first_info), cover_map = await asyncio.gather(
        _warm_first(),
        _fetch_spotify_track_covers(raw_items),
    )
    for idx, thumb in cover_map.items():
        if 0 <= idx < len(tracks):
            tracks[idx]["cover"] = thumb

    if first_info is not None and warmed_idx >= 0:
        warmed = tracks[warmed_idx]
        warmed_sid = warmed["id"].replace("custom-", "", 1)
        _cache_resolved_info(warmed_sid, first_info)
        if not warmed["cover"] and first_info.get("cover"):
            warmed["cover"] = first_info["cover"]
        if first_info.get("sourceUrl"):
            warmed["sourceUrl"] = first_info["sourceUrl"]
        warmed["isHls"] = bool(first_info.get("isHls"))
        if warmed_idx > 0:
            tracks.insert(0, tracks.pop(warmed_idx))
    elif kind == "track":
        raise ValueError("Không tìm thấy bài hát Spotify này trên YouTube.")

    return playlist_name, tracks


async def _expand_short_url(url: str) -> str:
    timeout = aiohttp.ClientTimeout(total=8, sock_connect=3, sock_read=4)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(url, allow_redirects=True) as resp:
                final_url = str(resp.url)
                return final_url.split("?", 1)[0] if "soundcloud.com" in final_url.lower() else final_url
    except Exception:
        return url


def _extract_soundcloud_flat_sync(sc_url: str) -> tuple[str, str, list[dict[str, Any]]]:
    import yt_dlp

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "playlistend": _MAX_SPOTIFY_TRACKS,
        "socket_timeout": 12,
        "cachedir": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(sc_url, download=False)
    if not isinstance(info, dict):
        raise ValueError("Không đọc được nội dung từ link SoundCloud này.")

    entries = info.get("entries")
    if isinstance(entries, list):
        playlist_name = str(info.get("title") or "SoundCloud Playlist").strip()[:120]
        uploader = str(info.get("uploader") or "SoundCloud").strip()[:80]
        raw_items: list[dict[str, Any]] = []
        for entry in entries[:_MAX_SPOTIFY_TRACKS]:
            if not isinstance(entry, dict):
                continue
            u = str(entry.get("url") or entry.get("webpage_url") or "").strip()
            if not u:
                continue
            slug = u.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").strip()
            t = str(entry.get("title") or slug or "SoundCloud Track").strip()[:120]
            a = str(entry.get("artist") or entry.get("uploader") or uploader).strip()[:80]
            thumb = str(entry.get("thumbnail") or "").strip()
            try:
                dur = max(1, int(round(float(entry.get("duration"))))) if entry.get("duration") else 180
            except (TypeError, ValueError):
                dur = 180
            raw_items.append({"title": t, "artist": a, "url": u, "cover": thumb, "duration": dur})
        return "playlist", playlist_name, raw_items

    return "track", "", []


async def resolve_soundcloud_url(sc_url: str) -> tuple[str, list[dict[str, Any]]]:
    kind, playlist_name, raw_items = await asyncio.to_thread(_extract_soundcloud_flat_sync, sc_url)
    if kind == "track" or not raw_items:
        info = await _extract_ytdlp(sc_url)
        sid = _stream_id_for(info["sourceUrl"] or sc_url)
        _cache_resolved_info(sid, info)
        resolved_sc = info["sourceUrl"] or sc_url
        track = {
            "id": f"custom-{sid}",
            "title": info["title"],
            "artist": info["artist"],
            "cover": info["cover"],
            "audioUrl": f"/api/study/stream/{sid}",
            "sourceUrl": resolved_sc,
            "shareUrl": resolved_sc,
            "duration": info["duration"],
            "license": "SoundCloud",
            "credit": f"SoundCloud · {info['artist']}",
            "mood": "custom",
            "fallbackColor": "#ff5500",
            "isCustom": True,
            "isHls": bool(info.get("isHls")),
            "scTrackId": str(info.get("scTrackId") or ""),
        }
        return "", [track]

    tracks: list[dict[str, Any]] = []
    for item in raw_items:
        sid = _stream_id_for(f"sc:{item['url']}")
        tracks.append(
            {
                "id": f"custom-{sid}",
                "title": item["title"],
                "artist": item["artist"],
                "cover": item["cover"],
                "audioUrl": f"/api/study/stream/{sid}",
                "sourceUrl": item["url"],
                "shareUrl": item["url"],
                "duration": item["duration"],
                "license": "SoundCloud",
                "credit": f"SoundCloud · {playlist_name}",
                "mood": "custom",
                "fallbackColor": "#ff5500",
                "isCustom": True,
                "isHls": True,
            }
        )

    # Pre-warm first playable track in the SoundCloud set
    for idx in range(min(3, len(tracks))):
        try:
            first_info = await _extract_ytdlp(tracks[idx]["sourceUrl"])
            warmed = tracks[idx]
            sid = warmed["id"].removeprefix("custom-")
            _cache_resolved_info(sid, first_info)
            warmed["duration"] = first_info["duration"]
            if first_info.get("cover"):
                warmed["cover"] = first_info["cover"]
            if first_info.get("artist"):
                warmed["artist"] = first_info["artist"]
            warmed["isHls"] = bool(first_info.get("isHls"))
            if idx > 0:
                tracks.insert(0, tracks.pop(idx))
            break
        except Exception:
            continue

    return playlist_name, tracks


def _extract_youtube_playlist_flat_sync(pl_url: str) -> tuple[str, list[dict[str, Any]]]:
    import yt_dlp

    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "playlistend": _MAX_SPOTIFY_TRACKS,
        "socket_timeout": 12,
        "cachedir": False,
    }
    cookie_path = _cookie_file_path()
    if cookie_path:
        opts["cookiefile"] = cookie_path
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(pl_url, download=False)
    if not isinstance(info, dict):
        raise ValueError("Không đọc được nội dung từ playlist YouTube này.")
    playlist_name = str(info.get("title") or "YouTube Playlist").strip()[:120]
    raw_items: list[dict[str, Any]] = []
    for entry in (info.get("entries") or [])[:_MAX_SPOTIFY_TRACKS]:
        if not isinstance(entry, dict) or entry.get("live_status") == "is_live":
            continue
        vid = str(entry.get("id") or "").strip()
        if not _YT_ID_RE.fullmatch(vid):
            continue
        title = str(entry.get("title") or "").strip()[:120]
        if not title or title.lower() in ("[deleted video]", "[private video]"):
            continue
        artist = str(entry.get("channel") or entry.get("uploader") or "YouTube").strip()[:80]
        thumb = str(entry.get("thumbnail") or "").strip() or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        try:
            dur = max(1, int(round(float(entry.get("duration"))))) if entry.get("duration") else 180
        except (TypeError, ValueError):
            dur = 180
        raw_items.append({"vid": vid, "title": title, "artist": artist, "cover": thumb, "duration": dur})
    if not raw_items:
        raise ValueError("Playlist YouTube này không có video công khai nào.")
    return playlist_name, raw_items


async def resolve_youtube_playlist_url(pl_url: str) -> tuple[str, list[dict[str, Any]]]:
    playlist_name, raw_items = await asyncio.to_thread(_extract_youtube_playlist_flat_sync, pl_url)
    tracks: list[dict[str, Any]] = []
    for item in raw_items:
        vid = item["vid"]
        src_url = f"https://www.youtube.com/watch?v={vid}"
        search_q = f"{item['title']} {item['artist']}".strip()
        sid = _stream_id_for(f"yt:{vid}")
        tracks.append(
            {
                "id": f"custom-{sid}",
                "title": item["title"],
                "artist": item["artist"],
                "cover": item["cover"],
                "audioUrl": (
                    f"/api/study/stream/{sid}?q={quote(search_q)}"
                    f"&title={quote(item['title'])}&artist={quote(item['artist'])}&dur={int(item['duration'] or 0)}"
                ),
                "sourceUrl": src_url,
                "shareUrl": src_url,
                "searchQuery": search_q,
                "duration": item["duration"],
                "license": "Custom",
                "credit": f"YouTube · {playlist_name}",
                "mood": "custom",
                "fallbackColor": "#ff0000",
                "isCustom": True,
                "isHls": False,
            }
        )

    for idx in range(min(3, len(tracks))):
        try:
            warmed = tracks[idx]
            first_info = await _extract_ytdlp(
                warmed["sourceUrl"],
                expected_title=warmed["title"],
                expected_artist=warmed["artist"],
                expected_duration=int(warmed["duration"] or 0),
            )
            sid = warmed["id"].removeprefix("custom-")
            _cache_resolved_info(sid, first_info)
            warmed["duration"] = first_info["duration"]
            if not warmed["cover"] and first_info.get("cover"):
                warmed["cover"] = first_info["cover"]
            warmed["isHls"] = bool(first_info.get("isHls"))
            if idx > 0:
                tracks.insert(0, tracks.pop(idx))
            break
        except Exception:
            continue

    return playlist_name, tracks


async def resolve_query(raw_query: str) -> dict[str, Any]:
    query = str(raw_query or "").strip()
    if not query:
        raise ValueError("Hãy dán link nhạc hoặc nhập tên bài hát.")
    if len(query) > 400:
        raise ValueError("Đường dẫn hoặc từ khóa quá dài.")

    _prune_cache()
    is_url = query.startswith(("http://", "https://"))
    norm_q = _normalize_youtube_url(query) if is_url else query
    cache_key = norm_q.lower()

    cached = _RESOLVE_CACHE.get(cache_key)
    if cached and time.time() - cached[0] <= _CACHE_TTL_SEC:
        return cached[1]

    inflight = _INFLIGHT_RESOLVES.get(cache_key)
    if inflight is not None and not inflight.done():
        return await asyncio.shield(inflight)

    loop = asyncio.get_running_loop()
    fut: asyncio.Future[dict[str, Any]] = loop.create_future()
    _INFLIGHT_RESOLVES[cache_key] = fut

    try:
        sp_match = _SPOTIFY_URL_RE.match(query)
        if sp_match:
            kind = sp_match.group(1).lower()
            spotify_id = sp_match.group(2)
            playlist_name, tracks = await resolve_spotify_url(kind, spotify_id)
            result = {
                "track": tracks[0],
                "tracks": tracks,
                "playlistName": playlist_name,
            }
            _RESOLVE_CACHE[cache_key] = (time.time(), result)
            fut.set_result(result)
            return result

        if is_url:
            if _SOUNDCLOUD_SHORT_RE.match(query):
                if not await asyncio.to_thread(_is_safe_public_url, query):
                    raise ValueError("Link không hợp lệ hoặc không được phép truy cập.")
                norm_q = await _expand_short_url(query)
            if not await asyncio.to_thread(_is_safe_public_url, norm_q):
                raise ValueError("Link không hợp lệ hoặc không được phép truy cập.")
            if _SOUNDCLOUD_URL_RE.match(norm_q):
                playlist_name, tracks = await resolve_soundcloud_url(norm_q)
                result = {
                    "track": tracks[0],
                    "tracks": tracks,
                    "playlistName": playlist_name,
                }
                _RESOLVE_CACHE[cache_key] = (time.time(), result)
                fut.set_result(result)
                return result
            if _YT_PLAYLIST_URL_RE.match(query):
                playlist_name, tracks = await resolve_youtube_playlist_url(query)
                result = {
                    "track": tracks[0],
                    "tracks": tracks,
                    "playlistName": playlist_name,
                }
                _RESOLVE_CACHE[cache_key] = (time.time(), result)
                fut.set_result(result)
                return result
            if _AUDIO_EXT_RE.search(norm_q):
                parsed = urlparse(norm_q)
                filename = parsed.path.rsplit("/", 1)[-1] or "Audio Track"
                title = re.sub(r"\.[a-zA-Z0-9]+$", "", filename).replace("%20", " ").strip()[:120] or "Audio Track"
                sid = _stream_id_for(norm_q)
                _STREAM_CACHE[sid] = {
                    "streamUrl": norm_q,
                    "sourceUrl": norm_q,
                    "headers": {},
                    "contentType": "audio/mpeg",
                    "created_at": time.time(),
                }
                track = {
                    "id": f"custom-{sid}",
                    "title": title,
                    "artist": parsed.hostname or "Direct Audio",
                    "cover": "",
                    "audioUrl": f"/api/study/stream/{sid}",
                    "sourceUrl": norm_q,
                    "shareUrl": norm_q,
                    "duration": 180,
                    "license": "Custom URL",
                    "credit": parsed.hostname or "Direct Audio",
                    "mood": "custom",
                    "fallbackColor": "#1d3557",
                    "isCustom": True,
                }
                result = {"track": track, "tracks": [track], "playlistName": ""}
                _RESOLVE_CACHE[cache_key] = (time.time(), result)
                fut.set_result(result)
                return result

        info = await _extract_ytdlp(norm_q)
        sid = _stream_id_for(info["sourceUrl"] or info["streamUrl"])
        _cache_resolved_info(sid, info)

        track = {
            "id": f"custom-{sid}",
            "title": info["title"],
            "artist": info["artist"],
            "cover": info["cover"],
            "audioUrl": f"/api/study/stream/{sid}",
            "sourceUrl": info["sourceUrl"],
            "shareUrl": info["sourceUrl"],
            "duration": info["duration"],
            "license": "SoundCloud" if info.get("isSoundCloud") else "Custom",
            "credit": info["artist"],
            "mood": "custom",
            "fallbackColor": "#ff5500" if info.get("isSoundCloud") else "#1d3557",
            "isCustom": True,
            "isHls": bool(info.get("isHls")),
            "scTrackId": str(info.get("scTrackId") or ""),
        }
        result = {"track": track, "tracks": [track], "playlistName": ""}
        _RESOLVE_CACHE[cache_key] = (time.time(), result)
        fut.set_result(result)
        return result
    except Exception as exc:
        if not fut.done():
            fut.set_exception(exc)
            fut.exception()
        raise
    finally:
        if _INFLIGHT_RESOLVES.get(cache_key) is fut:
            _INFLIGHT_RESOLVES.pop(cache_key, None)


_GENRE_HINTS_RE = re.compile(
    r"\b(vinahouse|vina\s*house|vina|remix|lofi|lo-fi|chill|acoustic|ballad|rap|hip[\s-]*hop|edm|house|deep\s*house|piano|jazz|indie|rock|sad|nightcore|slowed|reverb|cover|trap|phonk|bolero|vpop|kpop|jpop)\b",
    re.IGNORECASE,
)

_CLUB_MIX_BLOCK_RE = re.compile(
    r"\b(?:nonstop|vinahouse|vina\s*house|nhạc\s*sàn|nhac\s*san|bass\s*c[aă]ng|cực\s*mạnh|cuc\s*manh|megamix|dj\s*mix|mixtape)\b",
    re.IGNORECASE,
)
_ENERGETIC_SEED_RE = re.compile(
    r"\b(?:remix|rmx|mix|vinahouse|vina\s*house|vinadu|nonstop|jerk|jerkdrill|drill|trap|hoodtrap|phonk|edm|dj|club|house)\b",
    re.IGNORECASE,
)
_REMIX_STYLE_RE = re.compile(
    r"\b(?:remix|rmx|vinahouse|vina\s*house|nonstop|nhạc\s*sàn|nhac\s*san|bass\s*c[aă]ng|cực\s*mạnh|cuc\s*manh|megamix|dj\s*mix|mixtape|edm|phonk|club|dj)\b",
    re.IGNORECASE,
)
_CHILL_SEED_RE = re.compile(
    r"\b(?:lofi|lo-fi|chill|acoustic|piano|jazz|ambient|study|ballad|sleep|relax)\b",
    re.IGNORECASE,
)
_DRILL_TRAP_RE = re.compile(r"\b(?:jerk|jerkdrill|drill|hoodtrap|trap|vinadu)\b", re.IGNORECASE)


_SC_CLIENT_CACHE: tuple[float, str] = (0.0, "")
_SC_NOISE_WORDS = frozenset({
    "official", "mv", "audio", "lyrics", "lyric", "video", "hd", "4k", "ver", "version",
    "remix", "rmx", "mix", "vinadu", "prod", "feat", "ft", "by", "full", "mp3", "hq",
})


def _strip_accents(s: str) -> str:
    import unicodedata
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def _title_tokens(title: str) -> list[str]:
    clean = re.sub(r"\([^)]*\)|\[[^\]]*\]|【[^】]*】", " ", str(title or ""))
    clean = _strip_accents(clean).lower()
    toks = re.findall(r"[a-z0-9]+", clean)
    return [t for t in toks if len(t) > 1 and t not in _SC_NOISE_WORDS]


def _is_duplicate_title(cand_title: str, existing_token_sets: list[set[str]]) -> bool:
    cand_toks = _title_tokens(cand_title)
    if not cand_toks:
        return False
    cand_set = set(cand_toks)
    cand_str = " ".join(cand_toks)
    for prev_set in existing_token_sets:
        if not prev_set:
            continue
        if cand_set == prev_set:
            return True
        prev_str = " ".join(sorted(prev_set))
        if len(cand_set) >= 3 and len(prev_set) >= 3:
            overlap = len(cand_set & prev_set)
            smaller = min(len(cand_set), len(prev_set))
            if overlap / smaller >= 0.78:
                return True
        elif cand_str == prev_str:
            return True
    return False


def _get_sc_client_id(force_refresh: bool = False) -> str:
    global _SC_CLIENT_CACHE
    import yt_dlp

    ts, cached = _SC_CLIENT_CACHE
    if not force_refresh and cached and time.time() - ts < 6 * 3600:
        return cached
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as ydl:
            ie = ydl.get_info_extractor("Soundcloud")
            ie.initialize()
            cid = str(getattr(ie, "_CLIENT_ID", "") or "").strip()
            if cid:
                _SC_CLIENT_CACHE = (time.time(), cid)
                return cid
    except Exception:
        pass
    return ""


def _is_genre_mismatch(
    cand_title: str,
    cand_artist: str,
    seed_is_energetic: bool,
    seed_is_club: bool,
    seed_is_chill: bool,
) -> bool:
    cand_text = f"{cand_title} {cand_artist}"
    if not seed_is_club and _CLUB_MIX_BLOCK_RE.search(cand_text):
        return True
    if not seed_is_energetic and _REMIX_STYLE_RE.search(cand_text):
        return True
    if seed_is_chill and _DRILL_TRAP_RE.search(cand_text):
        return True
    return False


def _parse_clock_duration(txt: str) -> int:
    parts = [int(p) for p in re.findall(r"\d+", str(txt or ""))]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 1:
        return parts[0]
    return 0


def _fetch_yt_next_api(
    seed_vid: str,
    exclude_ids: set[str],
    existing_token_sets: list[set[str]],
    source_url: str,
    share_url: str,
    max_dur: int,
    seed_is_energetic: bool,
    seed_is_club: bool,
    seed_is_chill: bool,
) -> list[dict[str, Any]]:
    if not _YT_ID_RE.fullmatch(str(seed_vid or "")):
        return []
    payload = json.dumps(
        {
            "videoId": seed_vid,
            "context": {
                "client": {
                    "clientName": "WEB",
                    "clientVersion": "2.20240726.00.00",
                    "hl": "vi",
                    "gl": "VN",
                }
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://www.youtube.com/youtubei/v1/next",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception:
        return []

    raw_candidates: list[tuple[str, str, str, int]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            if "compactVideoRenderer" in node and isinstance(node["compactVideoRenderer"], dict):
                c = node["compactVideoRenderer"]
                v = str(c.get("videoId") or "").strip()
                t = c.get("title", {}).get("simpleText") or "".join(
                    str(x.get("text") or "") for x in (c.get("title", {}).get("runs") or []) if isinstance(x, dict)
                )
                ch = "".join(
                    str(x.get("text") or "") for x in (c.get("longBylineText", {}).get("runs") or []) if isinstance(x, dict)
                )
                dur_t = str((c.get("lengthText") or {}).get("simpleText") or "")
                if _YT_ID_RE.fullmatch(v) and t:
                    raw_candidates.append((v, t.strip(), ch.strip(), _parse_clock_duration(dur_t)))
            elif "lockupViewModel" in node and isinstance(node["lockupViewModel"], dict):
                lvm = node["lockupViewModel"]
                v = str(lvm.get("contentId") or "").strip()
                md = (lvm.get("metadata") or {}).get("lockupMetadataViewModel") or {}
                t = str(((md.get("title") or {}).get("content")) or "").strip()
                ch = ""
                rows = ((md.get("metadata") or {}).get("contentMetadataViewModel") or {}).get("metadataRows") or []
                if rows and isinstance(rows[0], dict):
                    parts = rows[0].get("metadataParts") or []
                    if parts and isinstance(parts[0], dict):
                        ch = str(((parts[0].get("text") or {}).get("content")) or "").strip()
                dur_t = ""
                ovs = ((lvm.get("contentImage") or {}).get("thumbnailViewModel") or {}).get("overlays") or []
                for ov in ovs:
                    if not isinstance(ov, dict):
                        continue
                    for b in ((ov.get("thumbnailBottomOverlayViewModel") or {}).get("badges") or []):
                        if not isinstance(b, dict):
                            continue
                        bt = str(((b.get("thumbnailBadgeViewModel") or {}).get("text")) or "")
                        if ":" in bt:
                            dur_t = bt
                            break
                    if dur_t:
                        break
                if _YT_ID_RE.fullmatch(v) and t:
                    raw_candidates.append((v, t, ch, _parse_clock_duration(dur_t)))
            for val in node.values():
                _walk(val)
        elif isinstance(node, list):
            for val in node:
                _walk(val)

    _walk(data)
    picked: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for vid, title, artist, dur in raw_candidates:
        if vid == seed_vid or dur <= 0 or dur > max_dur:
            continue
        u = f"https://www.youtube.com/watch?v={vid}"
        if u in seen_urls or u == source_url or u == share_url:
            continue
        sid = _stream_id_for(u)
        if f"custom-{sid}" in exclude_ids:
            continue
        t_str = title[:120]
        a_str = (artist or "YouTube")[:80]
        if not t_str or _is_duplicate_title(t_str, existing_token_sets):
            continue
        if _is_genre_mismatch(t_str, a_str, seed_is_energetic, seed_is_club, seed_is_chill):
            continue
        seen_urls.add(u)
        toks = set(_title_tokens(t_str))
        if toks:
            existing_token_sets.append(toks)
        picked.append(
            {
                "sid": sid,
                "title": t_str,
                "artist": a_str,
                "cover": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "url": u,
                "duration": dur,
                "scTrackId": "",
            }
        )
        if len(picked) >= 5:
            break
    return picked


def _fetch_sc_related_api(
    seed: dict[str, Any],
    exclude_ids: set[str],
    existing_token_sets: list[set[str]],
    source_url: str,
    share_url: str,
    max_dur: int,
    seed_is_energetic: bool,
    seed_is_club: bool,
    seed_is_chill: bool,
) -> list[dict[str, Any]]:
    cid = _get_sc_client_id(False)
    if not cid:
        return []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    sc_id = str(seed.get("scTrackId") or "").strip()
    if not sc_id.isdigit() and source_url:
        try:
            res_url = f"https://api-v2.soundcloud.com/resolve?url={quote(source_url, safe='')}&client_id={quote(cid)}"
            req = urllib.request.Request(res_url, headers=headers)
            with urllib.request.urlopen(req, timeout=7) as resp:
                obj = json.loads(resp.read().decode("utf-8", "ignore"))
                if isinstance(obj, dict) and obj.get("id"):
                    sc_id = str(obj["id"])
        except Exception:
            sc_id = ""
    if not sc_id.isdigit():
        return []

    rel_data = None
    for attempt in range(2):
        try:
            rel_url = f"https://api-v2.soundcloud.com/tracks/{sc_id}/related?client_id={quote(cid)}&limit=18&offset=0"
            req = urllib.request.Request(rel_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                rel_data = json.loads(resp.read().decode("utf-8", "ignore"))
            break
        except Exception:
            if attempt == 0:
                cid = _get_sc_client_id(True)
                if not cid:
                    break
    if not isinstance(rel_data, dict):
        return []

    picked: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in rel_data.get("collection") or []:
        if not isinstance(item, dict) or item.get("streamable") is False:
            continue
        u = str(item.get("permalink_url") or "").strip()
        if not u or u in seen_urls or u == source_url or u == share_url:
            continue
        raw_id = str(item.get("id") or "").strip()
        sid = _stream_id_for(f"sc:{u}")
        if f"custom-{sid}" in exclude_ids or (raw_id and _stream_id_for(u) in exclude_ids):
            continue
        t_str = str(item.get("title") or "").strip()[:120]
        if not t_str or _is_duplicate_title(t_str, existing_token_sets):
            continue
        try:
            dur = max(1, int(round(float(item.get("duration") or 180000) / 1000.0)))
        except (TypeError, ValueError):
            dur = 180
        if dur > max_dur:
            continue
        user_obj = item.get("user") if isinstance(item.get("user"), dict) else {}
        a_str = str(user_obj.get("username") or "SoundCloud").strip()[:80]
        if _is_genre_mismatch(t_str, a_str, seed_is_energetic, seed_is_club, seed_is_chill):
            continue
        art = str(item.get("artwork_url") or user_obj.get("avatar_url") or "").strip()
        if art:
            art = art.replace("-large.", "-t500x500.")
        seen_urls.add(u)
        toks = set(_title_tokens(t_str))
        if toks:
            existing_token_sets.append(toks)
        picked.append({
            "sid": sid,
            "title": t_str,
            "artist": a_str,
            "cover": art,
            "url": u,
            "duration": dur,
            "scTrackId": raw_id,
        })
        if len(picked) >= 5:
            break
    return picked


def _recommend_flat_sync(seed: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    import yt_dlp

    raw_title = str(seed.get("title") or "").strip()[:160]
    raw_artist = str(seed.get("artist") or "").strip()[:100]
    source_url = str(seed.get("sourceUrl") or "").strip()
    share_url = str(seed.get("shareUrl") or "").strip()
    search_q = str(seed.get("searchQuery") or "").strip()
    lic = str(seed.get("license") or "").strip()
    is_sc = (
        lic.lower() == "soundcloud"
        or "soundcloud.com" in source_url.lower()
        or "soundcloud.com" in share_url.lower()
    )

    clean_t, clean_a = _clean_lyric_parts(raw_title, raw_artist)
    seed_text = f"{raw_title} {raw_artist} {search_q}"
    genre_tokens = list(dict.fromkeys(m.group(1).lower() for m in _GENRE_HINTS_RE.finditer(seed_text)))
    genre_str = " ".join(genre_tokens[:2])
    seed_is_club = bool(_CLUB_MIX_BLOCK_RE.search(seed_text))
    seed_is_energetic = seed_is_club or bool(_ENERGETIC_SEED_RE.search(seed_text))
    seed_is_chill = (not seed_is_energetic) and bool(_CHILL_SEED_RE.search(seed_text))
    try:
        seed_dur = int(float(seed.get("duration") or 0))
    except (TypeError, ValueError):
        seed_dur = 0
    max_dur = 45 * 60 if seed_dur > 15 * 60 else 15 * 60

    exclude_ids = {str(x).strip() for x in (seed.get("excludeIds") or []) if str(x).strip()}
    existing_token_sets: list[set[str]] = []
    for ex in list(seed.get("excludeTitles") or []) + [raw_title]:
        toks = set(_title_tokens(str(ex)))
        if toks:
            existing_token_sets.append(toks)

    if is_sc:
        sc_related = _fetch_sc_related_api(
            seed,
            exclude_ids,
            existing_token_sets,
            source_url,
            share_url,
            max_dur,
            seed_is_energetic,
            seed_is_club,
            seed_is_chill,
        )
        if sc_related:
            return True, sc_related

    flat_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
        "playlistend": 16,
        "socket_timeout": 10,
        "cachedir": False,
    }
    cookie_path = _cookie_file_path()
    if cookie_path and not is_sc:
        flat_opts["cookiefile"] = cookie_path

    queries: list[str] = []
    if is_sc:
        if clean_a and genre_str:
            queries.append(f"scsearch10:{clean_a} {genre_str}")
        if genre_str:
            queries.append(f"scsearch10:{genre_str}")
        if clean_a:
            queries.append(f"scsearch10:{clean_a}")
        if not queries:
            queries.append("scsearch10:lofi chill beats")
    else:
        yt_m = re.search(r"(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})", source_url)
        if not yt_m and (search_q or clean_t):
            try:
                lookup_q = search_q or f"{clean_t} {clean_a}".strip()
                with yt_dlp.YoutubeDL(flat_opts) as ydl:
                    first_flat = ydl.extract_info(f"ytsearch1:{lookup_q}", download=False)
                for e in (first_flat or {}).get("entries") or []:
                    if isinstance(e, dict) and _YT_ID_RE.fullmatch(str(e.get("id") or "")):
                        yt_m = re.match(r"^([a-zA-Z0-9_-]{11})$", str(e["id"]))
                        break
            except Exception:
                pass
        if yt_m:
            yt_next = _fetch_yt_next_api(
                yt_m.group(1),
                exclude_ids,
                existing_token_sets,
                source_url,
                share_url,
                max_dur,
                seed_is_energetic,
                seed_is_club,
                seed_is_chill,
            )
            if yt_next:
                return False, yt_next
        if clean_a and genre_str:
            queries.append(f"ytsearch10:{clean_a} {genre_str}")
        elif clean_a:
            queries.append(f"ytsearch10:{clean_a} lofi chill" if seed_is_chill else f"ytsearch10:{clean_a}")
        if genre_str:
            queries.append(f"ytsearch10:{genre_str} chill")
        if not queries:
            queries.append("ytsearch10:lofi chill beats")

    picked: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for q in queries:
        try:
            with yt_dlp.YoutubeDL(flat_opts) as ydl:
                flat = ydl.extract_info(q, download=False)
        except Exception:
            continue
        for entry in (flat or {}).get("entries") or []:
            if not isinstance(entry, dict) or entry.get("live_status") == "is_live":
                continue
            vid = str(entry.get("id") or "").strip()
            u = str(entry.get("url") or entry.get("webpage_url") or "").strip()
            if not is_sc and _YT_ID_RE.fullmatch(vid):
                u = f"https://www.youtube.com/watch?v={vid}"
            if not u or u in seen_urls or u == source_url or u == share_url:
                continue
            sid = _stream_id_for(f"sc:{u}" if is_sc else u)
            if f"custom-{sid}" in exclude_ids:
                continue
            t_str = str(entry.get("title") or "").strip()[:120]
            if not t_str or _is_duplicate_title(t_str, existing_token_sets):
                continue
            a_str = str(entry.get("artist") or entry.get("uploader") or entry.get("channel") or ("SoundCloud" if is_sc else "YouTube")).strip()[:80]
            if _is_genre_mismatch(t_str, a_str, seed_is_energetic, seed_is_club, seed_is_chill):
                continue
            thumb = str(entry.get("thumbnail") or "").strip()
            if not thumb and not is_sc and _YT_ID_RE.fullmatch(vid):
                thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            try:
                dur = max(1, int(round(float(entry.get("duration"))))) if entry.get("duration") else 180
            except (TypeError, ValueError):
                dur = 180
            if dur > max_dur:
                continue
            seen_urls.add(u)
            toks = set(_title_tokens(t_str))
            if toks:
                existing_token_sets.append(toks)
            picked.append({
                "sid": sid,
                "title": t_str,
                "artist": a_str,
                "cover": thumb,
                "url": u,
                "duration": dur,
                "scTrackId": vid if is_sc else "",
            })
            if len(picked) >= 5:
                return is_sc, picked
    return is_sc, picked


async def recommend_tracks(seed: dict[str, Any]) -> list[dict[str, Any]]:
    async with _YTDLP_SEM:
        is_sc, raw_items = await asyncio.to_thread(_recommend_flat_sync, seed)
    tracks: list[dict[str, Any]] = []
    for item in raw_items:
        search_q = f"{item['title']} {item['artist']}".strip()
        tracks.append(
            {
                "id": f"custom-{item['sid']}",
                "title": item["title"],
                "artist": item["artist"],
                "cover": item["cover"],
                "audioUrl": (
                    f"/api/study/stream/{item['sid']}?q={quote(search_q)}"
                    f"&title={quote(item['title'])}&artist={quote(item['artist'])}&dur={int(item['duration'] or 0)}"
                ),
                "sourceUrl": item["url"],
                "shareUrl": item["url"],
                "searchQuery": search_q,
                "scTrackId": str(item.get("scTrackId") or ""),
                "duration": item["duration"],
                "license": "SoundCloud" if is_sc else "Custom",
                "credit": ("SoundCloud · Đề xuất" if is_sc else "Đề xuất tự động"),
                "mood": "custom",
                "fallbackColor": "#ff5500" if is_sc else "#1d3557",
                "isCustom": True,
                "isHls": is_sc,
            }
        )
    if tracks:
        for idx in range(min(2, len(tracks))):
            try:
                first_info = await _extract_ytdlp(tracks[idx]["sourceUrl"])
                sid = tracks[idx]["id"].removeprefix("custom-")
                _cache_resolved_info(sid, first_info)
                tracks[idx]["duration"] = first_info["duration"]
                if first_info.get("cover"):
                    tracks[idx]["cover"] = first_info["cover"]
                if first_info.get("artist"):
                    tracks[idx]["artist"] = first_info["artist"]
                tracks[idx]["isHls"] = bool(first_info.get("isHls"))
                if idx > 0:
                    tracks.insert(0, tracks.pop(idx))
                break
            except Exception:
                continue
    return tracks


_LYRICS_NOISE_RE = re.compile(
    r"\s*(?:\(|\[|【|\|).*(?:official|mv|music\s*video|lyrics?|audio|live|concert|ver\.?|version|hd|4k|prod\.?|vietsub|engsub|full\s*experience|mini[\s-]*ep|karaoke|slowed|reverb).*$",
    re.IGNORECASE,
)
_INSTRUMENTAL_HINT_RE = re.compile(
    r"\b(?:lofi|lo-fi|instrumental|không\s*lời|khong\s*loi|piano\s*solo|ambient|sleep|rain|white\s*noise|study\s*beats)\b",
    re.IGNORECASE,
)
_VOCAL_HINT_RE = re.compile(r"\b(?:lyrics?|vietsub|engsub|ver\.?|version|cover|rap|ft\.?|feat\.?)\b", re.IGNORECASE)


def _clean_lyric_parts(title: str, artist: str) -> tuple[str, str]:
    clean_t = _LYRICS_NOISE_RE.sub("", str(title or "")).strip(" -–—|")
    clean_t = re.sub(r"\s*\(feat\..*?\)|\s*ft\..*$", "", clean_t, flags=re.IGNORECASE).strip()
    clean_a = str(artist or "").split(",")[0].split("&")[0].strip()
    if clean_a.lower() in ("youtube", "custom", "spotify", "tệp trên máy", "local audio", "xyallia soundlab"):
        clean_a = ""
    return (clean_t or str(title or "").strip()), clean_a


def _norm_lyric_token(s: str) -> str:
    return re.sub(r"[\W_]+", " ", str(s or "").lower()).strip()


def _artist_matches(expected_artist: str, candidate_artist: str) -> bool:
    if not expected_artist:
        return True
    exp = _norm_lyric_token(expected_artist)
    cand = _norm_lyric_token(candidate_artist)
    if not exp or not cand:
        return False
    if exp in cand or cand in exp:
        return True
    exp_words = [w for w in exp.split() if len(w) >= 3 and w not in {"the", "beats", "music", "official", "feat"}]
    cand_words = set(cand.split())
    return any(w in cand_words for w in exp_words)


def _title_matches(expected_title: str, candidate_title: str) -> bool:
    exp = _norm_lyric_token(expected_title)
    cand = _norm_lyric_token(candidate_title)
    if not exp or not cand:
        return False
    return exp in cand or cand in exp


async def fetch_lyrics(title: str, artist: str = "", duration: int = 0, source_url: str = "") -> dict[str, Any]:
    raw_title = str(title or "").strip()
    clean_t, clean_a = _clean_lyric_parts(raw_title, artist)
    if not clean_t:
        return {"found": False, "syncedLyrics": "", "plainLyrics": ""}

    clean_src = str(source_url or "").strip()[:300]
    cache_key = f"{clean_t.lower()}|{clean_a.lower()}|{int(duration or 0)}|{clean_src[:120]}"
    cached = _LYRICS_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < 3600:
        return cached[1]

    headers = {"User-Agent": "XyalliaStudyPlayer/1.0 (+https://github.com/xyallia)"}
    timeout = aiohttp.ClientTimeout(total=10, sock_connect=4, sock_read=6)
    best_item: dict[str, Any] | None = None
    is_instrumental = bool(_INSTRUMENTAL_HINT_RE.search(raw_title) and not _VOCAL_HINT_RE.search(raw_title))

    async with aiohttp.ClientSession(timeout=timeout) as session:
        # 1. Exact match via LRCLIB /api/get when artist & duration are known
        if clean_a and duration > 0 and not is_instrumental:
            try:
                params = {"track_name": clean_t, "artist_name": clean_a, "duration": str(int(duration))}
                async with session.get("https://lrclib.net/api/get", params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json(content_type=None)
                        if isinstance(data, dict):
                            if data.get("instrumental"):
                                is_instrumental = True
                            elif data.get("syncedLyrics") or data.get("plainLyrics"):
                                best_item = data
            except Exception:
                pass

        # 2. Search via LRCLIB /api/search — supports YouTube where uploader name != singer name
        if not best_item and not is_instrumental:
            search_q = f"{clean_t} {clean_a}".strip()
            for q_try in ([search_q, clean_t] if clean_a else [clean_t]):
                try:
                    async with session.get("https://lrclib.net/api/search", params={"q": q_try}, headers=headers) as resp:
                        if resp.status != 200:
                            continue
                        items = await resp.json(content_type=None)
                        if not isinstance(items, list) or not items:
                            continue
                        candidates = []
                        for it in items:
                            if not isinstance(it, dict) or it.get("instrumental"):
                                continue
                            if not (it.get("syncedLyrics") or it.get("plainLyrics")):
                                continue
                            if not _title_matches(clean_t, str(it.get("trackName") or "")):
                                continue
                            cand_artist = str(it.get("artistName") or "")
                            artist_ok = (
                                not clean_a
                                or _artist_matches(clean_a, cand_artist)
                                or _artist_matches(cand_artist, raw_title)
                            )
                            item_dur = float(it["duration"]) if it.get("duration") else 0.0
                            dur_diff = abs(item_dur - float(duration)) if (duration > 0 and item_dur > 0) else 25.0
                            if duration > 0 and item_dur > 0 and dur_diff > 15.0:
                                continue
                            tight_dur = duration > 0 and item_dur > 0 and dur_diff <= 6.0
                            if not artist_ok and not tight_dur:
                                continue
                            candidates.append((it, artist_ok, dur_diff))
                        if not candidates:
                            continue

                        def _score(pair: tuple[dict[str, Any], bool, float]) -> tuple[int, int, float]:
                            it_obj, a_ok, d_diff = pair
                            has_synced = 0 if it_obj.get("syncedLyrics") else 1
                            return (has_synced, 0 if a_ok else 1, d_diff)

                        best_item = min(candidates, key=_score)[0]
                        break
                except Exception:
                    continue

    result = {
        "found": bool(best_item),
        "syncedLyrics": str((best_item or {}).get("syncedLyrics") or ""),
        "plainLyrics": str((best_item or {}).get("plainLyrics") or ""),
        "matchedTitle": str((best_item or {}).get("trackName") or clean_t),
        "matchedArtist": str((best_item or {}).get("artistName") or clean_a),
    }

    # 3. Fallback to Kugou Lyrics only if not marked instrumental
    if not result["syncedLyrics"] and not is_instrumental:
        kugou_lrc = await _fetch_kugou_lyrics(clean_t, clean_a, duration, raw_title)
        if kugou_lrc:
            result = {
                "found": True,
                "syncedLyrics": kugou_lrc,
                "plainLyrics": result["plainLyrics"],
                "matchedTitle": clean_t,
                "matchedArtist": clean_a,
            }

    # 4. Fallback to creator-uploaded YouTube subtitles (never auto-generated captions)
    if (
        not result["found"]
        and not is_instrumental
        and clean_src
        and ("youtube.com" in clean_src.lower() or "youtu.be" in clean_src.lower())
    ):
        yt_lrc = await _fetch_youtube_subtitles_lrc(clean_src)
        if yt_lrc:
            result = {
                "found": True,
                "syncedLyrics": yt_lrc,
                "plainLyrics": "",
                "matchedTitle": clean_t,
                "matchedArtist": clean_a,
            }

    if len(_LYRICS_CACHE) >= 128:
        oldest = min(_LYRICS_CACHE, key=lambda k: _LYRICS_CACHE[k][0])
        _LYRICS_CACHE.pop(oldest, None)
    _LYRICS_CACHE[cache_key] = (time.time(), result)
    return result


def _fetch_youtube_subtitles_sync(source_url: str) -> str:
    import yt_dlp

    if not _is_safe_public_url(source_url):
        return ""
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": 8}) as ydl:
            info = ydl.extract_info(source_url, download=False)
    except Exception:
        return ""
    subs = (info or {}).get("subtitles") or {}
    if not isinstance(subs, dict) or not subs:
        return ""
    lang_order = ("vi", "vi-VN", "en", "en-US", "en-GB", "ja", "ko", "zh", "zh-Hans", "zh-Hant")
    chosen_fmts = None
    for lang in lang_order:
        if subs.get(lang):
            chosen_fmts = subs[lang]
            break
    if not chosen_fmts:
        for k, v in subs.items():
            if k != "live_chat" and isinstance(v, list) and v:
                chosen_fmts = v
                break
    if not isinstance(chosen_fmts, list):
        return ""
    json3_url = ""
    for fmt in chosen_fmts:
        if isinstance(fmt, dict) and fmt.get("ext") == "json3" and fmt.get("url"):
            json3_url = str(fmt["url"])
            break
    if not json3_url:
        return ""
    try:
        req = urllib.request.Request(json3_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception:
        return ""
    events = (data or {}).get("events") or []
    lines: list[str] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        t_ms = ev.get("tStartMs")
        if t_ms is None:
            continue
        segs = ev.get("segs") or []
        txt = re.sub(r"\s+", " ", "".join(str(s.get("utf8") or "") for s in segs if isinstance(s, dict))).strip()
        if not txt or txt in ("♪", "♪♪", "[Music]", "[Âm nhạc]", "[music]"):
            continue
        sec_total = max(0.0, float(t_ms) / 1000.0)
        mm = int(sec_total // 60)
        ss = sec_total - mm * 60
        lines.append(f"[{mm:02d}:{ss:05.2f}] {txt}")
    return "\n".join(lines[:1500])


async def _fetch_youtube_subtitles_lrc(source_url: str) -> str:
    try:
        async with _YTDLP_SEM:
            return await asyncio.wait_for(asyncio.to_thread(_fetch_youtube_subtitles_sync, source_url), timeout=10.0)
    except Exception:
        return ""


async def _fetch_kugou_lyrics(title: str, artist: str, duration: int, raw_title: str = "") -> str:
    timeout = aiohttp.ClientTimeout(total=8, sock_connect=3, sock_read=5)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    dur_ms = int(duration * 1000) if duration > 0 else 0
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            song_hash = ""
            song_dur_ms = dur_ms
            for kw in ([f"{title} {artist}".strip(), title] if artist else [title]):
                async with session.get(
                    "http://msearchcdn.kugou.com/api/v3/search/song",
                    params={"keyword": kw, "page": 1, "pagesize": 5},
                ) as resp:
                    if resp.status != 200:
                        continue
                    kd = await resp.json(content_type=None)
                    infos = ((kd.get("data") or {}).get("info") or []) if isinstance(kd, dict) else []
                    matched_infos = []
                    for s in infos:
                        if not isinstance(s, dict):
                            continue
                        sname = str(s.get("songname") or "")
                        ssinger = str(s.get("singername") or "")
                        if not _title_matches(title, sname):
                            continue
                        if duration > 0 and s.get("duration"):
                            if abs(int(s["duration"]) - duration) > 10:
                                continue
                        # Require artist match (or singer named in raw YouTube title) OR tight duration match (<= 5s)
                        tight_dur = duration > 0 and s.get("duration") and abs(int(s["duration"]) - duration) <= 5
                        artist_ok = (not artist) or _artist_matches(artist, ssinger) or (raw_title and _artist_matches(ssinger, raw_title))
                        if not artist_ok and not tight_dur:
                            continue
                        matched_infos.append(s)
                    if matched_infos:
                        best_song = (
                            min(matched_infos, key=lambda s: abs(int(s.get("duration") or 0) - duration))
                            if duration > 0
                            else matched_infos[0]
                        )
                        song_hash = str(best_song.get("hash") or "").strip()
                        if not song_dur_ms and best_song.get("duration"):
                            song_dur_ms = int(best_song["duration"]) * 1000
                        if song_hash:
                            break

            if not song_hash:
                return ""

            search_params: dict[str, Any] = {
                "ver": 1,
                "man": "yes",
                "client": "mobi",
                "keyword": f"{title} {artist}".strip() if artist else title,
            }
            if song_dur_ms > 0:
                search_params["duration"] = song_dur_ms
            if song_hash:
                search_params["hash"] = song_hash

            async with session.get("https://krcs.kugou.com/search", params=search_params) as resp:
                if resp.status != 200:
                    return ""
                sd = await resp.json(content_type=None)
                cands = sd.get("candidates") or [] if isinstance(sd, dict) else []
                if not cands:
                    return ""
                cand = cands[0]
                cid = cand.get("id")
                akey = cand.get("accesskey")
                if not cid or not akey:
                    return ""

            async with session.get(
                "https://lyrics.kugou.com/download",
                params={"ver": 1, "client": "pc", "id": cid, "accesskey": akey, "fmt": "lrc", "charset": "utf8"},
            ) as dr:
                if dr.status != 200:
                    return ""
                dd = await dr.json(content_type=None)
                b64 = str(dd.get("content") or "") if isinstance(dd, dict) else ""
                if not b64:
                    return ""
                return base64.b64decode(b64).decode("utf-8", "ignore").strip()
    except Exception:
        return ""


def install_study_audio(app: web.Application, dashboard) -> None:
    stream_session_holder: dict[str, aiohttp.ClientSession | None] = {"session": None}

    async def _get_stream_session() -> aiohttp.ClientSession:
        sess = stream_session_holder["session"]
        if sess is None or sess.closed:
            connector = aiohttp.TCPConnector(limit=24, ttl_dns_cache=300)
            timeout = aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=30)
            sess = aiohttp.ClientSession(connector=connector, timeout=timeout)
            stream_session_holder["session"] = sess
        return sess

    async def _close_stream_session(_app: web.Application) -> None:
        sess = stream_session_holder["session"]
        if sess is not None and not sess.closed:
            await sess.close()

    app.on_cleanup.append(_close_stream_session)

    async def handle_resolve(request: web.Request) -> web.Response:
        if not dashboard._request_user(request):
            return web.json_response({"error": "Phiên đăng nhập đã hết hạn. Hãy dùng /db để mở lại."}, status=403)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Dữ liệu yêu cầu không hợp lệ."}, status=400)
        query = body.get("query") if isinstance(body, dict) else ""
        try:
            result = await asyncio.wait_for(resolve_query(str(query or "")), timeout=35.0)
            return web.json_response(
                {
                    "ok": True,
                    "track": result["track"],
                    "tracks": result["tracks"],
                    "playlistName": result.get("playlistName", ""),
                },
                headers={"Cache-Control": "no-store"},
            )
        except asyncio.TimeoutError:
            return web.json_response({"error": "Hết thời gian chờ khi lấy nhạc từ YouTube/Spotify. Hãy thử lại."}, status=504)
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)
        except Exception as exc:
            msg = str(exc) or "Không thể lấy nhạc từ link/từ khóa này."
            if len(msg) > 180:
                msg = "Không thể trích xuất nhạc từ nguồn này. Hãy thử link Spotify, YouTube hoặc tên bài khác."
            return web.json_response({"error": msg}, status=400)

    async def handle_recommend(request: web.Request) -> web.Response:
        if not dashboard._request_user(request):
            return web.json_response({"error": "Phiên đăng nhập đã hết hạn."}, status=403)
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        try:
            tracks = await asyncio.wait_for(recommend_tracks(body), timeout=28.0)
            return web.json_response({"ok": True, "tracks": tracks}, headers={"Cache-Control": "no-store"})
        except Exception:
            return web.json_response({"ok": False, "tracks": []}, status=200, headers={"Cache-Control": "no-store"})

    async def handle_prewarm(request: web.Request) -> web.Response:
        if not dashboard._request_user(request):
            return web.json_response({"error": "Phiên đăng nhập đã hết hạn."}, status=403)
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            return web.json_response({"ok": False}, status=400)
        source_url = str(body.get("sourceUrl") or "").strip()
        search_q = str(body.get("searchQuery") or "").strip()
        title_hint = str(body.get("title") or "").strip()
        artist_hint = str(body.get("artist") or "").strip()
        dur_hint = int(body.get("duration") or 0)
        req_sid = str(body.get("streamId") or "").strip()
        if not source_url and not search_q:
            return web.json_response({"ok": False}, status=200)
        is_sc = "soundcloud.com" in source_url.lower()
        target = source_url or search_q
        sid = req_sid if re.fullmatch(r"[a-f0-9]{16}", req_sid) else _stream_id_for(f"sc:{source_url}" if is_sc else target)
        cached = _STREAM_CACHE.get(sid)
        if cached and (time.time() - cached.get("created_at", 0.0)) < _STREAM_URL_REFRESH_AGE_SEC:
            return web.json_response({"ok": True, "cached": True, "isHls": bool(cached.get("isHls"))}, headers={"Cache-Control": "no-store"})
        try:
            info = None
            if source_url and await asyncio.to_thread(_is_safe_public_url, source_url):
                try:
                    info = await asyncio.wait_for(
                        _extract_ytdlp(
                            source_url,
                            expected_title=title_hint,
                            expected_artist=artist_hint,
                            expected_duration=dur_hint,
                        ),
                        timeout=20.0,
                    )
                except Exception:
                    info = None
            if not info and search_q:
                info = await asyncio.wait_for(
                    _extract_ytdlp(search_q, expected_title=title_hint, expected_artist=artist_hint, expected_duration=dur_hint),
                    timeout=20.0,
                )
            if not info:
                return web.json_response({"ok": False}, status=200, headers={"Cache-Control": "no-store"})
            _cache_resolved_info(sid, info)
            return web.json_response({"ok": True, "cached": False, "isHls": bool(info.get("isHls"))}, headers={"Cache-Control": "no-store"})
        except Exception:
            return web.json_response({"ok": False}, status=200, headers={"Cache-Control": "no-store"})

    async def _ensure_stream_entry(
        sid: str,
        source_hint: str,
        search_q: str,
        title_hint: str,
        artist_hint: str,
        dur_hint: int,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        now = time.time()
        existing = _STREAM_CACHE.get(sid)
        if existing:
            age = now - float(existing.get("created_at") or 0.0)
            if not force_refresh and age < _STREAM_URL_REFRESH_AGE_SEC:
                return existing
            if force_refresh and age < 5.0:
                return existing

        inflight = _INFLIGHT_STREAMS.get(sid)
        if inflight is not None and not inflight.done():
            return await asyncio.shield(inflight)

        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any] | None] = loop.create_future()
        _INFLIGHT_STREAMS[sid] = fut
        try:
            info: dict[str, Any] | None = None
            clean_src = source_hint.strip()
            if clean_src and await asyncio.to_thread(_is_safe_public_url, clean_src):
                if _AUDIO_EXT_RE.search(clean_src):
                    _STREAM_CACHE[sid] = {
                        "streamUrl": clean_src,
                        "sourceUrl": clean_src,
                        "headers": {},
                        "contentType": "audio/mpeg",
                        "isHls": False,
                        "segments": [],
                        "created_at": time.time(),
                    }
                    entry = _STREAM_CACHE[sid]
                    fut.set_result(entry)
                    return entry
                try:
                    info = await _extract_ytdlp(
                        clean_src,
                        expected_title=title_hint,
                        expected_artist=artist_hint,
                        expected_duration=dur_hint,
                    )
                except Exception:
                    info = None
            if not info and search_q and len(search_q) <= 240:
                try:
                    info = await _extract_ytdlp(
                        search_q,
                        expected_title=title_hint,
                        expected_artist=artist_hint,
                        expected_duration=dur_hint,
                    )
                except Exception:
                    info = None
            if info:
                _cache_resolved_info(sid, info)
                entry = _STREAM_CACHE[sid]
                fut.set_result(entry)
                return entry
            if existing is not None and not force_refresh:
                fut.set_result(existing)
                return existing
            fut.set_result(None)
            return None
        except Exception as exc:
            if not fut.done():
                fut.set_exception(exc)
                fut.exception()
            return existing if (existing is not None and not force_refresh) else None
        finally:
            if _INFLIGHT_STREAMS.get(sid) is fut:
                _INFLIGHT_STREAMS.pop(sid, None)

    async def handle_stream(request: web.Request) -> web.StreamResponse:
        if not dashboard._request_user(request):
            return web.Response(text="Unauthorized", status=403)
        sid = request.match_info.get("sid", "").strip()
        search_q = request.query.get("q", "").strip()
        title_hint = request.query.get("title", "").strip()
        artist_hint = request.query.get("artist", "").strip()
        source_hint = request.query.get("source", "").strip()
        force_refresh = request.query.get("retry") == "1"
        try:
            dur_hint = int(request.query.get("dur") or 0)
        except ValueError:
            dur_hint = 0
        entry = await _ensure_stream_entry(
            sid,
            source_hint,
            search_q,
            title_hint,
            artist_hint,
            dur_hint,
            force_refresh=force_refresh,
        )
        if not entry:
            return web.Response(text="Stream expired", status=404)

        req_headers = dict(entry.get("headers") or {})
        req_headers.setdefault("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        if "Range" in request.headers:
            req_headers["Range"] = request.headers["Range"]

        def _rewrite_m3u8(manifest: str, seg_sid: str, token_val: str, base_url: str) -> tuple[str, list[str]]:
            segs: list[str] = []
            tok_q = f"&token={quote(token_val)}" if token_val else ""

            def _reg(raw_u: str) -> str:
                abs_u = urljoin(base_url, raw_u.strip())
                idx = len(segs)
                segs.append(abs_u)
                return f"/api/study/hls-seg/{seg_sid}?idx={idx}{tok_q}"

            out_lines: list[str] = []
            for line in manifest.splitlines():
                st = line.strip()
                if not st:
                    out_lines.append(line)
                    continue
                if st.startswith("#"):
                    if 'URI="' in line:
                        line = re.sub(r'URI="([^"]+)"', lambda m: f'URI="{_reg(m.group(1))}"', line)
                    out_lines.append(line)
                else:
                    out_lines.append(_reg(st))
            return "\n".join(out_lines) + "\n", segs

        async def _refresh_stream_entry(current_entry: dict[str, Any]) -> dict[str, Any] | None:
            refreshed = None
            src_u = str(current_entry.get("sourceUrl") or "").strip()
            if src_u:
                try:
                    refreshed = await _extract_ytdlp(
                        src_u,
                        expected_title=title_hint,
                        expected_artist=artist_hint,
                        expected_duration=dur_hint,
                    )
                except Exception:
                    refreshed = None
            if not refreshed and search_q and len(search_q) <= 240:
                try:
                    refreshed = await _extract_ytdlp(
                        search_q,
                        expected_title=title_hint,
                        expected_artist=artist_hint,
                        expected_duration=dur_hint,
                    )
                except Exception:
                    refreshed = None
            if refreshed:
                _cache_resolved_info(sid, refreshed)
                return _STREAM_CACHE[sid]
            return None

        try:
            session = await _get_stream_session()
            tok_val = request.query.get("token", "").strip()

            def _hls_response(m3u8_text: str, active_entry: dict[str, Any], base_u: str) -> web.Response:
                rewritten, segs = _rewrite_m3u8(m3u8_text, sid, tok_val, base_u)
                active_entry["segments"] = segs
                return web.Response(
                    text=rewritten,
                    content_type="application/vnd.apple.mpegurl",
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
                )

            if entry.get("isHls") or ".m3u8" in str(entry.get("streamUrl") or "").lower():
                manifest_url = entry["streamUrl"]
                m_headers = {k: v for k, v in req_headers.items() if k.lower() != "range"}
                async with session.get(manifest_url, headers=m_headers) as m_resp:
                    if m_resp.status in (403, 410) and (entry.get("sourceUrl") or search_q):
                        new_entry = await _refresh_stream_entry(entry)
                        if new_entry:
                            entry = new_entry
                            manifest_url = entry["streamUrl"]
                            m_headers = dict(entry.get("headers") or {})
                            async with session.get(manifest_url, headers=m_headers) as m_retry:
                                if m_retry.status != 200:
                                    return web.Response(text="HLS manifest unavailable", status=502)
                                return _hls_response(await m_retry.text(), entry, manifest_url)
                    if m_resp.status != 200:
                        return web.Response(text="HLS manifest unavailable", status=502)
                    return _hls_response(await m_resp.text(), entry, manifest_url)

            async with session.get(entry["streamUrl"], headers=req_headers) as upstream:
                if upstream.status in (403, 410) and (entry.get("sourceUrl") or search_q):
                    new_entry = await _refresh_stream_entry(entry)
                    if new_entry:
                        entry = new_entry
                        req_headers = dict(entry.get("headers") or {})
                        if entry.get("isHls") or ".m3u8" in str(entry.get("streamUrl") or "").lower():
                            m_headers = {k: v for k, v in req_headers.items() if k.lower() != "range"}
                            async with session.get(entry["streamUrl"], headers=m_headers) as m_retry:
                                if m_retry.status != 200:
                                    return web.Response(text="HLS manifest unavailable", status=502)
                                return _hls_response(await m_retry.text(), entry, entry["streamUrl"])
                        if "Range" in request.headers:
                            req_headers["Range"] = request.headers["Range"]
                        async with session.get(entry["streamUrl"], headers=req_headers) as retry_up:
                            return await _pipe_stream(request, retry_up, entry.get("contentType", "audio/mp4"))
                return await _pipe_stream(request, upstream, entry.get("contentType", "audio/mp4"))
        except (asyncio.CancelledError, ConnectionResetError):
            return web.Response(status=499)
        except Exception:
            return web.Response(text="Stream unavailable", status=502)

    async def _pipe_stream(
        request: web.Request,
        upstream: aiohttp.ClientResponse,
        fallback_ctype: str,
    ) -> web.StreamResponse:
        if upstream.status not in (200, 206):
            return web.Response(text="Upstream error", status=502)
        out_headers = {
            "Content-Type": upstream.headers.get("Content-Type") or fallback_ctype,
            "Accept-Ranges": upstream.headers.get("Accept-Ranges", "bytes"),
            "Cache-Control": "private, max-age=600",
            "X-Content-Type-Options": "nosniff",
        }
        for h in ("Content-Length", "Content-Range"):
            if h in upstream.headers:
                out_headers[h] = upstream.headers[h]

        resp = web.StreamResponse(status=upstream.status, headers=out_headers)
        await resp.prepare(request)
        try:
            async for chunk in upstream.content.iter_chunked(65536):
                await resp.write(chunk)
        except (asyncio.CancelledError, ConnectionResetError):
            pass
        return resp

    async def handle_lyrics(request: web.Request) -> web.Response:
        if not dashboard._request_user(request):
            return web.json_response({"error": "Unauthorized"}, status=403)
        title = request.query.get("title", "").strip()[:160]
        artist = request.query.get("artist", "").strip()[:120]
        source_url = request.query.get("sourceUrl", "").strip()[:300]
        try:
            duration = max(0, int(float(request.query.get("duration") or 0)))
        except (TypeError, ValueError):
            duration = 0
        if not title:
            return web.json_response({"ok": True, "found": False, "syncedLyrics": "", "plainLyrics": ""})
        try:
            data = await asyncio.wait_for(fetch_lyrics(title, artist, duration, source_url), timeout=14.0)
            return web.json_response({"ok": True, **data}, headers={"Cache-Control": "private, max-age=600"})
        except Exception:
            return web.json_response({"ok": True, "found": False, "syncedLyrics": "", "plainLyrics": ""})

    async def handle_hls_segment(request: web.Request) -> web.StreamResponse:
        if not dashboard._request_user(request):
            return web.Response(text="Unauthorized", status=403)
        sid = request.match_info.get("sid", "").strip()
        entry = _STREAM_CACHE.get(sid)
        if not entry:
            return web.Response(text="Stream expired", status=404)
        try:
            idx = int(request.query.get("idx", "-1"))
        except ValueError:
            return web.Response(text="Bad segment index", status=400)
        segs = entry.get("segments") or []
        if idx < 0 or idx >= len(segs):
            return web.Response(text="Segment not found", status=404)
        seg_url = segs[idx]
        req_headers = dict(entry.get("headers") or {})
        req_headers.setdefault("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        if "Range" in request.headers:
            req_headers["Range"] = request.headers["Range"]
        try:
            session = await _get_stream_session()
            async with session.get(seg_url, headers=req_headers) as upstream:
                if upstream.status in (403, 410) and entry.get("sourceUrl"):
                    try:
                        refreshed = await _extract_ytdlp(str(entry["sourceUrl"]))
                    except Exception:
                        refreshed = None
                    if refreshed and refreshed.get("streamUrl"):
                        _cache_resolved_info(sid, refreshed)
                        entry = _STREAM_CACHE[sid]
                        m_headers = {k: v for k, v in dict(entry.get("headers") or {}).items() if k.lower() != "range"}
                        m_headers.setdefault("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
                        async with session.get(entry["streamUrl"], headers=m_headers) as m_resp:
                            if m_resp.status == 200:
                                raw_m3u8 = await m_resp.text()
                                new_segs: list[str] = []
                                for line in raw_m3u8.splitlines():
                                    st = line.strip()
                                    if not st:
                                        continue
                                    if st.startswith("#"):
                                        uri_m = re.search(r'URI="([^"]+)"', line)
                                        if uri_m:
                                            new_segs.append(urljoin(entry["streamUrl"], uri_m.group(1).strip()))
                                    else:
                                        new_segs.append(urljoin(entry["streamUrl"], st))
                                entry["segments"] = new_segs
                                if 0 <= idx < len(new_segs):
                                    retry_headers = dict(entry.get("headers") or {})
                                    retry_headers.setdefault("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
                                    if "Range" in request.headers:
                                        retry_headers["Range"] = request.headers["Range"]
                                    async with session.get(new_segs[idx], headers=retry_headers) as retry_up:
                                        return await _pipe_stream(request, retry_up, "audio/mp4")
                return await _pipe_stream(request, upstream, "audio/mp4")
        except (asyncio.CancelledError, ConnectionResetError):
            return web.Response(status=499)
        except Exception:
            return web.Response(text="Segment unavailable", status=502)

    app.router.add_post("/api/study/resolve", handle_resolve)
    app.router.add_post("/api/study/recommend", handle_recommend)
    app.router.add_post("/api/study/prewarm", handle_prewarm)
    app.router.add_get("/api/study/stream/{sid}", handle_stream)
    app.router.add_get("/api/study/hls-seg/{sid}", handle_hls_segment)
    app.router.add_get("/api/study/lyrics", handle_lyrics)
