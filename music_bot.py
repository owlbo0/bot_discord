"""Dedicated runner for Music Bot (Kiki) - Plays YouTube, Spotify, SoundCloud."""
import asyncio
import discord
from discord.ext import commands
from config import settings


class MusicBot(commands.Bot):
    async def setup_hook(self):
        await self.load_extension("cogs.music_voice")
        if settings.guild_id:
            guild = discord.Object(id=settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.voice_states = True
bot = MusicBot(command_prefix=["!", "m!", "!m"], intents=intents)


@bot.event
async def on_ready():
    print(f"🎵 Music Bot logged in as {bot.user} (ID: {bot.user.id})")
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
    print(f"[MusicBot] Command error in {getattr(ctx.command, 'qualified_name', 'unknown')}: {error!r}")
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
        print("🎵 Music Bot đã được dừng an toàn.")
