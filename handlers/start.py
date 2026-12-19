# -*- coding: utf-8 -*-
"""شروع و کاربر عادی v5"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ApplicationHandlerStop
from telegram.constants import ParseMode
import config as cfg
import core.database as db
import time as _time
from core.helpers import is_admin, send_typing, check_channel_membership, is_member_of_channel, safe_answer, safe_reply
from core.keyboards import start_user_kb, admin_main_kb


async def start_command(update, context):
    user = update.effective_user
    chat_type = update.effective_chat.type

    await send_typing(context, update.effective_chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(update.message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    if is_admin(user.id):
        text = (
            f"👑 *پنل ادمین کل*\n\n"
            f"👤 ادمین: {cfg.ADMIN_NAME}\n"
            f"🆔 آیدی: `{cfg.ADMIN_ID}`\n"
            f"🤖 نسخه: {cfg.BOT_VERSION}\n\n"
            f"⚙️ یک گزینه را انتخاب کنید:"
        )
        await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=admin_main_kb())
    else:
        if chat_type == "private":
            text = (
                f"⚽ *به ربات پاتبال {cfg.BOT_VERSION} خوش آمدی!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"🤖 من یک بات فوتبالم که فقط در *گپ‌ها* کار می‌کنم!\n\n"
                f"✨ *امکانات من:*\n"
                f"• ⚡ امتیازگیری با `سووووو` (هر ۷ دقیقه)\n"
                f"• ⚽ بازی فوتبال همیشگی (هر زمان)\n"
                f"• ⚔️ دوئل و بازی رقابتی گپ vs گپ\n"
                f"• 🏆 جام جهانی فوتبال (گپ سطح ۵+)\n"
                f"• 🛒 فروشگاه، سپرده، هدیه، قرعه کشی\n"
                f"• 📊 پروفایل و آمار پیشرفته\n"
                f"• 🎮 بسکتبال، توپ بازی، توپ دزدی، چیستان\n\n"
                f"⚠️ *نکته مهم:* برای کارکردن کامل در گپ، من باید *ادمین گپ* باشم!\n\n"
                f"👇 *منو به گپ ببر:*"
            )
            await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=start_user_kb())
        else:
            text = (
                f"⚽ سلام {user.first_name}!\n\n"
                f"🤖 من پاتبالم! ربات فوتبال کامل.\n\n"
                f"📋 *برای دیدن همه دستورات بگو:* `دستورات`"
            )
            await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN)


async def help_command(update, context):
    user = update.effective_user
    if await db.is_user_blocked(user.id):
        await safe_reply(update.message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    await send_typing(context, update.effective_chat.id)

    if is_admin(user.id) and update.effective_chat.type == "private":
        text = (
            f"👑 *دستورات ادمین کل:*\n\n"
            f"• `/start` - باز کردن پنل ادمین\n"
            f"• `بازی امشب جام جهانی` - تعیین بازی امشب جام جهانی (دستور سریع)\n\n"
            f"👇 *یا از دکمه‌های شیشه‌ای استفاده کن:*"
        )
        await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=admin_main_kb())
    else:
        text = (
            f"📋 *دستورات ربات پاتبال {cfg.BOT_VERSION}*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"⚡ *امتیازگیری:*\n"
            f"• `سووووو` - امتیاز بگیر (هر ۷ دقیقه)\n\n"
            f"👤 *کاربری:*\n"
            f"• `پروفایل فوتبالم` - پروفایل شما\n"
            f"• `پروفایل فوتبالی اش` - پروفایل دیگران (ریپلای روی پیام کاربر)\n"
            f"• `آمار پیشرفته فوتبالی` - آمار کامل شما\n"
            f"• `دستورات` - این پیام\n\n"
            f"🎁 *روزانه:*\n"
            f"• `جایزه روزانه` - ۱۵ دلار رایگان روزانه\n\n"
            f"📊 *آمار گپ:*\n"
            f"• `آمار گپ فوتبالی` - آمار کامل گپ\n"
            f"• `برترین های فوتبالی` - ۱۰ کاربر برتر\n\n"
            f"👥 *تیم:*\n"
            f"• `تغییر نام تیم [اسم]` - تغییر نام تیم گپ (مالک/ادمین)\n"
            f"• `اسم گذاری فوتبالی [اسم]` - اسم‌گذاری بازیکن\n\n"
            f"🎮 *بازی‌ها:*\n"
            f"• `شروع بازی` - بازی فوتبال ۷ دقیقه‌ای (مالک/ادمین گپ)\n"
            f"• `بازی رقابتی فوتبالی` - چالش گپ vs گپ\n"
            f"• `دوئل فوتبالی` - دوئل ۱v۱، ۶ دقیقه (ریپلای روی کاربر)\n"
            f"• `بسکتبال بازی` - بازی بسکتبال\n"
            f"• `توپ بازی` - بازی با توپ\n"
            f"• `توپ دزدی` - دزدی توپ\n"
            f"• `بترک فوتبالی` - شکستن توپ برای امتیاز\n"
            f"• `چی فوتبالی` - چیستان ایموجی (ریپلای جواب)\n"
            f"• `تایپیست فوتبالی` - تایپ انگلیسی و پاداش (سطح ۳+)\n\n"
            f"🏆 *جام جهانی:*\n"
            f"• `جام جهانی` - وضعیت جام جهانی\n"
            f"• `آمار جام جهانی` - آمار جام (در زمان بازی)\n"
            f"• `لایو جام جهانی` - بازی‌های زنده\n"
            f"• `ثبت نام جام جهانی` - ثبت‌نام تیم (مالک گپ، گپ سطح ۵+)\n\n"
            f"🛒 *اقتصادی:*\n"
            f"• `فروشگاه فوتبالی` - خرید شانس، توپ، بازیکن\n"
            f"• `سپرده گذاری فوتبالی` - سرمایه‌گذاری (۱.۵ برابر، ۲۴ ساعت)\n"
            f"• `هدیه فوتبالی X دلار` - هدیه به دیگران (ریپلای)\n"
            f"• `قرعه کشی فوتبالی` - قرعه کشی\n\n"
            f"🔔 *داور (ریپلای روی بازیکن):*\n"
            f"• `کارت قرمز` - اخراج بازیکن (حذف درجا)\n"
            f"• `کارت زرد` - اخطار بازیکن\n"
            f"• `سوت پایان` / `پایان بازی` - پایان بازی\n\n"
            f"🧹 *مدیریت گپ (مالک/ادمین):*\n"
            f"• `حذف تعداد X پیام` - پاک کردن پیام‌های ربات (حداکثر ۱۰۰)\n\n"
            f"⚠️ *نکته:* همه دستورات فقط در گپ کار می‌کنن! در پیوی فقط `/start` کار می‌کنه."
        )
        await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN)


async def add_to_group_callback(update, context):
    query = update.callback_query
    await safe_answer(query)
    bot_username = (await context.bot.get_me()).username
    add_url = f"https://t.me/{bot_username}?startgroup=true"
    text = (
        f"👥 *افزودن به گروپ*\n\n"
        f"👇 روی دکمه زیر بزن تا منو به گروپت اضافه کنی:\n\n"
        f"⚠️ *نکته:* بعد از اضافه شدن، من رو *ادمین گروپ* کن!"
    )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(text="➕ افزودن به گروپ", url=add_url)]])
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)


async def feedback_callback(update, context):
    """دکمه نظردهی"""
    query = update.callback_query
    user = query.from_user
    await safe_answer(query)

    # ذخیره state برای دریافت نظر
    if 'feedback_pending' not in context.user_data:
        context.user_data['feedback_pending'] = {}
    context.user_data['feedback_pending'][user.id] = True

    await query.edit_message_text(
        f"💡 *نظر دهی*\n\n"
        f"📝 نظر یا پیشنهاد خود را بفرستید:\n"
        f"(نظر شما به ادمین ارسال می‌شه)",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(text="❌ لغو", callback_data="feedback_cancel")
        ]])
    )


async def feedback_cancel_callback(update, context):
    """لغو نظردهی"""
    query = update.callback_query
    user = query.from_user
    await safe_answer(query)
    if 'feedback_pending' in context.user_data:
        context.user_data['feedback_pending'].pop(user.id, None)
    try:
        await query.edit_message_text("❌ لغو شد.")
    except:
        pass


async def handle_feedback_message(update, context):
    """دریافت پیام نظر"""
    message = update.message
    user = update.effective_user

    if not message or not user:
        return

    if 'feedback_pending' not in context.user_data or user.id not in context.user_data.get('feedback_pending', {}):
        return

    feedback_text = message.text or ""
    if not feedback_text.strip():
        return

    # حذف state
    context.user_data['feedback_pending'].pop(user.id, None)

    # ارسال به ادمین
    try:
        await context.bot.send_message(
            chat_id=cfg.ADMIN_ID,
            text=(
                f"💡 *نظر جدید!*\n\n"
                f"👤 از: {user.first_name}\n"
                f"🆔 آیدی: `{user.id}`\n\n"
                f"📝 نظر:\n{feedback_text}"
            ),
            parse_mode=ParseMode.MARKDOWN
        )
    except:
        pass

    await safe_reply(message, 
        "✅ نظر شما ارسال شد!\n🙏 ممنون از نظرت!",
        reply_to_message_id=message.message_id
    )


# ★★★ کش عضویت در کانال - برای جلوگیری از API call زیاد ★★★
_channel_cache = {}  # user_id -> (is_member, timestamp)
_CHANNEL_CACHE_TTL = 300  # ۵ دقیقه


async def _is_member_cached(context, user_id, channel_id):
    """چک عضویت با کش - فقط هر ۵ دقیقه یه بار API call می‌زنه"""
    now = _time.time()
    cached = _channel_cache.get(user_id)
    if cached:
        is_member, ts = cached
        if now - ts < _CHANNEL_CACHE_TTL:
            return is_member
    # API call
    is_member = await is_member_of_channel(context, user_id, channel_id)
    _channel_cache[user_id] = (is_member, now)
    return is_member


async def blocked_user_message(update, context):
    """هندلر اولیه - فقط چک مسدود بودن"""
    user = update.effective_user
    if not user: return
    if is_admin(user.id): return  # ادمین معاف

    # فقط برای پیام‌ها و callback‌ها
    if not update.message and not update.callback_query:
        return

    await db.create_user(user.id, user.username, user.first_name)

    # چک مسدود بودن
    if await db.is_user_blocked(user.id):
        if update.message:
            await safe_reply(update.message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید", reply_to_message_id=update.message.message_id)
        raise ApplicationHandlerStop

    # ★★★ زمین بازی حذف شد - هیچ محدودیتی نیست ★★★
