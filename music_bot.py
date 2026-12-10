"""Dedicated runner for Music Bot (Kiki) - Disabled by default (ENABLE_VOICE_MUSIC_BOT=0).
Running `python music_bot.py` while disabled clears Kiki's old slash commands from Discord and exits cleanly.
"""
import asyncio
import logging
import os
import discord
from discord.ext import commands
from config import settings

logger = logging.getLogger(__name__)


def _voice_music_enabled() -> bool:
    return os.getenv("ENABLE_VOICE_MUSIC_BOT", "0").strip().lower() in ("1", "true", "yes", "on")


class MusicBot(commands.Bot):
    async def setup_hook(self):
        if _voice_music_enabled():
            await self.load_extension("cogs.music_voice")
            if settings.guild_id:
                guild = discord.Object(id=settings.guild_id)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
            else:
                await self.tree.sync()
        else:
            # Wipe all legacy Kiki slash commands (/play, /pause, /queue, /autoplay, /loop, ...) to 0
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            if settings.guild_id:
                guild = discord.Object(id=settings.guild_id)
                self.tree.clear_commands(guild=guild)
                await self.tree.sync(guild=guild)
            logger.info("Đã xóa toàn bộ Slash Command cũ của Kiki về 0.")


intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True
bot = MusicBot(command_prefix=["!", "k!"], intents=intents)


@bot.event
async def on_ready():
    logger.info("Music Bot logged in as %s (ID: %s)", bot.user, bot.user.id)
    if not _voice_music_enabled():
        logger.info("ENABLE_VOICE_MUSIC_BOT=0: Đã dọn xong lệnh Kiki, đóng kết nối.")
        await bot.close()
        return
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.listening,
            name="/play or !p • YouTube & Spotify"
        )
    )


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    logger.warning("[MusicBot] Command error in %s: %r", getattr(ctx.command, 'qualified_name', 'unknown'), error)
    try:
        from cogs.music_voice import jockie_error
        err_msg = str(getattr(error, 'original', error))
        embed = jockie_error(err_msg)
        if ctx.interaction and ctx.interaction.response.is_done():
            await ctx.interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await ctx.reply(embed=embed, ephemeral=True)
    except Exception:
        pass


if __name__ == "__main__":
    token = settings.music_token or settings.token
    try:
        asyncio.run(bot.start(token))
    except KeyboardInterrupt:
        print("Music Bot đã được dừng an toàn.")
