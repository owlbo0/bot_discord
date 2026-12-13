"""Exchange a short Discord URL for an opaque, same-origin browser session."""
from __future__ import annotations

import hashlib
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

from aiohttp import web

from db.database import connection
import db.database as database

COOKIE = 'xyallia_web'
SESSION_TTL = 30 * 24 * 60 * 60
SESSION_CACHE_TTL = 30.0
PAGE_PATHS = frozenset({'/'} | {'/'+name for name in ('dashboard','streak','calendar','record','meal','guide','note','battle-gym','pet','study','notepad','translate')})
IDENTITY = 'dashboard_session_user'
_SESSION_CACHE: dict[tuple[str, str], tuple[str, int, float]] = {}


def _digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _loopback(request):
    return request.host.split(':')[0] in {'127.0.0.1', 'localhost'}


def _same_origin(request):
    try:
        origin = urlsplit(request.headers.get('Origin', ''))
    except ValueError:
        return False
    return origin.netloc.lower() == request.host.lower() and (
        origin.scheme == 'https' or (origin.scheme == 'http' and _loopback(request)))


def install_sessions(app, verify_token):
    @web.middleware
    async def session(request, handler):
        query_token = request.query.get('token')
        page = request.path in PAGE_PATHS and request.method == 'GET'
        if not page and not request.path.startswith('/api/'):
            return await handler(request)
        raw = request.cookies.get(COOKIE, '')
        now = int(time.time())
        current = None
        current_exp = 0
        if re.fullmatch(r'[A-Za-z0-9_-]{43}', raw):
            tok_hash = _digest(raw)
            cache_key = (str(database.DB_PATH), tok_hash)
            now_mono = time.monotonic()
            cached = _SESSION_CACHE.get(cache_key)
            if cached and cached[2] > now_mono and cached[1] > now:
                current = cached[0]
                current_exp = cached[1]
            else:
                if cached:
                    _SESSION_CACHE.pop(cache_key, None)
                async with connection() as db:
                    rows = await db.execute_fetchall(
                        'SELECT discord_id, expires_at FROM dashboard_web_sessions WHERE token_hash=? AND expires_at>?',
                        (tok_hash, now),
                    )
                    if rows:
                        current = rows[0]['discord_id']
                        current_exp = int(rows[0]['expires_at'])
                        if len(_SESSION_CACHE) > 512:
                            _SESSION_CACHE.clear()
                        _SESSION_CACHE[cache_key] = (current, current_exp, now_mono + SESSION_CACHE_TTL)
        session_transport = request.secure or _loopback(request) or request.headers.get('X-Forwarded-Proto') == 'https'
        if page and session_transport and query_token and (user := verify_token(query_token)):
            # Preserve calendar imports/edit query keys, but remove the Discord bearer from the address.
            params = [(k,v) for k,v in request.query.items() if k!='token']
            response = web.HTTPSeeOther(request.path + ('?'+urlencode(params) if params else ''),
                                        headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
            if current != user:
                value = secrets.token_urlsafe(32)
                old_hash = _digest(raw)
                new_hash = _digest(value)
                new_exp = now + SESSION_TTL
                async with connection() as db:
                    await db.execute('DELETE FROM dashboard_web_sessions WHERE expires_at<=? OR token_hash=?',(now,old_hash))
                    await db.execute('INSERT INTO dashboard_web_sessions VALUES(?,?,?)',(new_hash,user,new_exp))
                    await db.commit()
                _SESSION_CACHE.pop((str(database.DB_PATH), old_hash), None)
                _SESSION_CACHE[(str(database.DB_PATH), new_hash)] = (user, new_exp, time.monotonic() + SESSION_CACHE_TTL)
                response.set_cookie(COOKIE,value,max_age=SESSION_TTL,httponly=True,secure=request.secure or not _loopback(request),samesite='Lax',path='/')
            raise response
        if page and current and query_token:
            params = [(k,v) for k,v in request.query.items() if k!='token']
            raise web.HTTPSeeOther(
                request.path + ('?'+urlencode(params) if params else ''),
                headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'},
            )
        if current and not query_token:
            if request.method not in {'GET','HEAD','OPTIONS'} and not _same_origin(request):
                return web.json_response({'error':'Yêu cầu không đến từ trang Owl.'},status=403)
            request[IDENTITY] = current
            if page and current_exp - now < SESSION_TTL - 24 * 3600 and re.fullmatch(r'[A-Za-z0-9_-]{43}', raw):
                tok_hash = _digest(raw)
                new_exp = now + SESSION_TTL
                async with connection() as db:
                    await db.execute('UPDATE dashboard_web_sessions SET expires_at=? WHERE token_hash=?',(new_exp,tok_hash))
                    await db.commit()
                _SESSION_CACHE[(str(database.DB_PATH), tok_hash)] = (current, new_exp, time.monotonic() + SESSION_CACHE_TTL)
                resp = await handler(request)
                if isinstance(resp, web.Response) and not resp.prepared:
                    resp.set_cookie(COOKIE,raw,max_age=SESSION_TTL,httponly=True,secure=request.secure or not _loopback(request),samesite='Lax',path='/')
                return resp
        return await handler(request)

    async def logout(request):
        if request.get(IDENTITY):
            tok_hash = _digest(request.cookies[COOKIE])
            _SESSION_CACHE.pop((str(database.DB_PATH), tok_hash), None)
            async with connection() as db:
                await db.execute('DELETE FROM dashboard_web_sessions WHERE token_hash=?',(tok_hash,))
                await db.commit()
        response = web.json_response({'ok': True},headers={'Cache-Control':'no-store'})
        response.del_cookie(COOKIE,path='/')
        return response

    app.middlewares.append(session)
    app.router.add_post('/api/session/logout',logout)
