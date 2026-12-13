"""Personal BYOK (Bring Your Own Key) AI Assistant web endpoints.

Strictly uses the API key provided by the end-user in each request.
Auto-detects provider from key prefix (Gemini, Claude, OpenAI, Groq,
OpenRouter, xAI, DeepSeek), supports any OpenAI-compatible custom Base URL,
self-heals on HTTP 404 via /models discovery, and returns real token usage
plus provider rate-limit headers when present.
"""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import aiohttp
from aiohttp import web

from utils.ai_router import (
    AIError,
    ProviderConfig,
    _ProviderRetryableError,
    discover_live_models,
)

logger = logging.getLogger(__name__)

_MODEL_RE = re.compile(r"^[a-zA-Z0-9._:/-]{1,120}$")

PROVIDER_DEFAULTS: dict[str, dict[str, Any]] = {
    "gemini": {
        "kind": "gemini",
        "label": "Google Gemini",
        "model": "gemini-flash-lite-latest",
        "fallbacks": ("gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-flash-latest"),
        "base_url": "",
    },
    "vertex": {
        "kind": "gemini",
        "label": "Google Vertex AI (Gemini)",
        "model": "gemini-2.5-flash",
        "fallbacks": ("gemini-2.5-flash-lite", "gemini-3-flash-preview", "gemini-2.0-flash"),
        "base_url": "https://aiplatform.googleapis.com/v1/publishers/google/models",
    },
    "claude": {
        "kind": "anthropic",
        "label": "Anthropic Claude",
        "model": "claude-3-5-sonnet-latest",
        "fallbacks": ("claude-3-5-haiku-latest",),
        "base_url": "https://api.anthropic.com/v1/messages",
    },
    "openai": {
        "kind": "openai",
        "label": "OpenAI",
        "model": "gpt-4o-mini",
        "fallbacks": ("gpt-4.1-mini",),
        "base_url": "https://api.openai.com/v1/chat/completions",
    },
    "groq": {
        "kind": "openai",
        "label": "Groq",
        "model": "llama-3.3-70b-versatile",
        "fallbacks": (),
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
    },
    "openrouter": {
        "kind": "openai",
        "label": "OpenRouter",
        "model": "meta-llama/llama-3.3-70b-instruct:free",
        "fallbacks": (),
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
        "extra_headers": {
            "HTTP-Referer": "https://xyallia.local",
            "X-Title": "Xyallia Personal AI",
        },
    },
    "xai": {
        "kind": "openai",
        "label": "xAI Grok",
        "model": "grok-2-latest",
        "fallbacks": (),
        "base_url": "https://api.x.ai/v1/chat/completions",
    },
    "deepseek": {
        "kind": "openai",
        "label": "DeepSeek",
        "model": "deepseek-chat",
        "fallbacks": (),
        "base_url": "https://api.deepseek.com/v1/chat/completions",
    },
}

DEFAULT_SYSTEM_PROMPT = (
    "Bạn là trợ lý AI cá nhân thông minh, thân thiện và súc tích. "
    "Trả lời cùng ngôn ngữ với người dùng (mặc định tiếng Việt), đi thẳng vào trọng tâm, "
    "hỗ trợ học tập, lập kế hoạch, giải thích kiến thức và viết code rõ ràng."
)


