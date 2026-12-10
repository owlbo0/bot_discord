"""Unified AI Router: Tier 0 SQLite TTL cache & VN nutrition lookup + Tier 1 multi-provider router with circuit breaker, per-provider semaphores, and atomic quota."""
from __future__ import annotations

import asyncio
import contextvars
import hashlib
import json
import logging
import os
import re
import socket
import sqlite3
import threading
import time
import unicodedata
import weakref
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Callable

import aiohttp

import db.database as database
from config import local_now

logger = logging.getLogger(__name__)

DEFAULT_PROVIDERS = ("groq", "gemini", "openrouter", "deepseek")
SUPPORTED_PROVIDERS = frozenset(DEFAULT_PROVIDERS)
_MODEL_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", flags=re.IGNORECASE)
_WEIGHT_VOL_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|gram|gr|g|ml|l)\b")
_LEADING_COUNT_RE = re.compile(
    r"^(\d+(?:[.,]\d+)?)\s*(?:to|bat|chen|dia|ly|coc|hop|o|phan|suat|qua|trai|cu|lat|mieng|cai|tui|goi|chai|lon|bich|vien|muong|thia)?\b"
)


class AIError(Exception):
    def __init__(self, message: str, *, code: str = "provider_error", status: int | None = None):
        super().__init__(message)
        self.code = code
        self.status = status


class _ProviderRetryableError(Exception):
    def __init__(
        self,
        message: str,
        *,
        code: str = "provider_error",
        status: int | None = None,
        force_open: bool = False,
    ):
        super().__init__(message)
        self.code = code
        self.status = status
        self.force_open = force_open


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    kind: str
    api_key: str
    model: str
    fallback_models: tuple[str, ...] = ()
    base_url: str = ""
    supports_vision: bool = False
    max_concurrency: int = 4
    extra_headers: dict[str, str] = field(default_factory=dict)


@dataclass
class CircuitState:
    failures: int = 0
    open_until: float = 0.0


_state_lock = threading.Lock()
_circuits: dict[str, CircuitState] = {}
_discovered_models_cache: dict[str, tuple[float, list[str]]] = {}
_loop_semaphores: weakref.WeakKeyDictionary[
    asyncio.AbstractEventLoop, dict[str, tuple[int, asyncio.Semaphore]]
] = weakref.WeakKeyDictionary()
_request_user_ai_config: contextvars.ContextVar[dict[str, str] | None] = contextvars.ContextVar(
    "xyallia_request_user_ai_config", default=None
)


def set_request_user_ai_config(
    api_key: str,
    model: str = "",
    base_url: str = "",
    provider: str = "",
) -> contextvars.Token:
    key = (api_key or "").strip()
    if not key:
        return _request_user_ai_config.set(None)
    return _request_user_ai_config.set(
        {
            "api_key": key[:300],
            "model": (model or "").strip()[:120],
            "base_url": (base_url or "").strip()[:300],
            "provider": (provider or "").strip().lower()[:40],
        }
    )


def reset_request_user_ai_config(token: contextvars.Token) -> None:
    _request_user_ai_config.reset(token)


def get_request_user_ai_config() -> dict[str, str] | None:
    cfg = _request_user_ai_config.get()
    if cfg and cfg.get("api_key"):
        return cfg
    return None


def _monotonic() -> float:
    return time.monotonic()


def _classify_model_tier(model_id: str) -> str:
    low = model_id.lower()
    is_lite = any(k in low for k in ("-lite", "-mini", "haiku", "-8b", "-nano", "-small"))
    if is_lite:
        return "Nhanh"
    if any(k in low for k in ("-pro", "opus", "o1", "o3", "-r1", "405b")) and "flash" not in low:
        return "Mạnh"
    if any(k in low for k in ("flash", "sonnet", "gpt-4o", "gpt-4.1", "70b", "chat")):
        return "Cân bằng"
    return "Cân bằng"


def rank_discovered_models(models: list[str], provider_name: str = "") -> list[dict[str, str]]:
    seen: set[str] = set()
    unique: list[str] = []
    for m in models:
        clean = m.strip()
        if clean.startswith("models/"):
            clean = clean[len("models/"):]
        if clean and clean not in seen:
            seen.add(clean)
            unique.append(clean)

    def score(mid: str) -> tuple[int, str]:
        low = mid.lower()
        # Balanced smart + fast models first (avoid weak tiny models at rank 0)
        if provider_name == "gemini":
            if "flash" in low and "lite" not in low and "tts" not in low and "image" not in low:
                if "3" in low or "latest" in low:
                    return (0, mid)
                return (1, mid)
            if "pro" in low and "tts" not in low and "image" not in low:
                return (2, mid)
            if "flash-lite" in low:
                return (3, mid)
            return (4, mid)
        if provider_name == "claude":
            if "sonnet" in low:
                return (0, mid)
            if "haiku" in low:
                return (1, mid)
            if "opus" in low:
                return (2, mid)
            return (3, mid)
        if provider_name == "openai":
            if "gpt-4o-mini" in low or "gpt-4.1-mini" in low:
                return (0, mid)
            if "gpt-4o" in low or "gpt-4.1" in low:
                return (1, mid)
            if "mini" in low:
                return (2, mid)
            return (3, mid)
        if provider_name == "groq":
            if "llama-3.3-70b" in low:
                return (0, mid)
            if "70b" in low:
                return (1, mid)
            if "8b" in low:
                return (2, mid)
            return (3, mid)
        if "chat" in low or "flash" in low or "mini" in low:
            return (1, mid)
        return (2, mid)

    unique.sort(key=score)
    return [{"id": mid, "tier": _classify_model_tier(mid)} for mid in unique[:40]]


