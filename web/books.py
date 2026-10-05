"""Book links for Xyallia."""
from discord.ext import commands
from .cards import send_links


class Books(commands.Cog):
    @commands.hybrid_command(name='book', aliases=['books'], description='Tìm sách trên Open Library hoặc mở link sách')
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def book(self, ctx, *, query: str = 'random'):
        await send_links(ctx, query, 'books')


async def setup(bot):
    await bot.add_cog(Books())
