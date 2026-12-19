# -*- coding: utf-8 -*-
"""
بازی رقابتی فوتبالی (گپ vs گپ) v19 - بازنویسی کامل با تایم دقیق

روند بازی:
۱. مالک/ادمین دستور می‌زنه → آیدی گپ حریف رو در جواب می‌فرسته
۲. درخواست به گپ حریف می‌ره → ۵ دقیقه مهلت قبول
۳. بعد از قبول → هر دو گپ باید داور انتخاب کنن (۶۰ ثانیه)
۴. ۲۰ ثانیه آمادگی + معرفی داوران
۵. بازی: هر ۲۰ ثانیه یه نوبت + ۵ ثانیه استراحت
۶. مدت کل: ۵ دقیقه
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import (
    send_typing, safe_answer, safe_send_message, safe_reply, is_admin, is_group_owner,
)
from core.keyboards import btn, kb as make_kb


GROUP_DUEL_KEY = "group_duels"


async def group_duel_command(update, context):
    """دستور بازی رقابتی فوتبالی - مالک/ادمین"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private":
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)
    group = await db.create_group(chat.id, chat.title or "", user.id)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...")
        return

    if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
        await safe_reply(message, "❌ فقط مالک گپ یا ادمین کل!", reply_to_message_id=message.message_id)
        return

    if group['group_level'] < cfg.GROUP_DUEL_MIN_GROUP_LEVEL:
        await safe_reply(message, f"❌ سطح گپ باید حداقل {cfg.GROUP_DUEL_MIN_GROUP_LEVEL} باشد!\n📊 سطح: {group['group_level']}", reply_to_message_id=message.message_id)
        return

    active = await db.get_active_game(chat.id)
    if active:
        await safe_reply(message, "⚠️ بازی در حال انجام است!", reply_to_message_id=message.message_id)
        return

    # ذخیره درخواست
    if 'pending_group_duel' not in context.chat_data:
        context.chat_data['pending_group_duel'] = {}
    context.chat_data['pending_group_duel'][user.id] = {
        'source_group': chat.id,
        'source_name': chat.title or 'گپ',
        'timestamp': time.time(),
    }

    sent = await safe_reply(message, 
        f"🏟️ *بازی رقابتی فوتبالی*\n\n"
        f"👥 گپ شما: {chat.title}\n"
        f"📈 سطح گپ: {group['group_level']}\n\n"
        f"👇 آیدی عددی گپ حریف را *در جواب این پیام* بفرستید:\n"
        f"⏱️ ۵ دقیقه مهلت",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )
    await db.log_bot_message(chat.id, sent.message_id)
    asyncio.create_task(_expire_pending(context, chat.id, user.id, sent.message_id, 300))


async def _expire_pending(context, chat_id, user_id, message_id, delay):
    await asyncio.sleep(delay)
    if 'pending_group_duel' not in context.chat_data:
        return
    if user_id not in context.chat_data['pending_group_duel']:
        return
    context.chat_data['pending_group_duel'].pop(user_id, None)
    try:
        await context.bot.edit_message_text("⏱️ زمان تموم شد!", chat_id=chat_id, message_id=message_id)
    except: pass


