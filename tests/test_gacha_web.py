import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiohttp.test_utils import TestClient, TestServer

from tests import test_intake as fixtures
from web.dashboard import Dashboard, create_token

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"
OWNER_UID = 756384220825518190


class GachaWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await fixtures.IntakeWebTests.asyncSetUp(self)
        self.addAsyncCleanup(fixtures.IntakeWebTests.asyncTearDown, self)
        self.dash = Dashboard(SimpleNamespace(guilds=[]))
        self.dash._sync_streak_cards = AsyncMock()
        app = await self.dash.build_app()
        self.web = TestClient(TestServer(app))
        await self.web.start_server()
        self.addAsyncCleanup(self.web.close)

    def test_catalog_files_compact_and_complete(self):
        ex_path = WEB_ROOT / "gacha_exercises.json"
        food_path = WEB_ROOT / "gacha_food.json"
        self.assertTrue(ex_path.exists())
        self.assertTrue(food_path.exists())
        self.assertLess(ex_path.stat().st_size + food_path.stat().st_size, 1_100_000)

        exercises = json.loads(ex_path.read_text(encoding="utf-8"))
        foods = json.loads(food_path.read_text(encoding="utf-8"))
        self.assertGreater(len(exercises), 1000)
        self.assertGreater(len(foods), 100)
        countries = {f["c"] for f in foods}
        self.assertTrue({"vn", "cn", "jp", "kr", "fr", "gb"}.issubset(countries))

    async def test_other_user_can_access_gacha_and_unauthenticated_gets_403(self):
        tok = create_token(12345)
        for route in ("/battle-gym", "/gacha"):
            res = await self.web.get(f"{route}?token={tok}")
            self.assertEqual(res.status, 200)
            html = await res.text()
            self.assertIn('"gachaAllowed": true', html)
            self.assertIn(">Gacha</a>", html)

        r_boot = await self.web.get(f"/api/gacha/bootstrap?token={tok}")
        self.assertEqual(r_boot.status, 200)
        self.web.session.cookie_jar.clear()
        r_anon = await self.web.get("/api/gacha/bootstrap")
        self.assertEqual(r_anon.status, 403)
        r_roll_anon = await self.web.post("/api/gacha/roll", json={"machine": "food", "mode": "single"})
        self.assertEqual(r_roll_anon.status, 403)

    async def test_owner_can_use_food_and_gym_gacha_machines(self):
        tok = create_token(OWNER_UID)
        res = await self.web.get(f"/battle-gym?token={tok}")
        self.assertEqual(res.status, 200)
        html = await res.text()
        self.assertIn('"gachaAllowed": true', html)

        boot = await self.web.get(f"/api/gacha/bootstrap?token={tok}")
        self.assertEqual(boot.status, 200)
        bdata = await boot.json()
        self.assertGreater(bdata["counts"]["food"], 100)
        self.assertGreater(bdata["counts"]["gym"], 1000)
        self.assertNotIn("nhau", [m["id"] for m in bdata["mealTypes"]])

        # Food 1 meal
        rf1 = await self.web.post(
            f"/api/gacha/roll?token={tok}",
            json={"machine": "food", "mode": "single", "country": "vn", "mealType": "lunch"},
        )
        self.assertEqual(rf1.status, 200)
        df1 = await rf1.json()
        self.assertEqual(len(df1["items"]), 1)
        self.assertEqual(df1["items"][0]["country"], "vn")

        # Food 1 day (3 slots)
        rf3 = await self.web.post(
            f"/api/gacha/roll?token={tok}",
            json={"machine": "food", "mode": "multi", "country": "fr", "mealType": "all"},
        )
        self.assertEqual(rf3.status, 200)
        df3 = await rf3.json()
        self.assertEqual(len(df3["items"]), 3)
        self.assertEqual([x["slot"] for x in df3["items"]], ["Bữa sáng", "Bữa trưa", "Bữa tối"])

        # Gym 1 exercise
        rg1 = await self.web.post(
            f"/api/gacha/roll?token={tok}",
            json={"machine": "gym", "mode": "single", "muscle": "chest"},
        )
        self.assertEqual(rg1.status, 200)
        dg1 = await rg1.json()
        self.assertEqual(len(dg1["items"]), 1)
        self.assertEqual(dg1["items"][0]["bodyPart"], "chest")
        self.assertTrue(dg1["items"][0]["gifUrl"].endswith(".gif"))

        # Gym 5 exercises
        rg5 = await self.web.post(
            f"/api/gacha/roll?token={tok}",
            json={"machine": "gym", "mode": "multi", "muscle": "all"},
        )
        self.assertEqual(rg5.status, 200)
        dg5 = await rg5.json()
        self.assertEqual(len(dg5["items"]), 5)
        self.assertEqual(len({x["id"] for x in dg5["items"]}), 5)

        # Catalog pagination
        cat = await self.web.get(f"/api/gacha/catalog?machine=gym&muscle=legs&page=1&pageSize=12&token={tok}")
        self.assertEqual(cat.status, 200)
        cdata = await cat.json()
        self.assertEqual(len(cdata["items"]), 12)
        self.assertGreater(cdata["total"], 50)

        # Calisthenics (Body weight) mode roll + catalog filter
        rcal = await self.web.post(
            f"/api/gacha/roll?token={tok}",
            json={"machine": "gym", "mode": "multi", "muscle": "all", "style": "calisthenics"},
        )
        self.assertEqual(rcal.status, 200)
        dcal = await rcal.json()
        self.assertEqual(len(dcal["items"]), 5)
        for ex in dcal["items"]:
            self.assertEqual(ex["equipment"], "body weight")
            self.assertTrue(ex["gifUrl"].endswith(".gif"))

        cat_cal = await self.web.get(f"/api/gacha/catalog?machine=gym&muscle=all&style=calisthenics&page=1&pageSize=12&token={tok}")
        self.assertEqual(cat_cal.status, 200)
        ccal = await cat_cal.json()
        self.assertEqual(ccal["total"], 325)
        self.assertTrue(all(x["equipment"] == "body weight" for x in ccal["items"]))
