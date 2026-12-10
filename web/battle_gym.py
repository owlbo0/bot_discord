"""1v1 friendly rooms. Timing and finality are server-owned; reps are not verified."""
from datetime import datetime, time as local_time, timedelta
import asyncio
import os
import re
import secrets
import time

from aiohttp import web

from config import local_now, settings
from db.database import connection
from utils.gym_completion import complete_gym_day
from utils.streak_helper import is_user_allowed

EXERCISE = 'bodyweight_squat_side'
RULE = 1
DURATIONS = (30,45,60)
WAIT_TTL = 15 * 60
COUNTDOWN = 7
REPORT_TTL = 180


def epoch():
    return int(time.time())


def enabled():
    return os.getenv('BATTLE_MATCH_ENABLED','0')=='1'


async def expire(db,now):
    await db.execute("UPDATE battle_rooms SET state='cancelled',ended_reason='waiting_timeout' WHERE state='waiting' AND created_at<=?",(now-WAIT_TTL,))
    await db.execute("UPDATE battle_rooms SET state='cancelled',ended_reason='score_timeout' WHERE state='scheduled' AND ends_at<?",(now-REPORT_TTL,))


async def load_room(db,uid,room_id,now):
    rows=await db.execute_fetchall('SELECT r.* FROM battle_rooms r JOIN battle_players p ON p.room_id=r.id AND p.discord_id=? WHERE r.id=?',(uid,room_id))
    if not rows:
        return None
    room=dict(rows[0])
    state=room['state']
    if state=='waiting' and now>=room['created_at']+WAIT_TTL:
        state='cancelled';room['ended_reason']='waiting_timeout'
    elif state=='scheduled':
        if now<room['starts_at']:state='countdown'
        elif now<room['ends_at']:state='running'
        elif now<=room['ends_at']+REPORT_TTL:state='reporting'
        else:state='cancelled';room['ended_reason']='score_timeout'
    players=await db.execute_fetchall('SELECT p.discord_id,p.ready_at,p.reps,p.gym_credit,u.username FROM battle_players p LEFT JOIN users u ON u.discord_id=p.discord_id WHERE p.room_id=? ORDER BY p.discord_id=? DESC,p.discord_id',(room_id,room['owner_id']))
    return {'id':room_id,'state':state,'exercise':room['exercise'],'ruleVersion':room['rule_version'],'duration':room['seconds'],
            'startsAt':room['starts_at'],'endsAt':room['ends_at'],'reason':room['ended_reason'],'winnerId':room['winner_id'],
            'players':[{'id':r['discord_id'],'name':r['username'] or 'Người chơi','me':r['discord_id']==uid,'ready':r['ready_at'] is not None,
                        'reps':r['reps'] if r['discord_id']==uid or state=='finished' else None,'submitted':r['reps'] is not None,
                        'gymCredit':bool(r['gym_credit'])} for r in players]}


async def battle_data(uid):
    from web.gacha import is_gacha_allowed

    now=epoch()
    async with connection() as db:
        rows=await db.execute_fetchall("SELECT r.id FROM battle_rooms r JOIN battle_players p ON p.room_id=r.id AND p.discord_id=? "
                                      "ORDER BY CASE WHEN (r.state='waiting' AND r.created_at>?) OR (r.state='scheduled' AND r.ends_at>=?) THEN 0 ELSE 1 END, "
                                      "r.created_at DESC,r.rowid DESC LIMIT 12",(uid,now-WAIT_TTL,now-REPORT_TTL))
        rooms=[await load_room(db,uid,r['id'],now) for r in rows]
    return {'now':now,'rooms':rooms,'enabled':enabled(),'gymCreditEnabled':os.getenv('BATTLE_GYM_CREDIT','0')=='1','gachaAllowed':is_gacha_allowed(uid)}


