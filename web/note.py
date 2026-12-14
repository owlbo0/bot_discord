"""Private checklist; explicit completion persists independently of streaks."""
import html
from html.parser import HTMLParser
import re
import json
import asyncio
from datetime import date
from aiohttp import web
from config import local_now
from db.database import connection
from utils.intake_ai import IntakeError, normalize_image
from web.notifications import add_user_notification

STATUS_KEYS = {'none','todo','doing','blocked','ready','review','done'}
PRIORITY_KEYS = {'','low','medium','high'}
COLORS = {'default','gray','brown','blue','green','yellow','red','purple','pink','orange'}
IMAGE_LIMIT = 2 * 1024 * 1024
DOC_CONTENT_LIMIT = 60000
DOC_MAX_COUNT = 100
_ALLOWED_HTML_TAGS = {'p', 'br', 'div', 'span', 'h1', 'h2', 'h3', 'b', 'strong', 'i', 'em', 'u', 's', 'ul', 'ol', 'li', 'blockquote'}
_VOID_HTML_TAGS = {'br'}
_ALLOWED_FONTS = {'nunito', 'arial', 'georgia', 'consolas', 'times new roman', 'verdana', 'sans-serif', 'serif', 'monospace'}


async def _notify_completed_background(uid: int, title: str) -> None:
    try:
        await add_user_notification(
            uid,
            title=f"Đã xong: {title[:80]}",
            subtitle="Công việc trong Note",
            kind="note",
            badge="Note",
        )
    except Exception:
        pass


def _clean_css_color(val: str) -> str:
    s = val.strip().lower()
    if s == 'transparent':
        return 'transparent'
    if re.fullmatch(r'#[0-9a-f]{3}|#[0-9a-f]{6}', s):
        return s
    if re.fullmatch(r'rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(?:\s*,\s*(?:0|1|0?\.\d+))?\s*\)', s):
        return s
    return ''


def _clean_inline_style(raw: str) -> str:
    kept = []
    for part in str(raw or '').split(';'):
        if ':' not in part:
            continue
        prop, val = part.split(':', 1)
        prop = prop.strip().lower()
        val = val.strip()
        if not val:
            continue
        if prop in ('color', 'background-color'):
            c = _clean_css_color(val)
            if c:
                kept.append(f'{prop}:{c}')
        elif prop == 'font-size':
            m = re.fullmatch(r'(\d{1,2})(?:\.\d+)?px', val.lower())
            if m:
                px = max(10, min(72, int(m.group(1))))
                kept.append(f'font-size:{px}px')
        elif prop == 'font-family':
            families = []
            for f in val.split(','):
                clean_f = f.strip().strip('"\'').lower()
                if clean_f in _ALLOWED_FONTS:
                    families.append(f'"{clean_f.title()}"' if ' ' in clean_f else clean_f)
            if families:
                kept.append('font-family:' + ','.join(families))
        elif prop == 'font-weight' and val.lower() in ('normal', 'bold', '400', '500', '600', '700', '800', '900'):
            kept.append(f'font-weight:{val.lower()}')
        elif prop == 'font-style' and val.lower() in ('normal', 'italic'):
            kept.append(f'font-style:{val.lower()}')
        elif prop == 'text-decoration' and val.lower() in ('none', 'underline', 'line-through'):
            kept.append(f'text-decoration:{val.lower()}')
    return ';'.join(kept)


class _RichTextSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ('script', 'style', 'iframe', 'object', 'svg'):
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if t == 'font':
            t = 'span'
        if t not in _ALLOWED_HTML_TAGS:
            return
        attr_map = {k.lower(): v or '' for k, v in attrs}
        style_parts = []
        if attr_map.get('style'):
            cleaned = _clean_inline_style(attr_map['style'])
            if cleaned:
                style_parts.append(cleaned)
        if tag.lower() == 'font':
            if attr_map.get('color'):
                c = _clean_css_color(attr_map['color'])
                if c:
                    style_parts.append(f'color:{c}')
            if attr_map.get('face'):
                f = _clean_inline_style('font-family:' + attr_map['face'])
                if f:
                    style_parts.append(f)
        style_attr = f' style="{html.escape(";".join(style_parts), quote=True)}"' if style_parts else ''
        self.out.append(f'<{t}{style_attr}>')
        if t not in _VOID_HTML_TAGS:
            self.stack.append(t)

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ('script', 'style', 'iframe', 'object', 'svg'):
            if self.skip_depth:
                self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        if t == 'font':
            t = 'span'
        if t in _ALLOWED_HTML_TAGS and t not in _VOID_HTML_TAGS and t in self.stack:
            while self.stack:
                top = self.stack.pop()
                self.out.append(f'</{top}>')
                if top == t:
                    break

    def handle_data(self, data):
        if not self.skip_depth:
            self.out.append(html.escape(data))

    def result(self) -> str:
        while self.stack:
            self.out.append(f'</{self.stack.pop()}>')
        return ''.join(self.out)


