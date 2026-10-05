"""Book links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Books(commands.Cog):
    @commands.hybrid_command(name='book', aliases=['books'], description='Tìm sách trên Open Library hoặc xem preview link sách')
    @app_commands.describe(
        query='Tên sách, tác giả hoặc dán link sách để xem thông tin',
        add='Đường link sách, tài liệu uy tín bạn muốn đóng góp vào kho chung của server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def book(self, ctx, query: str = None, add: str = None):
        await send_links(ctx, query=query, kind='books', add_url=add)


async def setup(bot):
    await bot.add_cog(Books())