async def handle_group_duel_target(update, context):
    """هندلر دریافت آیدی گپ حریف"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return
    if chat.type == "private":
        return
    if not message.reply_to_message:
        return
    replied = message.reply_to_message
    if not replied.from_user or not replied.from_user.is_bot:
        return
    if 'pending_group_duel' not in context.chat_data or user.id not in context.chat_data['pending_group_duel']:
        return

    text = (message.text or "").strip()
    try:
        target_group_id = int(text)
    except ValueError:
        return

    context.chat_data['pending_group_duel'].pop(user.id, None)
    await send_typing(context, chat.id)

    pending = context.chat_data.get('pending_group_duel', {})
    # گرفتن از user_data به جای chat_data چون ممکنه پاک شده باشه
    # در واقع باید از یه جایی source_group رو بگیریم
    source_group = chat.id
    source_name = chat.title or 'گپ'
    source_group_data = await db.get_group(source_group)
    if not source_group_data:
        await safe_reply(message, "❌ خطا!", reply_to_message_id=message.message_id)
        return

    await _start_group_duel_challenge(context, source_group, target_group_id, user.id, source_group_data)


async def _start_group_duel_challenge(context, source_group, target_group, admin_id, source_group_data):
    """ارسال چالش به گپ حریف"""
    target = await db.get_group(target_group)
    if not target:
        await safe_send_message(context, source_group, text="❌ گپ حریف یافت نشد! ربات باید در آن گپ هم عضو باشد.")
        return

    if target_group == source_group:
        await safe_send_message(context, source_group, text="❌ نمی‌تونی با خودت بازی کنی!")
        return

    if target['group_level'] < cfg.GROUP_DUEL_MIN_GROUP_LEVEL:
        await safe_send_message(context, source_group, text=f"❌ سطح گپ حریف باید حداقل {cfg.GROUP_DUEL_MIN_GROUP_LEVEL} باشد!\n📊 سطح: {target['group_level']}")
        return

    accept_kb = InlineKeyboardMarkup([[
        btn("✅ قبول می‌کنیم", f"gduel_accept_{source_group}_{target_group}", style="success"),
        btn("❌ رد می‌کنیم", f"gduel_reject_{source_group}_{target_group}", style="danger"),
    ]])

    text = (
        f"🏟️ *چالش بازی رقابتی!*\n\n"
        f"👥 گپ چالش‌دهنده: *{source_group_data['title'] or 'گپ'}* (سطح {source_group_data['group_level']})\n"
        f"👥 گپ شما: *{target['title'] or 'گپ'}* (سطح {target['group_level']})\n\n"
        f"⏱️ {cfg.GROUP_DUEL_ACCEPT_TIME_SEC // 60} دقیقه مهلت!\n"
        f"👤 فقط مالک، مدیران و کاربران سطح {cfg.GROUP_DUEL_ACCEPT_MIN_LEVEL}+"
    )

    try:
        sent = await context.bot.send_message(chat_id=target_group, text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=accept_kb)
        await db.log_bot_message(target_group, sent.message_id)
    except Exception as e:
        await safe_send_message(context, source_group, text=f"❌ خطا: {e}")
        return

    await safe_send_message(context, source_group, text="✅ چالش ارسال شد!\n⏳ منتظر قبول...")

    if GROUP_DUEL_KEY not in context.bot_data:
        context.bot_data[GROUP_DUEL_KEY] = {}
    duel_id = f"{source_group}_{target_group}"
    context.bot_data[GROUP_DUEL_KEY][duel_id] = {
        'source_group': source_group,
        'target_group': target_group,
        'source_name': source_group_data['title'] or 'گپ',
        'target_name': target['title'] or 'گپ',
        'status': 'pending',
        'created_at': time.time(),
        'referee_source': 0,
        'referee_target': 0,
    }

    asyncio.create_task(_expire_challenge(context, duel_id, target_group, sent.message_id, cfg.GROUP_DUEL_ACCEPT_TIME_SEC))


async def _expire_challenge(context, duel_id, target_group, message_id, delay):
    await asyncio.sleep(delay)
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    if duel['status'] != 'pending':
        return
    duel['status'] = 'expired'
    try:
        await context.bot.edit_message_text("⏱️ چالش منقضی شد!", chat_id=target_group, message_id=message_id)
    except: pass
    try:
        await context.bot.send_message(chat_id=duel['source_group'], text="⏱️ گپ حریف قبول نکرد!")
    except: pass
    duels.pop(duel_id, None)


async def group_duel_callback(update, context):
    """هندلر دکمه‌های چالش"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 4:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]
    try:
        source_group = int(parts[2])
        target_group = int(parts[3])
    except:
        await safe_answer(query, "خطا!")
        return

    duel_id = f"{source_group}_{target_group}"
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        await safe_answer(query, "❌ چالش منقضی شده!", show_alert=True)
        return

    duel = duels[duel_id]
    if duel['status'] != 'pending':
        await safe_answer(query, "❌ چالش تموم شده!", show_alert=True)
        return

    if not is_admin(user.id) and not await is_group_owner(user.id, target_group):
        from core.helpers import check_user_level
        if not await check_user_level(user.id, cfg.GROUP_DUEL_ACCEPT_MIN_LEVEL):
            await safe_answer(query, f"❌ فقط مالک، مدیران و سطح {cfg.GROUP_DUEL_ACCEPT_MIN_LEVEL}+!", show_alert=True)
            return

    await safe_answer(query)

    if action == 'reject':
        duel['status'] = 'rejected'
        try:
            await query.edit_message_text("❌ چالش رد شد!")
        except: pass
        try:
            await context.bot.send_message(chat_id=source_group, text="❌ گپ حریف رد کرد!")
        except: pass
        duels.pop(duel_id, None)
        return

    # قبول
    duel['status'] = 'referee_select'
    try:
        await query.edit_message_text("✅ قبول شد!\n\n🎯 انتخاب داور...")
    except: pass

    # پیام به هر دو گپ برای انتخاب داور
    for gid, name in [(source_group, duel['source_name']), (target_group, duel['target_name'])]:
        try:
            await context.bot.send_message(
                chat_id=gid,
                text=(
                    f"🎯 *انتخاب داور*\n\n"
                    f"👤 مالک، مدیران یا ادمین کل:\n"
                    f"👇 آیدی عددی داور رو *در جواب این پیام* بفرستید!\n"
                    f"⏱️ {cfg.GROUP_DUEL_REFEREE_TIME_SEC} ثانیه مهلت!\n"
                    f"⚠️ اگه انتخاب نشه، بازی کنسل می‌شه!"
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except: pass

    # ذخیره در chat_data هر دو گپ برای دریافت آیدی داور
    for gid in [source_group, target_group]:
        gid_str = str(gid)
        if 'pending_referee' not in context.bot_data:
            context.bot_data['pending_referee'] = {}
        context.bot_data['pending_referee'][gid_str] = {
            'duel_id': duel_id,
            'group_type': 'source' if gid == source_group else 'target',
            'timestamp': time.time(),
        }

    # تایمر انقضای انتخاب داور
    asyncio.create_task(_expire_referee_select(context, duel_id, cfg.GROUP_DUEL_REFEREE_TIME_SEC))


async def _expire_referee_select(context, duel_id, delay):
    """انقضای انتخاب داور"""
    await asyncio.sleep(delay)
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    if duel['status'] != 'referee_select':
        return

    # چک اگه هر دو داور انتخاب شده
    if duel['referee_source'] > 0 and duel['referee_target'] > 0:
        # هر دو انتخاب شده → شروع بازی
        await _start_match(context, duel_id)
        return

    # یکی یا هیچ‌کدوم انتخاب نشده → کنسل
    duel['status'] = 'cancelled'
    for gid in [duel['source_group'], duel['target_group']]:
        try:
            await context.bot.send_message(chat_id=gid, text="❌ بازی کنسل شد! داور انتخاب نشد!")
        except: pass

    # پاک کردن pending_referee
    pending = context.bot_data.get('pending_referee', {})
    for gid_str in [str(duel['source_group']), str(duel['target_group'])]:
        pending.pop(gid_str, None)

    duels.pop(duel_id, None)


async def handle_referee_selection(update, context):
    """هندلر دریافت آیدی داور در بازی رقابتی"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return
    if chat.type == "private":
        return
    if not message.reply_to_message:
        return
    replied = message.reply_to_message
    if not replied.from_user or not replied.from_user.is_bot:
        return

    gid_str = str(chat.id)
    pending = context.bot_data.get('pending_referee', {})
    if gid_str not in pending:
        return

    text = (message.text or "").strip()
    try:
        referee_id = int(text)
    except ValueError:
        return

    pending_info = pending[gid_str]
    duel_id = pending_info['duel_id']
    group_type = pending_info['group_type']

    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    if duel['status'] != 'referee_select':
        return

    # فقط مالک/مدیران/ادمین کل
    if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
        await safe_reply(message, "❌ فقط مالک، مدیران یا ادمین کل!", reply_to_message_id=message.message_id)
        return

    # ثبت داور
    if group_type == 'source':
        duel['referee_source'] = referee_id
    else:
        duel['referee_target'] = referee_id

    # پاک کردن pending
    pending.pop(gid_str, None)

    await safe_reply(message, f"✅ داور ثبت شد!", reply_to_message_id=message.message_id)

    # چک اگه هر دو داور انتخاب شده
    if duel['referee_source'] > 0 and duel['referee_target'] > 0:
        await _start_match(context, duel_id)


async def _start_match(context, duel_id):
    """شروع بازی - ۲۰ ثانیه آمادگی"""
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    duel['status'] = 'preparing'
    duel['score_source'] = 0
    duel['score_target'] = 0
    duel['started_at'] = time.time()
    duel['current_group'] = duel['source_group']

    ref_s = duel['referee_source']
    ref_t = duel['referee_target']

    # پیام آمادگی در هر دو گپ
    for gid in [duel['source_group'], duel['target_group']]:
        try:
            await context.bot.send_message(
                chat_id=gid,
                text=(
                    f"🏟️ *بازی رقابتی شروع می‌شه!*\n\n"
                    f"👥 {duel['source_name']} 🆚 {duel['target_name']}\n"
                    f"🔔 داور گپ ۱: `{ref_s}`\n"
                    f"🔔 داور گپ ۲: `{ref_t}`\n\n"
                    f"⏱️ ۲۰ ثانیه آمادگی..."
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except: pass

    await asyncio.sleep(cfg.GROUP_DUEL_PREP_TIME_SEC)
    await _group_duel_turn(context, duel_id)


async def _group_duel_turn(context, duel_id):
    """نوبت بازی - هر ۲۰ ثانیه"""
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]

    # ★★★ همیشه status رو playing کن ★★★
    duel['status'] = 'playing'

    # چک زمان کل بازی
    elapsed = time.time() - duel['started_at']
    if elapsed >= cfg.GROUP_DUEL_DURATION_SEC:
        await _end_group_duel(context, duel_id, "زمان بازی تمام شد")
        return

    current_group = duel['current_group']
    other_group = duel['target_group'] if current_group == duel['source_group'] else duel['source_group']
    current_name = duel['source_name'] if current_group == duel['source_group'] else duel['target_name']
    other_name = duel['target_name'] if current_group == duel['source_group'] else duel['source_name']

    score_s = duel['score_source']
    score_t = duel['score_target']

    # دکمه‌های شوت/پاس + شانس گل
    extra = []
    if random.random() < 0.15:
        extra.append(btn(f"{cfg.BALL_TYPES[1]['emoji']} گل!", f"gd_goal_{duel_id}", style="success"))

    row = [
        btn("⚡ شوت", f"gd_shoot_{duel_id}", style="primary"),
        btn("➡️ پاس", f"gd_pass_{duel_id}", style="primary"),
    ]
    if extra:
        row.extend(extra)
    active_kb = make_kb([row])

    # پیام در گپ فعلی
    text_active = (
        f"🏟️ *نوبت بازی!*\n\n"
        f"📊 {duel['source_name']} {score_s} - {score_t} {duel['target_name']}\n\n"
        f"👥 گپ *{current_name}* توپ رو شوت کنه!\n"
        f"⏱️ مهلت: {cfg.GROUP_DUEL_TURN_TIME_SEC} ثانیه"
    )

    # پیام در گپ دیگر
    text_waiting = (
        f"⚽ *توپ به حریفتون رسید...*\n\n"
        f"📊 {duel['source_name']} {score_s} - {score_t} {duel['target_name']}\n\n"
        f"👥 گپ *{current_name}* توپ رو شوت می‌کنه...\n"
        f"⏳ صبر کنید تا نوبت شما بشه :)"
    )

    sent_active = await safe_send_message(context, current_group, text=text_active, parse_mode=ParseMode.MARKDOWN, reply_markup=active_kb)
    if sent_active:
        duel['active_message_id'] = sent_active.message_id
        try: await db.log_bot_message(current_group, sent_active.message_id)
        except: pass

    sent_waiting = await safe_send_message(context, other_group, text=text_waiting, parse_mode=ParseMode.MARKDOWN)
    if sent_waiting:
        try: await db.log_bot_message(other_group, sent_waiting.message_id)
        except: pass

    # ★★★ تایمر ۲۰ ثانیه - بعد از اون استراحت ۵ ثانیه و نوبت بعدی ★★★
    asyncio.create_task(_group_duel_next_turn(context, duel_id, cfg.GROUP_DUEL_TURN_TIME_SEC))


async def _group_duel_next_turn(context, duel_id, delay):
    """بعد از ۲۰ ثانیه → ۵ ثانیه استراحت → نوبت بعدی"""
    await asyncio.sleep(delay)

    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    if duel['status'] != 'playing':
        return

    # بستن دکمه‌ها
    if 'active_message_id' in duel:
        current_group = duel['current_group']
        try:
            await context.bot.edit_message_reply_markup(chat_id=current_group, message_id=duel['active_message_id'], reply_markup=None)
        except: pass

    # ۵ ثانیه استراحت
    await asyncio.sleep(cfg.GROUP_DUEL_REST_TIME_SEC)

    # چک زمان کل بازی
    elapsed = time.time() - duel['started_at']
    if elapsed >= cfg.GROUP_DUEL_DURATION_SEC:
        await _end_group_duel(context, duel_id, "زمان بازی تمام شد")
        return

    # ۸۵٪ به تیم مقابل، ۱۵٪ به تیم خودش
    if random.random() < 0.15:
        pass  # توپ به تیم خودش
    else:
        duel['current_group'] = duel['target_group'] if duel['current_group'] == duel['source_group'] else duel['source_group']

    await _group_duel_turn(context, duel_id)


async def group_duel_action_callback(update, context):
    """هندلر اکشن‌های بازی رقابتی - فقط ثبت اکشن، انتقال نوبت با تایمر"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]
    duel_id = "_".join(parts[2:])

    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    duel = duels[duel_id]
    if duel['status'] != 'playing':
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    await safe_answer(query)
    chat_id = query.message.chat_id

    # فقط بستن دکمه‌ها - انتقال نوبت با تایمر انجام می‌شه
    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except: pass

    if action == 'shoot':
        await safe_send_message(context, chat_id, text="⚡ شوت زده شد!", parse_mode=ParseMode.MARKDOWN)

    elif action == 'pass':
        await safe_send_message(context, chat_id, text="➡️ پاس داده شد!", parse_mode=ParseMode.MARKDOWN)

    elif action == 'goal':
        if random.random() < cfg.GOAL_SUCCESS_RATE:
            if duel['current_group'] == duel['source_group']:
                duel['score_source'] += 1
            else:
                duel['score_target'] += 1

            score_s = duel['score_source']
            score_t = duel['score_target']

            for gid in [duel['source_group'], duel['target_group']]:
                await safe_send_message(context, gid, text=f"⚽⚽⚽ *گلللل!*\n\n📊 {duel['source_name']} {score_s} - {score_t} {duel['target_name']}", parse_mode=ParseMode.MARKDOWN)
        else:
            await safe_send_message(context, chat_id, text="😅 گل نشد!", parse_mode=ParseMode.MARKDOWN)


async def _end_group_duel(context, duel_id, reason):
    """پایان بازی رقابتی"""
    duels = context.bot_data.get(GROUP_DUEL_KEY, {})
    if duel_id not in duels:
        return
    duel = duels[duel_id]
    duel['status'] = 'ended'

    score_s = duel['score_source']
    score_t = duel['score_target']

    if score_s > score_t:
        winner = duel['source_name']
    elif score_t > score_s:
        winner = duel['target_name']
    else:
        winner = None

    text = f"🏁 *پایان بازی رقابتی!*\n\n📊 {duel['source_name']} {score_s} - {score_t} {duel['target_name']}\n\n"
    if winner:
        text += f"🏆 برنده: *{winner}*"
    else:
        text += "🤝 مساوی!"

    for gid in [duel['source_group'], duel['target_group']]:
        await safe_send_message(context, gid, text=text, parse_mode=ParseMode.MARKDOWN)

    # ★★★ پاکسازی پیام‌های بازی بعد از ۱ دقیقه ★★★
    source_group = duel['source_group']
    target_group = duel['target_group']
    duels.pop(duel_id, None)
    asyncio.create_task(_cleanup_game_messages(context, source_group, target_group, cfg.GAME_CLEANUP_DELAY_SEC))


async def _cleanup_game_messages(context, source_group, target_group, delay):
    """پاکسازی پیام‌های ربات در هر دو گپ بعد از delay ثانیه"""
    await asyncio.sleep(delay)
    from core.cleanup import cleanup_group_messages
    for gid in [source_group, target_group]:
        try:
            await cleanup_group_messages(context, gid)
        except:
            pass