async def discover_live_models(
    session: aiohttp.ClientSession,
    *,
    kind: str,
    api_key: str,
    provider_name: str = "",
    base_url: str = "",
    extra_headers: dict[str, str] | None = None,
    timeout_seconds: float = 12.0,
) -> list[dict[str, str]]:
    key_hash = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]
    cache_key = f"{kind}:{provider_name}:{base_url}:{key_hash}"
    now = _monotonic()
    with _state_lock:
        cached = _discovered_models_cache.get(cache_key)
        if cached and cached[0] > now:
            return rank_discovered_models(cached[1], provider_name)

    found: list[str] = []
    try:
        if kind == "gemini":
            async with session.get(
                "https://generativelanguage.googleapis.com/v1beta/models?pageSize=60",
                headers={"x-goog-api-key": api_key},
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    skip_tokens = ("embedding", "imagen", "veo", "tts", "image", "aqa", "bisection", "robotics", "computer-use")
                    for m in data.get("models") or []:
                        if not isinstance(m, dict):
                            continue
                        methods = m.get("supportedGenerationMethods") or []
                        name = str(m.get("name") or "")
                        if "generateContent" not in methods or not name:
                            continue
                        low = name.lower()
                        if any(tok in low for tok in skip_tokens):
                            continue
                        found.append(name)
        elif kind == "anthropic":
            async with session.get(
                "https://api.anthropic.com/v1/models",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for m in data.get("data") or []:
                        if isinstance(m, dict) and m.get("id"):
                            found.append(str(m["id"]))
        else:
            models_url = base_url.rstrip("/")
            if models_url.endswith("/chat/completions"):
                models_url = models_url[: -len("/chat/completions")] + "/models"
            elif not models_url.endswith("/models"):
                models_url = models_url + "/models"
            headers = {"Authorization": f"Bearer {api_key}", **(extra_headers or {})}
            async with session.get(
                models_url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    skip_tokens = ("whisper", "tts", "dall-e", "embedding", "moderation", "audio", "realtime", "transcribe", "sora")
                    for m in data.get("data") or []:
                        if not isinstance(m, dict) or not m.get("id"):
                            continue
                        mid = str(m["id"])
                        if any(tok in mid.lower() for tok in skip_tokens):
                            continue
                        found.append(mid)
    except Exception as exc:
        logger.debug("Model discovery failed for %s: %s", provider_name or kind, exc)

    if found:
        with _state_lock:
            _discovered_models_cache[cache_key] = (now + 1800.0, found)
    return rank_discovered_models(found, provider_name)


def reset_router_state() -> None:
    with _state_lock:
        _circuits.clear()
        _loop_semaphores.clear()


reset_state = reset_router_state


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _env_float(name: str, default: float, minimum: float = 0.0) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, float(raw))
    except ValueError:
        return default


def _cb_cooldown_seconds() -> float:
    raw = os.getenv("AI_CIRCUIT_BREAKER_SECONDS", "").strip() or os.getenv("AI_CB_COOLDOWN_SECONDS", "").strip()
    if not raw:
        return 60.0
    try:
        return max(0.0, float(raw))
    except ValueError:
        return 60.0


def _cb_failure_threshold() -> int:
    return _env_int("AI_CB_FAILURE_THRESHOLD", 1, minimum=1)


def _is_circuit_open(name: str, now: float) -> bool:
    with _state_lock:
        state = _circuits.get(name)
        return bool(state and state.open_until > now)


def _record_success(name: str) -> None:
    with _state_lock:
        _circuits[name] = CircuitState(failures=0, open_until=0.0)


def _record_failure(name: str, now: float, *, force_open: bool = False) -> None:
    threshold = _cb_failure_threshold()
    cooldown = _cb_cooldown_seconds()
    with _state_lock:
        state = _circuits.setdefault(name, CircuitState())
        state.failures += 1
        if force_open or state.failures >= threshold:
            state.open_until = now + cooldown


def _get_semaphore(provider_name: str, limit: int) -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    with _state_lock:
        per_loop = _loop_semaphores.get(loop)
        if per_loop is None:
            per_loop = {}
            _loop_semaphores[loop] = per_loop
        entry = per_loop.get(provider_name)
        if entry is None or entry[0] != limit:
            sem = asyncio.Semaphore(limit)
            per_loop[provider_name] = (limit, sem)
            return sem
        return entry[1]


def _parse_provider_order() -> list[str]:
    raw = os.getenv("AI_PROVIDERS", ",".join(DEFAULT_PROVIDERS))
    order: list[str] = []
    seen: set[str] = set()
    for part in raw.split(","):
        name = part.strip().lower()
        if name in SUPPORTED_PROVIDERS and name not in seen:
            seen.add(name)
            order.append(name)
    return order


def _load_provider_configs(
    purpose: str = "text",
    *,
    gemini_model: str | None = None,
    gemini_fallbacks: tuple[str, ...] | None = None,
) -> list[ProviderConfig]:
    default_conc = _env_int("AI_PROVIDER_CONCURRENCY", 4, minimum=1)
    configs: list[ProviderConfig] = []

    for name in _parse_provider_order():
        conc = _env_int(f"{name.upper()}_MAX_CONCURRENCY", default_conc, minimum=1)
        if name == "groq":
            key = os.getenv("GROQ_API_KEY", "").strip()
            if not key:
                continue
            model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip() or "llama-3.3-70b-versatile"
            base_url = (
                os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions").strip()
                or "https://api.groq.com/openai/v1/chat/completions"
            )
            configs.append(
                ProviderConfig(
                    name="groq",
                    kind="openai",
                    api_key=key,
                    model=model,
                    base_url=base_url,
                    supports_vision=os.getenv("GROQ_VISION", "0").strip() == "1",
                    max_concurrency=conc,
                )
            )
        elif name == "gemini":
            key = os.getenv("GEMINI_API_KEY", "").strip()
            if not key:
                continue
            if gemini_model is not None:
                model = gemini_model.strip()
            elif purpose == "json":
                model = (
                    os.getenv("INTAKE_AI_MODEL", "").strip()
                    or os.getenv("GEMINI_MODEL", "").strip()
                    or "gemini-3-flash-preview"
                )
            else:
                model = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3-flash-preview"
            if not _MODEL_NAME_RE.fullmatch(model):
                raise AIError("GEMINI_MODEL trong cấu hình chưa hợp lệ.", code="invalid_config")
            fallbacks = (
                tuple(gemini_fallbacks)
                if gemini_fallbacks is not None
                else (
                    ("gemini-3-flash-preview", "gemini-flash-lite-latest", "gemini-3.1-flash-lite-preview", "gemini-3.5-flash-lite")
                    if purpose == "json"
                    else ("gemini-flash-lite-latest", "gemini-3-flash-preview", "gemini-3.1-flash-lite-preview", "gemini-3.5-flash-lite")
                )
            )
            configs.append(
                ProviderConfig(
                    name="gemini",
                    kind="gemini",
                    api_key=key,
                    model=model,
                    fallback_models=fallbacks,
                    supports_vision=True,
                    max_concurrency=conc,
                )
            )
        elif name == "openrouter":
            key = os.getenv("OPENROUTER_API_KEY", "").strip()
            if not key:
                continue
            model = (
                os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free").strip()
                or "meta-llama/llama-3.3-70b-instruct:free"
            )
            base_url = (
                os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1/chat/completions").strip()
                or "https://openrouter.ai/api/v1/chat/completions"
            )
            configs.append(
                ProviderConfig(
                    name="openrouter",
                    kind="openai",
                    api_key=key,
                    model=model,
                    base_url=base_url,
                    supports_vision=os.getenv("OPENROUTER_VISION", "0").strip() == "1",
                    max_concurrency=conc,
                    extra_headers={
                        "HTTP-Referer": os.getenv("OPENROUTER_REFERER", "https://github.com/xyallia-bot"),
                        "X-Title": os.getenv("OPENROUTER_TITLE", "Xyallia-Bot"),
                    },
                )
            )
        elif name == "deepseek":
            key = os.getenv("DEEPSEEK_API_KEY", "").strip()
            if not key:
                continue
            model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat"
            base_url = (
                os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1/chat/completions").strip()
                or "https://api.deepseek.com/v1/chat/completions"
            )
            configs.append(
                ProviderConfig(
                    name="deepseek",
                    kind="openai",
                    api_key=key,
                    model=model,
                    base_url=base_url,
                    supports_vision=os.getenv("DEEPSEEK_VISION", "0").strip() == "1",
                    max_concurrency=conc,
                )
            )
    return configs


def has_configured_provider() -> bool:
    if get_request_user_ai_config():
        return True
    try:
        return bool(_load_provider_configs("text"))
    except AIError:
        return False


# ---------------------------------------------------------------------------
# Tier 0: SQLite TTL Cache
# ---------------------------------------------------------------------------

def normalize_cache_query(text_value: str) -> str:
    return " ".join((text_value or "").casefold().split())


def make_cache_key(namespace: str, *parts: Any) -> str:
    raw = json.dumps({"ns": namespace, "parts": parts}, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def get_cached_response(cache_key: str) -> str | None:
    if not cache_key:
        return None
    try:
        async with database.connection() as db:
            rows = await db.execute_fetchall(
                "SELECT payload, expires_at FROM ai_response_cache WHERE cache_key=?",
                (cache_key,),
            )
            if not rows:
                return None
            expires_at = float(rows[0]["expires_at"])
            if expires_at <= time.time():
                try:
                    await db.execute("DELETE FROM ai_response_cache WHERE cache_key=?", (cache_key,))
                    await db.commit()
                except (sqlite3.Error, OSError):
                    pass
                return None
            return str(rows[0]["payload"])
    except (sqlite3.Error, ValueError, TypeError, OSError) as exc:
        logger.warning("Tier 0 cache read failed (fail-open): %s", exc)
        return None


async def set_cached_response(cache_key: str, payload: str, ttl_seconds: int) -> None:
    if not cache_key or ttl_seconds <= 0 or not payload:
        return
    expires_at = time.time() + float(ttl_seconds)
    try:
        async with database.connection() as db:
            await db.execute(
                "INSERT OR REPLACE INTO ai_response_cache(cache_key, payload, expires_at) VALUES (?, ?, ?)",
                (cache_key, payload, expires_at),
            )
            await db.commit()
    except (sqlite3.Error, ValueError, TypeError, OSError) as exc:
        logger.warning("Tier 0 cache write failed (ignored): %s", exc)


# ---------------------------------------------------------------------------
# Tier 0: Static Normalized Vietnamese Nutrition Lookup
# ---------------------------------------------------------------------------

def _normalize_vn_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", (value or "").casefold())
    stripped = "".join(ch for ch in normalized if not unicodedata.combining(ch)).replace("đ", "d")
    return re.sub(r"[^\w\s./]+", " ", stripped).strip()


_VN_NUTRITION_ENTRIES: tuple[dict[str, Any], ...] = (
    {
        "keys": ("pho bo", "pho bo tai", "pho bo chin", "pho tai", "pho chin"),
        "display_name": "Phở bò",
        "base_portion": "1 tô (~450g)",
        "base_grams": 450.0,
        "calories": 450.0,
        "protein_g": 24.0,
        "carbs_g": 56.0,
        "fat_g": 13.0,
        "fiber_g": 2.0,
    },
    {
        "keys": ("pho ga",),
        "display_name": "Phở gà",
        "base_portion": "1 tô (~420g)",
        "base_grams": 420.0,
        "calories": 410.0,
        "protein_g": 23.0,
        "carbs_g": 54.0,
        "fat_g": 10.0,
        "fiber_g": 2.0,
    },
    {
        "keys": ("com tam suon", "com suon"),
        "display_name": "Cơm tấm sườn",
        "base_portion": "1 đĩa (~420g)",
        "base_grams": 420.0,
        "calories": 620.0,
        "protein_g": 28.0,
        "carbs_g": 72.0,
        "fat_g": 22.0,
        "fiber_g": 2.5,
    },
    {
        "keys": ("com tam suon bi cha", "com suon bi cha"),
        "display_name": "Cơm tấm sườn bì chả",
        "base_portion": "1 đĩa (~480g)",
        "base_grams": 480.0,
        "calories": 740.0,
        "protein_g": 34.0,
        "carbs_g": 76.0,
        "fat_g": 31.0,
        "fiber_g": 2.5,
    },
    {
        "keys": ("bun bo hue", "bun bo"),
        "display_name": "Bún bò Huế",
        "base_portion": "1 tô (~480g)",
        "base_grams": 480.0,
        "calories": 510.0,
        "protein_g": 26.0,
        "carbs_g": 58.0,
        "fat_g": 18.0,
        "fiber_g": 3.0,
    },
    {
        "keys": ("bun cha", "bun cha ha noi"),
        "display_name": "Bún chả",
        "base_portion": "1 phần (~420g)",
        "base_grams": 420.0,
        "calories": 520.0,
        "protein_g": 25.0,
        "carbs_g": 62.0,
        "fat_g": 18.0,
        "fiber_g": 3.0,
    },
    {
        "keys": ("bun rieu", "bun rieu cua"),
        "display_name": "Bún riêu cua",
        "base_portion": "1 tô (~450g)",
        "base_grams": 450.0,
        "calories": 430.0,
        "protein_g": 21.0,
        "carbs_g": 54.0,
        "fat_g": 13.0,
        "fiber_g": 3.0,
    },
    {
        "keys": ("banh mi thit", "banh mi pate thit", "banh mi thap cam"),
        "display_name": "Bánh mì thịt",
        "base_portion": "1 ổ (~200g)",
        "base_grams": 200.0,
        "calories": 430.0,
        "protein_g": 18.0,
        "carbs_g": 52.0,
        "fat_g": 16.0,
        "fiber_g": 2.5,
    },
    {
        "keys": ("banh mi op la", "banh mi trung"),
        "display_name": "Bánh mì ốp la",
        "base_portion": "1 ổ (~170g)",
        "base_grams": 170.0,
        "calories": 380.0,
        "protein_g": 14.0,
        "carbs_g": 48.0,
        "fat_g": 14.0,
        "fiber_g": 2.0,
    },
    {
        "keys": ("hu tieu", "hu tieu nam vang"),
        "display_name": "Hủ tiếu",
        "base_portion": "1 tô (~430g)",
        "base_grams": 430.0,
        "calories": 410.0,
        "protein_g": 20.0,
        "carbs_g": 56.0,
        "fat_g": 11.0,
        "fiber_g": 2.0,
    },
    {
        "keys": ("xoi xeo",),
        "display_name": "Xôi xéo",
        "base_portion": "1 gói (~250g)",
        "base_grams": 250.0,
        "calories": 480.0,
        "protein_g": 12.0,
        "carbs_g": 78.0,
        "fat_g": 13.0,
        "fiber_g": 3.5,
    },
    {
        "keys": ("chao ga",),
        "display_name": "Cháo gà",
        "base_portion": "1 tô (~350g)",
        "base_grams": 350.0,
        "calories": 290.0,
        "protein_g": 18.0,
        "carbs_g": 38.0,
        "fat_g": 7.0,
        "fiber_g": 1.5,
    },
    {
        "keys": ("com trang",),
        "display_name": "Cơm trắng",
        "base_portion": "1 chén (~150g)",
        "base_grams": 150.0,
        "calories": 195.0,
        "protein_g": 4.0,
        "carbs_g": 43.0,
        "fat_g": 0.5,
        "fiber_g": 0.6,
    },
    {
        "keys": ("com gao lut", "gao lut"),
        "display_name": "Cơm gạo lứt",
        "base_portion": "1 chén (~150g)",
        "base_grams": 150.0,
        "calories": 170.0,
        "protein_g": 4.0,
        "carbs_g": 36.0,
        "fat_g": 1.4,
        "fiber_g": 2.7,
    },
    {
        "keys": ("uc ga luoc", "uc ga ap chao", "uc ga"),
        "display_name": "Ức gà luộc",
        "base_portion": "100g",
        "base_grams": 100.0,
        "calories": 165.0,
        "protein_g": 31.0,
        "carbs_g": 0.0,
        "fat_g": 3.6,
        "fiber_g": 0.0,
    },
    {
        "keys": ("trung op la", "trung chien"),
        "display_name": "Trứng ốp la",
        "base_portion": "1 quả (~55g)",
        "base_grams": 55.0,
        "calories": 95.0,
        "protein_g": 6.5,
        "carbs_g": 0.6,
        "fat_g": 7.4,
        "fiber_g": 0.0,
    },
    {
        "keys": ("trung luoc", "trung ga luoc"),
        "display_name": "Trứng luộc",
        "base_portion": "1 quả (~50g)",
        "base_grams": 50.0,
        "calories": 75.0,
        "protein_g": 6.3,
        "carbs_g": 0.5,
        "fat_g": 5.3,
        "fiber_g": 0.0,
    },
    {
        "keys": ("khoai lang luoc", "khoai lang hap", "khoai lang"),
        "display_name": "Khoai lang luộc",
        "base_portion": "1 củ vừa (~150g)",
        "base_grams": 150.0,
        "calories": 130.0,
        "protein_g": 2.4,
        "carbs_g": 30.0,
        "fat_g": 0.2,
        "fiber_g": 4.5,
    },
    {
        "keys": ("yen mach",),
        "display_name": "Yến mạch",
        "base_portion": "50g khô",
        "base_grams": 50.0,
        "calories": 190.0,
        "protein_g": 6.8,
        "carbs_g": 33.0,
        "fat_g": 3.5,
        "fiber_g": 5.0,
    },
    {
        "keys": ("thit kho tau", "thit kho trung"),
        "display_name": "Thịt kho tàu",
        "base_portion": "1 phần (~150g)",
        "base_grams": 150.0,
        "calories": 320.0,
        "protein_g": 18.0,
        "carbs_g": 7.0,
        "fat_g": 24.0,
        "fiber_g": 0.0,
    },
    {
        "keys": ("canh chua ca", "canh chua"),
        "display_name": "Canh chua cá",
        "base_portion": "1 tô (~300g)",
        "base_grams": 300.0,
        "calories": 180.0,
        "protein_g": 15.0,
        "carbs_g": 12.0,
        "fat_g": 7.5,
        "fiber_g": 2.5,
    },
    {
        "keys": ("rau muong xao toi", "rau muong xao"),
        "display_name": "Rau muống xào tỏi",
        "base_portion": "1 đĩa (~150g)",
        "base_grams": 150.0,
        "calories": 120.0,
        "protein_g": 3.5,
        "carbs_g": 7.0,
        "fat_g": 8.5,
        "fiber_g": 3.2,
    },
    {
        "keys": ("ca phe sua da", "ca phe sua", "bac xiu"),
        "display_name": "Cà phê sữa đá",
        "base_portion": "1 ly (~250ml)",
        "base_ml": 250.0,
        "calories": 155.0,
        "protein_g": 3.0,
        "carbs_g": 24.0,
        "fat_g": 5.0,
        "fiber_g": 0.0,
    },
    {
        "keys": ("ca phe den da", "ca phe den"),
        "display_name": "Cà phê đen đá",
        "base_portion": "1 ly (~200ml)",
        "base_ml": 200.0,
        "calories": 15.0,
        "protein_g": 0.3,
        "carbs_g": 3.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
    },
    {
        "keys": ("tra sua tran chau", "tra sua"),
        "display_name": "Trà sữa trân châu",
        "base_portion": "1 ly M (~500ml)",
        "base_ml": 500.0,
        "calories": 380.0,
        "protein_g": 4.0,
        "carbs_g": 64.0,
        "fat_g": 12.0,
        "fiber_g": 0.5,
    },
    {
        "keys": ("nuoc mia",),
        "display_name": "Nước mía",
        "base_portion": "1 ly (~350ml)",
        "base_ml": 350.0,
        "calories": 180.0,
        "protein_g": 0.5,
        "carbs_g": 44.0,
        "fat_g": 0.0,
        "fiber_g": 0.0,
    },
    {
        "keys": ("sua chua khong duong",),
        "display_name": "Sữa chua không đường",
        "base_portion": "1 hộp (100g)",
        "base_grams": 100.0,
        "calories": 65.0,
        "protein_g": 3.8,
        "carbs_g": 5.2,
        "fat_g": 3.0,
        "fiber_g": 0.0,
    },
    {
        "keys": ("sua chua co duong", "sua chua"),
        "display_name": "Sữa chua có đường",
        "base_portion": "1 hộp (100g)",
        "base_grams": 100.0,
        "calories": 95.0,
        "protein_g": 3.5,
        "carbs_g": 14.0,
        "fat_g": 2.6,
        "fiber_g": 0.0,
    },
    {
        "keys": ("sua tuoi khong duong",),
        "display_name": "Sữa tươi không đường",
        "base_portion": "1 hộp (180ml)",
        "base_ml": 180.0,
        "calories": 110.0,
        "protein_g": 5.8,
        "carbs_g": 8.6,
        "fat_g": 5.8,
        "fiber_g": 0.0,
    },
    {
        "keys": ("chuoi", "chuoi chin"),
        "display_name": "Chuối",
        "base_portion": "1 quả (~120g)",
        "base_grams": 120.0,
        "calories": 105.0,
        "protein_g": 1.3,
        "carbs_g": 27.0,
        "fat_g": 0.4,
        "fiber_g": 3.1,
    },
    {
        "keys": ("tao", "tao xanh", "tao do"),
        "display_name": "Táo",
        "base_portion": "1 quả (~180g)",
        "base_grams": 180.0,
        "calories": 95.0,
        "protein_g": 0.5,
        "carbs_g": 25.0,
        "fat_g": 0.3,
        "fiber_g": 4.4,
    },
    {
        "keys": ("oi",),
        "display_name": "Ổi",
        "base_portion": "1 quả (~150g)",
        "base_grams": 150.0,
        "calories": 70.0,
        "protein_g": 2.6,
        "carbs_g": 15.0,
        "fat_g": 1.0,
        "fiber_g": 5.4,
    },
)

_VN_EXACT_INDEX: dict[str, dict[str, Any]] = {}
_VN_TOKEN_INDEX: list[tuple[frozenset[str], int, dict[str, Any]]] = []
for _entry in _VN_NUTRITION_ENTRIES:
    for _key in _entry["keys"]:
        _VN_EXACT_INDEX[_key] = _entry
        _tokens = frozenset(_key.split())
        _VN_TOKEN_INDEX.append((_tokens, len(_tokens), _entry))
_VN_TOKEN_INDEX.sort(key=lambda item: item[1], reverse=True)

_COMPOSITE_FOOD_PREFIXES = frozenset({"banh", "keo", "sinh", "nuoc", "che", "mut", "kem", "tra"})


def _portion_scale(portion: str, entry: dict[str, Any]) -> float:
    norm = _normalize_vn_text(portion)
    if not norm:
        return 1.0

    factor = 1.0
    matched_explicit = False

    weight_match = _WEIGHT_VOL_RE.search(norm)
    if weight_match:
        amount = float(weight_match.group(1).replace(",", "."))
        unit = weight_match.group(2)
        if unit in ("kg", "g", "gram", "gr") and "base_grams" in entry:
            grams = amount * 1000.0 if unit == "kg" else amount
            factor = grams / float(entry["base_grams"])
            matched_explicit = True
        elif unit in ("ml", "l") and "base_ml" in entry:
            ml = amount * 1000.0 if unit == "l" else amount
            factor = ml / float(entry["base_ml"])
            matched_explicit = True

    if not matched_explicit:
        if re.search(r"\b1/2\b|\bnua\b", norm):
            factor = 0.5
            matched_explicit = True
        elif re.search(r"\b1/3\b", norm):
            factor = 1.0 / 3.0
            matched_explicit = True
        elif re.search(r"\b2/3\b", norm):
            factor = 2.0 / 3.0
            matched_explicit = True
        elif re.search(r"\b1/4\b", norm):
            factor = 0.25
            matched_explicit = True
        elif re.search(r"\b3/4\b", norm):
            factor = 0.75
            matched_explicit = True

    if not matched_explicit:
        count_match = _LEADING_COUNT_RE.match(norm)
        if count_match:
            amount = float(count_match.group(1).replace(",", "."))
            # Avoid misreading e.g. "100" without unit when base_portion is "100g"
            if not (
                amount >= 20
                and ("base_grams" in entry or "base_ml" in entry)
                and not re.search(r"\b(to|bat|chen|dia|ly|coc|hop|o|phan|suat|qua|trai|cu|lat|mieng|cai)\b", norm)
            ):
                factor = amount
                matched_explicit = True

    if not matched_explicit:
        if re.search(r"\b(nho|it|be|size s)\b", norm):
            factor = 0.75
        elif re.search(r"\b(lon|to|dac biet|nhieu|size l)\b", norm):
            factor = 1.3

    return max(0.1, min(10.0, factor))


def lookup_vn_nutrition(name: str, portion: str = "") -> dict[str, Any] | None:
    norm_name = _normalize_vn_text(name)
    if not norm_name:
        return None

    entry = _VN_EXACT_INDEX.get(norm_name)
    if entry is None:
        query_words = norm_name.split()
        query_set = set(query_words)
        for key_tokens, key_len, candidate in _VN_TOKEN_INDEX:
            if key_len == 1 and query_words and query_words[0] in _COMPOSITE_FOOD_PREFIXES:
                continue
            if key_tokens.issubset(query_set) and len(query_words) <= key_len + 2:
                entry = candidate
                break

    if entry is None:
        return None

    scale = _portion_scale(portion, entry)
    out_portion = (portion or "").strip() or entry["base_portion"]
    cal = round(float(entry["calories"]) * scale, 1)
    p = round(float(entry["protein_g"]) * scale, 1)
    c = round(float(entry["carbs_g"]) * scale, 1)
    f = round(float(entry["fat_g"]) * scale, 1)
    fib = round(float(entry["fiber_g"]) * scale, 1)
    return {
        "name": entry["display_name"],
        "portion": out_portion,
        "calories": cal,
        "kcal": cal,
        "protein_g": p,
        "carbs_g": c,
        "fat_g": f,
        "fiber_g": fib,
        "confidence": 0.9,
        "source": "tier0_vn_nutrition",
        "summary": f"{entry['display_name']} ({out_portion}): ~{cal} kcal (P:{p}g C:{c}g F:{f}g)",
    }


# ---------------------------------------------------------------------------
# Atomic Daily Quota Reservation (BEGIN IMMEDIATE)
# ---------------------------------------------------------------------------

async def reserve_user_quota(
    discord_id: str | int,
    kind: str = "text",
    limit: int | None = None,
    *,
    calendar_date: str | None = None,
    check_legacy_intake: bool = False,
) -> bool:
    if get_request_user_ai_config():
        return True
    if kind not in ("text", "vision"):
        raise ValueError(f"Unsupported quota kind: {kind}")
    if limit is None:
        env_key = "AI_VISION_DAILY_LIMIT" if kind == "vision" else "AI_TEXT_DAILY_LIMIT"
        default_limit = 30 if kind == "vision" else 50
        max_calls = _env_int(env_key, default_limit, minimum=1)
    else:
        max_calls = max(1, int(limit))

    col = "vision_calls" if kind == "vision" else "text_calls"
    day = calendar_date or local_now().date().isoformat()
    uid = str(discord_id)

    async with database.connection() as db:
        for attempt in range(2):
            try:
                await db.execute("BEGIN IMMEDIATE")
                if check_legacy_intake:
                    legacy_rows = await db.execute_fetchall(
                        "SELECT calls FROM intake_ai_usage WHERE discord_id=? AND calendar_date=?",
                        (uid, day),
                    )
                    if legacy_rows and int(legacy_rows[0]["calls"]) >= 30:
                        await db.rollback()
                        return False

                rows = await db.execute_fetchall(
                    f"SELECT {col} FROM ai_user_quota WHERE discord_id=? AND calendar_date=?",
                    (uid, day),
                )
                current = int(rows[0][0]) if rows else 0
                if current >= max_calls:
                    await db.rollback()
                    return False

                await db.execute(
                    f"INSERT INTO ai_user_quota(discord_id, calendar_date, {col}) VALUES(?, ?, 1) "
                    f"ON CONFLICT(discord_id, calendar_date) DO UPDATE SET {col} = {col} + 1",
                    (uid, day),
                )
                await db.commit()
                return True
            except sqlite3.OperationalError as exc:
                try:
                    await db.rollback()
                except sqlite3.Error:
                    pass
                if attempt == 0 and "no such table" in str(exc).lower():
                    await db.executescript(database.AI_SCHEMA)
                    await db.commit()
                    continue
                raise
            except Exception:
                try:
                    await db.rollback()
                except sqlite3.Error:
                    pass
                raise
    return False


# ---------------------------------------------------------------------------
# Tier 1: Multi-Provider Adapters & Routing
# ---------------------------------------------------------------------------

def _has_media_parts(items: list[dict[str, Any]]) -> bool:
    for item in items:
        if not isinstance(item, dict):
            continue
        if "inline_data" in item:
            return True
        parts = item.get("parts")
        if isinstance(parts, list) and _has_media_parts(parts):
            return True
        content = item.get("content")
        if isinstance(content, list):
            for chunk in content:
                if isinstance(chunk, dict) and chunk.get("type") in ("image_url", "input_image"):
                    return True
    return False


def _extract_message_text(item: dict[str, Any]) -> str:
    content = item.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(chunk.get("text", ""))
            for chunk in content
            if isinstance(chunk, dict) and chunk.get("text")
        )
    parts = item.get("parts")
    if isinstance(parts, list):
        return "\n".join(
            str(part.get("text", ""))
            for part in parts
            if isinstance(part, dict) and part.get("text")
        )
    return ""


def _to_openai_messages(messages: list[dict[str, Any]], system_prompt: str = "") -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if system_prompt:
        out.append({"role": "system", "content": system_prompt})
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role", "user")).lower()
        if role == "model":
            role = "assistant"
        elif role not in ("system", "user", "assistant"):
            role = "user"
        text_val = _extract_message_text(msg)
        if text_val:
            out.append({"role": role, "content": text_val})
    return out


def _to_gemini_contents(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role", "user")).lower()
        gemini_role = "model" if role in ("model", "assistant") else "user"
        if isinstance(msg.get("parts"), list):
            parts = msg["parts"]
        else:
            text_val = _extract_message_text(msg)
            parts = [{"text": text_val}] if text_val else []
        if parts:
            contents.append({"role": gemini_role, "parts": parts})
    return contents


def _parse_json_payload(raw_text: str) -> dict[str, Any]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = _FENCE_RE.sub("", cleaned).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object")
    return parsed


@asynccontextmanager
async def _default_session_scope(timeout_total: float):
    connector = aiohttp.TCPConnector(family=socket.AF_INET) if isinstance(aiohttp.ClientSession, type) else None
    session_kwargs: dict[str, Any] = {"timeout": aiohttp.ClientTimeout(total=timeout_total)}
    if connector is not None:
        session_kwargs.update(connector=connector, connector_owner=False)
    try:
        async with aiohttp.ClientSession(**session_kwargs) as client_session:
            yield client_session
    finally:
        if connector is not None:
            await connector.close()


async def _call_openai_provider(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, Any]],
    system_prompt: str,
    schema: dict[str, Any] | None,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
) -> Any:
    effective_system = system_prompt
    if schema is not None:
        schema_text = json.dumps(schema, ensure_ascii=False)
        effective_system = (
            f"{system_prompt}\n\nReturn strictly valid JSON matching this JSON schema:\n{schema_text}".strip()
        )
    payload: dict[str, Any] = {
        "model": provider.model,
        "messages": _to_openai_messages(messages, effective_system),
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if schema is not None:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json",
        **provider.extra_headers,
    }

    async with session.post(
        provider.base_url,
        headers=headers,
        json=payload,
        timeout=aiohttp.ClientTimeout(total=timeout_seconds),
    ) as response:
        status = response.status
        if status in (401, 403):
            raise _ProviderRetryableError(
                "API key chưa có quyền gọi AI. Chủ bot cần kiểm tra cấu hình.",
                code="auth",
                status=status,
                force_open=True,
            )
        if status == 429:
            raise _ProviderRetryableError(
                "AI đang giới hạn lượt truy cập. Hãy thử lại sau; chưa lưu dữ liệu.",
                code="rate_limit",
                status=429,
                force_open=True,
            )
        if status in (500, 502, 503, 504):
            raise _ProviderRetryableError(
                f"Model AI đang quá tải tạm thời (HTTP {status}).",
                code="server_error",
                status=status,
                force_open=True,
            )
        if status != 200:
            raise _ProviderRetryableError(
                f"AI chưa xử lý được yêu cầu (HTTP {status}).",
                code="http_error",
                status=status,
                force_open=False,
            )

        try:
            data = await response.json()
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty content")
            if schema is not None:
                return _parse_json_payload(content)
            return content
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise _ProviderRetryableError(
                "AI trả dữ liệu không đọc được. Chưa lưu dữ liệu; hãy thử lại.",
                code="malformed",
                force_open=False,
            ) from exc


async def _call_gemini_provider(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, Any]],
    system_prompt: str,
    schema: dict[str, Any] | None,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
    allow_submodel_fallback: bool,
) -> Any:
    gen_config: dict[str, Any] = {
        "temperature": temperature,
        "maxOutputTokens": max_tokens,
    }
    if schema is not None:
        gen_config["responseMimeType"] = "application/json"
        gen_config["responseJsonSchema"] = schema

    payload: dict[str, Any] = {
        "contents": _to_gemini_contents(messages),
        "generationConfig": gen_config,
    }
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    if allow_submodel_fallback and provider.fallback_models:
        candidates = [provider.model, *(m for m in provider.fallback_models if m != provider.model)]
    else:
        candidates = [provider.model]

    last_err: _ProviderRetryableError | None = None
    discovered_retry = False
    idx = 0
    base_models_url = (
        provider.base_url.rstrip("/")
        if provider.base_url
        else "https://generativelanguage.googleapis.com/v1beta/models"
    )
    while idx < len(candidates):
        current_model = candidates[idx]
        idx += 1
        try:
            async with session.post(
                f"{base_models_url}/{current_model}:generateContent",
                headers={"x-goog-api-key": provider.api_key},
                json=payload,
                timeout=aiohttp.ClientTimeout(total=timeout_seconds),
            ) as response:
                status = response.status
                if status in (401, 403):
                    raise _ProviderRetryableError(
                        "API key chưa có quyền gọi AI. Chủ bot cần kiểm tra cấu hình.",
                        code="auth",
                        status=status,
                        force_open=True,
                    )
                if status == 429:
                    last_err = _ProviderRetryableError(
                        "AI đang giới hạn lượt truy cập. Hãy thử lại sau; chưa lưu dữ liệu.",
                        code="rate_limit",
                        status=429,
                        force_open=True,
                    )
                    if idx < len(candidates):
                        continue
                    raise last_err
                if status in (500, 502, 503, 504):
                    last_err = _ProviderRetryableError(
                        f"Model AI {current_model} đang quá tải tạm thời (HTTP {status}).",
                        code="server_error",
                        status=status,
                        force_open=False,
                    )
                    if idx < len(candidates):
                        continue
                    raise last_err
                if status == 400 and schema is not None and "responseJsonSchema" in payload.get("generationConfig", {}):
                    # Some Gemini sub-models reject strict responseJsonSchema; retry cleanly with JSON mime only.
                    payload = dict(payload)
                    payload["generationConfig"] = {
                        k: v for k, v in payload["generationConfig"].items() if k != "responseJsonSchema"
                    }
                    candidates.insert(idx, current_model)
                    continue
                if status == 404:
                    last_err = _ProviderRetryableError(
                        f"Model AI {current_model} không còn khả dụng (HTTP 404).",
                        code="http_error",
                        status=404,
                        force_open=False,
                    )
                    if idx < len(candidates):
                        continue
                    if not discovered_retry:
                        discovered_retry = True
                        live = await discover_live_models(
                            session, kind="gemini", api_key=provider.api_key, provider_name="gemini"
                        )
                        for item in live[:3]:
                            if item["id"] not in candidates:
                                candidates.append(item["id"])
                        if idx < len(candidates):
                            continue
                    raise last_err
                if status != 200:
                    raise _ProviderRetryableError(
                        f"AI chưa xử lý được yêu cầu (HTTP {status}).",
                        code="http_error",
                        status=status,
                        force_open=False,
                    )

                try:
                    data = await response.json()
                    candidates_data = data.get("candidates") or []
                    if not candidates_data:
                        raise ValueError("Missing candidates")
                    candidate = candidates_data[0]
                    finish_reason = candidate.get("finishReason")
                    if finish_reason not in (None, "STOP"):
                        raise AIError(
                            "AI trả kết quả chưa đầy đủ. Hãy gửi nội dung ngắn hơn hoặc thử lại.",
                            code="incomplete",
                        )
                    parts = candidate["content"]["parts"]
                    raw_text = "\n".join(
                        p["text"] for p in parts if isinstance(p, dict) and p.get("text") and not p.get("thought")
                    ).strip()
                    if not raw_text:
                        raise ValueError("Empty response text")
                    if schema is not None:
                        return _parse_json_payload(raw_text)
                    return raw_text
                except AIError:
                    raise
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise _ProviderRetryableError(
                        "AI trả dữ liệu không đọc được. Chưa lưu dữ liệu; hãy thử lại.",
                        code="malformed",
                        force_open=False,
                    ) from exc
        except (asyncio.TimeoutError, aiohttp.ClientError) as exc:
            last_err = _ProviderRetryableError(
                f"Model AI {current_model} phản hồi quá chậm hoặc mất kết nối.",
                code="network",
                force_open=False,
            )
            if idx < len(candidates):
                continue
            raise last_err from exc

    raise last_err or _ProviderRetryableError("Không kết nối được AI.", code="provider_error", force_open=True)


