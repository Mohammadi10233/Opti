# -*- coding: utf-8 -*-
"""
دزدی توپ v9 - با تاخیر ۱ دقیقه + ۴۵٪ موفقیت + انتقال توپ به قربانی اگه شکست
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, get_cooldown_remaining, check_channel_membership, safe_reply


async def ball_theft_command(update, context):
    """دستور توپ دزدی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    # شرط سطح ۴
    if not await check_user_level(user.id, cfg.THEFT_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, 
            f"😤 دزدی مال حرفه‌ای‌هاست!\n📈 سطحت باید {cfg.THEFT_MIN_LEVEL}+ باشه!\n"
            f"📊 سطح شما: {ud['level'] if ud else 1}\n\n"
            f"💡 برو سوووو بگو و سطحت رو ببر بالا!",
            reply_to_message_id=message.message_id
        )
        return

    ud = await db.get_user(user.id)

    # ★★★ شرط داشتن توپ + چک توپ‌های دزدیده شده ★★★
    stolen_count = await db.get_stolen_balls_count(user.id)
    if ud['ball_type'] == 0 and stolen_count >= 2:
        await safe_reply(message, 
            "😤 توپ نداری و ۲ تا توپ دزدیده شده داری!\n"
            f"🛒 برو توپ بخر یا از توپ‌های دزدیده شده استفاده کن!\n\n"
            f"💡 برو سوووو بگو و پول دربیار!",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # ★★★ بررسی کاول دون ۴ ساعت ★★★
    remaining = get_cooldown_remaining(ud['last_theft_time'], cfg.THEFT_COOLDOWN_HOURS * 60)
    if remaining > 0:
        hours = remaining // 3600
        mins = (remaining % 3600) // 60
        await safe_reply(message, 
            f"⏱️ دزدی هر {cfg.THEFT_COOLDOWN_HOURS} ساعت یک بار!\n"
            f"⏳ {hours} ساعت و {mins} دقیقه صبر کن...",
            reply_to_message_id=message.message_id
        )
        return

    # ★★★ هزینه دزدی: اگه توپ نداره ۱۰ دلار، اگه داره رایگان ★★★
    theft_cost = cfg.THEFT_COST if ud['ball_type'] == 0 else 0
    if theft_cost > 0 and ud['gold'] < theft_cost:
        await safe_reply(message, 
            f"😤 {theft_cost} دلار نداری!\n"
            f"💰 شما: {ud['gold']} دلار\n\n"
            f"💡 برو سوووو بگو و پول دربیار!",
            reply_to_message_id=message.message_id
        )
        return

    # پیدا کردن قربانی تصادفی
    victim = await db.get_random_victim_with_ball(user.id)
    if not victim:
        await safe_reply(message, 
            "😤 هیچکس توپ نداره که بدزدی!\n"
            f"صبر کن تا یکی توپ بخره...",
            reply_to_message_id=message.message_id
        )
        return

    # ★★★ کسر هزینه (فقط اگه توپ نداره) ★★★
    new_gold = ud['gold'] - theft_cost
    await db.update_user(user.id, gold=new_gold, last_theft_time=int(time.time()))

    ball_info = cfg.BALL_TYPES.get(victim['ball_type'], cfg.BALL_TYPES[0])

    # ★★★ پیام شروع دزدی ★★★
    sent = await safe_reply(message, 
        f"🎩 *توپ دزدی شروع شد!*\n\n"
        f"👤 دزد: {user.first_name}\n"
        f"🎯 هدف: یه کاربر تصادفی با توپ {ball_info['emoji']} {ball_info['name']}\n"
        f"💰 هزینه: {cfg.THEFT_COST} دلار\n\n"
        f"⏳ نتیجه بعد از ۱ دقیقه مشخص می‌شه...",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )

    # ★★★ تاخیر ۱ دقیقه ★★★
    asyncio.create_task(_delayed_theft_result(context, chat_id, sent.message_id, user.id, victim, message.message_id))


async def _delayed_theft_result(context, chat_id, result_msg_id, thief_id, victim, original_msg_id):
    """نتیجه دزدی بعد از ۱ دقیقه"""
    await asyncio.sleep(cfg.THEFT_RESULT_DELAY_SEC)

    # گرفتن اطلاعات دزد
    thief = await db.get_user(thief_id)
    if not thief:
        return

    # گرفتن اطلاعات قربانی (ممکنه توپش عوض شده باشه)
    victim_data = await db.get_user(victim['user_id'])
    if not victim_data or victim_data['ball_type'] == 0:
        # قربانی توپش رو از دست داده
        try:
            await context.bot.edit_message_text(
                f"🎩 *نتیجه دزدی*\n\n"
                f"😅 قربانی توپش رو از دست داده!\n"
                f"💰 هزینه: {cfg.THEFT_COST} دلار (هدر رفت)",
                chat_id=chat_id,
                message_id=result_msg_id,
                parse_mode=ParseMode.MARKDOWN
            )
        except:
            pass
        return

    ball_type = victim_data['ball_type']
    ball_info = cfg.BALL_TYPES.get(ball_type, cfg.BALL_TYPES[0])

    # ★★★ ۴۵٪ موفقیت ★★★
    if random.random() < cfg.THEFT_SUCCESS_RATE:
        # ★★★ دزدی موفق ★★★
        await db.transfer_ball(victim_data['user_id'], thief_id)

        try:
            # به‌روزرسانی پیام نتیجه
            await context.bot.edit_message_text(
                f"🎩 *دزدی موفق!*\n\n"
                f"👤 دزد: {thief['first_name']}\n"
                f"⚽ توپ {ball_info['emoji']} {ball_info['name']} دزدیدی!\n"
                f"💰 هزینه: {cfg.THEFT_COST} دلار\n\n"
                f"🎉 خوش گذشت!",
                chat_id=chat_id,
                message_id=result_msg_id,
                parse_mode=ParseMode.MARKDOWN
            )
        except:
            pass

        # پیام قربانی
        try:
            await context.bot.send_message(
                chat_id=victim_data['user_id'],
                text=(
                    f"🚨 *توپت دزدیده شد!*\n\n"
                    f"😤 یکی توپ {ball_info['emoji']} {ball_info['name']} تو رو دزدید!\n"
                    f"🆔 دزد: `{thief_id}`\n\n"
                    f"💡 برو خودت یه توپ دیگه بخر یا دزدی کن!"
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except:
            pass
    else:
        # ★★★ دزدی ناموفق - توپ دزد به قربانی می‌رسه ★★★
        thief_ball_type = thief['ball_type']
        thief_ball_durability = thief['ball_durability']

        if thief_ball_type > 0:
            # انتقال توپ دزد به قربانی
            await db.update_user(thief_id, ball_type=0, ball_durability=0, ball_purchases=0)
            victim_new_gold = victim_data['gold']
            await db.update_user(victim_data['user_id'], ball_type=thief_ball_type, ball_durability=thief_ball_durability)

            thief_ball_info = cfg.BALL_TYPES.get(thief_ball_type, cfg.BALL_TYPES[0])

            try:
                await context.bot.edit_message_text(
                    f"🚨 *دزدی ناموفق!*\n\n"
                    f"👤 دزد: {thief['first_name']}\n"
                    f"❌ گفتی و گرفتن!\n"
                    f"💥 مجازات: توپ {thief_ball_info['emoji']} {thief_ball_info['name']} شما به قربانی رسید!\n"
                    f"💰 هزینه: {cfg.THEFT_COST} دلار (هدر رفت)\n\n"
                    f"💡 دفعه بعد موفق‌تر باش!",
                    chat_id=chat_id,
                    message_id=result_msg_id,
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass

            # پیام قربانی
            try:
                await context.bot.send_message(
                    chat_id=victim_data['user_id'],
                    text=(
                        f"🎉 *خبر خوب!*\n\n"
                        f"یکی خواست توپت رو بدزده ولی نشد!\n"
                        f"🎁 مجازات دزد: توپ {thief_ball_info['emoji']} {thief_ball_info['name']} به شما رسید!\n"
                        f"🆔 دزد: `{thief_id}`"
                    ),
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
        else:
            # دزد توپ نداشت (احتمالاً شکسته)
            try:
                await context.bot.edit_message_text(
                    f"🚨 *دزدی ناموفق!*\n\n"
                    f"👤 دزد: {thief['first_name']}\n"
                    f"❌ گفتی و گرفتن!\n"
                    f"💰 هزینه: {cfg.THEFT_COST} دلار (هدر رفت)\n\n"
                    f"💡 دفعه بعد موفق‌تر باش!",
                    chat_id=chat_id,
                    message_id=result_msg_id,
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
