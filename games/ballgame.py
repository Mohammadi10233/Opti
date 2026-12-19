# -*- coding: utf-8 -*-
"""
بازی توپ بازی v6 - خودکار (بدون ریپلای)
کاربر دستور می‌زنه → ربات دکمه ⚽ می‌فرسته → کاربر روش کلیک می‌کنه → نتیجه
"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import (
    send_typing, check_user_level, get_cooldown_remaining,
    get_ball_info, get_ball_cooldown, get_random_range, check_channel_membership,
    safe_answer, safe_reply,
)
from core.keyboards import btn
from telegram import InlineKeyboardMarkup


async def ball_game_command(update, context):
    """دستور توپ بازی"""
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat = update.effective_chat
    if not chat:
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    if not await check_user_level(user.id, cfg.BALLGAME_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, f"❌ توپ بازی نیاز به سطح {cfg.BALLGAME_MIN_LEVEL}+!\n📊 سطح: {ud['level'] if ud else 1}", reply_to_message_id=message.message_id)
        return

    ud = await db.get_user(user.id)

    # شرط داشتن توپ
    if ud['ball_type'] == 0:
        await safe_reply(message, 
            "😤 توپ نداری که بازی کنی!\n"
            "🛒 برو توپ بخر: `فروشگاه فوتبالی`\n\n"
            "💡 برو سوووو بگو و پول دربیار!",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # بررسی کاول دون
    cooldown_min = get_ball_cooldown(ud['ball_type'])
    remaining = get_cooldown_remaining(ud['last_ballgame_time'], cooldown_min)

    if remaining > 0:
        mins = remaining // 60
        secs = remaining % 60
        ball_info = get_ball_info(ud['ball_type'])
        await safe_reply(message, f"⏱️ کاول دون توپ {ball_info['emoji']} {ball_info['name']}\n⏳ {mins} دقیقه و {secs} ثانیه", reply_to_message_id=message.message_id)
        return

    ball_info = get_ball_info(ud['ball_type'])

    # ★★★ ربات دکمه ⚽ می‌فرسته، کاربر روش کلیک می‌کنه ★★★
    shoot_kb = InlineKeyboardMarkup([[btn(f"{ball_info['emoji']} شوت کن!", f"bg_shoot_{user.id}", style="primary")]])

    sent = await safe_reply(message, 
        f"⚽ *توپ بازی*\n\n👤 {user.first_name}\n⚽ توپ: {ball_info['emoji']} {ball_info['name']}\n\n👇 روی دکمه زیر بزن تا شوت کنی!\n⏱️ ۶۰ ثانیه مهلت!",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=shoot_kb,
        reply_to_message_id=message.message_id
    )
    if chat.type != "private":
        await db.log_bot_message(chat.id, sent.message_id)

    # ذخیره در chat_data
    if 'ball_games' not in context.chat_data:
        context.chat_data['ball_games'] = {}
    context.chat_data['ball_games'][sent.message_id] = {
        'user_id': user.id,
        'ball_type': ud['ball_type'],
        'completed': False,
        'started_at': time.time(),
    }

    asyncio.create_task(_expire_game(context, chat.id, sent.message_id, 60))


async def ball_game_action_callback(update, context):
    """★★★ هندلر کلیک روی دکمه شوت توپ بازی ★★★"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    await safe_answer(query)

    chat_id = query.message.chat_id
    message_id = query.message.message_id

    if 'ball_games' not in context.chat_data or message_id not in context.chat_data['ball_games']:
        await safe_answer(query, "❌ بازی منقضی شده!", show_alert=True)
        return

    gi = context.chat_data['ball_games'][message_id]
    if gi.get('completed'):
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    # فقط مالک بازی
    if user.id != gi['user_id']:
        await safe_answer(query, "❌ این بازی برای شما نیست!", show_alert=True)
        return

    # ثبت زمان بازی
    await db.update_user(user.id, last_ballgame_time=int(time.time()))

    ball_info = get_ball_info(gi['ball_type'])

    # ۵۵٪ موفقیت
    success = random.random() < cfg.BALLGAME_SUCCESS_RATE

    if success:
        gold = get_random_range(cfg.BALLGAME_WIN_GOLD_MIN, cfg.BALLGAME_WIN_GOLD_MAX)
        points = get_random_range(cfg.BALLGAME_WIN_POINTS_MIN, cfg.BALLGAME_WIN_POINTS_MAX)
        result = await db.add_points(user.id, points, gold)
        text = (
            f"⚽ *توپ بازی*\n\n"
            f"🎉 آفرین {user.first_name}!\n"
            f"⚽ توپ {ball_info['emoji']} {ball_info['name']}\n"
            f"✅ توپ رو گرفتی!\n\n"
            f"⭐ +{points} امتیاز\n💰 +{gold} دلار"
        )
    else:
        text = (
            f"⚽ *توپ بازی*\n\n"
            f"😅 {user.first_name} توپ رو گرفتی ولی ولش کردی!\n💔 هیچی نمی‌شه!"
        )
        result = None

    # ★★★ کاهش استهلاک توپ ★★★
    durability_result = await db.decrement_ball_durability(user.id)
    if durability_result and durability_result.get('broken'):
        broken_ball_info = cfg.BALL_TYPES.get(durability_result['ball_type'], cfg.BALL_TYPES[0])
        text += (
            f"\n\n💥 *توپت شکست!*\n"
            f"⚽ {broken_ball_info['emoji']} {broken_ball_info['name']} از بین رفت!\n"
            f"🛒 برو توپ جدید بخر: `فروشگاه فوتبالی`"
        )
    elif durability_result and not durability_result.get('broken'):
        text += f"\n\n📊 استهلاک توپ: {durability_result['remaining']} بازی دیگه"

    gi['completed'] = True
    try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
    except: pass
    context.chat_data['ball_games'].pop(message_id, None)

    if success and result and result.get('leveled_up'):
        from handlers.score import notify_level_up
        await notify_level_up(context, user.id, result['old_level'], result['new_level'])


async def _expire_game(context, chat_id, message_id, delay):
    await asyncio.sleep(delay)
    if 'ball_games' not in context.chat_data: return
    if message_id not in context.chat_data['ball_games']: return
    gi = context.chat_data['ball_games'][message_id]
    if not gi.get('completed'):
        try:
            await context.bot.edit_message_text("⏱️ زمان توپ بازی تمام شد!", chat_id=chat_id, message_id=message_id)
        except: pass
        context.chat_data['ball_games'].pop(message_id, None)
