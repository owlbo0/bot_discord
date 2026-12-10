import unittest
import asyncio
from unittest.mock import AsyncMock, patch
import db.database as database
from tests import test_intake as fixtures
from utils.intake_ai import IntakeError
from utils.meal_profile import validate_profile, normalize_plan
from web.dashboard import create_token

def profile():
    return dict(gender='male',age=20,height_cm='172,5',weight_kg='65.7',activity=1.375,goal_type='maintain',goal_weight_change=0,meals_count=3,preference='Không cay',expectedRevision=0)

def plan():
    return {'plan_name':'Thực đơn thử','target_calories':9999,'protein_g':999,'carbs_g':999,'fat_g':999,'fiber_g':999,
            'meals':[{'meal_type':name,'calories':9999,'items':[dict(name='Món thử',portion='1 phần',calories=100,protein_g=5,carbs_g=10,fat_g=2,fiber_g=1)]} for name in ('Sáng','Trưa','Tối')]}

class ProfileValidationTests(unittest.TestCase):
    def test_profile_decimal_and_invalid_inputs(self):
        p=validate_profile(profile());self.assertEqual(p['height_cm'],172.5);self.assertEqual(p['weight_kg'],65.7)
        for key,value in [('age',20.5),('age',True),('height_cm','1.72'),('weight_kg','NaN'),('activity',1.4),('goal_type','unknown'),('meals_count',2.5)]:
            with self.subTest(key=key),self.assertRaises(IntakeError):validate_profile(profile()|{key:value})
    def test_plan_recomputes_all_totals(self):
        cleaned=normalize_plan(plan());self.assertEqual(cleaned['target_calories'],300);self.assertEqual(cleaned['fiber_g'],3);self.assertEqual(cleaned['carbs_g'],30)
        bad=plan();bad['meals'][0]['items'][0]['calories']=float('inf')
        with self.assertRaises(IntakeError):normalize_plan(bad)
        with self.assertRaises(IntakeError):normalize_plan(plan(),expected_meals=2)

class MealProfileWebTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp=fixtures.IntakeWebTests.asyncSetUp
    asyncTearDown=fixtures.IntakeWebTests.asyncTearDown
    async def post(self,path,body,uid=1):
        r=await self.client.post('/api/meal/'+path+'?token='+create_token(uid),json=body);return r.status,await r.json()
    async def get(self,uid=1):
        r=await self.client.get('/api/record?token='+create_token(uid));return await r.json()
    async def save(self,**changes):return await self.post('profile',profile()|changes)
    async def draft(self,uid=1):
        r=await self.client.get('/api/meal/draft?token='+create_token(uid));return await r.json()
    async def settled(self):
        for _ in range(100):
            result=await self.draft()
            if result['state']!='running':return result
            await asyncio.sleep(.01)
        self.fail('Job did not settle')
    async def test_background_job_navigation_duplicate_private_edits_and_confirm(self):
        await self.save();gate=asyncio.Event()
        async def delayed(*args,**kwargs):await gate.wait();return plan()
        with patch('web.intake.suggest_meal_plan',side_effect=delayed) as ai:
            code,job=await self.post('start',{});self.assertEqual(code,200);self.assertEqual(job['state'],'running')
            self.assertEqual((await self.draft())['state'],'running')
            self.assertEqual((await self.draft(2))['state'],'idle')
            self.assertEqual((await self.post('start',{}))[1]['jobId'],job['jobId'])
            gate.set();ready=await self.settled();self.assertEqual(ready['state'],'ready');self.assertEqual(ai.call_count,1)
        edited=ready['plan'];edited['meals'][0]['items'][0]['calories']=200
        payload={'jobId':ready['jobId'],'plan':edited,'profileRevision':1}
        self.assertFalse((await self.post('draft',payload,uid=2))[1]['ok'])
        self.assertTrue((await self.post('draft',payload))[1]['ok'])
        self.assertEqual((await self.draft())['plan']['target_calories'],400)
        from web.intake import IntakeAPI
        self.assertEqual((await IntakeAPI(self.api.dashboard).draft_state('1'))['plan']['target_calories'],400)
        self.assertIsNone((await self.get())['todayMeal'])
        await self.post('confirm',{'plan':edited,'profileRevision':1})
        self.assertEqual((await self.draft())['state'],'idle')
        self.assertFalse((await self.post('draft',payload))[1]['ok'])
    async def test_job_error_is_retryable_and_keeps_previous_draft(self):
        await self.save()
        with patch('web.intake.suggest_meal_plan',AsyncMock(return_value=plan())):
            await self.post('start',{});first=await self.settled()
        with patch('web.intake.suggest_meal_plan',AsyncMock(side_effect=IntakeError('AI overloaded'))):
            await self.post('start',{});failed=await self.settled()
        self.assertEqual(failed['state'],'error');self.assertEqual(failed['plan'],first['plan'])
        with patch('web.intake.suggest_meal_plan',AsyncMock(return_value=plan())):
            await self.post('start',{});self.assertEqual((await self.settled())['state'],'ready')
        await self.post('discard',{'jobId':(await self.draft())['jobId']})
        self.assertEqual((await self.draft())['state'],'idle')
    async def test_profile_persistence_owner_and_revision(self):
        code,result=await self.save(userId='2');self.assertEqual(code,200);self.assertEqual(result['data']['mealProfile']['revision'],1)
        self.assertEqual((await self.get())['mealProfile']['weight_kg'],65.7);self.assertIsNone((await self.get(2))['mealProfile'])
        self.assertEqual((await self.save(weight_kg=63.7,expectedRevision=1))[0],200)
        self.assertEqual((await self.save(weight_kg=99,expectedRevision=1))[0],409)
        self.assertEqual((await self.save(age=20.5,expectedRevision=2))[0],400)
        self.assertEqual((await self.get())['mealProfile']['weight_kg'],63.7)
    async def test_generate_uses_db_profile_and_does_not_save_draft(self):
        await self.save()
        with patch('web.intake.suggest_meal_plan',AsyncMock(return_value=plan())) as ai:
            code,result=await self.post('today',{'weight_kg':249,'userId':'2'});self.assertEqual(code,200)
            self.assertEqual(result['plan']['target_calories'],300);self.assertIn('65.7',ai.call_args.kwargs['body_info']);self.assertEqual(ai.call_args.args[3],3)
        data=await self.get();self.assertIsNone(data['todayMeal']);self.assertEqual(data['savedPlans'],[])
    async def test_missing_profile_bad_ai_or_failure_never_saves(self):
        self.assertEqual((await self.post('today',{}))[0],400);await self.save()
        with patch('web.intake.suggest_meal_plan',AsyncMock(return_value={'meals':[]})):
            self.assertEqual((await self.post('today',{}))[0],400)
        await self.post('confirm',{'plan':plan(),'profileRevision':1})
        with patch('web.intake.suggest_meal_plan',AsyncMock(side_effect=IntakeError('AI overloaded'))):
            self.assertEqual((await self.post('today',{}))[0],400)
        self.assertEqual((await self.get())['todayMeal']['target_calories'],300)
    async def test_confirm_recomputes_edits_and_is_idempotent_private(self):
        await self.save();edited=plan()
        for meal in edited['meals']:
            for key in ('calories','protein_g','carbs_g','fat_g','fiber_g'):meal['items'][0][key]*=2
        for _ in range(2):code,result=await self.post('confirm',{'plan':edited,'profileRevision':1,'userId':'2'})
        self.assertEqual(code,200);p=result['data']['todayMeal']
        self.assertEqual([p[k] for k in ('target_calories','carbs_g','protein_g','fat_g','fiber_g')],[600,60,30,12,6])
        self.assertEqual(len(result['data']['savedPlans']),1);self.assertIsNone((await self.get(2))['todayMeal'])
        async with database.connection() as db:
            self.assertEqual(await db.execute_fetchall('SELECT * FROM nutrition_entries'),[])
            self.assertEqual((await db.execute_fetchall("SELECT current_streak FROM users WHERE discord_id='1'"))[0]['current_streak'],3)
    async def test_changed_profile_invalidates_old_draft_and_identical_plan_updates_revision(self):
        await self.save();await self.post('confirm',{'plan':plan(),'profileRevision':1});await self.save(weight_kg=63.7,expectedRevision=1)
        self.assertEqual((await self.post('confirm',{'plan':plan(),'profileRevision':1}))[0],409)
        code,result=await self.post('confirm',{'plan':plan(),'profileRevision':2});self.assertEqual(code,200);self.assertEqual(result['data']['todayMeal']['profileRevision'],2)
    async def test_delete_current_plan_owner_only_keeps_profile(self):
        await self.save();_,p=await self.post('confirm',{'plan':plan(),'profileRevision':1});pid=p['data']['savedPlans'][0]['id']
        self.assertEqual((await self.post('delete',{'id':pid},uid=2))[0],404);self.assertIsNotNone((await self.get())['todayMeal'])
        self.assertEqual((await self.post('delete',{'id':pid}))[0],200);self.assertIsNone((await self.get())['todayMeal']);self.assertIsNotNone((await self.get())['mealProfile'])
    async def test_item_estimate_and_shared_quota(self):
        with patch('web.intake.generate_json',AsyncMock(return_value=plan()['meals'][0]['items'][0])):
            code,p=await self.post('item',{'name':'Món mới','portion':'1 bát'});self.assertEqual(code,200);self.assertEqual(p['item']['calories'],100)
        async with database.connection() as db:
            await db.execute('INSERT OR REPLACE INTO intake_ai_usage VALUES(?,?,30)',('1',self.today));await db.commit()
        self.assertEqual((await self.post('item',{'name':'Món mới','portion':'1 bát'}))[0],429)
    async def test_all_new_routes_require_token(self):
        for path in ('profile','today','confirm','item','start','draft','discard'):
            r=await self.client.post('/api/meal/'+path+'?token='+create_token(1,lifetime=-1),json={});self.assertEqual(r.status,403)
