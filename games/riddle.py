# -*- coding: utf-8 -*-
"""چیستان با ایموجی v18"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import random, time, asyncio
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, get_cooldown_remaining, get_random_range, check_channel_membership, safe_reply

# ★★★ لیست ۹۰ چیستان ایموجی ★★★
RIDDLES = [
    # ===== آسان (easy) - 20 تا =====
    {"emojis": "⚽ + 🥅", "answer": "گل", "hint": "گ-", "level": "easy"},
    {"emojis": "🏀 + 🏀", "answer": "بسکتبال", "hint": "ب-----", "level": "easy"},
    {"emojis": "🦁 + 👑", "answer": "شیر شاه", "hint": "ش-- ش--", "level": "easy"},
    {"emojis": "🌞 + 🌙", "answer": "روز و شب", "hint": "ر-- و ش--", "level": "easy"},
    {"emojis": "🐱 + 🐭", "answer": "گربه و موش", "hint": "گ--- و م--", "level": "easy"},
    {"emojis": "☕ + 📖", "answer": "قهوه و کتاب", "hint": "ق--- و ک---", "level": "easy"},
    {"emojis": "🌙 + ⭐", "answer": "ماه و ستاره", "hint": "م-- و س----", "level": "easy"},
    {"emojis": "🔑 + 🚪", "answer": "کلید و در", "hint": "ک-- و د-", "level": "easy"},
    {"emojis": "🐶 + 🦴", "answer": "سگ و استخوان", "hint": "س- و ا-----", "level": "easy"},
    {"emojis": "🍎 + 📚", "answer": "سیب و کتاب", "hint": "س-- و ک---", "level": "easy"},
    {"emojis": "🚗 + 🏁", "answer": "مسابقه ماشین", "hint": "م----- م----", "level": "easy"},
    {"emojis": "🎸 + 🎵", "answer": "گیتار و موسیقی", "hint": "گ---- و م----", "level": "easy"},
    {"emojis": "🍕 + 😋", "answer": "پیتزا خوشمزه", "hint": "پ--- خ----", "level": "easy"},
    {"emojis": "💧 + 🌊", "answer": "آب و موج", "hint": "آ- و م--", "level": "easy"},
    {"emojis": "🎂 + 🎉", "answer": "تولد جشن", "hint": "ت--د ج--ن", "level": "easy"},
    {"emojis": "🚀 + 🌙", "answer": "سفر به ماه", "hint": "س--ر ب- م--", "level": "easy"},
    {"emojis": "❤️ + 🔥", "answer": "عشق آتشین", "hint": "ع-- آ---ن", "level": "easy"},
    {"emojis": "🌧️ + ☔", "answer": "باران و چتر", "hint": "ب--- و چ---", "level": "easy"},
    {"emojis": "🥇 + 🏆", "answer": "مدال طلا", "hint": "م--- ط--", "level": "easy"},
    {"emojis": "🌅 + ☀️", "answer": "طلوع آفتاب", "hint": "ط--- آ----", "level": "easy"},
    # ===== متوسط (medium) - 20 تا =====
    {"emojis": "🦅 + 🏔️", "answer": "عقاب کوه", "hint": "ع--- ک--", "level": "medium"},
    {"emojis": "🧊 + 🐻 + ❄️", "answer": "خرس قطبی", "hint": "خ-- ق---", "level": "medium"},
    {"emojis": "🌋 + 🔥", "answer": "آتشفشان", "hint": "آ------", "level": "medium"},
    {"emojis": "🐉 + 🏰", "answer": "اژدها و قلعه", "hint": "ا--- و ق---", "level": "medium"},
    {"emojis": "🧜‍♀️ + 🌊", "answer": "پری دریا", "hint": "پ-- د---", "level": "medium"},
    {"emojis": "🦈 + 🌊", "answer": "کوسه دریا", "hint": "ک--- د---", "level": "medium"},
    {"emojis": "🕷️ + 🕸️", "answer": "عنکبوت تار", "hint": "ا----- ت--", "level": "medium"},
    {"emojis": "🦕 + 🌴", "answer": "دایناسور جنگل", "hint": "د------- ج----", "level": "medium"},
    {"emojis": "🧙‍♂️ + 🪄", "answer": "جادوگر", "hint": "ج----", "level": "medium"},
    {"emojis": "🦉 + 🌙", "answer": "جغد شب", "hint": "ج-- ش-", "level": "medium"},
    {"emojis": "🏰 + 👑", "answer": "قلعه پادشاهی", "hint": "ق--- پ------", "level": "medium"},
    {"emojis": "🦄 + 🌈", "answer": "تک شاخ رنگین کمان", "hint": "ت- ش-- ر---- ک---", "level": "medium"},
    {"emojis": "🐙 + 🌊", "answer": "هشت پا دریا", "hint": "ه--- پ- د---", "level": "medium"},
    {"emojis": "🦊 + 🌲", "answer": "روباه جنگل", "hint": "ر--- ج---", "level": "medium"},
    {"emojis": "🐺 + 🌕", "answer": "گرگ کامل ماه", "hint": "گ-- ک--- م--", "level": "medium"},
    {"emojis": "🦩 + 🌊", "answer": "فلامینگو ساحل", "hint": "ف----- س---", "level": "medium"},
    {"emojis": "🦇 + 🌙", "answer": "خفاش شب", "hint": "خ---- ش-", "level": "medium"},
    {"emojis": "🐎 + 🌪️", "answer": "اسب طوفان", "hint": "ا-- ط---", "level": "medium"},
    {"emojis": "🦋 + 🌸", "answer": "پروانه و گل", "hint": "پ---- و گ-", "level": "medium"},
    {"emojis": "🐅 + 🌴", "answer": "ببر جنگل", "hint": "ب-- ج---", "level": "medium"},
    # ===== سخت (hard) - 20 تا =====
    {"emojis": "🏛️ + 📜 + ⚡", "answer": "معبد Zeus", "hint": "م--- ز--", "level": "hard"},
    {"emojis": "🗿 + 🏝️", "answer": "مویای جزیره", "hint": "م--- ج----", "level": "hard"},
    {"emojis": "🪐 + 👽 + 🚀", "answer": "سیاره بیگانه فضا", "hint": "س--- ب------ ف--", "level": "hard"},
    {"emojis": "🧬 + 🦿 + 🤖", "answer": "سایبورگ ژنتیک", "hint": "س------ ژ----", "level": "hard"},
    {"emojis": "🌋 + 🦖 + 💀", "answer": "انقراض دایناسور", "hint": "ا----- د-------", "level": "hard"},
    {"emojis": "🧊 + 🚢 + 🌊", "answer": "تایتانیک کوه یخ", "hint": "ت----- ک-- ی--", "level": "hard"},
    {"emojis": "🔮 + 🪄 + 👁️", "answer": "ساحر چشم", "hint": "س--- چ---", "level": "hard"},
    {"emojis": "⚔️ + 🛡️ + 🐉", "answer": "شوالیه اژدها", "hint": "ش----- ا---", "level": "hard"},
    {"emojis": "🧭 + 🗺️ + ⛵", "answer": "کاوشگر نقشه دریا", "hint": "ک----- ن--- د---", "level": "hard"},
    {"emojis": "🏺 + 📜 + 🔥", "answer": "تاریخ باستانی", "hint": "ت---- ب-----", "level": "hard"},
    {"emojis": "🦅 + 🐍 + 👑", "answer": "امپراتوری عقاب", "hint": "ا------ ع---", "level": "hard"},
    {"emojis": "🌌 + 🌟 + 🪐", "answer": "کهکشان سیاره ستاره", "hint": "ک----- س--- م---", "level": "hard"},
    {"emojis": "🧪 + 🦠 + ⚗️", "answer": "ویروس آزمایش", "hint": "و--- از----", "level": "hard"},
    {"emojis": "🪓 + 🌲 + 🏔️", "answer": "چوب بر کوه", "hint": "چ-- ب- ک--", "level": "hard"},
    {"emojis": "🗡️ + 🗝️ + 🚪", "answer": "کلید پادشاهی", "hint": "ک--- پ------", "level": "hard"},
    {"emojis": "🌋 + 🌋 + 🌊", "answer": "زنجیره آتشفشان", "hint": "ز----- آ------", "level": "hard"},
    {"emojis": "🦋 + 🌺 + 🌸", "answer": "باغ پروانه", "hint": "ب-- پ----", "level": "hard"},
    {"emojis": "⚖️ + ⚔️ + 👑", "answer": "عدالت سلطنتی", "hint": "ع--- س------", "level": "hard"},
    {"emojis": "🧜‍♀️ + 🧜‍♂️ + 🌊", "answer": "قلعه زیر دریا", "hint": "ق--- ز-- د---", "level": "hard"},
    {"emojis": "🏆 + ⚽ + 🥅", "answer": "جام جهانی فوتبال", "hint": "ج- ج---- ف-----", "level": "hard"},
]


async def riddle_command(update, context):
    """دستور چی فوتبالی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...")
        return

    if not await check_user_level(user.id, cfg.RIDDLE_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, f"❌ سطحت باید حداقل {cfg.RIDDLE_MIN_LEVEL} باشه!\n📊 سطح شما: {ud['level'] if ud else 1}", reply_to_message_id=message.message_id)
        return

    ud = await db.get_user(user.id)
    remaining = get_cooldown_remaining(ud.get('last_riddle_time', 0), cfg.RIDDLE_COOLDOWN_MIN)
    if remaining > 0:
        mins = remaining // 60
        secs = remaining % 60
        await safe_reply(message, f"⏳ تایپیست گرامی!\n\n{mins:02d}:{secs:02d} صبر کن... 😏", reply_to_message_id=message.message_id)
        return

    # انتخاب چیستان تصادفی
    riddle = random.choice(RIDDLES)
    level_key = riddle['level']
    diff = cfg.RIDDLE_DIFFICULTY_LEVELS.get(level_key, cfg.RIDDLE_DIFFICULTY_LEVELS['easy'])
    diff_name = diff['name']
    diff_emoji = diff['emoji']
    gold_range = diff['gold']
    points_range = diff['points']

    # ثبت زمان
    await db.update_user(user.id, last_riddle_time=int(time.time()))

    # ساخت متن
    text = (
        f"🧩 *چی فوتبالی!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"← {riddle['emojis']} = ؟\n\n"
        f"💡 راهنما:\n"
        f"`{riddle['hint']}`\n\n"
        f"📊 سختی: {diff_emoji} *{diff_name}*\n"
        f"💰 پاداش: {gold_range[0]}-{gold_range[1]} دلار + {points_range[0]}-{points_range[1]} امتیاز\n\n"
        f"👇 جواب رو در جواب همین پیام بنویس!\n"
        f"⏱️ مهلت: {cfg.RIDDLE_TIME_SEC} ثانیه"
    )

    sent = await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)

    if sent and update.effective_chat.type != "private":
        try: await db.log_bot_message(chat_id, sent.message_id)
        except: pass

    # ذخیره در chat_data
    if 'active_riddles' not in context.chat_data:
        context.chat_data['active_riddles'] = {}
    if sent:
        context.chat_data['active_riddles'][sent.message_id] = {
            'answer': riddle['answer'],
            'user_id': user.id,
            'started_at': time.time(),
            'completed': False,
            'level': level_key,
            'gold_range': gold_range,
            'points_range': points_range,
        }
        # تایمر انقضا
        asyncio.create_task(_expire_riddle(context, chat_id, sent.message_id, cfg.RIDDLE_TIME_SEC))


