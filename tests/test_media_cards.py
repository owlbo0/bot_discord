import unittest
from unittest.mock import AsyncMock, patch
from web.cards import book_card, movie_card, send_links


class CardTests(unittest.IsolatedAsyncioTestCase):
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
