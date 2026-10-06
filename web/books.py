"""Book links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Books(commands.Cog):
    @commands.hybrid_command(name='book', aliases=['books'], description='Tìm sách, xem link hoặc quản lý kho sách server')
    @app_commands.describe(
        query='Tên sách, link sách, hoặc random để gợi ý; để trống để xem kho cộng đồng',
        show_list='Xem danh sách link cộng đồng đã thêm',
        add='Link sách hoặc website sách: lưu vào kho và thêm tên miền làm nguồn tìm sách',
        delete='Số thứ tự (1, 2, 3...) hoặc link trong list để xoá khỏi kho server'
    )
    @app_commands.rename(show_list='list')
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def book(self, ctx, query: str = None, add: str = None, delete: str = None, show_list: bool = False):
        if show_list:
            await send_links(ctx, query='list', kind='books')
            return
        await send_links(ctx, query=query, kind='books', add_url=add, delete_target=delete)


async def setup(bot):
    await bot.add_cog(Books())
