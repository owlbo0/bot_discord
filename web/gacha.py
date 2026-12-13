"""Gacha Food & Gym Blind Box + CS2 Crate API."""
from __future__ import annotations

import json
from pathlib import Path
import random
import re
import time
from typing import Any

import aiohttp
from aiohttp import web

from db.database import connection
from utils.ai_router import complete_json

WEB_DIR = Path(__file__).resolve().parent

CDN_JSDELIVR_BASE = "https://cdn.jsdelivr.net/gh/hasaneyldrm/exercises-dataset@main/"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/hasaneyldrm/exercises-dataset/main/"

RARITY_META: list[dict[str, Any]] = [
    {"id": 1, "key": "common", "name": "B", "color": "#4b69ff", "weight": 42},
    {"id": 2, "key": "restricted", "name": "A", "color": "#8847ff", "weight": 30},
    {"id": 3, "key": "classified", "name": "S", "color": "#d32ce6", "weight": 16},
    {"id": 4, "key": "covert", "name": "SS", "color": "#eb4b4b", "weight": 9},
    {"id": 5, "key": "gold", "name": "SSS", "color": "#ffd700", "weight": 3},
]
RARITY_BY_ID = {r["id"]: r for r in RARITY_META}

COUNTRIES: list[dict[str, str]] = [
    {"id": "all", "name": "Tất cả quốc gia"},
    {"id": "vn", "name": "Việt Nam"},
    {"id": "fr", "name": "Pháp"},
    {"id": "it", "name": "Ý"},
    {"id": "es", "name": "Tây Ban Nha"},
    {"id": "gb", "name": "Anh"},
    {"id": "gr", "name": "Hy Lạp"},
    {"id": "us", "name": "Mỹ"},
    {"id": "jp", "name": "Nhật Bản"},
    {"id": "kr", "name": "Hàn Quốc"},
    {"id": "cn", "name": "Trung Quốc"},
    {"id": "th", "name": "Thái Lan"},
    {"id": "my", "name": "Malaysia"},
    {"id": "tr", "name": "Thổ Nhĩ Kỳ"},
    {"id": "mx", "name": "Mexico"},
    {"id": "in", "name": "Ấn Độ"},
    {"id": "br", "name": "Brazil"},
    {"id": "de", "name": "Đức"},
    {"id": "ru", "name": "Nga"},
    {"id": "pt", "name": "Bồ Đào Nha"},
    {"id": "ca", "name": "Canada"},
    {"id": "au", "name": "Úc"},
    {"id": "ph", "name": "Philippines"},
    {"id": "id", "name": "Indonesia"},
    {"id": "ma", "name": "Ma-rốc"},
    {"id": "pl", "name": "Ba Lan"},
    {"id": "ar", "name": "Argentina"},
    {"id": "jm", "name": "Jamaica"},
    {"id": "ie", "name": "Ireland"},
    {"id": "ua", "name": "Ukraine"},
    {"id": "eg", "name": "Ai Cập"},
    {"id": "world", "name": "Quốc gia khác"},
]
COUNTRY_NAME = {c["id"]: c["name"] for c in COUNTRIES}

MEAL_TYPES: list[dict[str, str]] = [
    {"id": "all", "name": "Tất cả bữa"},
    {"id": "breakfast", "name": "Ăn sáng"},
    {"id": "lunch", "name": "Ăn trưa"},
    {"id": "dinner", "name": "Ăn tối"},
    {"id": "late_night", "name": "Ăn đêm"},
    {"id": "drink", "name": "Đồ uống"},
    {"id": "snack", "name": "Ăn vặt"},
    {"id": "nhau", "name": "Món nhậu"},
]
MEAL_TYPE_NAME = {m["id"]: m["name"] for m in MEAL_TYPES}

