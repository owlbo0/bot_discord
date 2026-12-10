import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from web.books import Books
from web.cards import send_links


class BookListTests(unittest.IsolatedAsyncioTestCase):
    def context(self):
        ctx = MagicMock()
        ctx.guild.id = 123
        ctx.send = AsyncMock()
        ctx.defer = AsyncMock()
        return ctx

    async def test_list_and_empty_book_show_saved_links_without_random(self):
        resource = {'title': 'Nguồn sách cộng đồng', 'url': 'https://dtv-ebook.com.vn/',
                    'domain': 'dtv-ebook.com.vn'}
        for query in ('list', ' LIST ', 'danh sách', None):
            with self.subTest(query=query):
                ctx = self.context()
                with patch('web.cards.get_curated_resources', AsyncMock(return_value=[resource])) as saved, \
                     patch('web.cards.random_book', AsyncMock()) as random, \
                     patch('web.cards.book', AsyncMock()) as search:
                    await send_links(ctx, query=query, kind='books')
                saved.assert_awaited_once_with(123, kind='book', limit=8)
                random.assert_not_awaited()
                search.assert_not_awaited()
                self.assertIn(resource['url'], ctx.send.call_args.kwargs['embed'].description)

    async def test_empty_library_does_not_fall_through_to_random(self):
        with patch('web.cards.get_curated_resources', AsyncMock(return_value=[])), \
             patch('web.cards.random_book', AsyncMock()) as random:
            ctx = self.context()
            await send_links(ctx, query='list', kind='books')
        random.assert_not_awaited()
        self.assertIn('chưa có tài nguyên', ctx.send.call_args.kwargs['embed'].description)

    async def test_explicit_random_still_works(self):
        with patch('web.cards.random_book', AsyncMock(return_value=(discord.Embed(), discord.ui.View()))) as random:
            await send_links(self.context(), query='random', kind='books')
        random.assert_awaited_once()

    async def test_slash_list_option_routes_to_library(self):
        ctx = self.context()
        with patch('web.books.send_links', AsyncMock()) as send:
            await Books.book.callback(Books(), ctx, show_list=True)
        send.assert_awaited_once_with(ctx, query='list', kind='books')
        self.assertIn('list', [p.display_name for p in Books.book.app_command.parameters])
