# -*- coding: utf-8 -*-
"""قرعه کشی فوتبالی v8"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, time, random, json
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, check_channel_membership, safe_answer, safe_reply
from core.keyboards import btn


async def lottery_command(update, context):
    """دستور قرعه کشی فوتبالی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    # اگه ادمین هست
    if user.id == cfg.ADMIN_ID:
        # چک کردن آیا قرعه کشی فعالی هست
        active = await db.get_active_lottery()
        if active:
            # نمایش اطلاعات
            participants = await db.get_lottery_participants(active['id'])
            scheduled_time = active['scheduled_time']
            remaining = scheduled_time - int(time.time())
            if remaining < 0:
                remaining = 0
            h = remaining // 3600
            m = (remaining % 3600) // 60

            text = (
                f"🎰 *قرعه کشی فوتبالی فعال!*\n\n"
                f"⏰ زمان باقی‌مانده: {h} ساعت و {m} دقیقه\n"
                f"👥 شرکت‌کنندگان: {len(participants)} نفر\n\n"
                f"جوایز:\n"
                f"🥇 نفر اول: {cfg.LOTTERY_PRIZES[1]} دلار\n"
                f"🥈 نفر دوم: {cfg.LOTTERY_PRIZES[2]} دلار\n"
                f"🥉 نفر سوم: {cfg.LOTTERY_PRIZES[3]} دلار\n"
            )
            await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        else:
            # ادمین می‌تونه قرعه کشی جدید بسازه
            text = (
                f"🎰 *ساخت قرعه کشی جدید*\n\n"
                f"👤 شما ادمین هستید!\n\n"
                f"👇 برای ساخت قرعه کشی، ساعتی که می‌خواهید بعد از چند ساعت برگزار بشه رو بنویسید:\n"
                f"مثال: `قرعه کشی فوتبالی 2` (یعنی ۲ ساعت دیگه)\n\n"
                f"⚠️ اگه می‌خوای فوری برگزار بشه، 0 رو بفرست"
            )
            await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    # کاربر عادی
    if not await check_user_level(user.id, cfg.LOTTERY_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, 
            f"😤 قرعه کشی مال سطح {cfg.LOTTERY_MIN_LEVEL}+ هست!\n"
            f"📊 سطح شما: {ud['level'] if ud else 1}\n\n"
            f"💡 برو سوووو بگو و سطحت رو ببر بالا!",
            reply_to_message_id=message.message_id
        )
        return

    # چک کردن قرعه کشی فعال
    active = await db.get_active_lottery()
    if not active:
        await safe_reply(message, 
            "❌ قرعه کشی فعالی نیست!\n\n⏳ منتظر ادمین باشید تا قرعه کشی جدید بذاره.",
            reply_to_message_id=message.message_id
        )
        return

    participants = await db.get_lottery_participants(active['id'])
    scheduled_time = active['scheduled_time']
    remaining = scheduled_time - int(time.time())
    if remaining < 0:
        remaining = 0
    h = remaining // 3600
    m = (remaining % 3600) // 60

    # چک کردن آیا قبلاً شرکت کرده
    already_joined = False
    for p in participants:
        if p['user_id'] == user.id:
            already_joined = True
            break

    text = (
        f"🎰 *قرعه کشی فوتبالی*\n\n"
        f"⏰ زمان باقی‌مانده: {h} ساعت و {m} دقیقه\n"
        f"👥 شرکت‌کنندگان: {len(participants)} نفر\n\n"
        f"🏆 *جوایز:*\n"
        f"🥇 نفر اول: {cfg.LOTTERY_PRIZES[1]} دلار\n"
        f"🥈 نفر دوم: {cfg.LOTTERY_PRIZES[2]} دلار\n"
        f"🥉 نفر سوم: {cfg.LOTTERY_PRIZES[3]} دلار\n"
    )

    if already_joined:
        text += f"\n✅ شما قبلاً شرکت کردید!"
        await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
    else:
        text += f"\n👇 برای شرکت روی دکمه زیر بزن:"
        kb = InlineKeyboardMarkup([[btn("🎉 شرکت می‌کنم!", f"lottery_join_{active['id']}", style="success")]])
        await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb, reply_to_message_id=message.message_id)