MUSCLES: list[dict[str, Any]] = [
    {"id": "all", "name": "Ngẫu nhiên (Toàn thân)", "bodyParts": None},
    {"id": "chest", "name": "Ngực", "bodyParts": {"chest"}},
    {"id": "back", "name": "Lưng", "bodyParts": {"back"}},
    {"id": "legs", "name": "Chân", "bodyParts": {"upper legs", "lower legs"}},
    {"id": "shoulders", "name": "Vai & Cổ", "bodyParts": {"shoulders", "neck"}},
    {"id": "arms", "name": "Tay (Trước & Sau)", "bodyParts": {"upper arms", "lower arms"}},
    {"id": "abs", "name": "Bụng & Eo", "bodyParts": {"waist"}},
    {"id": "cardio", "name": "Cardio", "bodyParts": {"cardio"}},
]
MUSCLE_BY_ID = {m["id"]: m for m in MUSCLES}
GYM_STYLES: list[dict[str, str]] = [
    {"id": "all", "name": "Tất cả (Gym & Calisthenics)"},
    {"id": "calisthenics", "name": "Calisthenics (Body weight)"},
    {"id": "gym", "name": "Phòng Gym (Tạ & Máy)"},
]
BODY_PART_VI = {
    "chest": "Ngực",
    "back": "Lưng",
    "upper legs": "Đùi & Mông",
    "lower legs": "Bắp chân",
    "shoulders": "Vai",
    "neck": "Cổ",
    "upper arms": "Cánh tay trên",
    "lower arms": "Cẳng tay",
    "waist": "Bụng & Eo",
    "cardio": "Cardio",
}

_CACHE: dict[str, Any] = {"food": None, "foodById": None, "gym": None, "gymById": None}
_MDB_DETAIL_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_TRANSLATION_SCHEMA_READY_DB = ""

_RECIPE_TRANSLATE_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "ingredients": {"type": "array", "items": {"type": "string"}},
        "instructions": {"type": "string"},
    },
    "required": ["name", "ingredients", "instructions"],
    "additionalProperties": False,
}