def sanitize_rich_html(raw: str) -> str:
    parser = _RichTextSanitizer()
    parser.feed(str(raw or ''))
    parser.close()
    return parser.result()


async def _ensure_docs_table(db) -> None:
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS note_docs (
            discord_id TEXT NOT NULL,
            id TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (discord_id, id)
        )
        """
    )


def valid_color(color):
    return isinstance(color, str) and (color in COLORS or bool(re.fullmatch(r'#[0-9a-fA-F]{6}', color)))


def valid_time_or_hours(value):
    if re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value):
        return True
    return bool(re.fullmatch(r'\d+(?:\.\d{1,2})?', value) and float(value) <= 9999)


async def preferences(db, uid):
    rows = await db.execute_fetchall('SELECT payload FROM note_preferences WHERE discord_id=?',(uid,))
    return json.loads(rows[0]['payload']) if rows else {}


def clean_options(options, kind):
    if not isinstance(options,dict) or len(options)>35:
        raise ValueError
    defaults = STATUS_KEYS if kind=='status' else PRIORITY_KEYS
    result = {}
    for key, item in options.items():
        if kind=='tags':
            valid = 1<=len(key)<=40 and ',' not in key and key.strip()==key
        else:
            valid = bool(key) and (key in defaults or re.fullmatch(r'x[a-f0-9]{6}',key))
        if not valid or not isinstance(item,dict):
            raise ValueError
        label,color = item.get('label'),item.get('color')
        if not isinstance(label,str) or not 1<=len(label.strip())<=40 or not valid_color(color):
            raise ValueError
        result[key] = {'label':label.strip(),'color':color.lower() if color.startswith('#') else color}
    return result


async def note_data(uid):
    async with connection() as db:
        await _ensure_docs_table(db)
        rows = await db.execute_fetchall(
            """SELECT t.id,t.title,t.done,
               COALESCE(d.status,CASE WHEN t.done=1 THEN 'done' ELSE 'none' END) AS status,
               COALESCE(d.category,'') AS category, COALESCE(d.priority,'') AS priority,
               COALESCE(d.due_date,'') AS due_date, COALESCE(d.task_type,'') AS task_type,
               COALESCE(d.details,'') AS details, COALESCE(x.payload,'{}') AS extra
               FROM note_tasks t LEFT JOIN note_task_details d USING(discord_id,id)
               LEFT JOIN note_task_extra x USING(discord_id,id)
               WHERE t.discord_id=? ORDER BY t.rowid DESC""", (uid,))
        prefs = await preferences(db,uid)
        pictures = await db.execute_fetchall('SELECT id,kind FROM note_task_images WHERE discord_id=?',(uid,))
        doc_rows = await db.execute_fetchall(
            'SELECT id,title,content,updated_at FROM note_docs WHERE discord_id=? ORDER BY updated_at DESC, rowid DESC',
            (uid,),
        )
    media = {}
    for image in pictures:
        media.setdefault(image['id'],[]).append(image['kind'])
    tasks = [dict(row) for row in rows]
    for task in tasks:
        task['extra'] = json.loads(task['extra'])
        task['images'] = media.get(task['id'],[])
    docs = [dict(r) for r in doc_rows]
    return {'today': local_now().date().isoformat(), 'tasks': [t for t in tasks if not t['extra'].get('trashed')],
            'trash': [t for t in tasks if t['extra'].get('trashed')], 'preferences':prefs, 'docs': docs}


def extra_fields(body):
    limits = dict(sprint=50,start_date=10,estimated=8,actual=8,assignee=80,tags=180,dependencies=300,icon=16,cover=10,properties=800)
    extra = {}
    for key, limit in limits.items():
        if key not in body:
            continue
        value = body[key]
        if not isinstance(value,str) or len(value)>limit:
            raise ValueError
        extra[key] = value.strip()
    if extra.get('cover','') not in {'','blue','violet','green'}:
        raise ValueError
    if extra.get('start_date'):
        start = extra['start_date']
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',start):
            raise ValueError
        date.fromisoformat(start)
        if body.get('due_date') and start>body['due_date']:
            raise ValueError
    for key in ('estimated','actual'):
        value = extra.get(key)
        if value and not valid_time_or_hours(value):
            raise ValueError
    return extra


def metadata(body, prefs):
    fields = ('status','category','priority','due_date','task_type','details')
    values = tuple(body.get(key, 'none' if key=='status' else '') for key in fields)
    if any(not isinstance(v,str) or len(v)>limit for v,limit in zip(values,(12,50,8,10,40,1200))):
        raise ValueError('Thông tin công việc không hợp lệ.')
    status, _, priority, due, _, _ = values
    if status not in STATUS_KEYS | prefs.get('status',{}).keys() or priority not in PRIORITY_KEYS | prefs.get('priority',{}).keys():
        raise ValueError('Trạng thái hoặc ưu tiên không hợp lệ.')
    if due:
        date.fromisoformat(due)
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',due):
            raise ValueError('Ngày hạn không hợp lệ.')
    return tuple(v.strip() for v in values)


def install_note(app, dashboard):
    async def page(request):
        return await dashboard._render_private(request, 'note.html', note_data)

    async def api(request):
        def error(message, status=400):
            return web.json_response({'error': message}, status=status)

        uid = dashboard._request_user(request)
        if not uid:
            return error('Phiên đã hết hạn. Mở lại từ Discord.', 403)
        if request.method == 'POST':
            try:
                body = await request.json()
            except ValueError:
                return error('Dữ liệu không hợp lệ.')
            if not isinstance(body, dict):
                return error('Dữ liệu không hợp lệ.')
            tid,action = body.get('id'),body.get('action')
            if action not in ('group','group_color','options','view_settings','rename_sprint','trash_group','restore_group') and (not isinstance(tid, str) or not re.fullmatch(r'[a-f0-9]{32}', tid)):
                return error('Mã công việc không hợp lệ.')
            completed_note_title = None
            async with connection() as db:
                await _ensure_docs_table(db)
                await db.execute('BEGIN IMMEDIATE')
                prefs = await preferences(db,uid)
                if action in ('trash_group','restore_group'):
                    name=body.get('name')
                    if not isinstance(name,str) or not 1<=len(name.strip())<=50:
                        return error('Tên Sprint không hợp lệ.')
                    name=name.strip()
                    groups=prefs.setdefault('groups',[])
                    trash=prefs.setdefault('trashed_groups',[])
                    rows=await db.execute_fetchall('SELECT id,payload FROM note_task_extra WHERE discord_id=?',(uid,))
                    if action=='trash_group':
                        if name in trash:
                            return error('Sprint này đã ở trong thùng rác.',409)
                        if name not in groups and not any(json.loads(r['payload']).get('sprint')==name and not json.loads(r['payload']).get('trashed') for r in rows):
                            return error('Không tìm thấy Sprint.',404)
                        trash.append(name)
                        if name in groups:groups.remove(name)
                    else:
                        if name not in trash:return error('Không tìm thấy Sprint trong thùng rác.',404)
                        trash.remove(name)
                        if name not in groups:groups.append(name)
                    for row in rows:
                        extra=json.loads(row['payload'])
                        if action=='trash_group' and extra.get('sprint')==name and not extra.get('trashed'):
                            extra.update(trashed=True,trash_group=name)
                        elif action=='restore_group' and extra.get('trash_group')==name:
                            extra.pop('trashed',None);extra.pop('trash_group',None)
                        else:continue
                        await db.execute('UPDATE note_task_extra SET payload=? WHERE discord_id=? AND id=?',(json.dumps(extra,ensure_ascii=False),uid,row['id']))
                    await db.execute('INSERT OR REPLACE INTO note_preferences VALUES(?,?)',(uid,json.dumps(prefs,ensure_ascii=False)))
                elif action in ('trash','restore','inline'):
                    tasks=await db.execute_fetchall('SELECT title,done FROM note_tasks WHERE discord_id=? AND id=?',(uid,tid))
                    if not tasks:return error('Không tìm thấy công việc.',404)
                    rows=await db.execute_fetchall('SELECT payload FROM note_task_extra WHERE discord_id=? AND id=?',(uid,tid))
                    extra=json.loads(rows[0]['payload']) if rows else {}
                    if action=='trash':extra['trashed']=True
                    elif action=='restore':
                        extra.pop('trashed',None);extra.pop('trash_group',None)
                    else:
                        field,value=body.get('field'),body.get('value')
                        if extra.get('trashed'):return error('Khôi phục công việc trước khi chỉnh sửa.',409)
                        if not isinstance(value,str) or field not in ('status','priority','assignee','due_date','sprint'):
                            return error('Thuộc tính không hợp lệ.')
                        value=value.strip()
                        if field in ('assignee','sprint'):
                            if len(value)>(80 if field=='assignee' else 50):return error('Tên quá dài.')
                            extra[field]=value
                        else:
                            try:
                                metadata({field:value},prefs)
                                if field=='due_date' and value and extra.get('start_date','')>value:raise ValueError
                            except ValueError:return error('Giá trị không hợp lệ hoặc ngày hạn trước ngày bắt đầu.')
                            await db.execute("INSERT OR IGNORE INTO note_task_details VALUES(?,?,?,'','','','','')",
                                             (uid,tid,'done' if tasks[0]['done'] else 'none'))
                            await db.execute(f'UPDATE note_task_details SET {field}=? WHERE discord_id=? AND id=?',(value,uid,tid))
                            if field=='status':
                                if not tasks[0]['done'] and value=='done':
                                    completed_note_title = str(tasks[0]['title'] or '').strip()
                                await db.execute('UPDATE note_tasks SET done=? WHERE discord_id=? AND id=?',(int(value=='done'),uid,tid))
                    await db.execute('INSERT OR REPLACE INTO note_task_extra VALUES(?,?,?)',(uid,tid,json.dumps(extra,ensure_ascii=False)))
                elif action in ('group','group_color','options','view_settings'):
                    if action=='group':
                        name=body.get('name')
                        if not isinstance(name,str) or not 1<=len(name.strip())<=50:
                            return error('Tên nhóm phải dài từ 1 đến 50 ký tự.')
                        groups=prefs.setdefault('groups',[])
                        if name.strip() not in groups:
                            if len(groups)>=50:
                                return error('Đã đạt tối đa 50 nhóm.')
                            groups.append(name.strip())
                    elif action=='group_color':
                        name,color=body.get('name'),body.get('color')
                        if not isinstance(name,str) or not 1<=len(name.strip())<=50 or not valid_color(color):
                            return error('Tên nhóm hoặc màu không hợp lệ.')
                        name=name.strip()
                        group_colors=prefs.setdefault('group_colors',{})
                        if name not in group_colors and len(group_colors)>=100:
                            return error('Đã đạt tối đa 100 nhóm có màu riêng.')
                        group_colors[name]=color.lower() if color.startswith('#') else color
                    elif action=='options':
                        kind=body.get('kind')
                        if kind not in ('status','priority','tags'):
                            return error('Thuộc tính không hợp lệ.')
                        try:
                            opts=clean_options(body.get('options'),kind)
                        except ValueError:
                            return error('Tên, màu hoặc số lượng tùy chọn không hợp lệ.')
                        prefs[kind]=prefs.get(kind,{}) | opts
                        if len(prefs[kind])>35:
                            return error('Đã đạt tối đa 35 tùy chọn.')
                    else:
                        group,wrap=body.get('group'),body.get('wrap')
                        if group not in ('sprint','status') or type(wrap) is not bool:
                            return error('Cài đặt bảng không hợp lệ.')
                        prefs.update(group=group,wrap=wrap)
                    await db.execute('INSERT OR REPLACE INTO note_preferences VALUES(?,?)',(uid,json.dumps(prefs,ensure_ascii=False)))
                elif action in ('add','edit'):
                    title = body.get('title')
                    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
                        return error('Nhập công việc từ 1 đến 200 ký tự.')
                    try:
                        values = metadata(body,prefs)
                        extra = extra_fields(body)
                    except ValueError:
                        return error('Kiểm tra lại trạng thái, độ dài các trường và ngày hạn.')
                    remove_images = body.get('remove_images', [])
                    if not isinstance(remove_images, list) or any(kind not in ('icon', 'cover') for kind in remove_images):
                        return error('Loại ảnh không hợp lệ.')
                    done = int(values[0]=='done')
                    if action == 'add':
                        cursor = await db.execute('INSERT OR IGNORE INTO note_tasks(discord_id,id,title,done) VALUES(?,?,?,?)',
                                                  (uid,tid,title.strip(),done))
                    else:
                        prev_rows = await db.execute_fetchall('SELECT done FROM note_tasks WHERE discord_id=? AND id=?',(uid,tid))
                        prev_done = int(prev_rows[0]['done']) if prev_rows else 0
                        cursor = await db.execute('UPDATE note_tasks SET title=?,done=? WHERE discord_id=? AND id=?',
                                                  (title.strip(),done,uid,tid))
                        if not cursor.rowcount:
                            return error('Không tìm thấy công việc.',404)
                        if not prev_done and done:
                            completed_note_title = title.strip()
                    if cursor.rowcount:
                        await db.execute('INSERT OR REPLACE INTO note_task_details VALUES(?,?,?,?,?,?,?,?)',(uid,tid,*values))
                        if action == 'edit' and remove_images:
                            await db.executemany('DELETE FROM note_task_images WHERE discord_id=? AND id=? AND kind=?',
                                                 [(uid, tid, kind) for kind in remove_images])
                        if extra:
                            rows = await db.execute_fetchall('SELECT payload FROM note_task_extra WHERE discord_id=? AND id=?',(uid,tid))
                            merged = (json.loads(rows[0]['payload']) if rows else {}) | extra
                            await db.execute('INSERT OR REPLACE INTO note_task_extra VALUES(?,?,?)',(uid,tid,json.dumps(merged,ensure_ascii=False)))
                elif action == 'comment':
                    message, cid = body.get('message'), body.get('commentId')
                    if not isinstance(message,str) or not 1<=len(message.strip())<=600 or not isinstance(cid,str) or not re.fullmatch(r'[a-f0-9]{32}',cid):
                        return error('Ghi chú phải dài từ 1 đến 600 ký tự.')
                    if not await db.execute_fetchall('SELECT 1 FROM note_tasks WHERE discord_id=? AND id=?',(uid,tid)):
                        return error('Không tìm thấy công việc.',404)
                    rows = await db.execute_fetchall('SELECT payload FROM note_task_extra WHERE discord_id=? AND id=?',(uid,tid))
                    extra = json.loads(rows[0]['payload']) if rows else {}
                    comments = extra.setdefault('comments',[])
                    if not any(c['id']==cid for c in comments):
                        if len(comments)>=100:
                            return error('Công việc đã có tối đa 100 ghi chú.')
                        comments.append({'id':cid,'text':message.strip(),'at':local_now().isoformat(timespec='minutes')})
                        await db.execute('INSERT OR REPLACE INTO note_task_extra VALUES(?,?,?)',(uid,tid,json.dumps(extra,ensure_ascii=False)))
                elif action == 'rename_sprint':
                    old,new = body.get('old'),body.get('new')
                    if not all(isinstance(s,str) and 1<=len(s.strip())<=50 for s in (old,new)):
                        return error('Tên Sprint phải dài từ 1 đến 50 ký tự.')
                    if old in prefs.get('groups',[]):
                        prefs['groups']=list(dict.fromkeys(new.strip() if s==old else s for s in prefs['groups']))
                    group_colors=prefs.get('group_colors',{})
                    if old!=new.strip() and old in group_colors:
                        group_colors.setdefault(new.strip(),group_colors.pop(old))
                    await db.execute('INSERT OR REPLACE INTO note_preferences VALUES(?,?)',(uid,json.dumps(prefs,ensure_ascii=False)))
                    rows = await db.execute_fetchall('SELECT id,payload FROM note_task_extra WHERE discord_id=?',(uid,))
                    for row in rows:
                        extra=json.loads(row['payload'])
                        if extra.get('sprint')==old:
                            extra['sprint']=new.strip()
                            await db.execute('UPDATE note_task_extra SET payload=? WHERE discord_id=? AND id=?',
                                             (json.dumps(extra,ensure_ascii=False),uid,row['id']))
                elif action == 'save_doc':
                    title = body.get('title')
                    content = body.get('content', '')
                    if not isinstance(title, str) or len(title.strip()) > 150 or not isinstance(content, str) or len(content) > DOC_CONTENT_LIMIT:
                        return error('Tiêu đề hoặc nội dung ghi chú quá dài.')
                    clean_title = title.strip() or 'Ghi chú chưa đặt tên'
                    clean_html = sanitize_rich_html(content)
                    existing = await db.execute_fetchall('SELECT id FROM note_docs WHERE discord_id=?', (uid,))
                    existing_ids = {r['id'] for r in existing}
                    if tid not in existing_ids and len(existing_ids) >= DOC_MAX_COUNT:
                        return error('Đã đạt tối đa 100 trang ghi chú.')
                    now_str = local_now().isoformat(timespec='seconds')
                    await db.execute(
                        'INSERT OR REPLACE INTO note_docs(discord_id,id,title,content,updated_at) VALUES(?,?,?,?,?)',
                        (uid, tid, clean_title, clean_html, now_str),
                    )
                elif action == 'delete_doc':
                    await db.execute('DELETE FROM note_docs WHERE discord_id=? AND id=?', (uid, tid))
                elif action == 'check' and type(body.get('done')) is bool:
                    prev_rows = await db.execute_fetchall('SELECT title,done FROM note_tasks WHERE discord_id=? AND id=?',(uid,tid))
                    if not prev_rows:
                        return error('Không tìm thấy công việc.', 404)
                    prev_done = int(prev_rows[0]['done'])
                    await db.execute('UPDATE note_tasks SET done=? WHERE discord_id=? AND id=?',
                                     (int(body['done']),uid,tid))
                    await db.execute("INSERT OR IGNORE INTO note_task_details VALUES(?,?,?,'','','','','')",
                                     (uid,tid,'done' if body['done'] else 'todo'))
                    await db.execute('UPDATE note_task_details SET status=? WHERE discord_id=? AND id=?',
                                     ('done' if body['done'] else 'todo',uid,tid))
                    if not prev_done and body['done']:
                        completed_note_title = str(prev_rows[0]['title'] or '').strip()
                else:
                    return error('Thao tác không hợp lệ.')
                await db.commit()
            if completed_note_title:
                asyncio.create_task(_notify_completed_background(uid, completed_note_title))
        return web.json_response(await note_data(uid), headers={'Cache-Control':'no-store'})

    app.router.add_get('/note', page)
    app.router.add_get('/api/note', api)
    app.router.add_post('/api/note', api)

    async def image(request):
        uid=dashboard._request_user(request)
        tid,kind=request.match_info['task'],request.match_info['kind']
        if not uid:
            raise web.HTTPForbidden()
        if not re.fullmatch(r'[a-f0-9]{32}',tid) or kind not in ('icon','cover'):
            raise web.HTTPNotFound()
        if request.method=='GET':
            async with connection() as db:
                rows=await db.execute_fetchall('SELECT image FROM note_task_images WHERE discord_id=? AND id=? AND kind=?',(uid,tid,kind))
            if not rows:
                raise web.HTTPNotFound()
            return web.Response(body=rows[0]['image'],content_type='image/jpeg',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
        async with connection() as db:
            if not await db.execute_fetchall('SELECT 1 FROM note_tasks WHERE discord_id=? AND id=?',(uid,tid)):
                raise web.HTTPNotFound()
        raw=bytearray()
        async for chunk in request.content.iter_chunked(65536):
            raw.extend(chunk)
            if len(raw)>IMAGE_LIMIT:
                return web.json_response({'error':'Ảnh phải không quá 2 MB.'},status=413)
        try:
            clean=await asyncio.to_thread(normalize_image,bytes(raw))
        except IntakeError as exc:
            return web.json_response({'error':str(exc)},status=400)
        async with connection() as db:
            await db.execute('INSERT OR REPLACE INTO note_task_images VALUES(?,?,?,?)',(uid,tid,kind,clean))
            await db.commit()
        return web.json_response(await note_data(uid),headers={'Cache-Control':'no-store'})

    app.router.add_get('/api/note/image/{task}/{kind}', image)
    app.router.add_post('/api/note/image/{task}/{kind}', image)
