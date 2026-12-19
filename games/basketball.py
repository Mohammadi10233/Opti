# -*- coding: utf-8 -*-
"""
بازی بسکتبال v6 - خودکار (بدون ریپلای)
کاربر دستور می‌زنه → ربات ایموجی 🏀 می‌فرسته → کاربر روش کلیک می‌کنه → نتیجه
"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, get_cooldown_remaining, check_channel_membership, safe_answer, safe_reply
from core.keyboards import basketball_mode_kb


async def basketball_command(update, context):
    """دستور بریم بسکتبال"""
    message = update.message
    if not message:
        return
    user = update.effective_user
    if not user:
        return
    chat = update.effective_chat
    if not chat:
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return


    if not await check_user_level(user.id, cfg.BASKETBALL_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, f"❌ بسکتبال فقط برای سطح {cfg.BASKETBALL_MIN_LEVEL}+!\n📊 سطح: {ud['level'] if ud else 1}", reply_to_message_id=message.message_id)
        return

    ud = await db.get_user(user.id)
    remaining = get_cooldown_remaining(ud['last_basketball_time'], cfg.BASKETBALL_COOLDOWN_HOURS * 60)
    if remaining > 0:
        h = remaining // 3600
        m = (remaining % 3600) // 60
        await safe_reply(message, f"⏱️ هر ۱ ساعت یک بار!\n⏳ {h} ساعت و {m} دقیقه", reply_to_message_id=message.message_id)
        return

    sent = await safe_reply(message, 
        f"🏀 *بازی بسکتبال*\n\n👤 {user.first_name} حالت بازی رو انتخاب کن:",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=basketball_mode_kb(user.id),
        reply_to_message_id=message.message_id
    )
    if chat.type != "private":
        await db.log_bot_message(chat.id, sent.message_id)

    # ذخیره در chat_data
    if 'basketball_games' not in context.chat_data:
        context.chat_data['basketball_games'] = {}
    context.chat_data['basketball_games'][sent.message_id] = {
        'owner_id': user.id,
        'mode': None,
        'opponent_id': None,
        'owner_ready': False,
        'completed': False,
        'started_at': time.time(),
    }


async def basketball_mode_callback(update, context):
    """انتخاب حالت بسکتبال"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    await safe_answer(query)

    if data == "bb_cancel":
        if 'basketball_games' in context.chat_data:
            context.chat_data['basketball_games'].pop(query.message.message_id, None)
        try: await query.edit_message_text("❌ بازی لغو شد.")
        except: pass
        return

    chat_id = query.message.chat_id
    message_id = query.message.message_id

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    mode = parts[1]
    try:
        owner_id = int(parts[2])
    except:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    if user.id != owner_id:
        await safe_answer(query, "❌ این بازی برای شما نیست!", show_alert=True)
        return

    if 'basketball_games' not in context.chat_data or message_id not in context.chat_data['basketball_games']:
        await safe_answer(query, "❌ بازی منقضی شده!", show_alert=True)
        return

    gi = context.chat_data['basketball_games'][message_id]
    gi['mode'] = mode

    if mode == "solo":
        # ★★★ حالت تک نفره: ربات خودش 🏀 می‌فرسته و کاربر روش کلیک می‌کنه ★★★
        from core.keyboards import btn, kb
        from telegram import InlineKeyboardMarkup
        shoot_kb = InlineKeyboardMarkup([[btn("🏀 شوت کن!", f"bb_shoot_{message_id}", style="primary")]])
        text = (
            f"🏀 *بسکتبال تک نفره*\n\n"
            f"👤 {user.first_name}\n\n"
            f"👇 روی دکمه زیر بزن تا شوت کنی!\n"
            f"⏱️ ۶۰ ثانیه مهلت!"
        )
        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=shoot_kb)
        except: pass
        asyncio.create_task(_expire_game(context, chat_id, message_id, 60))

    elif mode == "duo":
        # ★★★ حالت دونفره ★★★
        text = (
            f"🏀 *بسکتبال دونفره*\n\n"
            f"👤 بازیکن ۱: {user.first_name}\n"
            f"👤 بازیکن ۲: ?\n\n"
            f"👇 {user.first_name} روی دکمه زیر بزن تا آماده بشی:"
        )
        from core.keyboards import btn, kb
        from telegram import InlineKeyboardMarkup
        ready_kb = InlineKeyboardMarkup([[btn("✅ من آماده‌ام", f"bb_ready_{message_id}", style="success")]])
        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=ready_kb)
        except: pass
        asyncio.create_task(_expire_game(context, chat_id, message_id, 120))


