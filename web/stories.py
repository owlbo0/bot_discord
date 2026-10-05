"""Wattpad story links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Stories(commands.Cog):
    @commands.hybrid_command(name='manga', description='Tìm truyện, xem link hoặc quản lý kho truyện server')
    @app_commands.describe(
        query='Tên truyện, thể loại hoặc dán link truyện để xem thông tin',
        add='Đường link truyện uy tín bạn muốn đóng góp vào kho chung của server',
        delete='Số thứ tự (1, 2, 3...) hoặc link trong list để xoá khỏi kho server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def manga(self, ctx, query: str = None, add: str = None, delete: str = None):
        await send_links(ctx, query=query, kind='stories', add_url=add, delete_target=delete)


async def setup(bot):
    await bot.add_cog(Stories())
