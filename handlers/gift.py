# -*- coding: utf-8 -*-
"""هدیه فوتبالی v14"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import re
import config as cfg
import core.database as db
from core.helpers import send_typing, check_channel_membership, safe_reply


async def gift_command(update, context):
    """دستور هدیه فوتبالی x دلار - ریپلای روی کاربر"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    # باید ریپلای کرده باشه
    if not message.reply_to_message:
        await safe_reply(message, 
            "⚠️ روی پیام کاربر مورد نظر ریپلای کن و بنویس:\n`هدیه فوتبالی x دلار`",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    target = message.reply_to_message.from_user
    if target.is_bot:
        await safe_reply(message, "❌ نمی‌تونی به ربات هدیه بدی!", reply_to_message_id=message.message_id)
        return

    if target.id == user.id:
        await safe_reply(message, "❌ نمی‌تونی به خودت هدیه بدی!", reply_to_message_id=message.message_id)
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)
    await db.create_user(target.id, target.username, target.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...", reply_to_message_id=message.message_id)
        return


    # پارس کردن مقدار دلار
    text = message.text or ""
    # الگو: هدیه فوتبالی x دلار
    match = re.match(r'^هدیه فوتبالی\s+(\d+)\s*دلار$', text.strip())
    if not match:
        await safe_reply(message, 
            "⚠️ فرمت اشتباه!\n\nمثال: `هدیه فوتبالی 50 دلار`",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    amount = int(match.group(1))
    if amount <= 0:
        await safe_reply(message, "❌ مقدار باید بیشتر از 0 باشه!", reply_to_message_id=message.message_id)
        return

    # چک موجودی
    ud = await db.get_user(user.id)
    if not ud or ud['gold'] < amount:
        await safe_reply(message, 
            f"😤 پول نداری!\n💰 شما: {ud['gold'] if ud else 0} | نیاز: {amount}\n\n💡 برو سوووو بگو!",
            reply_to_message_id=message.message_id
        )
        return

    # انتقال دلار
    td = await db.get_user(target.id)
    if not td:
        await safe_reply(message, "❌ کاربر یافت نشد!", reply_to_message_id=message.message_id)
        return

    await db.update_user(user.id, gold=ud['gold'] - amount)
    await db.update_user(target.id, gold=td['gold'] + amount)

    # نام‌ها
    from_name = ud.get('custom_name') or user.first_name
    to_name = td.get('custom_name') or target.first_name

    sent = await safe_reply(message, 
        f"🎁 *هدیه فوتبالی!*\n\n"
        f"👤 از: *{from_name}*\n"
        f"👤 به: *{to_name}*\n"
        f"💰 مبلغ: `{amount}` دلار\n\n"
        f"✅ هدیه با موفقیت ارسال شد!",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )

    if chat.type != "private":
        await db.log_bot_message(chat.id, sent.message_id)

    # اعلام به گیرنده در پیوی
    try:
        await context.bot.send_message(
            chat_id=target.id,
            text=(
                f"🎁 *هدیه دریافت کردی!*\n\n"
                f"👤 از: *{from_name}*\n"
                f"💰 مبلغ: `{amount}` دلار\n\n"
                f"✅ به حساب شما اضافه شد!"
            ),
            parse_mode=ParseMode.MARKDOWN
        )
    except:
        pass
