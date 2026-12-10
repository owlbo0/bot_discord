"""Shared daily Gym completion, independent of the source and of voice time."""
from utils.streak_helper import evaluate_daily_completion, refresh_user_streak


async def complete_gym_day(db, uid, day):
    cursor=await db.execute("INSERT INTO daily_target_completion(discord_id,category_name,calendar_date,done,done_at) "
                            "VALUES(?,'gym',?,1,CURRENT_TIMESTAMP) ON CONFLICT(discord_id,category_name,calendar_date) "
                            "DO UPDATE SET done=1,done_at=COALESCE(daily_target_completion.done_at,excluded.done_at) "
                            "WHERE daily_target_completion.done IS NOT 1",(uid,day.isoformat()))
    await evaluate_daily_completion(db,uid,day.isoformat())
    await refresh_user_streak(db,uid,day)
    return bool(cursor.rowcount)
