import unittest
from unittest.mock import AsyncMock, patch
from web.cards import openlibrary_book as book, book_card, movie_card, send_links


class CardTests(unittest.IsolatedAsyncioTestCase):
    async def test_unrelated_openlibrary_book_is_rejected(self):
        with patch('web.cards.fetch', AsyncMock(return_value={'docs': [
            {'title': 'Người Thầy Dạy Búp Bê (Tập Truyện)', 'cover_i': 123}
        ]})), patch('web.cards.get_curated_resources', AsyncMock(return_value=[
            {'url': 'https://dtv-ebook.com.vn/morisaki_8671.html'}
        ])):
            card, view = await book(None, 'Kỳ án ánh trăng', guild_id='1')
        self.assertIn('Kỳ án ánh trăng', card.title)
        self.assertFalse(card.image.url)
        self.assertTrue(any('site%3Adtv-ebook.com.vn' in button.url for button in view.children))

    async def test_matching_title_precedes_unrelated_cover(self):
        with patch('web.cards.fetch', AsyncMock(return_value={'docs': [
            {'title': 'Người Thầy Dạy Búp Bê', 'cover_i': 123},
            {'title': 'Kỳ án ánh trăng', 'author_name': ['Tác giả']}
        ]})), patch('web.cards.get_curated_resources', AsyncMock(return_value=[])):
            card, view = await book(None, 'Kỳ án ánh trăng', guild_id='1')
        self.assertEqual(card.title, 'Kỳ án ánh trăng')

    async def test_book_cover_and_direct_link(self):
        card, view = book_card({'volumeInfo': {'title': 'Alice', 'authors': ['Lewis Carroll'],
            'pageCount': 212, 'previewLink': 'https://books.google.com/books?id=123',
            'imageLinks': {'thumbnail': 'https://books.google.com/cover.jpg'}}})
        self.assertEqual(card.title, 'Alice')
        self.assertTrue(card.image.url)
        self.assertEqual(len(view.children), 1)
        self.assertIn('id=123', view.children[0].url)

    async def test_movie_layout_and_trailer(self):
        card, view = movie_card({'id': 155, 'title': 'The Dark Knight', 'release_date': '2008-07-16',
            'runtime': 152, 'poster_path': '/poster.jpg', 'backdrop_path': '/scene.jpg',
            'videos': {'results': [{'site': 'YouTube', 'type': 'Trailer', 'key': 'abc123'}]}}, 1)
        self.assertEqual(card.title, 'The Dark Knight (2008)')
        self.assertTrue(card.thumbnail.url)
        self.assertTrue(card.image.url)
        self.assertTrue(any(getattr(b, 'url', '') == 'https://www.youtube.com/watch?v=abc123' for b in view.children))

    async def test_missing_credentials(self):
        ctx = AsyncMock()
        with patch.dict('os.environ', {}, clear=True):
            await send_links(ctx, 'The Dark Knight', 'movies')
        self.assertIn('TMDB_READ_ACCESS_TOKEN', ctx.send.call_args.args[0])
        ctx.defer.assert_awaited_once()
