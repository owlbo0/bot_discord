"""Entry point for the Discord community growth bot with TempVoice Panel & Voice Creator."""
import asyncio
import logging

import discord
from discord.ext import commands

from config import settings
from db.database import initialize


class GrowthBot(commands.Bot):
    async def setup_hook(self):
        db = await initialize()
        await db.close()

        extensions = [
            "cogs.panel_hub",
            "cogs.voice_creator",
            "cogs.reminder_scheduler",
            "cogs.streak",
            "cogs.calendar_sync",
            "cogs.voice_tts",
        ]
        # Only load music cog on Bot 1 if there is no separate Bot 2 token
        if not settings.music_token:
            extensions.append("cogs.music_voice")

        for extension in extensions:
            await self.load_extension(extension)

        for extension in ("web.books", "web.stories", "web.movies", "web.dashboard", "web.learn"):
            try:
                await self.load_extension(extension)
            except Exception:
                logging.getLogger(__name__).exception("Không thể nạp tính năng tùy chọn %s", extension)

        # Register persistent views for DashboardPanel and VoiceSessionControlView
        from cogs.panel_hub import DashboardPanelView
        from cogs.voice_creator import VoiceSessionControlView
        self.add_view(DashboardPanelView(is_admin=True))
        self.add_view(VoiceSessionControlView())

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
bot = GrowthBot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    print(
        f"Command error in "
        f"{getattr(ctx.command, 'qualified_name', 'unknown')}: {error!r}"
    )
    if not ctx.author:
        return
    try:
        if ctx.interaction and ctx.interaction.response.is_done():
            await ctx.interaction.followup.send(
                "Lệnh gặp lỗi. Hãy xem cửa sổ PowerShell để biết chi tiết.",
                ephemeral=True,
            )
        else:
            await ctx.reply(
                "Lệnh gặp lỗi. Hãy xem cửa sổ PowerShell để biết chi tiết.",
                ephemeral=True,
            )
    except Exception:
        pass


async def run_bots():
    tasks = [bot.start(settings.token)]
    if settings.music_token:
        from music_bot import bot as music_bot
        tasks.append(music_bot.start(settings.music_token))
        print("khởi động 2 Bot (Xyallia & Kiki)")
    else:
        print("Đang khởi động Bot")

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(run_bots())
    except KeyboardInterrupt:
        print("\nCả 2 Bot đã được dừng an toàn.")
