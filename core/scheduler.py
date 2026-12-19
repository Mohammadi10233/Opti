# -*- coding: utf-8 -*-
"""زمان‌بند پاتبال v9"""
import asyncio, logging, time
from datetime import time as dt_time
import config as cfg
import core.database as db
from core.cleanup import cleanup_all_groups


async def setup_scheduler(application):
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Asia/Tehran")

    # پاکسازی نیمه‌شب
    application.job_queue.run_daily(daily_cleanup, time=dt_time(hour=0, minute=0, tzinfo=tz), name="daily_cleanup")

    # پیام انگیزشی هر ۸ ساعت
    application.job_queue.run_repeating(motivational_message, interval=cfg.MOTIVATIONAL_INTERVAL_HOURS * 3600, first=3600, name="motivational")

    # ★★★ چک جام جهانی هر ۱ دقیقه - اگه مهلت ثبت‌نام تموم شده، وضعیت رو به active تغییر بده ★★★
    application.job_queue.run_repeating(check_wc_registration_timeout, interval=60, first=10, name="wc_reg_timeout_check")

    # ★★★ چک بازی‌های زمان‌بندی شده جام جهانی هر ۳۰ ثانیه ★★★
    application.job_queue.run_repeating(check_wc_scheduled_matches, interval=30, first=15, name="wc_match_start_check")

    logging.info("Schedulers setup done (Tehran timezone)")


async def check_wc_registration_timeout(context):
    """چک می‌کنه اگه مهلت ثبت‌نام جام جهانی تموم شده، وضعیت رو به active تغییر بده"""
    try:
        wc = await db.get_active_worldcup()
        if not wc:
            return
        if wc['status'] == 'registration' and wc['registration_end'] and int(time.time()) > wc['registration_end']:
            from games.worldcup import start_worldcup
            logging.info(f"WC {wc['id']}: registration timeout detected, auto-starting...")
            try:
                await start_worldcup(context, wc['id'])
            except Exception as e:
                logging.error(f"WC auto-start error: {e}")
    except Exception as e:
        logging.error(f"check_wc_registration_timeout error: {e}")


async def check_wc_scheduled_matches(context):
    """چک می‌کنه اگه بازی زمان‌بندی شده جام جهانی زمانش رسیده، شروعش کنه"""
    try:
        conn = db.get_db()
        now = int(time.time())
        async with conn.execute(
            "SELECT id FROM wc_matches WHERE status='scheduled' AND match_time <= ? ORDER BY match_time LIMIT 1",
            (now,)
        ) as c:
            r = await c.fetchone()
            if r:
                match_id = r['id']
                logging.info(f"WC match {match_id}: scheduled time reached, auto-starting...")
                from games.worldcup import start_wc_match
                try:
                    await start_wc_match(context, match_id)
                except Exception as e:
                    logging.error(f"WC match auto-start error: {e}")
    except Exception as e:
        logging.error(f"check_wc_scheduled_matches error: {e}")


async def daily_cleanup(context):
    try:
        await cleanup_all_groups(context)
    except Exception as e:
        logging.error(f"cleanup error: {e}")


async def motivational_message(context):
    """پیام انگیزشی هر ۸ ساعت به همه گروپ‌ها"""
    import random
    msg = random.choice(cfg.MOTIVATIONAL_MESSAGES)
    groups = await db.get_all_groups()
    bot_username = (await context.bot.get_me()).username
    for g in groups:
        try:
            text = f"{msg}\n\n🤖 @{bot_username}"
            sent = await context.bot.send_message(
                chat_id=g['group_id'],
                text=text,
                parse_mode='Markdown'
            )
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass
