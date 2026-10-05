"""Movie links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Movies(commands.Cog):
    @commands.hybrid_command(name='movie', aliases=['movies'], description='Tìm phim trên TMDB, xem trailer hoặc quản lý kho phim server')
    @app_commands.describe(
        query='Tên phim, diễn viên hoặc dán link phim để xem thông tin',
        add='Đường link phim, trailer uy tín bạn muốn đóng góp vào kho chung của server',
        delete='Số thứ tự (1, 2, 3...) hoặc link trong list để xoá khỏi kho server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def movie(self, ctx, query: str = None, add: str = None, delete: str = None):
        await send_links(ctx, query=query, kind='movies', add_url=add, delete_target=delete)


async def setup(bot):
    await bot.add_cog(Movies())
