"""Book links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Books(commands.Cog):
    @commands.hybrid_command(name='book', aliases=['books'], description='Tìm sách, xem link hoặc quản lý kho sách server')
    @app_commands.describe(
        query='Tên sách, tác giả hoặc dán link sách để xem thông tin',
        add='Đường link sách, tài liệu uy tín bạn muốn đóng góp vào kho chung của server',
        delete='Số thứ tự (1, 2, 3...) hoặc link trong list để xoá khỏi kho server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def book(self, ctx, query: str = None, add: str = None, delete: str = None):
        await send_links(ctx, query=query, kind='books', add_url=add, delete_target=delete)


async def setup(bot):
    await bot.add_cog(Books())
