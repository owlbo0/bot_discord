"""Movie links for Xyallia."""
from discord import app_commands
from discord.ext import commands
from .cards import send_links


class Movies(commands.Cog):
    @commands.hybrid_command(name='movie', aliases=['movies'], description='Tìm phim trên TMDB hoặc xem preview link phim')
    @app_commands.describe(
        query='Tên phim, diễn viên hoặc dán link phim để xem thông tin',
        add='Đường link phim, bài phê bình uy tín bạn muốn đóng góp vào kho chung của server'
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def movie(self, ctx, query: str = None, add: str = None):
        await send_links(ctx, query=query, kind='movies', add_url=add)


async def setup(bot):
    await bot.add_cog(Movies())
