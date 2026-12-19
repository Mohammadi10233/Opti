# -*- coding: utf-8 -*-
"""پروفایل v8 - با عکس پروفایل + اسم سفارشی"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import core.database as db
from core.helpers import send_typing, get_next_level_info, make_progress_bar, get_ball_info, check_channel_membership, safe_reply


async def profile_command(update, context):
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    ud = await db.get_user(user.id)
    await _show_profile(update, user, ud)


async def profile_other_command(update, context):
    """پروفایل دیگران با ریپلای"""
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat_id = update.effective_chat.id

    if not message.reply_to_message:
        await safe_reply(message, "⚠️ روی پیام کاربر ریپلای کن!", reply_to_message_id=message.message_id)
        return

    target = message.reply_to_message.from_user
    if target.is_bot:
        await safe_reply(message, "❌ نمی‌تونی پروفایل ربات رو ببینی!")
        return

    await send_typing(context, chat_id)
    await db.create_user(target.id, target.username, target.first_name)

    td = await db.get_user(target.id)
    if not td:
        await safe_reply(message, "❌ کاربر یافت نشد!", reply_to_message_id=message.message_id)
        return

    await _show_profile(update, target, td, is_other=True)


async def show_profile_by_data(update, target_data, is_other=False):
    """نمایش پروفایل بر اساس داده کاربر (برای اسم گذاری)"""
    try:
        target_user = await update.get_bot().get_chat(target_data['user_id'])
    except:
        # اگه نتونستیم کاربر رو بگیریم، یه شی ساده می‌سازیم
        class FakeUser:
            def __init__(self, data):
                self.id = data['user_id']
                self.first_name = data.get('custom_name') or data.get('first_name') or 'نامشخص'
                self.username = data.get('username', '')
                self.photo = None
        target_user = FakeUser(target_data)

    await _show_profile(update, target_user, target_data, is_other=True)


async def _show_profile(update, user_obj, ud, is_other=False):
    rank = await _calculate_user_rank(ud['user_id'])
    team_name = "بدون تیم"
    if ud['team_id']:
        g = await db.get_group(ud['team_id'])
        if g and g['team_name']:
            team_name = g['team_name']

    level = ud['level']
    level_emoji = "⭐" * min(level, 5)
    li = get_next_level_info(level, ud['points'])
    pb = make_progress_bar(li['progress_pct'])
    ball_info = get_ball_info(ud['ball_type'])

    # نام نمایشی (اسم سفارشی یا first_name)
    display_name = ud.get('custom_name') or user_obj.first_name or 'نامشخص'

    title = "👤 *پروفایل فوتبالی" + (" دیگران" if is_other else "") + "*\n\n"
    text = (
        f"{title}"
        f"📝 نام: `{display_name}`\n"
        f"🆔 آیدی عددی: `{user_obj.id}`\n"
        f"📈 سطح: {level} {level_emoji}\n"
        f"⭐ امتیاز: `{ud['points']}`\n"
        f"💰 دلار: `{ud['gold']}`\n"
        f"🏆 رتبه: `{rank}`\n"
        f"👥 تیم: `{team_name}`\n"
        f"⚽ گل‌ها: `{ud['goals']}`\n"
        f"🎮 بازی‌ها: `{ud['games_played']}`\n"
        f"🏆 برد‌ها: `{ud['games_won']}`\n"
        f"🎲 سووو: `{ud['sooo_count']}`\n"
        f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n"
    )
    if ud['ball_type'] > 0:
        text += f"📊 استهلاک توپ: `{ud['ball_durability']}` بازی دیگه\n"
    text += f"\n📊 *پیشرفت سطح:*\n"

    if li['is_max']:
        text += f"🏆 *سطح حداکثری!*\n{pb}"
    else:
        text += (
            f"{pb}\n"
            f"📈 سطح {level} → سطح {li['next_level']}\n"
            f"⭐ `{ud['points']}` / `{li['next_threshold']}`\n"
            f"🎯 `{li['remaining']}` امتیاز تا سطح بعدی"
        )

    # ★★★ ارسال با عکس پروفایل اگه موجود باشه ★★★
    try:
        profile_photos = await update.get_bot().get_user_profile_photos(user_id=user_obj.id, limit=1)
        if profile_photos and profile_photos['total_count'] > 0 and profile_photos['photos']:
            photo = profile_photos['photos'][0][-1]  # بزرگترین سایز از اولین عکس
            await update.message.reply_photo(
                photo=photo['file_id'],
                caption=text,
                parse_mode=ParseMode.MARKDOWN,
                reply_to_message_id=update.message.message_id
            )
            return
    except Exception:
        pass

    # اگه عکس پروفایل نبود، فقط متن
    await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=update.message.message_id)


async def _calculate_user_rank(user_id):
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) + 1 as rank FROM users WHERE points > (SELECT points FROM users WHERE user_id = ?)", (user_id,)) as c:
        r = await c.fetchone()
        return r['rank'] if r else 0
