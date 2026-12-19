# -*- coding: utf-8 -*-
"""سپرده گذاری فوتبالی v27"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import re, time, asyncio
import config as cfg
import core.database as db
from core.helpers import send_typing, safe_reply


async def deposit_command(update, context):
    """دستور سپرده گذاری فوتبالی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...")
        return

    ud = await db.get_user(user.id)

    # پارس مقدار
    text = (message.text or "").strip()
    match = re.match(r'^سپرده گذاری فوتبالی\s+(\d+)$', text)
    if not match:
        # نمایش راهنما
        deposits = await db.get_user_deposits(user.id, 5)
        today_count = await db.get_deposit_count_today(user.id)

        text_msg = (
            f"💰 *سپرده گذاری فوتبالی*\n\n"
            f"📈 سود: ۱.۵ برابر (۵۰٪ سود)\n"
            f"⏱️ مدت: ۲۴ ساعت\n"
            f"📊 تعداد امروز: {today_count}/{cfg.DEPOSIT_MAX_PER_DAY}\n"
            f"💰 دلار شما: `{ud['gold']}`\n\n"
        )
        if deposits:
            text_msg += "📋 *سپرده‌های اخیر:*\n"
            for d in deposits:
                status_emoji = "✅" if d['status'] == 'completed' else "⏳"
                text_msg += f"{status_emoji} `{d['amount']}` → `{d['return_amount']}` دلار\n"
        text_msg += f"\n👇 برای سپرده گذاری:\n`سپرده گذاری فوتبالی 30`"
        await safe_reply(message, text_msg, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    amount = int(match.group(1))
    if amount < 10:
        await safe_reply(message, "❌ حداقل ۱۰ دلار!", reply_to_message_id=message.message_id)
        return

    if amount > ud['gold']:
        await safe_reply(message, 
            f"😤 پول نداری!\n💰 شما: {ud['gold']} | نیاز: {amount}",
            reply_to_message_id=message.message_id
        )
        return

    # چک تعداد امروز
    today_count = await db.get_deposit_count_today(user.id)
    if today_count >= cfg.DEPOSIT_MAX_PER_DAY:
        await safe_reply(message, 
            f"⏱️ امروز {cfg.DEPOSIT_MAX_PER_DAY} بار سپرده گذاشتی!\nفردا بیا!",
            reply_to_message_id=message.message_id
        )
        return

    # محاسبه
    return_amount = int(amount * cfg.DEPOSIT_MULTIPLIER)
    return_time = int(time.time()) + cfg.DEPOSIT_DURATION_HOURS * 3600

    # کسر پول
    await db.update_user(user.id, gold=ud['gold'] - amount)

    # ثبت سپرده
    deposit_id = await db.create_deposit(user.id, amount, return_amount, return_time)

    # زمان بازگشت
    return_time_str = time.strftime("%H:%M", time.localtime(return_time))
    return_date_str = time.strftime("%Y-%m-%d", time.localtime(return_time))

    await safe_reply(message, 
        f"💰 *سپرده گذاری موفق!*\n\n"
        f"💵 مبلغ سپرده: `{amount}` دلار\n"
        f"📈 سود: ۵۰٪\n"
        f"💰 بازگشت: `{return_amount}` دلار\n"
        f"⏱️ زمان بازگشت: {return_date_str} ساعت {return_time_str}\n\n"
        f"✅ فردا همون موقع، `{return_amount}` دلار به شما داده می‌شه!",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )

    # زمان‌بند بازگشت
    asyncio.create_task(_process_deposit_return(context, deposit_id, user.id, return_amount))


async def _process_deposit_return(context, deposit_id, user_id, return_amount):
    """پرداخت سپرده بعد از ۲۴ ساعت"""
    delay = cfg.DEPOSIT_DURATION_HOURS * 3600
    await asyncio.sleep(delay)

    # چک اگه هنوز pending هست
    deposits = await db.get_user_deposits(user_id, 100)
    deposit = None
    for d in deposits:
        if d['id'] == deposit_id and d['status'] == 'pending':
            deposit = d
            break

    if not deposit:
        return

    # پرداخت
    ud = await db.get_user(user_id)
    if ud:
        await db.update_user(user_id, gold=ud['gold'] + return_amount)
        await db.complete_deposit(deposit_id)

        # اعلام در پیوی
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=(
                    f"💰 *سپرده شما بازگشت!*\n\n"
                    f"💵 مبلغ سپرده: `{deposit['amount']}` دلار\n"
                    f"📈 سود: ۵۰٪\n"
                    f"💰 بازگشت: `{return_amount}` دلار\n\n"
                    f"✅ به حساب شما اضافه شد!"
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except:
            pass
