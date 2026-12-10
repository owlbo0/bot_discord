import random
import discord
from discord import app_commands
from discord.ext import commands

from utils.pinterest import fetch_pinterest_pins


class PinterestCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="pinterest", description="Tìm kiếm và lấy ảnh ngẫu nhiên từ Pinterest")
    @app_commands.describe(query="Từ khóa tìm kiếm ảnh trên Pinterest")
    async def pinterest(self, interaction: discord.Interaction, query: str):
        await interaction.response.defer()

        pins = await fetch_pinterest_pins(query)
        if not pins:
            await interaction.followup.send(
                f"Không tìm thấy ảnh nào trên Pinterest với từ khóa: `{query}`.",
                ephemeral=True
            )
            return

        pin = random.choice(pins)

        embed = discord.Embed(
            title=pin["title"][:256] if pin["title"] else query,
            url=pin["pin_url"],
            color=0xE60023
        )
        embed.set_image(url=pin["url"])
        embed.set_footer(
            text=f"Pinterest • {query}",
            icon_url="https://assets.stickpng.com/images/580b57fcd9996e24bc43c52e.png"
        )

        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(PinterestCog(bot))
