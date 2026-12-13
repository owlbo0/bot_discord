"""Channel Resolver: dynamically resolves target channels by purpose.
Supports #huongdan, #streak, #calender, #deadline, #music with name matching and fallback.
"""
from __future__ import annotations

import unicodedata
import discord
from discord.ext import commands
from config import settings
from db.database import connection, get_setting, set_setting


def normalize_channel_name(name: str) -> str:
    """Normalize channel name by removing dashes, underscores, and diacritics."""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().replace("-", "").replace("_", "").strip()


PURPOSE_ALIASES: dict[str, list[str]] = {
    "huongdan": ["huongdan", "huong-dan", "huong_dan", "setmission", "bangdieukhien"],
    "streak": ["streak", "bangstreak", "heatmap", "donggop", "challenge"],
    "calendar": ["calender", "calendar", "lich", "lichtrinh", "lichbancanhan"],
    "deadline": ["deadline", "nhacnho", "thongbao", "tiendo", "nhacviec"],
    "music": ["music", "amnhac", "botmusic", "nhac"],
    "movie": ["movie", "movies", "phim", "xemphim"],
    "manga": ["manga", "truyen", "mangas", "comic", "comics"],
    "book": ["book", "books", "sach", "docsach"],
}


async def resolve_channel(
    guild: discord.Guild | None,
    purpose: str,
    bot: commands.Bot | None = None,
) -> discord.TextChannel | None:
    """
    Resolve the designated channel for a given purpose.
    Strict scope: only resolves channels inside '✨ HABIT & MISSION ✨' (created by /setup).
    Priority:
    1. Saved database setting (e.g. 'channel_huongdan_id') inside '✨ HABIT & MISSION ✨'
    2. Channels inside '✨ HABIT & MISSION ✨' category matching PURPOSE_ALIASES
    3. None when nothing matches (server must run /setup first)
    """
    if not guild:
        if bot and bot.guilds:
            guild = bot.guilds[0]
        else:
            return None

    purpose_key = purpose.lower().strip()
    cat = discord.utils.get(guild.categories, name="✨ HABIT & MISSION ✨")

    # 1. Check database setting (must live inside ✨ HABIT & MISSION ✨)
    try:
        async with connection() as db:
            saved_id = await get_setting(db, f"channel_{purpose_key}_id", guild.id)
            if saved_id:
                ch = guild.get_channel(int(saved_id))
                if isinstance(ch, discord.TextChannel) and ch.category and ch.category.name == "✨ HABIT & MISSION ✨":
                    return ch
    except Exception:
        pass

    aliases = PURPOSE_ALIASES.get(purpose_key, [purpose_key])

    # 2. Match channels strictly inside the bot-created category
    if cat:
        for ch in cat.text_channels:
            norm = normalize_channel_name(ch.name)
            if any(alias in norm or norm in alias for alias in aliases):
                return ch

    # No matching bot channel: never fall back to other server channels.
    return None
