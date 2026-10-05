"""Build URL buttons without blocking Discord's event loop on web requests."""
from urllib.parse import urlencode, urlsplit

import discord


def google_url(query: str) -> str:
    return 'https://www.google.com/search?' + urlencode({'q': query})


async def send_links(ctx, query: str, kind: str):
    query = query.strip()
    if not query or len(query) > 300:
        await ctx.send('Hãy nhập tên hoặc link dài từ 1 đến 300 ký tự.', allowed_mentions=discord.AllowedMentions.none())
        return
    try:
        parsed = urlsplit(query)
        direct = parsed.scheme in ('http', 'https') and bool(parsed.hostname)
    except ValueError:
        direct = False
    view = discord.ui.View(timeout=None)
    if kind == 'books':
        label = 'Mở sách' if direct else 'Tìm sách trên Google'
        url = query if direct else google_url(f'{query} sách đọc thử')
        title = 'Sách'
    elif kind == 'stories':
        label = 'Mở truyện' if direct else 'Tìm truyện trên Google'
        url = query if direct else google_url(f'site:wattpad.com/story/ {query}')
        title = 'Truyện · Wattpad'
    else:
        label = 'Mở trang phim' if direct else 'Tìm phim trên Google'
        url = query if direct else google_url(f'{query} phim')
        title = 'Phim'
    view.add_item(discord.ui.Button(label=label, style=discord.ButtonStyle.link, url=url))
    if kind == 'movies' and not direct:
        view.add_item(discord.ui.Button(label='Tìm trailer', url=google_url(f'{query} official trailer')))
        view.add_item(discord.ui.Button(label='Tìm phim tương tự', url=google_url(f'phim tương tự {query}')))
    description = 'Nhấn nút để mở liên kết bạn cung cấp.' if direct else (
        f'**{discord.utils.escape_markdown(query)}**\nNhấn nút để xem kết quả Google và chọn tác phẩm phù hợp.'
    )
    await ctx.send(embed=discord.Embed(title=title, description=description), view=view,
                   allowed_mentions=discord.AllowedMentions.none())