def install_battle(app,dashboard):
    def error(message,status=400):
        return web.json_response({'error':message},status=status,headers={'Cache-Control':'no-store'})

    async def page(request):
        return await dashboard._render_private(request,'battle-gym.html',battle_data)

    async def api(request):
        uid=dashboard._request_user(request)
        if not uid:
            return error('Phiên đã hết hạn. Dùng /db để mở lại Pet.',403)
        if request.method=='GET':
            return web.json_response(await battle_data(uid),headers={'Cache-Control':'no-store'})
        try:
            body=await request.json()
            if not isinstance(body,dict):raise ValueError
        except (ValueError,TypeError):
            return error('Dữ liệu không hợp lệ.')
        action=body.get('action');room_id=body.get('roomId');credited=[]
        if not enabled() and action in ('create','join','ready'):
            return error('Phòng đấu đang tắt trong lúc kiểm chứng camera. Bạn có thể tập thử.',503)
        if action!='create' and (not isinstance(room_id,str) or not re.fullmatch('[0-9a-f]{12}',room_id)):
            return error('Mã phòng không hợp lệ.')
        async with connection() as db:
            await db.execute('BEGIN IMMEDIATE')
            now=epoch()
            await expire(db,now)
            if action in ('create','join'):
                if not await db.execute_fetchall('SELECT 1 FROM users WHERE discord_id=?',(uid,)):
                    return error('Dùng /db trong Discord để đăng ký danh tính trước.',403)
                active=await db.execute_fetchall("SELECT r.id FROM battle_rooms r JOIN battle_players p ON p.room_id=r.id WHERE p.discord_id=? AND r.state IN ('waiting','scheduled')",(uid,))
                if active:
                    if action=='create' or active[0]['id']==room_id:
                        return web.json_response({'roomId':active[0]['id'],'data':await battle_data(uid)},headers={'Cache-Control':'no-store'})
                    return error('Bạn đã ở một phòng đang hoạt động.',409)
                if action=='create':
                    seconds=body.get('duration')
                    if body.get('exercise')!=EXERCISE or type(seconds) is not int or seconds not in DURATIONS:
                        return error('Chọn bài và thời lượng hợp lệ.')
                    room_id=secrets.token_hex(6)
                    await db.execute("INSERT INTO battle_rooms(id,owner_id,exercise,rule_version,seconds,created_at,state) VALUES(?,?,?,?,?,?,'waiting')",(room_id,uid,EXERCISE,RULE,seconds,now))
                else:
                    room=await db.execute_fetchall("SELECT id FROM battle_rooms WHERE id=? AND state='waiting'",(room_id,))
                    count=await db.execute_fetchall('SELECT COUNT(*) AS n FROM battle_players WHERE room_id=?',(room_id,))
                    if not room or count[0]['n']>=2:
                        return error('Không tìm thấy phòng đang nhận người chơi.',404)
                await db.execute('INSERT INTO battle_players(room_id,discord_id) VALUES(?,?)',(room_id,uid))
            else:
                room=await load_room(db,uid,room_id,now)
                if not room:
                    return error('Không tìm thấy phòng của bạn.',404)
                state=room['state']
                me=next(p for p in room['players'] if p['me'])
                if action=='ready':
                    ready=body.get('ready')
                    if type(ready) is not bool:
                        return error('Trạng thái sẵn sàng không hợp lệ.')
                    if state!='waiting' and not (state in ('countdown','running') and ready and me['ready']):
                        return error('Trận không còn ở giai đoạn chuẩn bị.',409)
                    if state=='waiting':
                        await db.execute('UPDATE battle_players SET ready_at=? WHERE room_id=? AND discord_id=?',(now if ready else None,room_id,uid))
                        ready_count=await db.execute_fetchall('SELECT COUNT(ready_at) AS n FROM battle_players WHERE room_id=?',(room_id,))
                        if ready_count[0]['n']==2:
                            start=now+COUNTDOWN
                            await db.execute("UPDATE battle_rooms SET state='scheduled',starts_at=?,ends_at=? WHERE id=?",(start,start+room['duration'],room_id))
                elif action=='leave':
                    if state in ('waiting','countdown','running'):
                        await db.execute("UPDATE battle_rooms SET state='cancelled',ended_reason='left' WHERE id=?",(room_id,))
                    elif state=='reporting':
                        await db.execute("UPDATE battle_rooms SET state='cancelled',ended_reason='left_after_round' WHERE id=?",(room_id,))
                elif action=='score':
                    reps=body.get('reps')
                    if type(reps) is not int or not 0<=reps<=room['duration']:
                        return error('Số lượt ngoài giới hạn của luật.')
                    if me['submitted']:
                        if me['reps']!=reps:
                            return error('Điểm đã gửi không thể thay đổi.',409)
                    elif state!='reporting':
                        return error('Chỉ nhận điểm sau khi hết giờ, trong 3 phút.',409)
                    else:
                        await db.execute('UPDATE battle_players SET reps=? WHERE room_id=? AND discord_id=?',(reps,room_id,uid))
                        scores=await db.execute_fetchall('SELECT discord_id,reps FROM battle_players WHERE room_id=? AND reps IS NOT NULL ORDER BY reps DESC',(room_id,))
                        if len(scores)==2:
                            winner=scores[0]['discord_id'] if scores[0]['reps']>scores[1]['reps'] else None
                            await db.execute("UPDATE battle_rooms SET state='finished',winner_id=?,ended_reason='both_submitted' WHERE id=?",(winner,room_id))
                            local=local_now();round_end=datetime.fromtimestamp(room['endsAt'],settings.timezone)
                            if os.getenv('BATTLE_GYM_CREDIT','0')=='1' and local.hour<23 and round_end.hour<23 and local.date()==round_end.date():
                                start_day=int(datetime.combine(local.date(),local_time.min,settings.timezone).timestamp())
                                next_day=int(datetime.combine(local.date()+timedelta(days=1),local_time.min,settings.timezone).timestamp())
                                for score in scores:
                                    player=score['discord_id']
                                    if score['reps']>=5 and await is_user_allowed(db,player) and await db.execute_fetchall("SELECT 1 FROM user_targets WHERE discord_id=? AND category_name='gym'",(player,)):
                                        claimed=await db.execute_fetchall('SELECT 1 FROM battle_players p JOIN battle_rooms r ON r.id=p.room_id WHERE p.discord_id=? AND p.gym_credit=1 AND r.ends_at>=? AND r.ends_at<? LIMIT 1',(player,start_day,next_day))
                                        if claimed:
                                            continue
                                        if await complete_gym_day(db,player,local.date()):
                                            await db.execute('UPDATE battle_players SET gym_credit=1 WHERE room_id=? AND discord_id=?',(room_id,player))
                                            credited.append(player)
                else:
                    return error('Thao tác không hợp lệ.')
            await db.commit()
        for player in credited:
            asyncio.create_task(dashboard._sync_streak_cards(player))
        return web.json_response({'roomId':room_id,'data':await battle_data(uid)},headers={'Cache-Control':'no-store'})

    app.router.add_get('/battle-gym',page)
    app.router.add_get('/pet',page)
    app.router.add_get('/api/battle-gym',api)
    app.router.add_post('/api/battle-gym',api)
    app.router.add_get('/api/pet',api)
    app.router.add_post('/api/pet',api)
