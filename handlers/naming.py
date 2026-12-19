# -*- coding: utf-8 -*-
"""اسم گذاری فوتبالی v8"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import config as cfg
import core.database as db
from core.helpers import send_typing, check_channel_membership, safe_reply


async def name_setting_command(update, context):
    """دستور اسم گذاری فوتبالی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    # گرفتن اسم جدید از پیام
    text = message.text or ""
    if "اسم گذاری فوتبالی" in text:
        name = text.replace("اسم گذاری فوتبالی", "").strip()
    else:
        name = " ".join(context.args) if context.args else ""

    if not name:
        ud = await db.get_user(user.id)
        current_name = ud.get('custom_name', '') if ud else ''
        text_msg = "📝 *اسم گذاری فوتبالی*\n\n"
        if current_name:
            text_msg += f"👤 اسم فعلی شما: *{current_name}*\n\n"
        text_msg += "👇 اسم جدیدت رو بنویس!\nمثال: `اسم گذاری فوتبالی رونالدو`\n\n"
        text_msg += f"⚠️ بین {cfg.NAME_MIN_LENGTH} تا {cfg.NAME_MAX_LENGTH} کاراکتر"
        await safe_reply(message, text_msg, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    # اعتبارسنجی
    if len(name) < cfg.NAME_MIN_LENGTH:
        await safe_reply(message, 
            f"😤 اسم خیلی کوتاهه!\nحداقل {cfg.NAME_MIN_LENGTH} کاراکتر بنویس!",
            reply_to_message_id=message.message_id
        )
        return

    if len(name) > cfg.NAME_MAX_LENGTH:
        await safe_reply(message, 
            f"😤 اسم خیلی بلنده!\nحداکثر {cfg.NAME_MAX_LENGTH} کاراکتر بنویس!",
            reply_to_message_id=message.message_id
        )
        return

    # ذخیره
    await db.update_user(user.id, custom_name=name)

    await safe_reply(message, 
        f"✅ *اسم شما ثبت شد!*\n\n👤 اسم جدید: *{name}*\n\n💡 حالا هر کی اسمت رو بفرسته، پروفایلت رو می‌بینه!",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )


async def profile_by_name_command(update, context):
    """وقتی کاربر اسم خودش رو بفرسته، پروفایلشو نشون بده
    فقط خودش می‌تونه - دیگران اگه اسمشو بفرستن هیچ اتفاقی نمی‌افته"""
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat_id = update.effective_chat.id
    if not message.text:
        return
    text = (message.text or "").strip()

    if not text or len(text) < cfg.NAME_MIN_LENGTH or len(text) > cfg.NAME_MAX_LENGTH:
        return  # طول مناسب نیست، بذار بقیه هندلرها اجرا بشن

    # جستجوی کاربر با این اسم
    conn = db.get_db()
    async with conn.execute(
        "SELECT * FROM users WHERE custom_name = ? AND custom_name != '' AND is_blocked = 0 LIMIT 1",
        (text,)
    ) as c:
        r = await c.fetchone()
        if not r:
            return  # کاربری با این اسم نیست

    target_data = dict(r)

    # ★★★ فقط خودش می‌تونه پروفایلشو ببینه ★★★
    # اگه شخص دیگه‌ای اسمشو فرستاده، هیچ اتفاقی نمی‌افته
    if target_data['user_id'] != user.id:
        return  # شخص دیگه‌ای اسمشو فرستاده، بی‌خیال شو

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)


    # نمایش پروفایل خودش
    from handlers.profile import show_profile_by_data
    await show_profile_by_data(update, target_data, is_other=False)