async def _ensure_translation_table() -> None:
    global _TRANSLATION_SCHEMA_READY_DB
    import db.database as _db_mod

    cur_db = str(getattr(_db_mod, "DB_PATH", ""))
    if _TRANSLATION_SCHEMA_READY_DB == cur_db:
        return
    async with connection() as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS gacha_recipe_translations (
                mdb_id TEXT NOT NULL,
                lang TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                PRIMARY KEY (mdb_id, lang)
            )
            """
        )
        await db.commit()
    _TRANSLATION_SCHEMA_READY_DB = cur_db


async def _translate_recipe_if_needed(
    cache_key: str,
    lang: str,
    name: str,
    ingredients: list[str],
    instructions: str,
    country_name: str,
    user_id: str,
) -> dict[str, Any] | None:
    norm_lang = "zh-CN" if lang.lower().startswith("zh") else ("en" if lang.lower().startswith("en") else "vi")
    needs_enrich = not ingredients and not instructions
    if norm_lang == "en" and not needs_enrich:
        return None
    await _ensure_translation_table()
    async with connection() as db:
        rows = await db.execute_fetchall(
            "SELECT payload_json FROM gacha_recipe_translations WHERE mdb_id=? AND lang=?",
            (cache_key, norm_lang),
        )
        if rows:
            try:
                cached = json.loads(rows[0]["payload_json"])
                if isinstance(cached, dict) and (cached.get("ingredients") or cached.get("instructions")):
                    return cached
            except Exception:
                pass

    target_label = (
        "English"
        if norm_lang == "en"
        else ("Simplified Chinese (简体中文)" if norm_lang == "zh-CN" else "Vietnamese (Tiếng Việt tự nhiên, dễ hiểu)")
    )
    if needs_enrich:
        sys_instruction = (
            f"Provide the traditional dish name, main ingredients with practical quantities, and concise step-by-step "
            f"cooking instructions for '{name}' (origin: {country_name}) in {target_label}."
        )
        prompt_obj = {"name": name, "origin": country_name}
    else:
        sys_instruction = (
            f"Translate this dish name, ingredient list (keep quantities/units accurate), and cooking instructions "
            f"into {target_label}. Keep step formatting clear and concise."
        )
        prompt_obj = {
            "name": name,
            "ingredients": ingredients[:20],
            "instructions": instructions[:3500],
        }
    try:
        translated = await complete_json(
            instruction=sys_instruction,
            parts=[{"text": json.dumps(prompt_obj, ensure_ascii=False)}],
            schema=_RECIPE_TRANSLATE_SCHEMA,
            user_id=user_id,
            temperature=0.2 if needs_enrich else 0.1,
            max_tokens=2048,
            timeout_seconds=18.0,
        )
        if isinstance(translated, dict) and (translated.get("ingredients") or translated.get("instructions")):
            clean = {
                "name": str(translated.get("name") or name).strip()[:160],
                "ingredients": [str(x).strip() for x in (translated.get("ingredients") or ingredients) if str(x).strip()],
                "instructions": str(translated.get("instructions") or instructions).strip(),
            }
            async with connection() as db:
                await db.execute(
                    "INSERT OR REPLACE INTO gacha_recipe_translations(mdb_id, lang, payload_json) VALUES(?,?,?)",
                    (cache_key, norm_lang, json.dumps(clean, ensure_ascii=False)),
                )
                await db.commit()
            return clean
    except Exception:
        pass
    return None


def is_gacha_allowed(user_id: object) -> bool:
    return bool(str(user_id or "").strip())


def _load_food() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    if _CACHE["food"] is None:
        raw = json.loads((WEB_DIR / "gacha_food.json").read_text(encoding="utf-8"))
        items = [x for x in raw if isinstance(x, dict) and x.get("id")]
        _CACHE["food"] = items
        _CACHE["foodById"] = {str(x["id"]): x for x in items}
    return _CACHE["food"], _CACHE["foodById"]


def _load_gym() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    if _CACHE["gym"] is None:
        raw = json.loads((WEB_DIR / "gacha_exercises.json").read_text(encoding="utf-8"))
        items = [x for x in raw if isinstance(x, dict) and x.get("id")]
        _CACHE["gym"] = items
        _CACHE["gymById"] = {str(x["id"]): x for x in items}
    return _CACHE["gym"], _CACHE["gymById"]


def _filter_food(country: str = "all", meal_type: str = "all", query: str = "") -> list[dict[str, Any]]:
    items, _ = _load_food()
    q = (query or "").strip().lower()
    out = []
    for it in items:
        if country and country != "all" and it.get("c") != country:
            continue
        if meal_type and meal_type != "all" and meal_type not in (it.get("mt") or []):
            continue
        if q and q not in str(it.get("n") or "").lower() and q not in str(it.get("d") or "").lower():
            continue
        out.append(it)
    return out


def _filter_gym(muscle: str = "all", query: str = "", style: str = "all") -> list[dict[str, Any]]:
    items, _ = _load_gym()
    m_def = MUSCLE_BY_ID.get(muscle) or MUSCLE_BY_ID["all"]
    bps = m_def["bodyParts"]
    q = (query or "").strip().lower()
    st = (style or "all").strip().lower()
    out = []
    for it in items:
        eq_val = str(it.get("eq") or "").strip().lower()
        if st == "calisthenics" and eq_val != "body weight":
            continue
        if st == "gym" and eq_val == "body weight":
            continue
        if bps is not None and it.get("bp") not in bps:
            continue
        if q:
            hay = f"{it.get('n', '')} {it.get('tg', '')} {it.get('eq', '')} {it.get('bp', '')}".lower()
            if q not in hay:
                continue
        out.append(it)
    return out


def _weighted_pick_one(pool: list[dict[str, Any]], exclude_ids: set[str] | None = None) -> dict[str, Any] | None:
    avail = [it for it in pool if not exclude_ids or str(it["id"]) not in exclude_ids]
    if not avail:
        return None
    buckets: dict[int, list[dict[str, Any]]] = {1: [], 2: [], 3: [], 4: [], 5: []}
    for it in avail:
        r = int(it.get("r") or 1)
        buckets[r if r in buckets else 1].append(it)
    active_tiers = [r for r in RARITY_META if buckets[r["id"]]]
    if not active_tiers:
        return random.choice(avail)
    chosen_tier = random.choices(active_tiers, weights=[t["weight"] for t in active_tiers], k=1)[0]
    return random.choice(buckets[chosen_tier["id"]])


def _sets_reps_for(item: dict[str, Any]) -> str:
    bp = str(item.get("bp") or "")
    eq = str(item.get("eq") or "").lower()
    if bp == "cardio":
        return "3 hiệp × 45 giây · nghỉ 30s"
    if "body weight" in eq or bp == "waist":
        return "3–4 hiệp × 12–15 lần"
    if "barbell" in eq or "olympic" in eq:
        return "4 hiệp × 6–10 lần"
    return "3–4 hiệp × 10–12 lần"


def _serialize_food(item: dict[str, Any], slot: str = "") -> dict[str, Any]:
    r_id = int(item.get("r") or 1)
    r_meta = RARITY_BY_ID.get(r_id, RARITY_BY_ID[1])
    c_code = str(item.get("c") or "vn")
    mts = item.get("mt") or ["lunch"]
    country_label = str(item.get("origin") or "").strip() if c_code == "world" else ""
    return {
        "machine": "food",
        "id": item["id"],
        "name": item["n"],
        "country": c_code,
        "countryName": country_label or COUNTRY_NAME.get(c_code, c_code.upper()),
        "mealTypes": mts,
        "mealTypeLabels": [MEAL_TYPE_NAME.get(m, m) for m in mts],
        "rarity": r_id,
        "rarityName": r_meta["name"],
        "rarityColor": r_meta["color"],
        "img": item.get("img") or "",
        "mdb": item.get("mdb") or "",
        "desc": item.get("d") or "",
        "ingredients": item.get("ing") or [],
        "slot": slot,
    }


def _serialize_gym(item: dict[str, Any], include_gif: bool = False, slot: str = "") -> dict[str, Any]:
    r_id = int(item.get("r") or 1)
    r_meta = RARITY_BY_ID.get(r_id, RARITY_BY_ID[1])
    img_rel = str(item.get("img") or "")
    gif_rel = str(item.get("gif") or "")
    bp = str(item.get("bp") or "")
    out: dict[str, Any] = {
        "machine": "gym",
        "id": item["id"],
        "name": item["n"],
        "bodyPart": bp,
        "bodyPartVi": BODY_PART_VI.get(bp, bp),
        "equipment": item.get("eq") or "body weight",
        "target": item.get("tg") or "",
        "secondaryMuscles": item.get("sm") or [],
        "rarity": r_id,
        "rarityName": r_meta["name"],
        "rarityColor": r_meta["color"],
        "thumbUrl": CDN_JSDELIVR_BASE + img_rel if img_rel else "",
        "thumbFallbackUrl": GITHUB_RAW_BASE + img_rel if img_rel else "",
        "setsReps": _sets_reps_for(item),
        "steps": item.get("st") or [],
        "slot": slot,
    }
    if include_gif and gif_rel:
        out["gifUrl"] = CDN_JSDELIVR_BASE + gif_rel
        out["gifFallbackUrl"] = GITHUB_RAW_BASE + gif_rel
    return out


def install_gacha(app: web.Application, dashboard) -> None:
    def _deny(message: str = "Liên kết đã hết hạn. Hãy dùng /db để lấy liên kết mới.", status: int = 403) -> web.Response:
        return web.json_response({"error": message}, status=status, headers={"Cache-Control": "no-store"})

    def _require_owner(request: web.Request) -> str | None:
        uid = dashboard._request_user(request)
        if not uid or not is_gacha_allowed(uid):
            return None
        return uid

    async def gacha_page(request: web.Request) -> web.StreamResponse:
        async def _gacha_page_data(uid: str) -> dict[str, Any]:
            return {"gachaAllowed": is_gacha_allowed(uid)}
        return await dashboard._render_private(request, "battle-gym.html", _gacha_page_data)

    async def gacha_css(request: web.Request) -> web.Response:
        text = (WEB_DIR / "gacha.css").read_text(encoding="utf-8")
        return web.Response(text=text, content_type="text/css", charset="utf-8", headers={"Cache-Control": "no-cache"})

    async def gacha_js(request: web.Request) -> web.Response:
        text = (WEB_DIR / "gacha.js").read_text(encoding="utf-8")
        return web.Response(
            text=text,
            content_type="application/javascript",
            charset="utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    async def machine3d_js(request: web.Request) -> web.Response:
        text = (WEB_DIR / "machine3d.js").read_text(encoding="utf-8")
        return web.Response(
            text=text,
            content_type="application/javascript",
            charset="utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    async def three_min_js(request: web.Request) -> web.Response:
        target = WEB_DIR / "three.min.js"
        if not target.is_file():
            return web.Response(status=404)
        return web.FileResponse(
            target,
            headers={"Content-Type": "application/javascript; charset=utf-8", "Cache-Control": "public, max-age=604800", "X-Content-Type-Options": "nosniff"},
        )

    async def gacha_sound(request: web.Request) -> web.StreamResponse:
        filename = request.match_info.get("filename", "")
        if not re.fullmatch(r"[a-z0-9-]+\.(mp3|wav)", filename):
            return web.Response(status=404)
        target = WEB_DIR / "gacha-sound" / filename
        if not target.is_file():
            return web.Response(status=404)
        ctype = "audio/wav" if filename.endswith(".wav") else "audio/mpeg"
        return web.FileResponse(
            target,
            headers={"Content-Type": ctype, "Cache-Control": "public, max-age=604800"},
        )

    async def api_bootstrap(request: web.Request) -> web.Response:
        if not _require_owner(request):
            return _deny()
        food_items, _ = _load_food()
        gym_items, _ = _load_gym()
        return web.json_response(
            {
                "countries": COUNTRIES,
                "mealTypes": MEAL_TYPES,
                "muscles": [{"id": m["id"], "name": m["name"]} for m in MUSCLES],
                "gymStyles": GYM_STYLES,
                "rarities": RARITY_META,
                "counts": {"food": len(food_items), "gym": len(gym_items)},
            },
            headers={"Cache-Control": "no-store"},
        )

    async def api_roll(request: web.Request) -> web.Response:
        if not _require_owner(request):
            return _deny()
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, TypeError):
            return _deny("Dữ liệu không hợp lệ.", 400)

        machine = str(body.get("machine") or "food").strip().lower()
        mode = str(body.get("mode") or "single").strip().lower()
        raw_exclude = body.get("excludeIds")
        exclude_ids: set[str] = {str(x).strip() for x in raw_exclude[:500] if x} if isinstance(raw_exclude, list) else set()

        if machine == "food":
            country = str(body.get("country") or "all").strip().lower()
            meal_type = str(body.get("mealType") or "all").strip().lower()
            all_country_pool = _filter_food(country, "all")
            if not all_country_pool:
                all_country_pool, _ = _load_food()
            if mode == "multi":
                picks: list[dict[str, Any]] = []
                used: set[str] = set(exclude_ids)
                for mt_key, slot_label in (("breakfast", "Bữa sáng"), ("lunch", "Bữa trưa"), ("dinner", "Bữa tối")):
                    sub = _filter_food(country, mt_key)
                    picked = (
                        _weighted_pick_one(sub, used)
                        or _weighted_pick_one(all_country_pool, used)
                        or _weighted_pick_one(sub, set(p["id"] for p in picks))
                        or _weighted_pick_one(all_country_pool)
                    )
                    if picked:
                        used.add(str(picked["id"]))
                        picks.append(_serialize_food(picked, slot=slot_label))
                return web.json_response({"machine": "food", "mode": "multi", "items": picks}, headers={"Cache-Control": "no-store"})

            pool = _filter_food(country, meal_type) or all_country_pool
            picked = _weighted_pick_one(pool, exclude_ids) or _weighted_pick_one(pool)
            items = [_serialize_food(picked, slot=MEAL_TYPE_NAME.get(meal_type, ""))] if picked else []
            return web.json_response({"machine": "food", "mode": "single", "items": items}, headers={"Cache-Control": "no-store"})

        if machine == "gym":
            muscle = str(body.get("muscle") or "all").strip().lower()
            style = str(body.get("style") or "all").strip().lower()
            pool = _filter_gym(muscle, style=style)
            if not pool:
                pool = _filter_gym("all", style=style)
            if not pool:
                pool, _ = _load_gym()
            if mode == "multi":
                picks_g: list[dict[str, Any]] = []
                used_g: set[str] = set(exclude_ids)
                if muscle == "all":
                    spread = ["chest", "back", "legs", "shoulders", "abs"]
                    for idx, m_key in enumerate(spread, start=1):
                        sub = _filter_gym(m_key, style=style)
                        picked = (
                            _weighted_pick_one(sub, used_g)
                            or _weighted_pick_one(pool, used_g)
                            or _weighted_pick_one(sub, {str(x["id"]) for x in picks_g})
                            or _weighted_pick_one(pool, {str(x["id"]) for x in picks_g})
                            or _weighted_pick_one(pool)
                        )
                        if picked:
                            used_g.add(str(picked["id"]))
                            picks_g.append(_serialize_gym(picked, include_gif=True, slot=f"Bài {idx}"))
                else:
                    for idx in range(1, 6):
                        picked = (
                            _weighted_pick_one(pool, used_g)
                            or _weighted_pick_one(pool, {str(x["id"]) for x in picks_g})
                            or _weighted_pick_one(pool)
                        )
                        if picked:
                            used_g.add(str(picked["id"]))
                            picks_g.append(_serialize_gym(picked, include_gif=True, slot=f"Bài {idx}"))
                return web.json_response({"machine": "gym", "mode": "multi", "items": picks_g}, headers={"Cache-Control": "no-store"})

            picked = _weighted_pick_one(pool, exclude_ids) or _weighted_pick_one(pool)
            items = [_serialize_gym(picked, include_gif=True)] if picked else []
            return web.json_response({"machine": "gym", "mode": "single", "items": items}, headers={"Cache-Control": "no-store"})

        return _deny("Loại máy không hợp lệ.", 400)

    async def api_catalog(request: web.Request) -> web.Response:
        if not _require_owner(request):
            return _deny()
        machine = request.query.get("machine", "food").strip().lower()
        q = request.query.get("q", "").strip()
        try:
            page = max(1, int(request.query.get("page") or 1))
        except ValueError:
            page = 1
        try:
            page_size = min(48, max(6, int(request.query.get("pageSize") or 24)))
        except ValueError:
            page_size = 24

        if machine == "gym":
            muscle = request.query.get("muscle", "all").strip().lower()
            style = request.query.get("style", "all").strip().lower()
            filtered = _filter_gym(muscle, q, style=style)
            total = len(filtered)
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = min(page, total_pages)
            start = (page - 1) * page_size
            chunk = filtered[start : start + page_size]
            # Keep catalog grid lightweight: static thumbnails only; GIFs load on demand in detail modal
            out_items = [_serialize_gym(it, include_gif=True) for it in chunk]
        else:
            country = request.query.get("country", "all").strip().lower()
            meal_type = request.query.get("mealType", "all").strip().lower()
            filtered = _filter_food(country, meal_type, q)
            total = len(filtered)
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = min(page, total_pages)
            start = (page - 1) * page_size
            chunk = filtered[start : start + page_size]
            out_items = [_serialize_food(it) for it in chunk]

        return web.json_response(
            {"machine": machine, "total": total, "page": page, "pageSize": page_size, "totalPages": total_pages, "items": out_items},
            headers={"Cache-Control": "no-store"},
        )

    async def api_food_detail(request: web.Request) -> web.Response:
        uid = _require_owner(request)
        if not uid:
            return _deny()
        item_id = request.match_info.get("item_id", "").strip()
        lang = request.query.get("lang", "vi").strip() or "vi"
        _, by_id = _load_food()
        item = by_id.get(item_id)
        if not item:
            return _deny("Không tìm thấy món ăn.", 404)
        payload = _serialize_food(item)
        mdb = str(item.get("mdb") or "").strip()
        if mdb:
            cached = _MDB_DETAIL_CACHE.get(mdb)
            if cached and (time.time() - cached[0]) < 86400:
                payload.update(cached[1])
            else:
                try:
                    timeout = aiohttp.ClientTimeout(total=8, sock_connect=3, sock_read=5)
                    async with aiohttp.ClientSession(timeout=timeout) as session:
                        async with session.get(f"https://www.themealdb.com/api/json/v1/1/lookup.php?i={mdb}") as resp:
                            if resp.status == 200:
                                data = await resp.json(content_type=None)
                                meal = ((data or {}).get("meals") or [None])[0]
                                if isinstance(meal, dict):
                                    ings = []
                                    for i in range(1, 21):
                                        ing = str(meal.get(f"strIngredient{i}") or "").strip()
                                        msr = str(meal.get(f"strMeasure{i}") or "").strip()
                                        if ing:
                                            ings.append(f"{ing} ({msr})" if msr else ing)
                                    extra = {
                                        "ingredients": ings or payload["ingredients"],
                                        "instructions": str(meal.get("strInstructions") or "").strip(),
                                        "category": str(meal.get("strCategory") or "").strip(),
                                    }
                                    if len(_MDB_DETAIL_CACHE) > 256:
                                        _MDB_DETAIL_CACHE.clear()
                                    _MDB_DETAIL_CACHE[mdb] = (time.time(), extra)
                                    payload.update(extra)
                except Exception:
                    pass
            translated = await _translate_recipe_if_needed(
                f"mdb:{mdb}",
                lang,
                payload["name"],
                list(payload.get("ingredients") or []),
                str(payload.get("instructions") or ""),
                payload["countryName"],
                uid,
            )
            if translated:
                payload.update(translated)
        elif not payload.get("instructions"):
            translated = await _translate_recipe_if_needed(
                f"item:{item_id}",
                lang,
                payload["name"],
                list(payload.get("ingredients") or []),
                "",
                payload["countryName"],
                uid,
            )
            if translated:
                payload.update(translated)
        return web.json_response(payload, headers={"Cache-Control": "private, max-age=300"})

    app.router.add_get("/gacha", gacha_page)
    app.router.add_get("/battle-gym", gacha_page)
    app.router.add_get("/gacha.css", gacha_css)
    app.router.add_get("/gacha.js", gacha_js)
    app.router.add_get("/machine3d.js", machine3d_js)
    app.router.add_get("/three.min.js", three_min_js)
    app.router.add_get("/gacha-sound/{filename}", gacha_sound)
    app.router.add_get("/api/gacha/bootstrap", api_bootstrap)
    app.router.add_post("/api/gacha/roll", api_roll)
    app.router.add_get("/api/gacha/catalog", api_catalog)
    app.router.add_get("/api/gacha/food-detail/{item_id}", api_food_detail)