async def _execute_user_byok_route(
    user_cfg: dict[str, str],
    *,
    messages: list[dict[str, Any]],
    system_prompt: str,
    schema: dict[str, Any] | None,
    has_media: bool,
    session: aiohttp.ClientSession | None,
    session_factory: Callable[[], Any] | None,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
) -> Any:
    from web.ai_assistant import (
        PROVIDER_DEFAULTS,
        _build_user_provider,
        _call_anthropic_provider,
        _detect_provider,
        _normalize_base_url,
    )

    api_key = user_cfg["api_key"]
    model_override = user_cfg.get("model", "")
    raw_base = user_cfg.get("base_url", "")
    req_provider = user_cfg.get("provider", "")
    try:
        clean_base = _normalize_base_url(raw_base) if raw_base else ""
        primary_name = _detect_provider(req_provider, api_key, clean_base)
        provider = _build_user_provider(primary_name, api_key, model_override, clean_base)
    except ValueError as exc:
        raise AIError(str(exc), code="invalid_config") from exc

    label = (PROVIDER_DEFAULTS.get(provider.name) or {}).get("label", "Custom API")
    vision_capable = provider.name in ("gemini", "vertex", "openai", "claude", "openrouter", "custom")
    if has_media and not vision_capable:
        raise AIError(
            f"API Key riêng của bạn ({label}) hiện chỉ hỗ trợ văn bản, chưa hỗ trợ đọc ảnh. "
            "Hãy dùng key hỗ trợ ảnh (Google Gemini, OpenAI, Claude) hoặc xóa key riêng trong Cài đặt để dùng bot mặc định.",
            code="no_vision_provider",
        )

    @asynccontextmanager
    async def _acquire_session():
        if session is not None:
            yield session
        elif session_factory is not None:
            async with session_factory() as custom_session:
                yield custom_session
        else:
            async with _default_session_scope(timeout_seconds + 15.0) as default_session:
                yield default_session

    async def _invoke(active_session: aiohttp.ClientSession, target: ProviderConfig) -> Any:
        if target.kind == "gemini":
            return await _call_gemini_provider(
                active_session,
                target,
                messages=messages,
                system_prompt=system_prompt,
                schema=schema,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout_seconds=timeout_seconds,
                allow_submodel_fallback=bool(target.fallback_models),
            )
        if target.kind == "anthropic":
            eff_system = system_prompt
            if schema is not None:
                eff_system = (
                    f"{system_prompt}\n\nReturn strictly valid JSON matching this JSON schema:\n"
                    f"{json.dumps(schema, ensure_ascii=False)}"
                ).strip()
            raw_text = await _call_anthropic_provider(
                active_session,
                target,
                messages=messages,
                system_prompt=eff_system,
                max_tokens=max_tokens,
                timeout_seconds=timeout_seconds,
            )
            return _parse_json_payload(raw_text) if schema is not None else raw_text
        return await _call_openai_provider(
            active_session,
            target,
            messages=messages,
            system_prompt=system_prompt,
            schema=schema,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )

    # Never forward a user's API key to a second vendor on auth failure.
    try:
        async with _acquire_session() as active_session:
            return await _invoke(active_session, provider)
    except AIError:
        raise
    except _ProviderRetryableError as exc:
        if exc.code == "auth" or exc.status in (401, 403):
            raise AIError(
                f"API Key riêng của bạn bị nhà cung cấp {label} từ chối (HTTP {exc.status or 401}). "
                "Hãy kiểm tra lại key trong Cài đặt.",
                code="auth",
                status=exc.status or 401,
            ) from exc
        if exc.code == "rate_limit" or exc.status == 429:
            raise AIError(
                f"Nhà cung cấp {label} báo giới hạn lượt gọi / hết hạn mức (HTTP 429) trực tiếp trên API Key của bạn "
                "(thường gặp ở gói miễn phí). Hệ thống không giới hạn hay lưu giữ key của bạn.",
                code="rate_limit",
                status=429,
            ) from exc
        if exc.code == "server_error" or (exc.status and exc.status >= 500):
            raise AIError(
                f"Máy chủ của nhà cung cấp {label} đang quá tải tạm thời (HTTP {exc.status or 503}). "
                "Đây là lỗi từ phía hãng cung cấp API, hãy thử lại sau ít phút.",
                code="server_error",
                status=exc.status or 503,
            ) from exc
        raise AIError(
            f"Nhà cung cấp {label} chưa xử lý được yêu cầu (HTTP {exc.status or 'lỗi'}): {exc}",
            code=exc.code,
            status=exc.status,
        ) from exc
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        raise AIError(
            f"Không kết nối được tới nhà cung cấp {label} hoặc đã hết thời gian chờ.",
            code="network",
        ) from exc