async def basketball_action_callback(update, context):
    """★★★ هندلر کلیک روی دکمه شوت/آماده‌بودن ★★★"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    await safe_answer(query)

    chat_id = query.message.chat_id
    message_id = query.message.message_id

    if 'basketball_games' not in context.chat_data or message_id not in context.chat_data['basketball_games']:
        await safe_answer(query, "❌ بازی منقضی شده!", show_alert=True)
        return

    gi = context.chat_data['basketball_games'][message_id]
    if gi.get('completed'):
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    # ===== شوت تک نفره =====
    if data.startswith("bb_shoot_"):
        if user.id != gi['owner_id']:
            await safe_answer(query, "❌ این بازی برای شما نیست!", show_alert=True)
            return

        await db.update_user(user.id, last_basketball_time=int(time.time()))
        success = random.random() < 0.5

        if success:
            result = await db.add_points(user.id, cfg.BASKETBALL_SOLO_WIN_POINTS, cfg.BASKETBALL_SOLO_WIN_GOLD)
            text = (
                f"🏀 *بسکتبال تک نفره*\n\n"
                f"🎉 آفرین {user.first_name}!\n"
                f"✅ توپ رو انداختی!\n\n"
                f"⭐ +{cfg.BASKETBALL_SOLO_WIN_POINTS} امتیاز\n"
                f"💰 +{cfg.BASKETBALL_SOLO_WIN_GOLD} دلار"
            )
        else:
            text = (
                f"🏀 *بسکتبال تک نفره*\n\n"
                f"😅 {user.first_name} توپ رو انداختی ولی نشد!\n"
                f"💔 هیچی نمی‌شه!"
            )
            result = None

        gi['completed'] = True
        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
        except: pass
        context.chat_data['basketball_games'].pop(message_id, None)

        if success and result and result.get('leveled_up'):
            from handlers.score import notify_level_up
            await notify_level_up(context, user.id, result['old_level'], result['new_level'])
        return

    # ===== آماده بودن دونفره =====
    if data.startswith("bb_ready_"):
        # بازیکن ۱ آماده می‌شه
        if user.id == gi['owner_id'] and not gi.get('owner_ready'):
            gi['owner_ready'] = True
            from core.keyboards import btn
            from telegram import InlineKeyboardMarkup
            join_kb = InlineKeyboardMarkup([[btn("🏀 من حریفم!", f"bb_join_{message_id}", style="primary")]])
            text = (
                f"🏀 *بسکتبال دونفره*\n\n"
                f"👤 بازیکن ۱: {user.first_name} ✅ آماده!\n"
                f"👤 بازیکن ۲: ?\n\n"
                f"👇 حالا حریف روی دکمه زیر بزنه!"
            )
            try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=join_kb)
            except: pass
            return

        # اگه بازیکن ۱ دوباره بزنه
        if user.id == gi['owner_id'] and gi.get('owner_ready'):
            await safe_answer(query, "⏳ منتظر حریف هستیم!", show_alert=True)
            return

    # ★★★ حریف پیوست (bb_join_) ★★★
    if data.startswith("bb_join_"):
        # فقط اگه بازیکن ۱ آماده شده و حریف هنوز نپیوسته
        if not gi.get('owner_ready'):
            await safe_answer(query, "❌ بازیکن ۱ هنوز آماده نشده!", show_alert=True)
            return

        if gi['opponent_id'] is not None:
            await safe_answer(query, "❌ حریف قبلاً پیوسته!", show_alert=True)
            return

        # بازیکن ۱ نمی‌تونه حریف خودش باشه
        if user.id == gi['owner_id']:
            await safe_answer(query, "❌ شما نمی‌تونی حریف خودت باشی!", show_alert=True)
            return

        # ★★★ چک سطح حریف (باید سطح ۴+ باشه) ★★★
        await db.create_user(user.id, user.username, user.first_name)
        opp_data = await db.get_user(user.id)
        if not opp_data or opp_data['level'] < cfg.BASKETBALL_MIN_LEVEL:
            await safe_answer(query, 
                f"❌ حریف باید سطح {cfg.BASKETBALL_MIN_LEVEL}+ باشه!\n📊 سطح شما: {opp_data['level'] if opp_data else 1}",
                show_alert=True
            )
            return

        # ثبت حریف
        gi['opponent_id'] = user.id
        await _play_duo(context, chat_id, message_id, gi['owner_id'], user.id)
        gi['completed'] = True
        context.chat_data['basketball_games'].pop(message_id, None)
        return


async def _expire_game(context, chat_id, message_id, delay):
    await asyncio.sleep(delay)
    if 'basketball_games' not in context.chat_data: return
    if message_id not in context.chat_data['basketball_games']: return
    gi = context.chat_data['basketball_games'][message_id]
    if not gi.get('completed'):
        try:
            await context.bot.edit_message_text("⏱️ زمان بازی بسکتبال تمام شد!", chat_id=chat_id, message_id=message_id)
        except: pass
        context.chat_data['basketball_games'].pop(message_id, None)


async def _play_duo(context, chat_id, message_id, p1_id, p2_id):
    """اجرای بازی دونفره"""
    await db.update_user(p1_id, last_basketball_time=int(time.time()))
    await db.update_user(p2_id, last_basketball_time=int(time.time()))

    try:
        u1 = await context.bot.get_chat(p1_id)
        u2 = await context.bot.get_chat(p2_id)
        n1 = u1.first_name or "بازیکن ۱"
        n2 = u2.first_name or "بازیکن ۲"
    except:
        n1, n2 = "بازیکن ۱", "بازیکن ۲"

    winner_id = random.choice([p1_id, p2_id])
    loser_id = p2_id if winner_id == p1_id else p1_id
    wn = n1 if winner_id == p1_id else n2
    ln = n2 if winner_id == p1_id else n1

    win_result = await db.add_points(winner_id, cfg.BASKETBALL_WIN_POINTS, cfg.BASKETBALL_WIN_GOLD)
    await db.add_points(loser_id, cfg.BASKETBALL_LOSE_POINTS, cfg.BASKETBALL_LOSE_GOLD)

    text = (
        f"🏀 *بسکتبال دونفره*\n\n"
        f"👤 {n1} 🆚 {n2}\n\n"
        f"🎮 در حال بازی...\n🏀🏀🏀\n\n"
        f"🏆 *برنده:* {wn}\n⭐ +{cfg.BASKETBALL_WIN_POINTS} امتیاز\n💰 +{cfg.BASKETBALL_WIN_GOLD} دلار\n\n"
        f"💔 *بازنده:* {ln}\n⭐ {cfg.BASKETBALL_LOSE_POINTS} امتیاز\n💰 {cfg.BASKETBALL_LOSE_GOLD} دلار"
    )

    try: await context.bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, parse_mode=ParseMode.MARKDOWN)
    except: pass

    if win_result and win_result.get('leveled_up'):
        from handlers.score import notify_level_up
        await notify_level_up(context, winner_id, win_result['old_level'], win_result['new_level'])
