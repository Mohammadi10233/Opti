# -*- coding: utf-8 -*-
"""
تایپیست فوتبالی - بازی تایپ انگلیسی با پاداش
- 5 ثانیه آمادگی (جمله نشون داده نمیشه)
- 10 ثانیه مهلت تایپ
- 2 دقیقه cooldown
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ApplicationHandlerStop
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import is_admin, send_typing, check_user_level, safe_answer, safe_send_message, safe_reply, safe_edit

# state های تایپیست فعال
TYPIST_STATES = {}  # user_id -> {'sentence': ..., 'started_at': ..., 'message_id': ..., 'phase': 'prep'/'typing'}


def _format_cooldown(remaining_sec):
    """فرمت cooldown به MM:SS با اعداد انگلیسی"""
    m = remaining_sec // 60
    s = remaining_sec % 60
    return f"{m:02d}:{s:02d}"


async def typist_command(update, context):
    """دستور تایپیست فوتبالی"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private":
        await safe_reply(message, "❌ این دستور فقط در گپ کار می‌کنه!", reply_to_message_id=message.message_id)
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...", reply_to_message_id=message.message_id)
        return

    # چک سطح
    if not is_admin(user.id) and not await check_user_level(user.id, cfg.TYPIST_MIN_LEVEL):
        u = await db.get_user(user.id)
        await safe_reply(message, f"❌ سطحت باید حداقل {cfg.TYPIST_MIN_LEVEL} باشه!\n📊 سطح شما: {u['level'] if u else 1}", reply_to_message_id=message.message_id)
        return

    # چک cooldown
    ud = await db.get_user(user.id)
    if ud:
        last = ud.get('last_typist_time', 0) or 0
        now = int(time.time())
        elapsed = now - last
        if elapsed < cfg.TYPIST_COOLDOWN_SEC:
            remaining = cfg.TYPIST_COOLDOWN_SEC - elapsed
            cooldown_str = _format_cooldown(remaining)
            await safe_reply(message,
                f"⏳ تایپیست گرامی!\n\n{cooldown_str} صبر کن... 😏",
                reply_to_message_id=message.message_id
            )
            return

    # اگه قبلاً فعال داره
    if user.id in TYPIST_STATES:
        await safe_reply(message, "⚠️ شما قبلاً یه تایپیست فعلی دارید! اول اون رو تموم کنید!", reply_to_message_id=message.message_id)
        return

    # انتخاب جمله رندوم
    sentence = random.choice(cfg.TYPIST_SENTENCES)

    # ثبت state (phase=prep)
    TYPIST_STATES[user.id] = {
        'sentence': sentence,
        'started_at': time.time(),
        'message_id': None,
        'chat_id': chat.id,
        'phase': 'prep',
    }

    # پیام آمادگی (بدون جمله)
    prep_text = (
        f"⌨️ *تایپیست فوتبالی!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 {user.first_name} بازی رو شروع کرد!\n\n"
        f"⏱️ آمادگی: {cfg.TYPIST_PREP_SEC} ثانیه\n"
        f"⌨️ کیبورد رو انگلیسی کن!\n\n"
        f"⏳ آماده شو..."
    )

    sent = await safe_send_message(context, chat.id, text=prep_text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        TYPIST_STATES[user.id]['message_id'] = sent.message_id
        try: await db.log_bot_message(chat.id, sent.message_id)
        except: pass

    # ثبت cooldown
    await db.update_user(user.id, last_typist_time=int(time.time()))

    # بعد از 5 ثانیه، جمله رو نشون بده و فاز typing رو شروع کن
    asyncio.create_task(_typist_show_sentence(context, user.id, chat.id, sent.message_id if sent else None))


async def _typist_show_sentence(context, user_id, chat_id, message_id):
    """بعد از 5 ثانیه آمادگی، جمله رو نشون بده و فاز typing رو شروع کن"""
    await asyncio.sleep(cfg.TYPIST_PREP_SEC)

    state = TYPIST_STATES.get(user_id)
    if not state or state.get('phase') != 'prep':
        return

    sentence = state['sentence']

    # آپدیت state به فاز typing
    state['phase'] = 'typing'
    state['started_at'] = time.time()

    # نمایش جمله
    typing_text = (
        f"⌨️ *همین الان تایپ کن!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 *جمله:*\n"
        f"```\n{sentence}\n```\n\n"
        f"⏱️ مهلت: {cfg.TYPIST_TIME_SEC} ثانیه\n"
        f"👇 *جمله رو (دقیقاً) در جواب این پیام بنویس!*"
    )

    try:
        if message_id:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=typing_text,
                parse_mode=ParseMode.MARKDOWN
            )
        else:
            sent = await safe_send_message(context, chat_id, text=typing_text, parse_mode=ParseMode.MARKDOWN)
            if sent:
                state['message_id'] = sent.message_id
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass
    except:
        sent = await safe_send_message(context, chat_id, text=typing_text, parse_mode=ParseMode.MARKDOWN)
        if sent:
            state['message_id'] = sent.message_id

    # تایمر 10 ثانیه
    asyncio.create_task(_typist_timeout(context, user_id, chat_id))


