"""Movie links for Xyallia."""
from discord.ext import commands
from .cards import send_links


class Movies(commands.Cog):
    @commands.hybrid_command(name='movie', aliases=['movies'], description='Tìm phim, trailer hoặc mở link phim')
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def movie(self, ctx, *, query: str = 'random'):
        await send_links(ctx, query, 'movies')


async def setup(bot):
    await bot.add_cog(Movies())
