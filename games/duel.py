# -*- coding: utf-8 -*-
"""سیستم دوئل ۱v۱ فوتبالی v12"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, check_channel_membership, safe_answer, safe_send_message, safe_edit, safe_reply
from core.keyboards import btn


# ذخیره دوئل‌های فعال در chat_data
DUEL_KEY = "active_duels"


async def duel_challenge_command(update, context):
    """دستور چالش فوتبالی - ریپلای روی پیام طرف"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    # باید ریپلای کرده باشه
    if not message.reply_to_message:
        await safe_reply(message, "⚠️ روی پیام طرف مقابل ریپلای کن و بنویس: `چالش فوتبالی`", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    target = message.reply_to_message.from_user
    if target.is_bot:
        await safe_reply(message, "❌ نمی‌تونی ربات رو چالش کنی!", reply_to_message_id=message.message_id)
        return

    if target.id == user.id:
        await safe_reply(message, "❌ نمی‌تونی خودت رو چالش کنی!", reply_to_message_id=message.message_id)
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)
    await db.create_user(target.id, target.username, target.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...", reply_to_message_id=message.message_id)
        return

    # ★★★ چک سطح چالش‌دهنده ★★★
    if not await check_user_level(user.id, cfg.DUEL_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, f"❌ سطحت باید حداقل {cfg.DUEL_MIN_LEVEL} باشه!\n📊 سطح شما: {ud['level'] if ud else 1}", reply_to_message_id=message.message_id)
        return

    # ★★★ چک سطح چالش‌شونده ★★★
    if not await check_user_level(target.id, cfg.DUEL_MIN_LEVEL):
        td = await db.get_user(target.id)
        await safe_reply(message, f"❌ سطح طرف مقابل باید حداقل {cfg.DUEL_MIN_LEVEL} باشه!\n📊 سطح: {td['level'] if td else 1}", reply_to_message_id=message.message_id)
        return

    # چک محدودیت روزانه
    can, msg = await db.can_duel(user.id)
    if not can:
        await safe_reply(message, msg, reply_to_message_id=message.message_id)
        return

    # ثبت چالش
    await db.increment_duel_count(user.id)

    # ساختن کیبورد قبول/رد
    duel_id = f"{user.id}_{target.id}_{int(time.time())}"
    kb = InlineKeyboardMarkup([[
        btn("✅ قبول می‌کنم", f"duel_accept_{duel_id}", style="success"),
        btn("❌ رد می‌کنم", f"duel_reject_{duel_id}", style="danger"),
    ]])

    ud = await db.get_user(user.id)
    td = await db.get_user(target.id)
    challenger_name = ud.get('custom_name') or user.first_name
    challenged_name = td.get('custom_name') or target.first_name

    text = (
        f"⚔️ *چالش دوئل فوتبالی!*\n\n"
        f"👤 چالش‌دهنده: *{challenger_name}* (سطح {ud['level']})\n"
        f"👤 چالش‌شونده: *{challenged_name}* (سطح {td['level']})\n\n"
        f"🏆 جایزه برنده: +{cfg.DUEL_WIN_POINTS} امتیاز + {cfg.DUEL_WIN_GOLD} دلار\n"
        f"💔 بازنده: -{cfg.DUEL_LOSE_POINTS} امتیاز\n\n"
        f"⏱️ {cfg.DUEL_ACCEPT_TIME_SEC} ثانیه وقت داری!"
    )

    sent = await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb, reply_to_message_id=message.message_id)

    # ذخیره اطلاعات دوئل
    if DUEL_KEY not in context.chat_data:
        context.chat_data[DUEL_KEY] = {}
    context.chat_data[DUEL_KEY][duel_id] = {
        'challenger_id': user.id,
        'challenged_id': target.id,
        'challenger_name': challenger_name,
        'challenged_name': challenged_name,
        'message_id': sent.message_id,
        'status': 'pending',
        'created_at': time.time(),
    }

    # تایمر انقضا
    asyncio.create_task(_expire_duel_challenge(context, chat.id, duel_id, sent.message_id, cfg.DUEL_ACCEPT_TIME_SEC))


async def _expire_duel_challenge(context, chat_id, duel_id, message_id, delay):
    """انقضای چالش"""
    await asyncio.sleep(delay)
    if DUEL_KEY not in context.chat_data or duel_id not in context.chat_data[DUEL_KEY]:
        return
    duel = context.chat_data[DUEL_KEY][duel_id]
    if duel['status'] != 'pending':
        return
    duel['status'] = 'expired'
    try:
        await context.bot.edit_message_text("⏱️ چالش منقضی شد!", chat_id=chat_id, message_id=message_id)
    except: pass
    context.chat_data[DUEL_KEY].pop(duel_id, None)


