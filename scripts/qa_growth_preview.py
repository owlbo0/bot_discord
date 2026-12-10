"""Run with python -m scripts.qa_growth_preview; localhost and fake data only."""
import asyncio
import os
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from datetime import timedelta
from aiohttp import web
import db.database as store
from config import local_now
from web.dashboard import Dashboard, create_token


async def main():
    with TemporaryDirectory() as temp:
        store.DB_PATH = Path(temp) / 'preview.sqlite'
        port=os.getenv('PREVIEW_PORT','18761')
        os.environ.update(DASHBOARD_HOST='127.0.0.1', DASHBOARD_PORT=port, DASHBOARD_SECRET='preview-loopback-only', BATTLE_MATCH_ENABLED='1', BATTLE_GYM_CREDIT='0', GEMINI_API_KEY='')
        db = await store.initialize()
        today = local_now().date()
        for uid, name in [('111','Mai · Demo'),('222','Nam · Demo'),('333','Khách · Demo')]:
            await db.execute('INSERT INTO users(discord_id,username,current_streak,max_streak) VALUES(?,?,4,9)',(uid,name))
        for name, value in [('gym','30m'),('study','2h'),('sleep','8h'),('drink','2L'),('meal','3 bữa')]:
            await db.execute('INSERT INTO user_targets(discord_id,category_name,target_value) VALUES(?,?,?)',('111',name,value))
        for days in range(7):
            day=(today-timedelta(days=days)).isoformat()
            await db.execute('INSERT INTO voice_time_tracking(discord_id,category_name,calendar_date,seconds_spent,target_seconds) VALUES(?,?,?,?,?)',('111','gym',day,600+120*days,1200 if days else 1800))
            if days % 2==0:
                await db.execute("INSERT INTO daily_target_completion(discord_id,category_name,calendar_date,done) VALUES('111','sleep',?,1)",(day,))
        await db.commit();await db.close()
        dash=Dashboard(SimpleNamespace(guilds=[]))
        await dash.cog_load()
        # Fixture-only URL minting for Playwright; separate ephemeral listener omitted.
        for uid in (111,222,333):
            print(f'PREVIEW {uid} http://127.0.0.1:{port}/dashboard?token={create_token(uid)}',flush=True)
        try:
            await asyncio.Event().wait()
        finally:
            await dash.cog_unload()


if __name__=='__main__':
    asyncio.run(main())