async def _execute_route(
    *,
    purpose: str,
    messages: list[dict[str, Any]],
    system_prompt: str,
    schema: dict[str, Any] | None,
    has_media: bool,
    session: aiohttp.ClientSession | None,
    session_factory: Callable[[], Any] | None,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
    gemini_model: str | None,
    gemini_fallbacks: tuple[str, ...] | None,
) -> Any:
    user_cfg = get_request_user_ai_config()
    if user_cfg:
        return await _execute_user_byok_route(
            user_cfg,
            messages=messages,
            system_prompt=system_prompt,
            schema=schema,
            has_media=has_media,
            session=session,
            session_factory=session_factory,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )

    providers = _load_provider_configs(
        purpose,
        gemini_model=gemini_model,
        gemini_fallbacks=gemini_fallbacks,
    )

    if has_media:
        eligible = [p for p in providers if p.supports_vision]
        if not eligible:
            raise AIError(
                "Chưa cấu hình GEMINI_API_KEY trên máy chủ; chưa thể đọc ảnh bằng AI. Không có dữ liệu giả được lưu.",
                code="no_vision_provider",
            )
    else:
        eligible = providers
        if not eligible:
            raise AIError(
                "Chưa cấu hình GEMINI_API_KEY / API key AI (AI_PROVIDERS) trên máy chủ; chưa thể gọi AI. Không có dữ liệu giả được lưu.",
                code="no_provider",
            )

    now = _monotonic()
    active = [p for p in eligible if not _is_circuit_open(p.name, now)]
    if not active:
        raise AIError(
            "Các AI provider đang tạm thời bị giới hạn. Vui lòng thử lại sau giây lát.",
            code="circuit_open",
        )

    @asynccontextmanager
    async def _acquire_session():
        if session is not None:
            yield session
        elif session_factory is not None:
            async with session_factory() as custom_session:
                yield custom_session
        else:
            async with _default_session_scope(timeout_seconds + 15.0) as default_session:
                yield default_session

    last_error: _ProviderRetryableError | None = None
    saw_rate_limit = False

    async with _acquire_session() as active_session:
        for idx, provider in enumerate(active):
            sem = _get_semaphore(provider.name, provider.max_concurrency)
            has_more_providers = idx + 1 < len(active)
            try:
                async with sem:
                    if provider.kind == "openai":
                        result = await _call_openai_provider(
                            active_session,
                            provider,
                            messages=messages,
                            system_prompt=system_prompt,
                            schema=schema,
                            temperature=temperature,
                            max_tokens=max_tokens,
                            timeout_seconds=timeout_seconds,
                        )
                    else:
                        allow_submodel = bool(provider.fallback_models) and (
                            has_media or gemini_fallbacks is not None or not has_more_providers
                        )
                        result = await _call_gemini_provider(
                            active_session,
                            provider,
                            messages=messages,
                            system_prompt=system_prompt,
                            schema=schema,
                            temperature=temperature,
                            max_tokens=max_tokens,
                            timeout_seconds=timeout_seconds,
                            allow_submodel_fallback=allow_submodel,
                        )
                _record_success(provider.name)
                return result
            except AIError:
                raise
            except _ProviderRetryableError as exc:
                if exc.status == 429:
                    saw_rate_limit = True
                _record_failure(provider.name, _monotonic(), force_open=exc.force_open)
                last_error = exc
                logger.warning("AI provider %s failed (%s, status=%s); trying fallback", provider.name, exc.code, exc.status)
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                _record_failure(provider.name, _monotonic(), force_open=True)
                last_error = _ProviderRetryableError(
                    "Không kết nối được AI hoặc đã hết thời gian chờ. Chưa lưu dữ liệu.",
                    code="network",
                    force_open=True,
                )
                logger.warning("AI provider %s network/timeout error: %s", provider.name, exc)

    if saw_rate_limit:
        raise AIError(
            "AI đang giới hạn lượt truy cập. Hãy thử lại sau; chưa lưu dữ liệu.",
            code="rate_limit",
            status=429,
        )
    if last_error is not None:
        raise AIError(str(last_error), code=last_error.code, status=last_error.status)
    raise AIError("Không kết nối được dịch vụ AI. Hãy thử lại sau.")