async def duel_callback(update, context):
    """هندلر دکمه‌های دوئل"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]  # accept or reject
    duel_id = "_".join(parts[2:])

    if DUEL_KEY not in context.chat_data or duel_id not in context.chat_data[DUEL_KEY]:
        await safe_answer(query, "❌ چالش منقضی شده!", show_alert=True)
        return

    duel = context.chat_data[DUEL_KEY][duel_id]
    if duel['status'] != 'pending':
        await safe_answer(query, "❌ چالش تموم شده!", show_alert=True)
        return

    # فقط چالش‌شونده می‌تونه قبول/رد کنه
    if user.id != duel['challenged_id']:
        await safe_answer(query, "❌ فقط چالش‌شونده می‌تونه جواب بده!", show_alert=True)
        return

    await safe_answer(query)

    if action == 'reject':
        duel['status'] = 'rejected'
        try:
            await safe_edit(query, f"❌ *چالش رد شد!*\n\n👤 {duel['challenged_name']} چالش رو رد کرد!", parse_mode=ParseMode.MARKDOWN)
        except: pass
        context.chat_data[DUEL_KEY].pop(duel_id, None)
        return

    # قبول
    duel['status'] = 'accepted'
    try:
        await safe_edit(query, "✅ چالش قبول شد!\n\n🎮 شروع دوئل...", parse_mode=ParseMode.MARKDOWN)
    except: pass

    # شروع دوئل — به عنوان task اجرا کن تا بقیه هندلرها بلاک نشن
    asyncio.create_task(_start_duel(context, duel_id, query.message.chat_id))


async def _start_duel(context, duel_id, chat_id):
    """شروع دوئل - ۱۰ ثانیه آمادگی بعد شروع"""
    duel = context.chat_data[DUEL_KEY][duel_id]

    # انتخاب شروع‌کننده
    starter = random.choice([duel['challenger_id'], duel['challenged_id']])

    duel['status'] = 'playing'
    duel['current_player'] = starter
    duel['score1'] = 0  # challenger
    duel['score2'] = 0  # challenged
    duel['started_at'] = time.time()
    duel['is_penalty'] = False

    starter_name = duel['challenger_name'] if starter == duel['challenger_id'] else duel['challenged_name']

    text = (
        f"⚔️ *دوئل شروع شد!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👤 {duel['challenger_name']} 🆚 {duel['challenged_name']}\n\n"
        f"⏱️ مدت: {cfg.DUEL_DURATION_SEC // 60} دقیقه\n"
        f"⏱️ هر نوبت: {cfg.DUEL_TURN_TIMEOUT_SEC} ثانیه\n"
        f"😴 استراحت: {cfg.DUEL_TURN_REST_SEC} ثانیه\n\n"
        f"👤 شروع‌کننده: *{starter_name}*\n"
        f"🎮 نوبت اول بعد از ۱۰ ثانیه..."
    )

    sent = await safe_send_message(context, chat_id, text=text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        try: await db.log_bot_message(chat_id, sent.message_id)
        except: pass

    # ★★★ ۱۰ ثانیه آمادگی ★★★
    await asyncio.sleep(cfg.DUEL_PREP_TIME_SEC)
    await _duel_turn(context, duel_id, chat_id)


async def _duel_turn(context, duel_id, chat_id):
    """★★★ حلقه اصلی دوئل - هر نوبت ۲۰ ثانیه + ۵ ثانیه استراحت ★★★"""
    while True:
        duel = context.chat_data[DUEL_KEY].get(duel_id)
        if not duel or duel['status'] != 'playing':
            return

        elapsed = time.time() - duel['started_at']
        if elapsed >= cfg.DUEL_DURATION_SEC:
            await _end_duel(context, duel_id, chat_id, "زمان تموم شد")
            return

        current_player = duel['current_player']
        try:
            u = await context.bot.get_chat(current_player)
            player_name = u.first_name or "بازیکن"
        except:
            player_name = "بازیکن"

        ud = await db.get_user(current_player)
        level = ud['level'] if ud else 1
        goal_boost = ud['goal_boost'] if ud else 0
        comeback_boost = ud['comeback_boost'] if ud else 0
        hatrick_boost = ud['hatrick_boost'] if ud else 0

        goal_chance = level * 0.03 + goal_boost
        rare_event = random.choices(['hatrick', 'comeback', 'none'], weights=[8, 6, 86], k=1)[0]

        extra = []
        if random.random() < goal_chance:
            extra.append(btn(f"{cfg.BALL_TYPES[1]['emoji']} گل!", f"duel_goal_{duel_id}", style="success"))
        if rare_event == 'hatrick' and random.random() < 0.10 + hatrick_boost:
            extra.append(btn("🎯 هتریک", f"duel_hatrick_{duel_id}", style="primary"))
        elif rare_event == 'comeback' and random.random() < 0.08 + comeback_boost:
            extra.append(btn("🔥 برگردان", f"duel_comeback_{duel_id}", style="danger"))

        row = [
            btn("⚡ شوت", f"duel_shoot_{duel_id}", style="primary"),
            btn("➡️ پاس", f"duel_pass_{duel_id}", style="primary"),
        ]
        if extra:
            row.extend(extra)
        kb = InlineKeyboardMarkup([row])

        score1 = duel['score1']
        score2 = duel['score2']

        remaining = max(0, cfg.DUEL_DURATION_SEC - elapsed)
        rem_min = int(remaining) // 60
        rem_sec = int(remaining) % 60

        text = (
            f"⚔️ *نوبت دوئل!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📊 {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}\n"
            f"⏳ زمان بازی: {rem_min}:{rem_sec:02d}\n\n"
            f"👤 *{player_name}* شوت کن یا پاس بده!\n"
            f"⏱️ مهلت: {cfg.DUEL_TURN_TIMEOUT_SEC} ثانیه"
        )

        sent = await safe_send_message(context, chat_id, text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)
        if sent:
            try: await db.log_bot_message(chat_id, sent.message_id)
            except: pass
            duel['turn_message_id'] = sent.message_id
        else:
            duel['turn_message_id'] = None

        # ★★★ ریست اکشن ★★★
        duel['action_taken'] = False
        duel['action_type'] = None

        # ★★★ صبر ۲۰ ثانیه ★★★
        await asyncio.sleep(cfg.DUEL_TURN_TIMEOUT_SEC)

        duel = context.chat_data[DUEL_KEY].get(duel_id)
        if not duel or duel['status'] != 'playing':
            return

        # بستن دکمه‌ها
        if duel.get('turn_message_id'):
            try:
                await context.bot.edit_message_reply_markup(chat_id=chat_id, message_id=duel['turn_message_id'], reply_markup=None)
            except:
                pass

        # اگه اکشنی ثبت نشده، پیام timeout
        if not duel.get('action_taken'):
            try:
                u2 = await context.bot.get_chat(current_player)
                name = u2.first_name or "کاربر"
            except:
                name = "کاربر"
            sent2 = await safe_send_message(context, chat_id, text=f"⏱️ *{name}* توپ رو شوت نکرد یا پاس نداد!", parse_mode=ParseMode.MARKDOWN)
            if sent2:
                try: await db.log_bot_message(chat_id, sent2.message_id)
                except: pass

        # ★★★ صبر ۵ ثانیه استراحت ★★★
        await asyncio.sleep(cfg.DUEL_TURN_REST_SEC)

        duel = context.chat_data[DUEL_KEY].get(duel_id)
        if not duel or duel['status'] != 'playing':
            return

        elapsed = time.time() - duel['started_at']
        if elapsed >= cfg.DUEL_DURATION_SEC:
            await _end_duel(context, duel_id, chat_id, "زمان تموم شد")
            return

        # ★★★ ۸۵٪ به حریف، ۱۵٪ به خودش ★★★
        if random.random() < 0.15:
            pass  # توپ به خودش
        else:
            duel['current_player'] = duel['challenged_id'] if duel['current_player'] == duel['challenger_id'] else duel['challenger_id']
        # ادامه حلقه → نوبت بعدی


async def duel_action_callback(update, context):
    """★★★ هندلر اکشن‌های دوئل - فقط ثبت می‌کنه، نوبت عوض نمی‌کنه ★★★"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]
    duel_id = "_".join(parts[2:])

    duel = context.chat_data.get(DUEL_KEY, {}).get(duel_id)
    if not duel or duel['status'] != 'playing':
        await safe_answer(query, "❌ دوئل تموم شده!", show_alert=True)
        return

    if duel['current_player'] != user.id:
        ud = await db.get_user(user.id)
        if ud:
            ny = ud['yellow_cards'] + 1
            if ny >= cfg.YELLOW_CARD_LIMIT:
                await db.update_user(user.id, yellow_cards=0, red_cards=ud['red_cards'] + 1)
                winner = duel['challenged_id'] if user.id == duel['challenger_id'] else duel['challenger_id']
                loser = user.id
                await safe_answer(query, "🟥 کارت قرمز! حذف شدی!", show_alert=True)
                await _end_duel_with_winner(context, duel_id, query.message.chat_id, winner, loser, "کارت قرمز!")
                return
            else:
                await db.update_user(user.id, yellow_cards=ny)
                await safe_answer(query, f"🟨 کارت زرد! نوبت تو نیست!\nکارت‌های زرد: {ny}/{cfg.YELLOW_CARD_LIMIT}", show_alert=True)
        return

    # ★★★ چک اگه قبلاً اکشن زده ★★★
    if duel.get('action_taken'):
        await safe_answer(query, "قبلاً اکشن زدی!", show_alert=True)
        return

    duel['action_taken'] = True
    duel['action_type'] = action

    await safe_answer(query)
    message_id = query.message.message_id

    try:
        await context.bot.edit_message_reply_markup(chat_id=query.message.chat_id, message_id=message_id, reply_markup=None)
    except: pass

    chat_id = query.message.chat_id

    # ★★★ پردازش اکشن و نمایش فوری ★★★
    if action == 'shoot':
        sent = await safe_send_message(context, chat_id, text=f"⚡ *{user.first_name}* شوت زد!", parse_mode=ParseMode.MARKDOWN)
        if sent:
            try: await db.log_bot_message(chat_id, sent.message_id)
            except: pass

    elif action == 'pass':
        sent = await safe_send_message(context, chat_id, text=f"➡️ *{user.first_name}* پاس داد!", parse_mode=ParseMode.MARKDOWN)
        if sent:
            try: await db.log_bot_message(chat_id, sent.message_id)
            except: pass

    elif action == 'goal':
        if random.random() < cfg.GOAL_SUCCESS_RATE:
            if duel['current_player'] == duel['challenger_id']:
                duel['score1'] += 1
                score1 = duel['score1']
                score2 = duel['score2']
            else:
                duel['score2'] += 1
                score1 = duel['score1']
                score2 = duel['score2']

            ud = await db.get_user(user.id)
            if ud:
                await db.update_user(user.id, goals=ud['goals'] + 1, goal_boost=0)

            goal_msgs = [
                f"⚽ گلللل! *{user.first_name}* گل زد!\n📊 نتیجه: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}",
                f"⚽ سووووو! *{user.first_name}* گل زد!\n📊 نتیجه: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}",
                f"⚽ گوولللللل! *{user.first_name}* گل زد!\n📊 نتیجه: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}",
            ]
            sent = await safe_send_message(context, chat_id, text=random.choice(goal_msgs), parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass

            # چک برد
            if duel['score1'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenger_id'], duel['challenged_id'], "۳ گل!")
                return
            if duel['score2'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenged_id'], duel['challenger_id'], "۳ گل!")
                return
        else:
            sent = await safe_send_message(context, chat_id, text=f"😅 *{user.first_name}* گل نزد!", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass

    elif action == 'hatrick':
        ud = await db.get_user(user.id)
        hb = ud['hatrick_boost'] if ud else 0
        if hb > 0:
            await db.update_user(user.id, hatrick_boost=0)
        if random.random() < 0.5 + hb:
            # هتریک موفق - مثل گل
            if duel['current_player'] == duel['challenger_id']:
                duel['score1'] += 1
                score1 = duel['score1']
                score2 = duel['score2']
            else:
                duel['score2'] += 1
                score1 = duel['score1']
                score2 = duel['score2']
            ud2 = await db.get_user(user.id)
            if ud2:
                await db.update_user(user.id, goals=ud2['goals'] + 1)
            sent = await safe_send_message(context, chat_id, text=f"🎯⚽ *هتریک و گل!*\n\n🎉 *{user.first_name}* هتریک زد!\n📊 نتیجه: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass
            if duel['score1'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenger_id'], duel['challenged_id'], "هتریک!")
                return
            if duel['score2'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenged_id'], duel['challenger_id'], "هتریک!")
                return
        else:
            sent = await safe_send_message(context, chat_id, text=f"🎯 *{user.first_name}* هتریک زد ولی گل نشد! 😅", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass

    elif action == 'comeback':
        ud = await db.get_user(user.id)
        cb = ud['comeback_boost'] if ud else 0
        if cb > 0:
            await db.update_user(user.id, comeback_boost=0)
        if random.random() < 0.6 + cb:
            if duel['current_player'] == duel['challenger_id']:
                duel['score1'] += 1
                score1 = duel['score1']
                score2 = duel['score2']
            else:
                duel['score2'] += 1
                score1 = duel['score1']
                score2 = duel['score2']
            ud2 = await db.get_user(user.id)
            if ud2:
                await db.update_user(user.id, goals=ud2['goals'] + 1)
            sent = await safe_send_message(context, chat_id, text=f"🔥⚽ *برگردان و گل!*\n\n🎉 *{user.first_name}* برگردان زد!\n📊 نتیجه: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass
            if duel['score1'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenger_id'], duel['challenged_id'], "برگردان!")
                return
            if duel['score2'] >= cfg.DUEL_WIN_GOALS:
                await _end_duel_with_winner(context, duel_id, chat_id, duel['challenged_id'], duel['challenger_id'], "برگردان!")
                return
        else:
            sent = await safe_send_message(context, chat_id, text=f"🔥 *{user.first_name}* برگردان زد ولی نشد! 😐", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(chat_id, sent.message_id)
                except: pass

    # ★★★ نوبت عوض نمی‌شه - حلقه اصلی ۲۰ ثانیه صبر می‌کنه ★★★


async def _end_duel_with_winner(context, duel_id, chat_id, winner_id, loser_id, reason):
    """پایان دوئل با برنده مشخص"""
    duel = context.chat_data[DUEL_KEY][duel_id]
    duel['status'] = 'ended'

    # ثبت نتیجه
    await db.record_duel_result(winner_id, loser_id)

    # نام‌ها
    winner_name = duel['challenger_name'] if winner_id == duel['challenger_id'] else duel['challenged_name']
    loser_name = duel['challenged_name'] if winner_id == duel['challenger_id'] else duel['challenger_name']

    score1 = duel['score1']
    score2 = duel['score2']

    text = (
        f"🏁 *پایان دوئل!*\n\n"
        f"🏆 برنده: *{winner_name}*\n"
        f"💔 بازنده: *{loser_name}*\n\n"
        f"📊 نتیجه نهایی: {duel['challenger_name']} {score1} - {score2} {duel['challenged_name']}\n\n"
        f"📝 دلیل: {reason}\n\n"
        f"🎁 برنده: +{cfg.DUEL_WIN_POINTS} امتیاز + {cfg.DUEL_WIN_GOLD} دلار\n"
        f"💔 بازنده: -{cfg.DUEL_LOSE_POINTS} امتیاز"
    )

    sent = await safe_send_message(context, chat_id, text=text, parse_mode=ParseMode.MARKDOWN)
    await db.log_bot_message(chat_id, sent.message_id)

    context.chat_data[DUEL_KEY].pop(duel_id, None)


async def _end_duel(context, duel_id, chat_id, reason):
    """پایان دوئل - تعیین برنده بر اساس امتیاز"""
    duel = context.chat_data[DUEL_KEY][duel_id]
    if duel['score1'] > duel['score2']:
        winner = duel['challenger_id']
        loser = duel['challenged_id']
    elif duel['score2'] > duel['score1']:
        winner = duel['challenged_id']
        loser = duel['challenger_id']
    else:
        # مساوی - هیچی به هیچکی
        duel['status'] = 'ended'
        text = (
            f"🏁 *پایان دوئل!*\n\n"
            f"🤝 بازی مساوی شد!\n\n"
            f"📊 نتیجه: {duel['challenger_name']} {duel['score1']} - {duel['score2']} {duel['challenged_name']}\n\n"
            f"📝 دلیل: {reason}"
        )
        sent = await safe_send_message(context, chat_id, text=text, parse_mode=ParseMode.MARKDOWN)
        await db.log_bot_message(chat_id, sent.message_id)
        # ثبت آمار بدون پاداش
        for uid in [duel['challenger_id'], duel['challenged_id']]:
            u = await db.get_user(uid)
            if u:
                await db.update_user(uid, duels_played=u['duels_played'] + 1)
        context.chat_data[DUEL_KEY].pop(duel_id, None)
        return

    await _end_duel_with_winner(context, duel_id, chat_id, winner, loser, reason)
