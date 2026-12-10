import asyncio
import json
import logging
import random
import time
from urllib.parse import quote, quote_plus
import aiohttp

logger = logging.getLogger(__name__)

BASE_URL = "https://in.pinterest.com"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36 Edg/139.0.0.0"
)

async def fetch_pinterest_pins(query: str, page_size: int = 30) -> list[dict]:
    clean_query = query.strip()
    if not clean_query:
        return []

    source_url = f"/search/pins/?q={quote(clean_query)}&rs=typed"
    headers = {
        'Host': 'in.pinterest.com',
        'Sec-Ch-Ua-Platform': '"Windows"',
        'Sec-Ch-Ua': '"Chromium";v="137", "Not/A)Brand";v="24"',
        'Sec-Ch-Ua-Model': '""',
        'Sec-Ch-Ua-Mobile': '?0',
        'X-Requested-With': 'XMLHttpRequest',
        'Accept': 'application/json, text/javascript, */*, q=0.01',
        'X-Pinterest-Source-Url': source_url,
        'X-Pinterest-Appstate': 'active',
        'Accept-Language': 'en-US,en;q=0.9',
        'Screen-Dpr': '1',
        'X-Pinterest-Pws-Handler': 'www/search/[scope].js',
        'User-Agent': USER_AGENT,
        'Sec-Ch-Ua-Platform-Version': '""',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Dest': 'empty',
        'Referer': f'{BASE_URL}/',
        'Priority': 'u=1, i',
    }

    payload = {
        "options": {
            "applied_unified_filters": None,
            "appliedProductFilters": "---",
            "article": None,
            "auto_correction_disabled": False,
            "corpus": None,
            "customized_rerank_type": None,
            "domains": None,
            "filters": None,
            "journey_depth": None,
            "page_size": str(page_size),
            "price_max": None,
            "price_min": None,
            "query_pin_sigs": None,
            "query": clean_query,
            "redux_normalize_feed": True,
            "request_params": None,
            "rs": "typed",
            "scope": "pins",
            "selected_one_bar_modules": None,
            "source_id": None,
            "source_module_id": None,
            "seoDrawerEnabled": False,
            "source_url": quote_plus(source_url),
            "top_pin_id": None,
            "top_pin_ids": None
        },
        "context": {}
    }

    encoded = quote_plus(json.dumps(payload, separators=(',', ':')))
    time_epoch = int(time.time() * 1000)
    api_url = (
        f"{BASE_URL}/resource/BaseSearchResource/get/"
        f"?source_url={quote_plus(source_url)}&data={encoded}&_={time_epoch}"
    )

    try:
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            async with session.get(f"{BASE_URL}{source_url}"):
                pass

            async with session.get(api_url) as resp:
                if resp.status != 200:
                    logger.warning("Pinterest search returned status %s", resp.status)
                    return []
                data = await resp.json()

        results = data.get("resource_response", {}).get("data", {}).get("results", [])
        pins = []
        for item in results:
            if not isinstance(item, dict):
                continue
            imgs = item.get("images") or {}
            img_data = imgs.get("orig") or imgs.get("736x") or imgs.get("474x")
            if not img_data or not img_data.get("url"):
                continue

            pin_id = item.get("id")
            pins.append({
                "url": img_data["url"],
                "width": img_data.get("width"),
                "height": img_data.get("height"),
                "title": item.get("title") or item.get("grid_title") or clean_query,
                "pin_url": f"https://www.pinterest.com/pin/{pin_id}/" if pin_id else None
            })
        return pins
    except Exception as exc:
        logger.exception("Error searching Pinterest for %s: %s", clean_query, exc)
        return []