async def lottery_admin_create(update, context):
    """ادمین قرعه کشی می‌سازه - 'قرعه کشی فوتبالی 2'"""
    message = update.message
    user = update.effective_user

    if user.id != cfg.ADMIN_ID:
        return  # فقط ادمین

    text = (message.text or "").strip()
    # حذف «قرعه کشی فوتبالی»
    hours_str = text.replace("قرعه کشی فوتبالی", "").strip()

    try:
        hours = int(hours_str)
    except ValueError:
        await safe_reply(message, 
            "❌ فرمت اشتباه!\n\nمثال: `قرعه کشی فوتبالی 2` (یعنی ۲ ساعت دیگه)",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    # چک کردن قرعه کشی فعال
    active = await db.get_active_lottery()
    if active:
        await safe_reply(message, "❌ قرعه کشی فعالی وجود داره! اول صبر کن تموم بشه.")
        return

    # ساخت قرعه کشی
    scheduled_time = int(time.time()) + hours * 3600
    lottery_id = await db.create_lottery(user.id, scheduled_time)

    # ارسال پیام به همه گروپ‌ها
    groups = await db.get_all_groups()
    sent_count = 0
    for g in groups:
        try:
            from core.keyboards import btn
            kb = InlineKeyboardMarkup([[btn("🎉 شرکت می‌کنم!", f"lottery_join_{lottery_id}", style="success")]])
            text_msg = (
                f"🎰 *قرعه کشی فوتبالی!*\n\n"
                f"⏰ زمان: {hours} ساعت دیگه\n\n"
                f"🏆 *جوایز:*\n"
                f"🥇 نفر اول: {cfg.LOTTERY_PRIZES[1]} دلار\n"
                f"🥈 نفر دوم: {cfg.LOTTERY_PRIZES[2]} دلار\n"
                f"🥉 نفر سوم: {cfg.LOTTERY_PRIZES[3]} دلار\n\n"
                f"👇 برای شرکت روی دکمه زیر بزن!\n"
                f"📈 شرط: سطح {cfg.LOTTERY_MIN_LEVEL}+"
            )
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text_msg, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)
            await db.log_bot_message(g['group_id'], sent.message_id)
            sent_count += 1
            await asyncio.sleep(0.05)
        except:
            pass

    await safe_reply(message, 
        f"✅ قرعه کشی ساخته شد!\n⏰ {hours} ساعت دیگه\n📤 به {sent_count} گروپ ارسال شد!",
        parse_mode=ParseMode.MARKDOWN
    )

    # زمان‌بند برگزاری قرعه کشی
    asyncio.create_task(_run_lottery(context, lottery_id, hours * 3600))


async def lottery_join_callback(update, context):
    """هندلر دکمه شرکت در قرعه کشی"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    try:
        lottery_id = int(parts[2])
    except:
        await safe_answer(query, "خطا!")
        return

    lottery = await db.get_lottery(lottery_id)
    if not lottery or lottery['status'] != 'active':
        await safe_answer(query, "❌ قرعه کشی تموم شده!", show_alert=True)
        return

    if await db.is_user_blocked(user.id):
        await safe_answer(query, "🚫 مسدود شدید...", show_alert=True)
        return

    # چک سطح
    if not await check_user_level(user.id, cfg.LOTTERY_MIN_LEVEL):
        await safe_answer(query, f"❌ سطحت باید {cfg.LOTTERY_MIN_LEVEL}+ باشه!", show_alert=True)
        return

    # شرکت
    success = await db.join_lottery(lottery_id, user.id)
    if success:
        participants = await db.get_lottery_participants(lottery_id)
        await safe_answer(query, f"✅ شرکت کردید!\n👥 شرکت‌کنندگان: {len(participants)}", show_alert=False)
    else:
        await safe_answer(query, "❌ شما قبلاً شرکت کردید!", show_alert=True)


async def _run_lottery(context, lottery_id, delay):
    """اجرای قرعه کشی پس از زمان مشخص"""
    await asyncio.sleep(delay)

    lottery = await db.get_lottery(lottery_id)
    if not lottery or lottery['status'] != 'active':
        return

    participants = await db.get_lottery_participants(lottery_id)

    if len(participants) == 0:
        await db.finish_lottery(lottery_id, {})
        # اعلام به همه گروپ‌ها
        groups = await db.get_all_groups()
        for g in groups:
            try:
                await context.bot.send_message(chat_id=g['group_id'], text="❌ قرعه کشی لغو شد! هیچ کس شرکت نکرد.")
            except:
                pass
        return

    # انتخاب برندگان تصادفی
    user_ids = [p['user_id'] for p in participants]
    random.shuffle(user_ids)

    winners = {}
    prizes = cfg.LOTTERY_PRIZES
    for place in [1, 2, 3]:
        if user_ids:
            winner_id = user_ids.pop(0)
            winners[place] = winner_id
            # واریز جایزه
            ud = await db.get_user(winner_id)
            if ud:
                await db.update_user(winner_id, gold=ud['gold'] + prizes[place])

    await db.finish_lottery(lottery_id, winners)

    # گرفتن اسم برندگان
    winner_names = {}
    for place, wid in winners.items():
        try:
            u = await context.bot.get_chat(wid)
            ud = await db.get_user(wid)
            name = ud.get('custom_name') if ud else None
            if not name:
                name = u.first_name or "نامشخص"
            winner_names[place] = name
        except:
            winner_names[place] = f"کاربر {wid}"

    # اعلام به همه گروپ‌ها
    groups = await db.get_all_groups()
    result_text = (
        f"🎰 *نتایج قرعه کشی فوتبالی!*\n\n"
        f"👥 شرکت‌کنندگان: {len(participants)}\n\n"
        f"🏆 *برندگان:*\n"
    )
    if 1 in winners:
        result_text += f"🥇 {winner_names[1]} - {prizes[1]} دلار\n"
    if 2 in winners:
        result_text += f"🥈 {winner_names[2]} - {prizes[2]} دلار\n"
    if 3 in winners:
        result_text += f"🥉 {winner_names[3]} - {prizes[3]} دلار\n"

    result_text += f"\n💰 جوایز واریز شد!"

    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=result_text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(g['group_id'], sent.message_id)
        except:
            pass

    # اعلام به برندگان در پیوی
    for place, wid in winners.items():
        try:
            await context.bot.send_message(
                chat_id=wid,
                text=f"🎉 *تبریک!*\n\n🏆 شما نفر {place} در قرعه کشی شدید!\n💰 جایزه: {prizes[place]} دلار واریز شد!",
                parse_mode=ParseMode.MARKDOWN
            )
        except:
            pass
