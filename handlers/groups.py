# -*- coding: utf-8 -*-
"""مدیریت گروه v5"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import config as cfg
import core.database as db
from core.helpers import is_admin, is_group_owner, send_typing, sanitize_team_name, safe_reply


async def on_group_join(update, context):
    """وقتی ربات به گروه اضافه میشه"""
    new_members = update.message.new_chat_members if update.message and update.message.new_chat_members else []
    bot_id = (await context.bot.get_me()).id

    for member in new_members:
        if member.id == bot_id:
            chat = update.effective_chat
            owner_id = 0
            try:
                admins = await context.bot.get_chat_administrators(chat.id)
                for admin in admins:
                    if admin.status == 'creator':
                        owner_id = admin.user.id
                        break
                    elif admin.status == 'administrator' and owner_id == 0:
                        owner_id = admin.user.id
            except: pass
            if update.effective_user and owner_id == 0:
                owner_id = update.effective_user.id

            await db.create_group(chat.id, chat.title or "", owner_id)

            bot_is_admin = False
            try:
                mi = await context.bot.get_chat_member(chat.id, bot_id)
                if mi.status in ['administrator', 'creator']:
                    bot_is_admin = True
            except: pass

            if bot_is_admin:
                text = (
                    f"⚽ *سلام به همگی! من پاتبالم! 🤖*\n\n"
                    f"🏆 ربات فوتبال کامل با امکانات بی‌نظیر!\n\n"
                    f"✨ *امکانات:*\n"
                    f"• ⚡ امتیازگیری با `سووووو` (هر ۷ دقیقه)\n"
                    f"• 🌙 بازی فوتبال شبانه ساعت ۲۱\n"
                    f"• ⚔️ دوئل ۱v۱ و بازی رقابتی گپ vs گپ\n"
                    f"• 🏆 جام جهانی فوتبال (گپ سطح ۵+)\n"
                    f"• 🛒 فروشگاه، سپرده، هدیه، قرعه کشی\n"
                    f"• 📊 پروفایل، آمار، لیدربورد\n"
                    f"• 🎮 بسکتبال، توپ بازی، توپ دزدی، چیستان\n\n"
                    f"📋 *برای دیدن همه دستورات بگید:* `دستورات`\n\n"
                    f"👥 *مالک گپ می‌تونه:*\n"
                    f"• `تغییر نام تیم [اسم]` - تنظیم نام تیم\n"
                    f"• `حذف تعداد X پیام` - پاکسازی پیام‌های ربات\n\n"
                    f"🎉 *بیاید با هم بازی کنیم!*"
                )
            else:
                text = (
                    f"⚽ *سلام به همگی! من پاتبالم! 🤖*\n\n"
                    f"⚠️ *هشدار مهم:*\n"
                    f"برای کارکردن کامل، من باید *ادمین گپ* باشم!\n"
                    f"اگر ادمین نباشم، فقط پیام‌هایی که ریپلای می‌کنید رو می‌بینم.\n\n"
                    f"👇 *راه‌حل:*\n"
                    f"۱. روی تنظیمات گپ بزنید\n"
                    f"۲. `Administrators` رو انتخاب کنید\n"
                    f"۳. من رو ادمین کنید\n\n"
                    f"📋 بعد از ادمین شدن، بگید: `دستورات`"
                )

            sent = await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(chat.id, sent.message_id)


async def change_team_name_command(update, context):
    """تغییر نام تیم"""
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat = update.effective_chat
    if not chat:
        return

    if chat.type == "private": return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)
    group = await db.create_group(chat.id, chat.title or "", user.id)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
        await safe_reply(message, "❌ فقط مالک گپ یا ادمین کل می‌تونه نام تیم رو تغییر بده!", reply_to_message_id=message.message_id)
        return

    text = message.text or ""
    if "تغییر نام تیم" in text:
        name = text.replace("تغییر نام تیم", "").strip()
    else:
        name = " ".join(context.args) if context.args else ""

    if not name:
        await safe_reply(message, "📝 لطفاً نام تیم رو بنویس!\n\nمثال: `تغییر نام تیم شاهین‌های پاتبال`", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    clean, error = sanitize_team_name(name)
    if error:
        await safe_reply(message, f"❌ {error}", reply_to_message_id=message.message_id)
        return

    await db.update_group(chat.id, team_name=clean)
    sent = await safe_reply(message, f"✅ نام تیم تغییر کرد!\n\n👥 نام جدید: *{clean}*", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
    await db.log_bot_message(chat.id, sent.message_id)


async def set_group_owner(update, context):
    """تنظیم مالک گروه"""
    if update.effective_chat.type == "private": return
    chat = update.effective_chat
    user = update.effective_user
    if not user: return

    group = await db.get_group(chat.id)
    if not group:
        await db.create_group(chat.id, chat.title or "", user.id)
    elif group['owner_id'] == 0:
        await db.update_group(chat.id, owner_id=user.id)
