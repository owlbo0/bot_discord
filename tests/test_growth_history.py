import unittest
from datetime import timedelta

from config import local_now
from db.database import connection
from tests import test_intake as fixtures
from web.dashboard import dashboard_data


class HistoryTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.IntakeWebTests.asyncSetUp
    asyncTearDown = fixtures.IntakeWebTests.asyncTearDown

    async def test_history_uses_daily_snapshot_not_new_target(self):
        today = local_now().date()
        async with connection() as db:
            await db.execute("INSERT OR REPLACE INTO user_targets(discord_id,category_name,target_value) VALUES('1','gym','2h')")
            for days, target in [(0, 1800), (1, 1800), (2, 0)]:
                await db.execute("INSERT INTO voice_time_tracking(discord_id,category_name,calendar_date,seconds_spent,target_seconds) VALUES('1','gym',?,900,?)", ((today-timedelta(days=days)).isoformat(),target))
            await db.commit()
        result = await dashboard_data('1')
        self.assertEqual(result['categorySeries']['gym'][-3:], [None,50,12])
        self.assertEqual(result['series']['gym'][-3:], [.25,.25,.25])
