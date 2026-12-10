import unittest
from io import BytesIO
from PIL import Image
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from db.database import connection
from tests import test_intake as fixtures
from web.dashboard import create_token
from web.note import install_note


class NoteTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.IntakeWebTests.asyncSetUp
    asyncTearDown = fixtures.IntakeWebTests.asyncTearDown

    async def test_options_empty_groups_and_images_are_private(self):
        app=web.Application()
        install_note(app,self.api.dashboard)
        tid='d'*32
        async with TestClient(TestServer(app)) as client:
            token='?token='+create_token(1)
            other='?token='+create_token(2)
            api='/api/note'
            async def post(**body):
                return await client.post(api+token,json=body)
            self.assertEqual((await post(action='group',name='Sprint trống')).status,200)
            self.assertEqual((await post(action='group_color',name='Sprint trống',color='brown')).status,200)
            res=await post(action='rename_sprint',old='Sprint trống',new='Sprint 2')
            prefs=(await res.json())['preferences']
            self.assertEqual(prefs['groups'],['Sprint 2'])
            self.assertEqual(prefs['group_colors'],{'Sprint 2':'brown'})
            self.assertEqual((await post(action='view_settings',group='status',wrap=False)).status,200)
            self.assertEqual((await post(action='options',kind='status',options={'xabc123':{'label':'Đợi phản hồi','color':'yellow'}})).status,200)
            self.assertEqual((await post(action='add',id=tid,title='Việc',status='xabc123')).status,200)
            response=await client.get(api+other)
            self.assertEqual((await response.json())['preferences'],{})
            image_url=f'{api}/image/{tid}/cover'
            self.assertEqual((await client.post(image_url+token,data=b'not an image')).status,400)
            buf=BytesIO()
            Image.new('RGB',(4,4),'blue').save(buf,'PNG')
            self.assertEqual((await client.post(image_url+other,data=buf.getvalue())).status,404)
            saved=await client.post(image_url+token,data=buf.getvalue())
            self.assertEqual((await saved.json())['tasks'][0]['images'],['cover'])
            self.assertEqual((await client.get(image_url+other)).status,404)
            image=await client.get(image_url+token)
            self.assertEqual(image.content_type,'image/jpeg')
            self.assertEqual(image.headers['Cache-Control'],'no-store')
            self.assertEqual((await post(action='inline',id=tid,field='status',value='done')).status,200)
            self.assertEqual((await post(action='inline',id=tid,field='sprint',value='Sprint 2')).status,200)
            self.assertEqual((await post(action='inline',id=tid,field='priority',value='unknown')).status,400)
            self.assertEqual((await post(action='trash_group',name='Sprint 2')).status,200)
            group_trash=await (await client.get(api+token)).json()
            self.assertEqual(group_trash['tasks'],[])
            self.assertEqual(group_trash['trash'][0]['extra']['trash_group'],'Sprint 2')
            self.assertEqual((await post(action='restore_group',name='Sprint 2')).status,200)
            self.assertEqual((await post(action='trash',id=tid)).status,200)
            self.assertEqual((await client.post(api+other,json={'action':'restore','id':tid})).status,404)
            restored=await (await post(action='restore',id=tid)).json()
            self.assertEqual(restored['tasks'][0]['done'],1)
            self.assertEqual(restored['tasks'][0]['images'],['cover'])
            icon_url=f'{api}/image/{tid}/icon'
            self.assertEqual((await client.post(icon_url+token,data=buf.getvalue())).status,200)
            edit=dict(action='edit',id=tid,title='Việc',status='done',cover='violet',remove_images=['cover'])
            self.assertEqual((await client.post(api+other,json=edit)).status,404)
            self.assertEqual((await client.get(image_url+token)).status,200)
            result=await post(**edit)
            self.assertEqual(result.status,200)
            task=(await result.json())['tasks'][0]
            self.assertEqual(task['images'],['icon'])
            self.assertEqual(task['extra']['cover'],'violet')
            self.assertEqual((await client.get(image_url+token)).status,404)

    async def test_tracker_preserves_old_tasks_and_is_private(self):
        app = web.Application()
        install_note(app, self.api.dashboard)
        old, new = 'a'*32, 'b'*32
        async with connection() as db:
            await db.execute("INSERT INTO note_tasks VALUES('1',?,'Việc cũ',1)",(old,))
            await db.commit()
        async with TestClient(TestServer(app)) as client:
            url = '/api/note?token='+create_token(1)
            peer = '/api/note?token='+create_token(2)
            initial = await (await client.get(url)).json()
            self.assertEqual(initial['tasks'][0]['status'],'done')
            task = dict(id=new,title='Bài tập',status='review',category='Toán',priority='high',due_date='2026-12-01',sprint='Sprint 1',start_date='2026-11-29',estimated='2.5')
            for _ in range(2):
                self.assertEqual((await client.post(url,json=task|{'action':'add'})).status,200)
            self.assertEqual((await client.post(peer,json=task|{'action':'edit'})).status,404)
            self.assertEqual((await client.post(url,json=task|{'action':'edit','due_date':'2026-02-31'})).status,400)
            self.assertEqual((await client.post(url,json=task|{'action':'edit','start_date':'2026-12-03'})).status,400)
            comment=dict(action='comment',id=new,commentId='c'*32,message='Đã lên kế hoạch')
            self.assertEqual((await client.post(peer,json=comment)).status,404)
            for _ in range(2):
                self.assertEqual((await client.post(url,json=comment)).status,200)
            self.assertEqual((await client.post(url,json=dict(action='rename_sprint',id=new,old='Sprint 1',new='Ôn thi'))).status,200)
            await client.post(url,json={'action':'check','id':new,'done':True})
            saved = (await (await client.get(url)).json())['tasks']
            self.assertEqual(len(saved),2)
            self.assertEqual((saved[0]['status'],saved[0]['due_date']),('done','2026-12-01'))
            self.assertEqual(saved[0]['extra']['sprint'],'Ôn thi')
            self.assertEqual(saved[0]['extra']['estimated'],'2.5')
            self.assertEqual(len(saved[0]['extra']['comments']),1)
            self.assertEqual((await (await client.get(peer)).json())['tasks'],[])
            self.assertEqual((await client.get('/api/note')).status,403)

            # Rich text notes CRUD + HTML XSS sanitization + per-user isolation
            doc_id = 'd' * 32
            dirty_html = '<h1>Tiêu đề</h1><p><span style="font-size:26px;color:#3d5a80;background-color:#ffd54f">Nội dung</span><script>alert(1)</script><img src=x onerror=alert(2)></p>'
            res_save = await client.post(url, json={'action': 'save_doc', 'id': doc_id, 'title': 'Ghi chú Toán', 'content': dirty_html})
            self.assertEqual(res_save.status, 200)
            docs = (await res_save.json())['docs']
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0]['title'], 'Ghi chú Toán')
            self.assertIn('<h1>Tiêu đề</h1>', docs[0]['content'])
            self.assertIn('font-size:26px', docs[0]['content'])
            self.assertIn('color:#3d5a80', docs[0]['content'])
            self.assertNotIn('<script', docs[0]['content'])
            self.assertNotIn('onerror', docs[0]['content'])
            self.assertEqual((await (await client.get(peer)).json())['docs'], [])

            res_del = await client.post(url, json={'action': 'delete_doc', 'id': doc_id})
            self.assertEqual(res_del.status, 200)
            self.assertEqual((await res_del.json())['docs'], [])
