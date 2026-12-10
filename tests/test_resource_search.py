import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from db import database


class ResourceSearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_accented_query_matches_existing_slug_and_respects_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(database, 'DB_PATH', Path(directory) / 'test.sqlite'):
                async with database.connection() as db:
                    await db.executescript(database.SCHEMA)
                url = 'https://dtv-ebook.com.vn/nhung-giac-mo-o-hieu-sach-morisaki-8671.html'
                for guild, kind in [('1', 'book'), ('2', 'book'), ('1', 'manga')]:
                    await database.add_curated_resource(
                        guild, '42', kind, 'Nhung Giac Mo O Hieu Sach Morisaki 8671.Html',
                        url if (guild, kind) == ('1', 'book') else url + f'?guild={guild}&kind={kind}'
                    )
                results = await database.search_curated_resources(
                    '1', 'book', 'Những Giấc Mơ Ở Hiệu Sách Morisaki'
                )
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0]['url'], url)
                self.assertEqual(results[0]['guild_id'], '1')
                self.assertEqual(results[0]['kind'], 'book')
                self.assertEqual(await database.search_curated_resources('1', 'book', 'không tồn tại'), [])
                self.assertEqual(await database.search_curated_resources('1', 'book', '...'), [])
