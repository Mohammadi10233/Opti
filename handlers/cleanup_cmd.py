# -*- coding: utf-8 -*-
"""
دستورات پاکسازی پیام و کنترل دستورات در پیوی v1
- فقط /start در پیوی کار می‌کنه
- مالک/ادمین گپ می‌تونه با «حذف تعداد X پیام» پیام‌های ربات رو پاک کنه
"""
from telegram import Update
from telegram.ext import ContextTypes, ApplicationHandlerStop
from telegram.constants import ParseMode
import asyncio, logging
import config as cfg
import core.database as db
from core.helpers import is_admin, is_chat_admin, send_typing, safe_reply, safe_delete_message, safe_send_message


# ★★★ دستورات مجاز در پیوی ★★★
PRIVATE_ALLOWED_COMMANDS = ['/start', '/help']

# دستورات متنی مجاز در پیوی (فقط help)
PRIVATE_ALLOWED_TEXTS = ['دستورات', 'کمک']


async def private_chat_gate(update, context):
    """گیت پیوی - فقط /start و /help در پیوی کار می‌کنه، بقیه بلاک می‌شن"""
    user = update.effective_user
    if not user:
        return
    chat = update.effective_chat
    if not chat or chat.type != "private":
        return  # فقط پیوی رو چک می‌کنیم

    # ادمین کل در پیوی همه دستورات رو می‌تونه بزنه
    if is_admin(user.id):
        return

    # چک دستور
    if update.message and update.message.text:
        text = update.message.text.strip()
        # اگه با / شروع می‌شه
        if text.startswith('/'):
            cmd = text.split()[0].lower()
            if cmd in ['/start', '/help']:
                return
            # بقیه دستورات در پیوی بلاک
            await safe_reply(update.message,
                "🚫 *این دستور فقط در گپ کار می‌کنه!*\n\n"
                "💡 برای استفاده از دستورات ربات، من رو به گپ خودت اضافه کن و دستور رو اونجا بزن.\n\n"
                "👇 برای افزودن به گپ:",
                parse_mode=ParseMode.MARKDOWN
            )
            raise ApplicationHandlerStop
        # اگه متن معمولی هست (نه /)
        if text in PRIVATE_ALLOWED_TEXTS:
            return
        # اگه دکمه شیشه‌ای نیست و callback نیست، چک کن
        # اگه طول متن کوتاه هست و شبیه دستور نیست، فقط راهنمایی کن
        # اما اگه callback هست، بذار بره (verify_channel و ...)
        if not update.callback_query:
            # فقط اگه متن شبیه دستور باشه ( Persian command keywords )
            known_commands = [
                'فوتبالی', 'سووووو', 'پروفایل', 'فروشگاه', 'توپ بازی', 'توپ دزدی',
                'بسکتبال بازی', 'دوئل فوتبالی', 'چی فوتبالی', 'بترک فوتبالی',
                'جام جهانی', 'قرعه کشی', 'هدیه فوتبالی', 'سپرده گذاری',
                'اسم گذاری فوتبالی', 'تغییر نام تیم', 'شروع بازی', 'بازی رقابتی',
                'کارت قرمز', 'کارت زرد', 'سوت پایان', 'پایان بازی',
                'آمار گپ', 'آمار پیشرفته', 'برترین', 'جایزه روزانه',
                'ثبت نام جام جهانی', 'ثبت نام در جام جهانی',
                'حذف تعداد',
            ]
            text_check = text.strip()
            # اگه با یکی از دستورات شروع می‌شه
            if any(text_check.startswith(cmd) or text_check == cmd for cmd in known_commands):
                await safe_reply(update.message,
                    "🚫 *این دستور فقط در گپ کار می‌کنه!*\n\n"
                    "💡 برای استفاده، من رو به گپ خودت اضافه کن و دستور رو اونجا بزن.",
                    parse_mode=ParseMode.MARKDOWN
                )
                raise ApplicationHandlerStop
    return


