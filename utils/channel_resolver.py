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
    "music": ["music", "amnhac", "kiki", "botmusic", "nhac"],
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
    Priority:
    1. Saved database setting (e.g. 'channel_huongdan_id')
    2. Channels inside '✨ HABIT & MISSION ✨' category
    3. Exact or fuzzy match on channel name against PURPOSE_ALIASES
    4. Global config settings.channel_id (for huongdan/mission)
    5. Guild system channel or first writable text channel as fallback
    """
    if not guild:
        if bot and bot.guilds:
            guild = bot.guilds[0]
        else:
            return None

    purpose_key = purpose.lower().strip()

    # 1. Check database setting
    try:
        async with connection() as db:
            saved_id = await get_setting(db, f"channel_{purpose_key}_id")
            if saved_id:
                ch = guild.get_channel(int(saved_id))
                if isinstance(ch, discord.TextChannel):
                    return ch
    except Exception:
        pass

    aliases = PURPOSE_ALIASES.get(purpose_key, [purpose_key])

    # 2. Prioritize channels inside the habit/mission category
    cat = discord.utils.get(guild.categories, name="✨ HABIT & MISSION ✨")
    if cat:
        for ch in cat.text_channels:
            norm = normalize_channel_name(ch.name)
            if any(alias in norm or norm in alias for alias in aliases):
                return ch

    # 3. Match channel names across the entire guild
    for ch in guild.text_channels:
        norm = normalize_channel_name(ch.name)
        if any(alias in norm or norm in alias for alias in aliases):
            return ch

    # 3. Fallback for huongdan to settings.channel_id if specified
    if purpose_key == "huongdan" and settings.channel_id:
        ch = guild.get_channel(settings.channel_id)
        if isinstance(ch, discord.TextChannel):
            return ch

    # 4. Fallback to system channel or first text channel
    if guild.system_channel and isinstance(guild.system_channel, discord.TextChannel):
        return guild.system_channel
    if guild.text_channels:
        return guild.text_channels[0]

    return None
