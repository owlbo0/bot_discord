import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import discord

from db import database
from web.book_sources import SourceSearch, search_community_books
from web.cards import book, send_links


class SourceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db_patch = patch.object(database, 'DB_PATH', Path(self.directory.name) / 'test.sqlite')
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        async with database.connection() as db:
            await db.executescript(database.SCHEMA)
        await database.add_curated_resource('1', '7', 'book', 'Morisaki',
                                            'https://dtv-ebook.com.vn/morisaki_8671.html')
        await database.add_curated_resource('2', '7', 'book', 'Other server',
                                            'https://other.example/book')

    def session(self, candidates):
        response = MagicMock()
        response.json = AsyncMock(return_value={'web': {'results': candidates}})
        session = MagicMock()
        session.get.return_value.__aenter__ = AsyncMock(return_value=response)
        session.get.return_value.__aexit__ = AsyncMock(return_value=False)
        return session

    async def test_new_book_found_on_domain_of_another_saved_book(self):
        target = 'https://dtv-ebook.com.vn/ky-an-anh-trang_1198.html'
        session = self.session([
            {'title': 'Kỳ Án Ánh Trăng - Quỷ Cổ Nữ', 'url': target},
            {'title': 'Người Thầy Dạy Búp Bê', 'url': 'https://dtv-ebook.com.vn/other.html',
             'description': 'Kỳ án ánh trăng'},
            {'title': 'Kỳ án ánh trăng', 'url': 'https://dtv-ebook.com.vn.evil.example/book'},
            {'title': 'Kỳ án ánh trăng', 'url': 'https://other.example/book'},
        ])
        with patch.dict(os.environ, {'BRAVE_SEARCH_API_KEY': 'test'}):
            report = await search_community_books(session, 'kỳ án ánh trăng', '1')
        self.assertEqual([r['url'] for r in report.results], [target])
        self.assertEqual(report.domains, ['dtv-ebook.com.vn'])
        self.assertIn('site:dtv-ebook.com.vn', session.get.call_args.kwargs['params']['q'])
        self.assertNotIn('other.example', session.get.call_args.kwargs['params']['q'])

    async def test_missing_key_preserves_saved_results_and_reports_limitation(self):
        session = MagicMock()
        with patch.dict(os.environ, {'BRAVE_SEARCH_API_KEY': ''}):
            report = await search_community_books(session, 'Morisaki', '1')
        self.assertEqual(report.status, 'not_configured')
        self.assertEqual(len(report.results), 1)
        session.get.assert_not_called()

    async def test_api_failure_preserves_saved_results(self):
        session = MagicMock()
        session.get.side_effect = aiohttp.ClientError('unavailable')
        with patch.dict(os.environ, {'BRAVE_SEARCH_API_KEY': 'test'}):
            report = await search_community_books(session, 'Morisaki', '1')
        self.assertEqual(report.status, 'partial')
        self.assertEqual(len(report.results), 1)

    async def test_openlibrary_failure_does_not_hide_community_book(self):
        target = 'https://dtv-ebook.com.vn/ky-an-anh-trang_1198.html'
        report = SourceSearch(results=[{'title': 'Kỳ án ánh trăng', 'url': target,
                                       'domain': 'dtv-ebook.com.vn'}])
        with patch('web.cards.search_community_books', AsyncMock(return_value=report)), \
             patch('web.cards.openlibrary_book', AsyncMock(side_effect=TimeoutError)):
            card, view = await book(None, 'Kỳ án ánh trăng', '1')
        self.assertEqual(view.children[0].url, target)
        self.assertIn('Kỳ án ánh trăng', card.title)

    async def test_both_sources_are_kept(self):
        library_view = discord.ui.View()
        library_view.add_item(discord.ui.Button(label='Open Library', url='https://openlibrary.org/works/OL1W'))
        report = SourceSearch(results=[{'title': 'Morisaki', 'url': 'https://dtv-ebook.com.vn/morisaki.html',
                                       'domain': 'dtv-ebook.com.vn'}])
        with patch('web.cards.search_community_books', AsyncMock(return_value=report)), \
             patch('web.cards.openlibrary_book', AsyncMock(return_value=(discord.Embed(), library_view))):
            _, view = await book(None, 'Morisaki', '1')
        self.assertEqual(len(view.children), 2)
        self.assertEqual(view.children[1].label, 'Open Library')

    async def test_saved_match_still_runs_combined_book_search(self):
        ctx = MagicMock()
        ctx.guild.id = 1
        ctx.defer = AsyncMock()
        ctx.send = AsyncMock()
        saved = {'title': 'Morisaki', 'url': 'https://dtv-ebook.com.vn/morisaki.html'}
        with patch('web.cards.search_curated_resources', AsyncMock(return_value=[saved])), \
             patch('web.cards.book', AsyncMock(return_value=(discord.Embed(), discord.ui.View()))) as search:
            await send_links(ctx, query='Morisaki', kind='books')
        search.assert_awaited_once()
        self.assertEqual(search.call_args.kwargs['guild_id'], 1)
        ctx.send.assert_awaited_once()
