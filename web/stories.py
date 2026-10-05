"""Wattpad story links for Xyallia."""
from discord.ext import commands
from .cards import send_links


class Stories(commands.Cog):
    @commands.hybrid_command(name='manga', description='Tìm thông tin truyện theo tên hoặc link')
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def manga(self, ctx, *, query: str = 'random'):
        await send_links(ctx, query, 'stories')


async def setup(bot):
    await bot.add_cog(Stories())
