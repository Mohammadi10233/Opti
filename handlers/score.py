# -*- coding: utf-8 -*-
"""امتیازگیری سوووو v5"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import time, random
import config as cfg
import core.database as db
from core.helpers import is_sooo_message, send_typing, get_cooldown_remaining, format_time, get_random_range, check_channel_membership, safe_reply


async def handle_sooo(update, context):
    """هندلر پیام سوووو"""
    message = update.message
    user = update.effective_user
    text = message.text or ""

    if not is_sooo_message(text):
        return

    chat_id = update.effective_chat.id
    chat_type = update.effective_chat.type

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    # ★★★ چک عضویت در کانال ★★★

    ud = await db.get_user(user.id)
    remaining = get_cooldown_remaining(ud['last_sooo_time'], cfg.SOOO_COOLDOWN_MIN)

    if remaining > 0:
        await safe_reply(message, f"⏱️ قهرمان! {format_time(remaining)} دقیقه صبر کن...", parse_mode=ParseMode.MARKDOWN)
        return

    points = get_random_range(cfg.SOOO_POINTS_MIN, cfg.SOOO_POINTS_MAX)
    gold = get_random_range(cfg.SOOO_GOLD_MIN, cfg.SOOO_GOLD_MAX)

    result = await db.add_points(user.id, points, gold)
    await db.update_user(user.id, last_sooo_time=int(time.time()), sooo_count=ud['sooo_count'] + 1)

    leveled_up = result['leveled_up'] if result else False

    # ★★★ پیام تصادفی سوووو ★★★
    time_str = format_time(cfg.SOOO_COOLDOWN_MIN * 60)
    msg_template = random.choice(cfg.SOOO_MESSAGES)
    reply_text = msg_template.format(gold=gold, points=points, time=time_str)

    if leveled_up and result:
        reply_text += (
            f"\n\n🎊 *تبریک! سطحت بالا رفت!*\n"
            f"📈 سطح {result['old_level']} → سطح {result['new_level']}\n"
            f"🎁 +{cfg.LEVEL_UP_GOLD_REWARD} دلار هدیه!"
        )
        await db.update_user(user.id, gold=result['new_gold'] + cfg.LEVEL_UP_GOLD_REWARD)

    await safe_reply(message, reply_text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)

    # ★★★ افزایش سطح گپ ★★★
    if chat_type != "private":
        group = await db.get_group(chat_id)
        if not group:
            group = await db.create_group(chat_id, update.effective_chat.title or "", user.id)
        gresult = await db.increment_group_sooo(chat_id)
        if gresult and gresult['leveled_up']:
            sent = await context.bot.send_message(
                chat_id=chat_id,
                text=f"🎊 *ارتقای سطح گپ!*\n\n📈 سطح گپ از {gresult['old_level']} به {gresult['new_level']} رسید!\n⭐ تعداد سوووو: {gresult['new_count']}\n\n🎉 تبریک به همه اعضا!",
                parse_mode=ParseMode.MARKDOWN
            )
            await db.log_bot_message(chat_id, sent.message_id)

    if leveled_up and result:
        try: await notify_level_up(context, user.id, result['old_level'], result['new_level'])
        except: pass


async def notify_level_up(context, user_id, old_level, new_level):
    """اعلام سطح بالا با همه قابلیت‌ها"""
    text = (
        f"🎊 *تبریک! سطحت بالا رفت!* 🎊\n\n"
        f"📈 سطح {old_level} → سطح {new_level}\n"
        f"🎁 +{cfg.LEVEL_UP_GOLD_REWARD} دلار هدیه!\n\n"
        f"🔓 *قابلیت‌های باز شده (تا سطح {new_level}):*\n"
    )
    all_features = get_all_features_up_to(new_level)
    for f in all_features:
        text += f"• {f}\n"
    try: await context.bot.send_message(chat_id=user_id, text=text, parse_mode=ParseMode.MARKDOWN)
    except: pass


def get_all_features_up_to(level):
    """همه قابلیت‌های تا سطح مشخص"""
    features = []
    features.append("⚽ امتیازگیری با «سووووو»")
    features.append("👤 پروفایل - دستور: پروفایل فوتبالم")
    features.append("📊 آمار - دستور: آمار پیشرفته فوتبالی")
    if level >= 2:
        features.append("🛒 فروشگاه - دستور: فروشگاه فوتبالی")
        features.append("⚽ توپ بازی - دستور: توپ بازی")
        features.append("🎁 جایزه روزانه - دستور: جایزه روزانه")
        features.append("🎰 قرعه کشی - دستور: قرعه کشی فوتبالی")
        features.append("📝 اسم گذاری - دستور: اسم گذاری فوتبالی")
    if level >= 3:
        features.append("⚽ بازی شبانه")
        features.append("🏆 برترین‌ها - دستور: برترین های فوتبالی")
        features.append("⚔️ دوئل - دستور: دوئل فوتبالی (ریپلای)")
    if level >= 4:
        features.append("🏀 بسکتبال - دستور: بسکتبال بازی")
        features.append("🎩 توپ دزدی - دستور: توپ دزدی")
        features.append("🧩 چیستان - دستور: چی فوتبالی")
    if level >= 5:
        features.append("🌍 جام جهانی - دستور: جام جهانی فوتبال")
    if level >= 7:
        features.append("👑 پروفایل طلایی")
    if level >= 10:
        features.append("🏆 سطح حداکثری!")
    return features
