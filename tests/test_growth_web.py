import time
import unittest
from datetime import datetime, time as daytime
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient,TestServer

from config import local_now,settings
from db.database import connection
from tests import test_intake as fixtures
from web.battle_gym import COUNTDOWN,REPORT_TTL,install_battle
from web.dashboard import create_token,verify_token
from web.session import install_sessions


class GrowthWebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await fixtures.IntakeWebTests.asyncSetUp(self)
        self.addAsyncCleanup(fixtures.IntakeWebTests.asyncTearDown,self)
        self.dash=self.api.dashboard
        self.dash._sync_streak_cards=AsyncMock()
        app=web.Application()
        install_sessions(app,verify_token)
        install_battle(app,self.dash)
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

    async def test_battle_lifecycle_retry_reload_and_single_gym_credit(self):
        clock=[int(datetime.combine(local_now().date(),daytime(12),settings.timezone).timestamp())]
        def wall():return datetime.fromtimestamp(clock[0],settings.timezone)
        with patch.dict('os.environ',{'BATTLE_MATCH_ENABLED':'1','BATTLE_GYM_CREDIT':'1','ALLOW_ALL_TESTERS':'true'}), \
             patch('web.battle_gym.epoch',side_effect=lambda:clock[0]),patch('web.battle_gym.local_now',side_effect=wall):
            for expected_credit in (True,False):
                status,created=await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side')
                self.assertEqual(status,200);rid=created['roomId']
                self.assertEqual((await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side'))[1]['roomId'],rid)
                self.assertEqual((await self.call('battle-gym',3))[1]['rooms'],[])
                self.assertEqual((await self.call('battle-gym',3,action='ready',roomId=rid,ready=True))[0],404)
                self.assertEqual((await self.call('battle-gym',2,action='join',roomId=rid))[0],200)
                self.assertEqual((await self.call('battle-gym',3,action='join',roomId=rid))[0],404)
                for uid in (1,2):self.assertEqual((await self.call('battle-gym',uid,action='ready',roomId=rid,ready=True))[0],200)
                self.assertEqual((await self.call('battle-gym'))[1]['rooms'][0]['state'],'countdown')
                self.assertEqual((await self.call('battle-gym',action='score',roomId=rid,reps=6))[0],409)
                clock[0]+=COUNTDOWN+1
                self.assertEqual((await self.call('battle-gym',2))[1]['rooms'][0]['state'],'running')
                clock[0]+=30
                self.assertEqual((await self.call('battle-gym'))[1]['rooms'][0]['state'],'reporting')
                self.assertEqual((await self.call('battle-gym',action='score',roomId=rid,reps=6))[0],200)
                self.assertEqual((await self.call('battle-gym',action='score',roomId=rid,reps=6))[0],200)
                self.assertEqual((await self.call('battle-gym',action='score',roomId=rid,reps=7))[0],409)
                self.assertEqual((await self.call('battle-gym',2))[1]['rooms'][0]['players'][0]['reps'],None)
                status,p=await self.call('battle-gym',2,action='score',roomId=rid,reps=5)
                self.assertEqual(status,200);room=p['data']['rooms'][0];self.assertEqual((room['state'],room['winnerId']),('finished','1'))
                self.assertEqual([r['gymCredit'] for r in room['players']],[expected_credit,expected_credit])
                if expected_credit:
                    async with connection() as db:
                        self.assertEqual(len(await db.execute_fetchall("SELECT 1 FROM daily_target_completion WHERE category_name='gym'")),2)
                        await db.execute("DELETE FROM daily_target_completion WHERE category_name='gym'")
                        await db.commit()
                clock[0]+=1
            async with connection() as db:
                self.assertEqual(await db.execute_fetchall("SELECT 1 FROM daily_target_completion WHERE category_name='gym'"),[])
                self.assertEqual(await db.execute_fetchall('SELECT 1 FROM voice_time_tracking'),[])

    async def test_battle_flag_and_timeout_never_touch_gym(self):
        with patch.dict('os.environ',{'BATTLE_MATCH_ENABLED':'0'}):
            self.assertEqual((await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side'))[0],503)
        clock=[1000000]
        with patch.dict('os.environ',{'BATTLE_MATCH_ENABLED':'1'}),patch('web.battle_gym.epoch',side_effect=lambda:clock[0]):
            rid=(await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side'))[1]['roomId']
            await self.call('battle-gym',2,action='join',roomId=rid)
            for uid in (1,2):await self.call('battle-gym',uid,action='ready',roomId=rid,ready=True)
            clock[0]+=COUNTDOWN+30+REPORT_TTL+1
            self.assertEqual((await self.call('battle-gym',action='score',roomId=rid,reps=6))[0],409)
            self.assertEqual((await self.call('battle-gym'))[1]['rooms'][0]['reason'],'score_timeout')
            rid=(await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side'))[1]['roomId']
            self.assertEqual((await self.call('battle-gym',action='leave',roomId=rid))[1]['data']['rooms'][0]['reason'],'left')
        async with connection() as db:
            self.assertEqual(await db.execute_fetchall('SELECT 1 FROM daily_target_completion'),[])

    async def test_battle_state_survives_new_app_and_late_match_cannot_credit(self):
        clock=[int(datetime.combine(local_now().date(),daytime(22,59,55),settings.timezone).timestamp())]
        with patch.dict('os.environ',{'BATTLE_MATCH_ENABLED':'1','BATTLE_GYM_CREDIT':'1'}), \
             patch('web.battle_gym.epoch',side_effect=lambda:clock[0]), \
             patch('web.battle_gym.local_now',side_effect=lambda:datetime.fromtimestamp(clock[0],settings.timezone)):
            rid=(await self.call('battle-gym',action='create',duration=30,exercise='bodyweight_squat_side'))[1]['roomId']
            await self.call('battle-gym',2,action='join',roomId=rid)
            for uid in (1,2):await self.call('battle-gym',uid,action='ready',roomId=rid,ready=True)
            new_app=web.Application();install_battle(new_app,self.dash)
            async with TestClient(TestServer(new_app)) as restarted:
                def url(uid):return '/api/battle-gym?token='+create_token(uid)
                state=(await (await restarted.get(url(2))).json())['rooms'][0]
                self.assertEqual((state['id'],state['state']), (rid,'countdown'))
                clock[0]+=COUNTDOWN+30
                for uid in (1,2):
                    response=await restarted.post(url(uid),json={'action':'score','roomId':rid,'reps':5})
                    self.assertEqual(response.status,200)
                self.assertEqual((await response.json())['data']['rooms'][0]['state'],'finished')
            async with connection() as db:
                self.assertEqual(await db.execute_fetchall('SELECT 1 FROM daily_target_completion'),[])