async def _typist_timeout(context, user_id, chat_id):
    """بستن تایپیست بعد از 10 ثانیه"""
    await asyncio.sleep(cfg.TYPIST_TIME_SEC)

    state = TYPIST_STATES.get(user_id)
    if not state:
        return
    if state.get('phase') != 'typing':
        return  # قبلاً جواب داده

    sentence = state['sentence']

    # حذف state
    TYPIST_STATES.pop(user_id, None)

    # محاسبه جریمه
    lose_gold = random.randint(cfg.TYPIST_LOSE_GOLD_MIN, cfg.TYPIST_LOSE_GOLD_MAX)
    lose_points = random.randint(cfg.TYPIST_LOSE_POINTS_MIN, cfg.TYPIST_LOSE_POINTS_MAX)

    # کم کردن از کاربر
    ud = await db.get_user(user_id)
    if ud:
        new_gold = max(0, ud['gold'] - lose_gold)
        new_points = max(0, ud['points'] - lose_points)
        await db.update_user(user_id, gold=new_gold, points=new_points)

    try:
        u = await context.bot.get_chat(user_id)
        name = u.first_name or "کاربر"
    except:
        name = "کاربر"

    text = (
        f"⏱️❌ *زمان تموم شد!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 {name} نتوانست تایپ کنه!\n"
        f"📝 جمله: `{sentence}`\n\n"
        f"💔 جریمه:\n"
        f"💰 -{lose_gold} دلار\n"
        f"📊 -{lose_points} امتیاز"
    )
    sent = await safe_send_message(context, chat_id, text=text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        try: await db.log_bot_message(chat_id, sent.message_id)
        except: pass


async def handle_typist_answer(update, context):
    """هندلر جواب تایپیست - چک می‌کنه اگه کاربر جمله رو درست تایپ کرده"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    # اگه ریپلای روی پیام تایپیست هست
    if not message.reply_to_message:
        return

    state = TYPIST_STATES.get(user.id)
    if not state:
        return  # تایپیست فعالی نیست

    if state.get('phase') != 'typing':
        return  # هنوز فاز آمادگی هست

    # چک اگه ریپلای روی پیام تایپیست هست
    if message.reply_to_message.message_id != state.get('message_id'):
        return

    text = (message.text or "").strip()
    sentence = state['sentence']

    # حذف state
    TYPIST_STATES.pop(user.id, None)

    # چک درست بودن
    if text == sentence:
        # موفق!
        win_gold = random.randint(cfg.TYPIST_WIN_GOLD_MIN, cfg.TYPIST_WIN_GOLD_MAX)
        win_points = random.randint(cfg.TYPIST_WIN_POINTS_MIN, cfg.TYPIST_WIN_POINTS_MAX)

        ud = await db.get_user(user.id)
        if ud:
            new_gold = ud['gold'] + win_gold
            new_points = ud['points'] + win_points
            await db.update_user(user.id, gold=new_gold, points=new_points)

        result_text = (
            f"✅ *عالی بود!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 {user.first_name} جمله رو درست تایپ کرد!\n"
            f"📝 جمله: `{sentence}`\n\n"
            f"🎁 پاداش:\n"
            f"💰 +{win_gold} دلار\n"
            f"📊 +{win_points} امتیاز"
        )
    else:
        # ناموفق
        lose_gold = random.randint(cfg.TYPIST_LOSE_GOLD_MIN, cfg.TYPIST_LOSE_GOLD_MAX)
        lose_points = random.randint(cfg.TYPIST_LOSE_POINTS_MIN, cfg.TYPIST_LOSE_POINTS_MAX)

        ud = await db.get_user(user.id)
        if ud:
            new_gold = max(0, ud['gold'] - lose_gold)
            new_points = max(0, ud['points'] - lose_points)
            await db.update_user(user.id, gold=new_gold, points=new_points)

        result_text = (
            f"❌ *اشتباه تایپ کردی!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 {user.first_name} جمله رو اشتباه تایپ کرد!\n"
            f"📝 جمله درست: `{sentence}`\n"
            f"📝 تایپ شما: `{text}`\n\n"
            f"💔 جریمه:\n"
            f"💰 -{lose_gold} دلار\n"
            f"📊 -{lose_points} امتیاز"
        )

    sent = await safe_send_message(context, chat.id, text=result_text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        try: await db.log_bot_message(chat.id, sent.message_id)
        except: pass
