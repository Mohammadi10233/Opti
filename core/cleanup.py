# -*- coding: utf-8 -*-
"""پاکسازی پیام‌های ربات v5"""
import asyncio, logging
import core.database as db


async def cleanup_group_messages(context, group_id):
    msg_ids = await db.get_bot_messages(group_id, max_age_hours=24)
    if not msg_ids: return 0
    deleted = 0
    for mid in msg_ids:
        try:
            await context.bot.delete_message(chat_id=group_id, message_id=mid)
            deleted += 1
            await asyncio.sleep(0.05)
        except Exception as e:
            logging.debug(f"delete {mid} in {group_id}: {e}")
            continue
    await db.clear_bot_messages(group_id)
    return deleted


async def cleanup_all_groups(context):
    groups = await db.get_all_groups()
    for g in groups:
        gid = g['group_id']
        deleted = await cleanup_group_messages(context, gid)
        if deleted > 0:
            try:
                sent = await context.bot.send_message(
                    chat_id=gid,
                    text=(
                        f"🧹 *پاکسازی روزانه انجام شد!*\n\n"
                        f"📊 تعداد پیام پاک شده: {deleted}\n"
                        f"⏰ زمان: نیمه‌شب\n\n"
                        f"✨ گپ تمیز و مرتب شد!"
                    ),
                    parse_mode='Markdown'
                )
                await db.log_bot_message(gid, sent.message_id)
            except: pass
        await asyncio.sleep(0.5)
