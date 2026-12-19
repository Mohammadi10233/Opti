# -*- coding: utf-8 -*-
"""جایزه روزانه v5"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import time
import config as cfg
import core.database as db
from core.helpers import send_typing, check_channel_membership, safe_reply


async def daily_reward_command(update, context):
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    if not await db.can_claim_daily(user.id):
        t = time.localtime()
        midnight = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 0, 0, 0, 0, -1))
        remaining = int(midnight - time.time())
        h = remaining // 3600
        m = (remaining % 3600) // 60
        await safe_reply(message, f"⏳ شما امروز جایزه رو گرفتید!\n⏱️ تا فردا شب (۰۰:۰۰): {h} ساعت و {m} دقیقه", reply_to_message_id=message.message_id)
        return

    success = await db.claim_daily_reward(user.id, cfg.DAILY_REWARD_GOLD)
    if success:
        await safe_reply(message, f"🎁 *جایزه روزانه!*\n\n✅ شما `{cfg.DAILY_REWARD_GOLD}` دلار دریافت کردید!\n⏰ فردا هم می‌تونی بگیری!", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
    else:
        await safe_reply(message, "❌ خطا در دریافت جایزه!", reply_to_message_id=message.message_id)
