import time
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from db.database import connection
from tests import test_intake as fixtures
from web.dashboard import create_token, verify_token
from web.session import install_sessions


class GrowthWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await fixtures.IntakeWebTests.asyncSetUp(self)
        self.addAsyncCleanup(fixtures.IntakeWebTests.asyncTearDown, self)
        self.dash = self.api.dashboard
        self.dash._sync_streak_cards = AsyncMock()
        app = web.Application()
        install_sessions(app, verify_token)
        app.router.add_get('/dashboard',self.dash.handle_dashboard)
        app.router.add_get('/api/dashboard',self.dash.api_dashboard)
        app.router.add_post('/api/complete',self.dash.api_complete)
        self.web=TestClient(TestServer(app));await self.web.start_server()
        self.addAsyncCleanup(self.web.close)
        async with connection() as db:
            await db.execute("INSERT INTO users(discord_id,username) VALUES('3','Guest')")
            await db.execute("INSERT INTO user_targets(discord_id,category_name,target_value) VALUES('1','gym','30m'),('2','gym','30m'),('1','drink','2L')")
            await db.commit()

    async def call(self,path,uid=1,**body):
        url=f'/api/{path}?token={create_token(uid)}'
        res=await (self.web.post(url,json=body) if body else self.web.get(url))
        return res.status,await res.json()

    async def test_link_exchanges_cookie_and_keeps_session_after_link_expiry(self):
        link=create_token(1,lifetime=5)
        res=await self.web.get('/dashboard?token='+link,allow_redirects=False)
        self.assertEqual(res.status,303);self.assertEqual(res.headers['Location'],'/dashboard')
        self.assertIn('HttpOnly',res.headers['Set-Cookie']);self.assertIn('SameSite=Lax',res.headers['Set-Cookie'])
        with patch('web.dashboard.time.time',return_value=time.time()+10):
            self.assertIsNone(verify_token(link))
            self.assertEqual((await self.web.get('/api/dashboard')).status,200)
            expired_page=await self.web.get('/dashboard?token='+link,allow_redirects=False)
            self.assertEqual(expired_page.status,303);self.assertEqual(expired_page.headers['Location'],'/dashboard')
            self.assertEqual((await self.web.get('/api/dashboard?token='+link)).status,403)
            self.assertEqual((await self.web.post('/api/complete',headers={'Origin':'https://outside.invalid'},json={'category':'drink','done':True})).status,403)
            origin=str(self.web.make_url('/').origin())
            self.assertEqual((await self.web.post('/api/complete',headers={'Origin':origin},json={'category':'drink','done':True})).status,200)
            self.assertEqual((await self.web.post('/api/session/logout',headers={'Origin':origin})).status,200)
            self.assertEqual((await self.web.get('/api/dashboard')).status,403)

    async def test_old_link_redirect_preserves_url_state_and_new_link_switches_identity(self):
        res=await self.web.get('/battle-gym?room=012345abcdef&token='+create_token(1),allow_redirects=False)
        self.assertEqual(res.headers['Location'],'/battle-gym?room=012345abcdef')
        await self.web.get('/dashboard?token='+create_token(2))
        self.assertEqual((await (await self.web.get('/api/dashboard')).json())['username'],'Lan')
        with patch('web.session.time.time',return_value=time.time()+31*24*3600):
            self.assertEqual((await self.web.get('/api/dashboard')).status,403)