def _normalize_base_url(raw: str) -> str:
    url = (raw or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Base URL phải bắt đầu bằng https:// hoặc http:// hợp lệ.")
    clean = url.rstrip("/")
    if not clean.endswith("/chat/completions") and not clean.endswith("/messages"):
        clean = clean + "/chat/completions"
    return clean


def _detect_provider(requested: str, api_key: str, base_url: str = "") -> str:
    if base_url:
        return "custom"
    req = (requested or "").strip().lower()
    if req in PROVIDER_DEFAULTS:
        return req
    if api_key.startswith("AIza") or api_key.startswith("AQ."):
        return "gemini"
    if api_key.startswith("sk-ant-"):
        return "claude"
    if api_key.startswith("gsk_"):
        return "groq"
    if api_key.startswith("sk-or-"):
        return "openrouter"
    if api_key.startswith("xai-"):
        return "xai"
    return "openai"


def _build_user_provider(
    provider_name: str,
    api_key: str,
    model_override: str = "",
    base_url_override: str = "",
) -> ProviderConfig:
    if provider_name == "custom":
        clean_url = _normalize_base_url(base_url_override)
        model = (model_override or "").strip() or "gpt-4o-mini"
        if not _MODEL_RE.fullmatch(model):
            raise ValueError("Tên model không hợp lệ.")
        return ProviderConfig(
            name="custom",
            kind="openai",
            api_key=api_key,
            model=model,
            base_url=clean_url,
            max_concurrency=2,
        )

    spec = PROVIDER_DEFAULTS[provider_name]
    model = (model_override or "").strip() or spec["model"]
    if not _MODEL_RE.fullmatch(model):
        raise ValueError("Tên model không hợp lệ.")
    return ProviderConfig(
        name=provider_name,
        kind=spec["kind"],
        api_key=api_key,
        model=model,
        fallback_models=spec["fallbacks"] if not model_override.strip() else (),
        base_url=spec["base_url"],
        supports_vision=provider_name == "gemini",
        max_concurrency=2,
        extra_headers=dict(spec.get("extra_headers") or {}),
    )


def _sanitize_messages(raw_messages: Any) -> list[dict[str, str]]:
    if not isinstance(raw_messages, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in raw_messages[-20:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role not in ("user", "assistant"):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        cleaned.append({"role": role, "content": content[:8000]})
    return cleaned


def _extract_rate_limit(headers: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    rem = (
        headers.get("x-ratelimit-remaining-requests")
        or headers.get("anthropic-ratelimit-requests-remaining")
    )
    lim = (
        headers.get("x-ratelimit-limit-requests")
        or headers.get("anthropic-ratelimit-requests-limit")
    )
    if rem is not None:
        try:
            out["remainingRequests"] = int(rem)
        except ValueError:
            pass
    if lim is not None:
        try:
            out["limitRequests"] = int(lim)
        except ValueError:
            pass
    return out


async def _call_anthropic_provider(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, str]],
    system_prompt: str,
    max_tokens: int,
    timeout_seconds: float,
) -> str:
    text, _, _, _ = await _call_anthropic_detailed(
        session,
        provider,
        messages=messages,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )
    return text


async def _call_anthropic_detailed(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, str]],
    system_prompt: str,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str, dict[str, int], dict[str, Any]]:
    candidates = [provider.model, *(m for m in provider.fallback_models if m != provider.model)]
    discovered = False
    last_err: Exception | None = None
    idx = 0
    while idx < len(candidates):
        current_model = candidates[idx]
        idx += 1
        payload: dict[str, Any] = {
            "model": current_model,
            "max_tokens": max_tokens,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        }
        if system_prompt:
            payload["system"] = system_prompt
        headers = {
            "x-api-key": provider.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with session.post(
            provider.base_url,
            headers=headers,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=timeout_seconds),
        ) as resp:
            status = resp.status
            if status in (401, 403):
                raise _ProviderRetryableError("Auth failed", code="auth", status=status, force_open=True)
            if status == 429:
                last_err = _ProviderRetryableError("Rate limit", code="rate_limit", status=429, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status in (500, 502, 503, 504):
                last_err = _ProviderRetryableError(f"HTTP {status}", code="server_error", status=status, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status == 404:
                last_err = _ProviderRetryableError(f"Model {current_model} không khả dụng (404).", code="http_error", status=404)
                if idx < len(candidates):
                    continue
                if not discovered:
                    discovered = True
                    live = await discover_live_models(
                        session, kind="anthropic", api_key=provider.api_key, provider_name="claude"
                    )
                    for item in live[:3]:
                        if item["id"] not in candidates:
                            candidates.append(item["id"])
                    if idx < len(candidates):
                        continue
                raise last_err
            if status != 200:
                raise _ProviderRetryableError(f"Claude trả về lỗi HTTP {status}.", code="http_error", status=status)
            data = await resp.json()
            blocks = data.get("content") or []
            text = "\n".join(
                str(b.get("text") or "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
            ).strip()
            if not text:
                raise _ProviderRetryableError("Phản hồi rỗng từ Claude.", code="malformed")
            raw_usage = data.get("usage") or {}
            p_tok = int(raw_usage.get("input_tokens") or 0)
            c_tok = int(raw_usage.get("output_tokens") or 0)
            usage = {"promptTokens": p_tok, "completionTokens": c_tok, "totalTokens": p_tok + c_tok}
            return text, current_model, usage, _extract_rate_limit(resp.headers)
    raise last_err or _ProviderRetryableError("Không kết nối được Claude.", code="provider_error")


async def _call_gemini_detailed(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, str]],
    system_prompt: str,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str, dict[str, int], dict[str, Any]]:
    contents = [
        {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
        for m in messages
    ]
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": 0.65, "maxOutputTokens": max_tokens},
    }
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    candidates = [provider.model, *(m for m in provider.fallback_models if m != provider.model)]
    discovered = False
    last_err: Exception | None = None
    idx = 0
    base_models_url = (
        provider.base_url.rstrip("/")
        if provider.base_url
        else "https://generativelanguage.googleapis.com/v1beta/models"
    )
    while idx < len(candidates):
        current_model = candidates[idx]
        idx += 1
        async with session.post(
            f"{base_models_url}/{current_model}:generateContent",
            headers={"x-goog-api-key": provider.api_key},
            json=payload,
            timeout=aiohttp.ClientTimeout(total=timeout_seconds),
        ) as resp:
            status = resp.status
            if status in (401, 403):
                raise _ProviderRetryableError("Auth failed", code="auth", status=status, force_open=True)
            if status == 429:
                last_err = _ProviderRetryableError("Rate limit", code="rate_limit", status=429, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status in (500, 502, 503, 504):
                last_err = _ProviderRetryableError(f"HTTP {status}", code="server_error", status=status, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status == 404:
                last_err = _ProviderRetryableError(f"Model {current_model} không khả dụng (404).", code="http_error", status=404)
                if idx < len(candidates):
                    continue
                if not discovered:
                    discovered = True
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
                raise _ProviderRetryableError(f"Gemini trả về lỗi HTTP {status}.", code="http_error", status=status)
            data = await resp.json()
            cands = data.get("candidates") or []
            if not cands:
                raise _ProviderRetryableError("Phản hồi rỗng từ Gemini.", code="malformed")
            parts = (cands[0].get("content") or {}).get("parts") or []
            text = "\n".join(
                str(p.get("text") or "") for p in parts if isinstance(p, dict) and p.get("text") and not p.get("thought")
            ).strip()
            if not text:
                raise _ProviderRetryableError("Phản hồi rỗng từ Gemini.", code="malformed")
            meta = data.get("usageMetadata") or {}
            p_tok = int(meta.get("promptTokenCount") or 0)
            c_tok = int(meta.get("candidatesTokenCount") or 0)
            t_tok = int(meta.get("totalTokenCount") or (p_tok + c_tok))
            usage = {"promptTokens": p_tok, "completionTokens": c_tok, "totalTokens": t_tok}
            return text, current_model, usage, _extract_rate_limit(resp.headers)
    raise last_err or _ProviderRetryableError("Không kết nối được Gemini.", code="provider_error")


async def _call_openai_detailed(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    *,
    messages: list[dict[str, str]],
    system_prompt: str,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str, dict[str, int], dict[str, Any]]:
    oai_msgs: list[dict[str, str]] = []
    if system_prompt:
        oai_msgs.append({"role": "system", "content": system_prompt})
    oai_msgs.extend(messages)

    candidates = [provider.model, *(m for m in provider.fallback_models if m != provider.model)]
    discovered = False
    last_err: Exception | None = None
    idx = 0
    while idx < len(candidates):
        current_model = candidates[idx]
        idx += 1
        payload = {
            "model": current_model,
            "messages": oai_msgs,
            "temperature": 0.65,
            "max_tokens": max_tokens,
        }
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
        ) as resp:
            status = resp.status
            if status in (401, 403):
                raise _ProviderRetryableError("Auth failed", code="auth", status=status, force_open=True)
            if status == 429:
                last_err = _ProviderRetryableError("Rate limit", code="rate_limit", status=429, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status in (500, 502, 503, 504):
                last_err = _ProviderRetryableError(f"HTTP {status}", code="server_error", status=status, force_open=True)
                if idx < len(candidates):
                    continue
                raise last_err
            if status == 404:
                last_err = _ProviderRetryableError(f"Model {current_model} không khả dụng (404).", code="http_error", status=404)
                if idx < len(candidates):
                    continue
                if not discovered:
                    discovered = True
                    live = await discover_live_models(
                        session,
                        kind="openai",
                        api_key=provider.api_key,
                        provider_name=provider.name,
                        base_url=provider.base_url,
                        extra_headers=provider.extra_headers,
                    )
                    for item in live[:3]:
                        if item["id"] not in candidates:
                            candidates.append(item["id"])
                    if idx < len(candidates):
                        continue
                raise last_err
            if status != 200:
                raise _ProviderRetryableError(f"AI trả về lỗi HTTP {status}.", code="http_error", status=status)
            data = await resp.json()
            content = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            if not content:
                raise _ProviderRetryableError("Phản hồi rỗng từ AI.", code="malformed")
            raw_usage = data.get("usage") or {}
            p_tok = int(raw_usage.get("prompt_tokens") or 0)
            c_tok = int(raw_usage.get("completion_tokens") or 0)
            t_tok = int(raw_usage.get("total_tokens") or (p_tok + c_tok))
            usage = {"promptTokens": p_tok, "completionTokens": c_tok, "totalTokens": t_tok}
            return content, current_model, usage, _extract_rate_limit(resp.headers)
    raise last_err or _ProviderRetryableError("Không kết nối được AI.", code="provider_error")


async def _run_single_provider_detailed(
    session: aiohttp.ClientSession,
    provider: ProviderConfig,
    messages: list[dict[str, str]],
    *,
    system_prompt: str,
    max_tokens: int,
    timeout_seconds: float,
) -> tuple[str, str, dict[str, int], dict[str, Any]]:
    if provider.kind == "gemini":
        return await _call_gemini_detailed(
            session,
            provider,
            messages=messages,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )
    if provider.kind == "anthropic":
        return await _call_anthropic_detailed(
            session,
            provider,
            messages=messages,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )
    return await _call_openai_detailed(
        session,
        provider,
        messages=messages,
        system_prompt=system_prompt,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
    )


async def _run_user_completion(
    requested_provider: str,
    api_key: str,
    messages: list[dict[str, str]],
    *,
    model_override: str = "",
    base_url_override: str = "",
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
    max_tokens: int = 1200,
    timeout_seconds: float = 55.0,
) -> tuple[str, str, str, dict[str, int], dict[str, Any]]:
    clean_base = _normalize_base_url(base_url_override) if base_url_override.strip() else ""
    primary_name = _detect_provider(requested_provider, api_key, clean_base)
    primary = _build_user_provider(primary_name, api_key, model_override, clean_base)

    # Strictly send the user's API key only to the single selected/detected provider.
    async with aiohttp.ClientSession() as session:
        reply, used_model, usage, rate_limit = await _run_single_provider_detailed(
            session,
            primary,
            messages,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )
        return reply, primary.name, used_model, usage, rate_limit


def _friendly_error(exc: Exception, provider_name: str = "") -> tuple[int, str]:
    label = (PROVIDER_DEFAULTS.get(provider_name) or {}).get("label", "nhà cung cấp AI")
    if isinstance(exc, (_ProviderRetryableError, AIError)):
        code = getattr(exc, "code", "")
        status = getattr(exc, "status", None)
        if code == "auth" or status in (401, 403):
            return (
                401,
                f"API Key của bạn bị {label} từ chối (HTTP {status or 401}). "
                "Hãy kiểm tra lại key, hoặc nếu dùng hãng khác/proxy thì điền thêm Base URL ở Tùy chọn nâng cao.",
            )
        if code == "rate_limit" or status == 429:
            return (
                429,
                f"{label} báo giới hạn lượt gọi / hết hạn mức (HTTP 429) trực tiếp trên API Key của bạn "
                "(hay gặp ở gói miễn phí). Hệ thống không giới hạn hay lưu giữ key của bạn.",
            )
        if code == "server_error" or (status and status >= 500):
            return (
                502,
                f"Máy chủ của {label} đang quá tải tạm thời (HTTP {status or 503}). "
                "Đây là lỗi từ phía hãng cung cấp API, hãy thử lại sau ít phút.",
            )
        return 502, str(exc) or f"Không gọi được {label} với API Key này."
    if isinstance(exc, ValueError):
        return 400, str(exc)
    return 502, f"Không thể kết nối tới {label}. Hãy kiểm tra mạng hoặc API Key."


def _demo_daily_limit() -> int:
    try:
        val = int(os.getenv("DEMO_AI_DAILY_LIMIT") or "15")
    except ValueError:
        val = 15
    return max(1, min(200, val))


def _demo_today_str() -> str:
    return datetime.now(timezone(timedelta(hours=7))).date().isoformat()


_DEMO_QUOTA_USAGE: dict[str, tuple[str, int]] = {}


def _get_demo_quota(uid: Any) -> tuple[int, int, int]:
    limit = _demo_daily_limit()
    today = _demo_today_str()
    key = str(uid)
    rec = _DEMO_QUOTA_USAGE.get(key)
    used = rec[1] if rec and rec[0] == today else 0
    remaining = max(0, limit - used)
    return used, remaining, limit


def _consume_demo_quota(uid: Any) -> tuple[int, int]:
    limit = _demo_daily_limit()
    today = _demo_today_str()
    key = str(uid)
    rec = _DEMO_QUOTA_USAGE.get(key)
    used = (rec[1] if rec and rec[0] == today else 0) + 1
    _DEMO_QUOTA_USAGE[key] = (today, used)
    return max(0, limit - used), limit


def _demo_provider_candidates() -> list[tuple[str, str, str]]:
    candidates: list[tuple[str, str, str]] = []
    demo_primary = (os.getenv("DEMO_AI_API_KEY") or "").strip()
    demo_model = (os.getenv("DEMO_AI_MODEL") or "").strip()
    if demo_primary:
        candidates.append((_detect_provider("", demo_primary), demo_primary, demo_model))
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if gemini_key and gemini_key != demo_primary:
        candidates.append(("gemini", gemini_key, demo_model or "gemini-flash-lite-latest"))
    groq_key = (os.getenv("DEMO_GROQ_API_KEY") or os.getenv("GROQ_API_KEY") or "").strip()
    if groq_key and groq_key != demo_primary:
        candidates.append(("groq", groq_key, ""))
    openrouter_key = (os.getenv("DEMO_OPENROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEY") or "").strip()
    if openrouter_key and openrouter_key != demo_primary:
        candidates.append(("openrouter", openrouter_key, ""))
    return candidates


def install(app: web.Application, owner: Any) -> None:
    async def api_ai_demo_status(request: web.Request) -> web.Response:
        uid = owner._request_user(request)
        if not uid:
            return web.json_response({"error": "Chưa đăng nhập phiên web."}, status=401)
        candidates = _demo_provider_candidates()
        _, remaining, limit = _get_demo_quota(uid)
        return web.json_response(
            {
                "available": bool(candidates),
                "remaining": remaining if candidates else 0,
                "limit": limit,
            }
        )

    async def api_ai_chat(request: web.Request) -> web.Response:
        uid = owner._request_user(request)
        if not uid:
            return web.json_response({"error": "Chưa đăng nhập phiên web."}, status=401)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Dữ liệu gửi lên không hợp lệ."}, status=400)

        api_key = str(body.get("apiKey") or "").strip()
        if len(api_key) > 300:
            return web.json_response({"error": "API Key quá dài hoặc không hợp lệ."}, status=400)

        messages = _sanitize_messages(body.get("messages"))
        if not messages or messages[-1]["role"] != "user":
            return web.json_response({"error": "Hãy nhập nội dung tin nhắn."}, status=400)

        if not api_key:
            candidates = _demo_provider_candidates()
            if not candidates:
                return web.json_response(
                    {"error": "Bạn chưa nhập API Key cá nhân. Hãy mở Cài đặt để nhập key của riêng bạn."},
                    status=400,
                )
            _, remaining, limit = _get_demo_quota(uid)
            if remaining <= 0:
                return web.json_response(
                    {
                        "error": f"Bạn đã dùng hết {limit} lượt AI Demo miễn phí hôm nay. Hãy dán API Key cá nhân trong Cài đặt để dùng tiếp không giới hạn.",
                        "demoExhausted": True,
                        "demoRemaining": 0,
                        "demoLimit": limit,
                    },
                    status=429,
                )

            last_exc: Exception | None = None
            last_provider = candidates[0][0]
            for prov_name, prov_key, prov_model in candidates:
                last_provider = prov_name
                try:
                    reply, used_provider, used_model, usage, rate_limit = await _run_user_completion(
                        prov_name,
                        prov_key,
                        messages,
                        model_override=prov_model,
                        timeout_seconds=55.0,
                    )
                    new_remaining, limit = _consume_demo_quota(uid)
                    return web.json_response(
                        {
                            "reply": reply,
                            "provider": used_provider,
                            "model": used_model,
                            "usage": usage,
                            "rateLimit": rate_limit,
                            "demoMode": True,
                            "demoRemaining": new_remaining,
                            "demoLimit": limit,
                        }
                    )
                except Exception as exc:
                    last_exc = exc
                    logger.info("Demo AI chat fallback (%s failed): %s", prov_name, exc)
                    continue

            status, msg = _friendly_error(last_exc or RuntimeError("Demo AI unavailable"), last_provider)
            return web.json_response({"error": msg, "demoMode": True}, status=status)

        detected = _detect_provider(str(body.get("provider") or ""), api_key, str(body.get("baseUrl") or "").strip())
        try:
            reply, used_provider, used_model, usage, rate_limit = await _run_user_completion(
                str(body.get("provider") or ""),
                api_key,
                messages,
                model_override=str(body.get("model") or ""),
                base_url_override=str(body.get("baseUrl") or ""),
            )
            return web.json_response(
                {
                    "reply": reply,
                    "provider": used_provider,
                    "model": used_model,
                    "usage": usage,
                    "rateLimit": rate_limit,
                }
            )
        except Exception as exc:
            status, msg = _friendly_error(exc, detected)
            logger.info("Personal AI chat failed (%s): %s", detected, status)
            return web.json_response({"error": msg}, status=status)

    async def api_ai_test(request: web.Request) -> web.Response:
        if not owner._request_user(request):
            return web.json_response({"error": "Chưa đăng nhập phiên web."}, status=401)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Dữ liệu gửi lên không hợp lệ."}, status=400)

        api_key = str(body.get("apiKey") or "").strip()
        if not api_key:
            return web.json_response({"error": "Vui lòng nhập API Key trước khi kiểm tra."}, status=400)

        detected = _detect_provider(str(body.get("provider") or ""), api_key, str(body.get("baseUrl") or "").strip())
        try:
            _, used_provider, used_model, _, _ = await _run_user_completion(
                str(body.get("provider") or ""),
                api_key,
                [{"role": "user", "content": "Trả lời ngắn gọn: OK"}],
                model_override=str(body.get("model") or ""),
                base_url_override=str(body.get("baseUrl") or ""),
                system_prompt="Trả lời ngắn gọn: OK",
                max_tokens=256,
                timeout_seconds=35.0,
            )
            return web.json_response({"ok": True, "provider": used_provider, "model": used_model})
        except Exception as exc:
            status, msg = _friendly_error(exc, detected)
            return web.json_response({"ok": False, "error": msg}, status=status)

    async def api_ai_models(request: web.Request) -> web.Response:
        if not owner._request_user(request):
            return web.json_response({"error": "Chưa đăng nhập phiên web."}, status=401)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "Dữ liệu gửi lên không hợp lệ."}, status=400)

        api_key = str(body.get("apiKey") or "").strip()
        if not api_key:
            return web.json_response({"error": "Chưa có API Key."}, status=400)

        raw_base = str(body.get("baseUrl") or "").strip()
        try:
            clean_base = _normalize_base_url(raw_base) if raw_base else ""
            provider_name = _detect_provider(str(body.get("provider") or ""), api_key, clean_base)
            provider = _build_user_provider(provider_name, api_key, "", clean_base)
        except ValueError as exc:
            return web.json_response({"error": str(exc)}, status=400)

        async with aiohttp.ClientSession() as session:
            models = await discover_live_models(
                session,
                kind=provider.kind,
                api_key=provider.api_key,
                provider_name=provider.name,
                base_url=provider.base_url,
                extra_headers=provider.extra_headers,
            )

        return web.json_response(
            {
                "provider": provider.name,
                "label": (PROVIDER_DEFAULTS.get(provider.name) or {}).get("label", "Custom API"),
                "models": models,
            }
        )

    app.router.add_get("/api/ai/demo-status", api_ai_demo_status)
    app.router.add_post("/api/ai/chat", api_ai_chat)
    app.router.add_post("/api/ai/test", api_ai_test)
    app.router.add_post("/api/ai/models", api_ai_models)