async def delete_messages_command(update, context):
    """حذف تعداد X پیام ربات - فقط مالک/ادمین گپ"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private":
        return  # در پیوی کار نمی‌کنه

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    # چک دسترسی - فقط مالک گپ، ادمین تلگرام، یا ادمین کل
    if not is_admin(user.id) and not await is_chat_admin(context, user.id, chat.id):
        await safe_reply(message,
            "❌ *دسترسی نداری!*\n\n"
            "💡 فقط مالک گپ یا ادمین‌های تلگرام می‌تونن پیام‌ها رو پاک کنن.",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # پارس کردن تعداد
    text = message.text or ""
    # حذف کلمات اضافی و گرفتن عدد
    import re
    # الگو: حذف تعداد X پیام
    match = re.match(r'^حذف\s+تعداد\s+(\d+)\s+پیام\s*$', text.strip())
    if not match:
        await safe_reply(message,
            "❌ *فرمت اشتباه!*\n\n"
            "📝 فرمت صحیح: `حذف تعداد X پیام`\n"
            "💡 مثال: `حذف تعداد 10 پیام`\n\n"
            "⚠️ حداکثر ۱۰۰ پیام در هر بار",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    count = int(match.group(1))
    if count < 1:
        await safe_reply(message, "❌ حداقل ۱ پیام باید پاک کنی!", reply_to_message_id=message.message_id)
        return
    if count > 100:
        count = 100  # محدود به ۱۰۰

    # چک اینکه ربات ادمین گپ هست (برای حذف پیام لازمه)
    bot_id = (await context.bot.get_me()).id
    try:
        bot_member = await context.bot.get_chat_member(chat.id, bot_id)
        if bot_member.status not in ['administrator', 'creator']:
            await safe_reply(message,
                "❌ *من ادمین گپ نیستم!*\n\n"
                "💡 برای پاک کردن پیام‌ها، باید ادمین گپ باشم.\n"
                "👇 لطفاً من رو ادمین گپ کنید.",
                parse_mode=ParseMode.MARKDOWN,
                reply_to_message_id=message.message_id
            )
            return
    except:
        pass  # اگه نتونست چک کنه، بذار ادامه بده

    # پیام شروع
    progress_msg = await safe_send_message(
        context, chat.id,
        f"🧹 *شروع پاکسازی...*\n\n"
        f"📊 تعداد درخواستی: {count} پیام\n"
        f"⏳ لطفاً صبر کنید...",
        parse_mode=ParseMode.MARKDOWN
    )
    if progress_msg:
        await db.log_bot_message(chat.id, progress_msg.message_id)

    # گرفتن لیست پیام‌های ربات از دیتابیس (آخرین‌ها)
    # از آخر به اول پاک می‌کنیم
    conn = db.get_db()
    async with conn.execute(
        "SELECT message_id FROM bot_messages WHERE group_id=? ORDER BY id DESC LIMIT ?",
        (chat.id, count + 10)  # کمی بیشتر می‌گیریم چون بعضیا ممکنه پاک شده باشن
    ) as c:
        rows = await c.fetchall()
        msg_ids = [r['message_id'] for r in rows]

    if not msg_ids:
        # حذف پیام پیشرفت
        if progress_msg:
            await safe_delete_message(context, chat.id, progress_msg.message_id)
        await safe_reply(message,
            "ℹ️ *هیچ پیامی برای پاک کردن نیست!*\n\n"
            "💡 پیام‌های ربات در ۲۴ ساعت گذشته در دیتابیس نیستن.",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    deleted_count = 0
    failed_count = 0
    target = min(count, len(msg_ids))

    for i, mid in enumerate(msg_ids):
        if deleted_count >= count:
            break
        ok = await safe_delete_message(context, chat.id, mid)
        if ok:
            deleted_count += 1
        else:
            failed_count += 1
        # آپدیت پیام پیشرفت هر ۵ پیام
        if (i + 1) % 5 == 0 and progress_msg:
            try:
                await context.bot.edit_message_text(
                    chat_id=chat.id,
                    message_id=progress_msg.message_id,
                    text=(
                        f"🧹 *در حال پاکسازی...*\n\n"
                        f"✅ پاک شده: {deleted_count}\n"
                        f"❌ ناموفق: {failed_count}\n"
                        f"📊 هدف: {count}\n"
                        f"⏳ صبر کنید..."
                    ),
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
        await asyncio.sleep(0.1)  # جلوگیری از flood limit

    # پاک کردن از دیتابیس
    conn = db.get_db()  # رفرش کانکشن
    if msg_ids:
        placeholders = ",".join("?" * len(msg_ids))
        await conn.execute(
            f"DELETE FROM bot_messages WHERE group_id=? AND message_id IN ({placeholders})",
            [chat.id] + msg_ids
        )
        await conn.commit()

    # حذف پیام پیشرفت
    if progress_msg:
        await safe_delete_message(context, chat.id, progress_msg.message_id)

    # پیام موفقیت
    success_msg = await safe_send_message(
        context, chat.id,
        f"✅ *پاکسازی انجام شد!*\n\n"
        f"🧹 تعداد پاک شده: {deleted_count} پیام\n"
        f"❌ ناموفق: {failed_count} پیام\n"
        f"👤 توسط: {user.first_name}",
        parse_mode=ParseMode.MARKDOWN
    )
    if success_msg:
        await db.log_bot_message(chat.id, success_msg.message_id)