async def complete_text(
    messages: list[dict[str, Any]],
    mode: str = "ask",
    user_id: str | int | None = None,
    *,
    system_prompt: str = "",
    session: aiohttp.ClientSession | None = None,
    session_factory: Callable[[], Any] | None = None,
    cache_key: str | None = None,
    cache_ttl: int = 0,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    timeout_seconds: float = 45.0,
    gemini_model: str | None = None,
    gemini_fallbacks: tuple[str, ...] | None = None,
) -> str:
    del mode, user_id
    if cache_key and cache_ttl > 0:
        cached = await get_cached_response(cache_key)
        if cached is not None:
            return cached

    has_media = _has_media_parts(messages)
    answer = await _execute_route(
        purpose="text",
        messages=messages,
        system_prompt=system_prompt,
        schema=None,
        has_media=has_media,
        session=session,
        session_factory=session_factory,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
        gemini_model=gemini_model,
        gemini_fallbacks=gemini_fallbacks,
    )
    if cache_key and cache_ttl > 0 and isinstance(answer, str) and answer.strip():
        await set_cached_response(cache_key, answer, cache_ttl)
    return answer


async def complete_json(
    instruction: str,
    parts: list[dict[str, Any]],
    schema: dict[str, Any],
    user_id: str | int | None = None,
    *,
    session: aiohttp.ClientSession | None = None,
    session_factory: Callable[[], Any] | None = None,
    cache_key: str | None = None,
    cache_ttl: int = 0,
    temperature: float = 0.1,
    max_tokens: int = 8192,
    timeout_seconds: float = 25.0,
    gemini_model: str | None = None,
    gemini_fallbacks: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    del user_id
    if cache_key and cache_ttl > 0:
        cached = await get_cached_response(cache_key)
        if cached is not None:
            try:
                parsed = json.loads(cached)
                if isinstance(parsed, dict):
                    return parsed
            except (ValueError, TypeError):
                pass

    has_media = _has_media_parts(parts)
    messages = [{"role": "user", "parts": parts}]
    parsed = await _execute_route(
        purpose="json",
        messages=messages,
        system_prompt=instruction,
        schema=schema,
        has_media=has_media,
        session=session,
        session_factory=session_factory,
        temperature=temperature,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
        gemini_model=gemini_model,
        gemini_fallbacks=gemini_fallbacks,
    )
    if cache_key and cache_ttl > 0 and isinstance(parsed, dict):
        await set_cached_response(cache_key, json.dumps(parsed, ensure_ascii=False), cache_ttl)
    return parsed