async def _expire_riddle(context, chat_id, message_id, delay):
    """انقضای چیستان"""
    await asyncio.sleep(delay)
    if 'active_riddles' not in context.chat_data:
        return
    if message_id not in context.chat_data['active_riddles']:
        return
    riddle = context.chat_data['active_riddles'][message_id]
    if not riddle['completed']:
        riddle['completed'] = True
        try:
            await context.bot.edit_message_text(
                f"⏱️ زمان تموم شد!\n\n📝 جواب درست: *{riddle['answer']}*",
                chat_id=chat_id,
                message_id=message_id,
                parse_mode=ParseMode.MARKDOWN
            )
        except: pass
        context.chat_data['active_riddles'].pop(message_id, None)


async def handle_riddle_answer(update, context):
    """هندلر جواب چیستان - وقتی کاربر در جواب پیام چیستان جواب می‌فرسته"""
    message = update.message
    user = update.effective_user

    if not message or not user:
        return

    chat_id = update.effective_chat.id if update.effective_chat else None
    if not chat_id:
        return

    # باید ریپلای کرده باشه
    if not message.reply_to_message:
        return

    replied = message.reply_to_message
    if not replied.from_user or not replied.from_user.is_bot:
        return

    message_id = replied.message_id

    # چک وجود چیستان فعال
    if 'active_riddles' not in context.chat_data or message_id not in context.chat_data['active_riddles']:
        return

    riddle = context.chat_data['active_riddles'][message_id]
    if riddle['completed']:
        return

    # فقط کاربری که چیستان رو شروع کرده
    if user.id != riddle['user_id']:
        return

    answer = (message.text or "").strip()
    correct_answer = riddle['answer'].strip()

    # مقایسه (فارسی نرمال‌سازی)
    import unicodedata
    norm_answer = unicodedata.normalize('NFKC', answer).replace('ي', 'ی').replace('ك', 'ک').lower()
    norm_correct = unicodedata.normalize('NFKC', correct_answer).replace('ي', 'ی').replace('ك', 'ک').lower()

    if norm_answer == norm_correct:
        # ★★★ جواب درست ★★★
        riddle['completed'] = True
        gold_range = riddle.get('gold_range', (10, 30))
        points_range = riddle.get('points_range', (1, 3))
        gold = random.randint(gold_range[0], gold_range[1])
        points = random.randint(points_range[0], points_range[1])
        result = await db.add_points(user.id, points, gold)

        success_text = (
            f"🎉 *آفرین! درست بود!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📝 جواب: *{correct_answer}*\n"
            f"💰 پاداش: +{gold} دلار +{points} امتیاز"
        )

        try:
            await context.bot.edit_message_text(success_text, chat_id=chat_id, message_id=message_id, parse_mode=ParseMode.MARKDOWN)
        except: pass

        # حذف پیام کاربر
        try:
            await message.delete()
        except: pass

        context.chat_data['active_riddles'].pop(message_id, None)
