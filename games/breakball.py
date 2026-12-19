# -*- coding: utf-8 -*-
"""توپ را بترکون v13"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import config as cfg
import core.database as db
from core.helpers import send_typing, check_channel_membership, safe_answer, safe_reply
from core.keyboards import break_ball_kb, break_ball_confirm_kb


async def break_ball_command(update, context):
    """دستور توپ را بترکون"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    ud = await db.get_user(user.id)

    # اگه توپ نداره
    if ud['ball_type'] == 0:
        await safe_reply(message, 
            "😤 توپ نداری که بترکونیش!\n🛒 برو توپ بخر: `فروشگاه فوتبالی`",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    ball_info = cfg.BALL_TYPES.get(ud['ball_type'], cfg.BALL_TYPES[0])

    text = (
        f"💥 *توپ را بترکون*\n\n"
        f"⚽ توپ فعلی شما: {ball_info['emoji']} {ball_info['name']}\n"
        f"📊 استهلاک: {ud['ball_durability']} بازی دیگه\n\n"
        f"⚠️ آیا مطمئن هستید که می‌خواهید این توپ را بترکونید؟\n"
        f"❌ این کار غیرقابل بازگشت است!"
    )

    sent = await safe_reply(message, 
        text,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=break_ball_confirm_kb(ud['ball_type']),
        reply_to_message_id=message.message_id
    )

    if update.effective_chat.type != "private":
        await db.log_bot_message(chat_id, sent.message_id)


async def break_ball_callback(update, context):
    """هندلر دکمه‌های توپ را بترکون"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    await safe_answer(query)

    if data == "breakcancel":
        try:
            await query.edit_message_text("✅ عملیات لغو شد.")
        except:
            pass
        return

    # breakconfirm_<ball_type>
    if data.startswith("breakconfirm_"):
        try:
            ball_type = int(data.replace("breakconfirm_", ""))
        except:
            await safe_answer(query, "خطا!", show_alert=True)
            return

        await db.create_user(user.id, user.username, user.first_name)
        ud = await db.get_user(user.id)

        # چک که هنوز همون توپ رو داره
        if ud['ball_type'] != ball_type:
            await safe_answer(query, "❌ این توپ رو دیگه نداری!", show_alert=True)
            try:
                await query.edit_message_text("❌ این توپ رو دیگه نداری!")
            except:
                pass
            return

        ball_info = cfg.BALL_TYPES.get(ball_type, cfg.BALL_TYPES[0])

        # بترکون توپ رو
        await db.update_user(user.id, ball_type=0, ball_durability=0, ball_purchases=0)

        text = (
            f"💥 *توپ بترکید!*\n\n"
            f"⚽ {ball_info['emoji']} {ball_info['name']} از بین رفت!\n\n"
            f"🛒 می‌تونی توپ جدید بخر: `فروشگاه فوتبالی`"
        )

        try:
            await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
        except:
            pass
