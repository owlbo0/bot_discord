"""Wattpad story links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Stories(commands.Cog):
    @commands.hybrid_command(name='manga', description='Tìm truyện theo tên, tag hoặc xem preview link truyện')
    @app_commands.describe(
        query='Tên truyện, thể loại hoặc dán link truyện để xem thông tin',
        add='Đường link truyện uy tín bạn muốn đóng góp vào kho chung của server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def manga(self, ctx, query: str = None, add: str = None):
        await send_links(ctx, query=query, kind='stories', add_url=add)


async def setup(bot):
    await bot.add_cog(Stories())
