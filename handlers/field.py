# -*- coding: utf-8 -*-
"""
هندلر زمین بازی - حذف شد (v43)
زمین بازی دیگه لازم نیست - همه می‌تونن بازی کنن بدون ساخت زمین
"""
from telegram import Update
from telegram.ext import ContextTypes


async def field_command(update, context):
    """دستور فوتبالی - دیگر لازم نیست"""
    # هیچ کاری نمی‌کنه - فقط پیام راهنما
    if update.message:
        await update.message.reply_text(
            "ℹ️ ساختن زمین بازی دیگه لازم نیست!\n\n"
            "🎮 مستقیم بازی کن: `شروع بازی`\n"
            "⚔️ دوئل: `دوئل فوتبالی`",
            parse_mode='Markdown'
        )


async def field_callback(update, context):
    """کالبک زمین بازی - حذف شد"""
    query = update.callback_query
    if query:
        try:
            await query.answer("زمین بازی حذف شد!", show_alert=True)
        except:
            pass
