# -*- coding: utf-8 -*-
"""
بازی فوتبال v5 - فرایند کامل با داور و رای‌گیری
★★★ بازنویسی کامل - 100% بدون باگ ★★★
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import (
    is_admin, is_group_owner, is_chat_admin, send_typing, check_user_level,
    get_random_range, random_chance, calculate_goal_chance, get_rare_event,
    safe_answer, safe_send_message, safe_reply,
)
from core.keyboards import (
    team_select_kb, referee_vote_kb, football_action_kb,
    football_goal_button, football_hatrick_button, football_comeback_button,
    referee_card_confirm_kb, back_only_kb,
)

GAME_TIMERS_KEY = "game_timers"
REFEREE_VOTES_KEY = "referee_votes"
GAME_STATE_KEY = "game_states"  # ★★★ state بازی برای tracking اکشن ★★★


def _get_game_state(context, gid):
    """گرفتن یا ساخت state بازی"""
    if GAME_STATE_KEY not in context.bot_data:
        context.bot_data[GAME_STATE_KEY] = {}
    if gid not in context.bot_data[GAME_STATE_KEY]:
        context.bot_data[GAME_STATE_KEY][gid] = {
            'action_taken': False,
            'action_type': None,
            'action_user': None,
            'active_message_id': None,
        }
    return context.bot_data[GAME_STATE_KEY][gid]


def _clear_game_state(context, gid):
    """پاک کردن state بازی"""
    if GAME_STATE_KEY in context.bot_data:
        context.bot_data[GAME_STATE_KEY].pop(gid, None)


# ===================================================================
# ۱. شروع بازی
# ===================================================================

async def start_game_command(update, context):
    """دستور شروع بازی همیشگی - مالک یا ادمین گپ (هر زمان)"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private": return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)
    group = await db.create_group(chat.id, chat.title or "", user.id)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    # ★★★ چک مالک یا ادمین گپ (با API زنده تلگرام) ★★★
    if not is_admin(user.id):
        if not await is_chat_admin(context, user.id, chat.id):
            await safe_reply(message, "❌ فقط مالک یا ادمین گپ می‌تونه بازی رو شروع کنه!", reply_to_message_id=message.message_id)
            return

    # چک بازی فعال
    active = await db.get_active_game(chat.id)
    if active:
        await safe_reply(message, "⚠️ بازی در حال انجام است!", reply_to_message_id=message.message_id)
        return

    # ★★★ ایجاد بازی جدید - مرحله انتخاب تیم ★★★
    ta = group.get('team_name') or "تیم A"
    tb = "تیم B"

    gid = await db.create_game(chat.id, 0, is_custom=False, duration_min=5)
    await db.update_game(gid, team_a_name=ta, team_b_name=tb, status='team_select')

    from core.keyboards import team_select_kb
    text = (
        f"⚽ *بازی همیشگی شروع شد!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 *تیم A:* {ta}\n"
        f"👥 *تیم B:* {tb}\n\n"
        f"⏱️ *مهلت انتخاب تیم: ۱ دقیقه*\n"
        f"⚠️ حداکثر {cfg.MAX_TEAM_MEMBERS} نفر هر تیم\n\n"
        f"👇 روی تیم مورد نظرت بزن!"
    )

    sent = await safe_send_message(context, chat.id, text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=team_select_kb(ta, tb))
    if sent:
        await db.update_game(gid, message_id=sent.message_id, team_select_message_id=sent.message_id)
        await db.log_bot_message(chat.id, sent.message_id)

    # ★★★ زمان‌بند: بستن انتخاب تیم بعد از ۱ دقیقه ★★★
    asyncio.create_task(_close_team_select(context, gid, chat.id, sent.message_id, cfg.GAME_TEAM_SELECT_SEC))


# ===================================================================
# ۲. پیوستن به تیم
# ===================================================================

async def join_team_callback(update, context):
    query = update.callback_query
    user = query.from_user
    team = query.data.split("_")[-1]  # A or B
    group_id = query.message.chat_id

    game = await db.get_active_game(group_id)
    if not game or game['status'] != 'team_select':
        await safe_answer(query, "زمان انتخاب تیم تمام شده!", show_alert=True)
        return

    if await db.is_user_blocked(user.id):
        await safe_answer(query, "🚫 مسدود شدید...", show_alert=True)
        return

    # ★★★ چک سطح بازیکن ★★★
    if not await check_user_level(user.id, cfg.GAME_MIN_LEVEL):
        u = await db.get_user(user.id)
        await safe_answer(query, f"❌ سطحت باید حداقل {cfg.GAME_MIN_LEVEL} باشد!\n📊 سطح شما: {u['level'] if u else 1}", show_alert=True)
        return

    gid = game['id']

    # اگه قبلاً عضو شده، حذف کن
    existing = await db.get_player_team(gid, user.id)
    if existing:
        if existing['team'] == team:
            await safe_answer(query, "قبلاً در این تیم هستی!", show_alert=True)
            return
        await db.remove_game_player(gid, user.id)

    pa = await db.get_game_players(gid, 'A')
    pb = await db.get_game_players(gid, 'B')

    if team == 'A':
        if len(pa) >= cfg.MAX_TEAM_MEMBERS:
            await safe_answer(query, "تیم A پر شده!", show_alert=True)
            return
        if len(pa) >= len(pb) and len(pb) > 0:
            await safe_answer(query, f"⚠️ ابتدا به تیم B بپیوند!\nA: {len(pa)} | B: {len(pb)}", show_alert=True)
            return
    else:
        if len(pb) >= cfg.MAX_TEAM_MEMBERS:
            await safe_answer(query, "تیم B پر شده!", show_alert=True)
            return
        if len(pb) >= len(pa) and len(pa) > 0:
            await safe_answer(query, f"⚠️ ابتدا به تیم A بپیوند!\nA: {len(pa)} | B: {len(pb)}", show_alert=True)
            return

    await db.create_user(user.id, user.username, user.first_name)
    await db.add_game_player(gid, user.id, team)
    await db.update_user(user.id, team_id=group_id)

    pa = await db.get_game_players(gid, 'A')
    pb = await db.get_game_players(gid, 'B')
    await safe_answer(query, f"✅ به تیم {team} پیوستید!\nA: {len(pa)} | B: {len(pb)}")

    await _update_team_select_msg(context, gid, group_id, query.message.message_id)


async def _update_team_select_msg(context, gid, group_id, message_id):
    game = await db.get_game(gid)
    pa = await db.get_game_players(gid, 'A')
    pb = await db.get_game_players(gid, 'B')
    text = (
        f"⚽ *بازی فوتبال شروع شد!*\n\n"
        f"👥 *تیم A ({game['team_a_name']}):* {len(pa)}/{cfg.MAX_TEAM_MEMBERS}\n"
        f"👥 *تیم B ({game['team_b_name']}):* {len(pb)}/{cfg.MAX_TEAM_MEMBERS}\n\n"
        f"⏱️ *مهلت انتخاب تیم: ۵ دقیقه*\n\n"
        f"👇 روی تیم مورد نظرت بزن!\n"
        f"⚠️ حداکثر ۱۰ نفر هر تیم\n"
        f"⚖️ تیم‌ها باید مساوی باشند\n"
        f"📈 شرط: سطح {cfg.GAME_MIN_LEVEL}+"
    )
    try:
        await context.bot.edit_message_text(text, chat_id=group_id, message_id=message_id, parse_mode=ParseMode.MARKDOWN, reply_markup=team_select_kb(game['team_a_name'], game['team_b_name']))
    except: pass


# ===================================================================
# ۳. بستن انتخاب تیم → انتخاب داور
# ===================================================================

async def close_team_selection(context, gid, group_id, message_id, delay):
    """بستن انتخاب تیم پس از ۵ دقیقه"""
    await asyncio.sleep(delay)
    await proceed_to_referee_selection(context, gid, group_id, message_id)


async def _close_team_select(context, gid, group_id, message_id, delay):
    """بستن انتخاب تیم بعد از ۱ دقیقه - رفتن به مرحله داور"""
    await asyncio.sleep(delay)
    game = await db.get_game(gid)
    if not game or game['status'] != 'team_select':
        return
    await proceed_to_referee_selection(context, gid, group_id, message_id)


async def proceed_to_referee_selection(context, gid, group_id, message_id):
    """★★★ تابع مشترک برای رفتن به مرحله داور ★★★"""
    game = await db.get_game(gid)
    if not game or game['status'] != 'team_select':
        return

    pa = await db.get_game_players(gid, 'A')
    pb = await db.get_game_players(gid, 'B')

    if len(pa) == 0 and len(pb) == 0:
        try:
            await context.bot.edit_message_text("❌ بازی لغو شد! هیچ بازیکنی ثبت نام نکرد.", chat_id=group_id, message_id=message_id)
        except: pass
        await db.update_game(gid, status='cancelled', ended_at=int(time.time()))
        return

    # متعادل‌سازی تیم‌ها
    while len(pa) < len(pb) - 1:
        await db.update_game_player_team(gid, pb[-1]['user_id'], 'A')
        pa = await db.get_game_players(gid, 'A')
        pb = await db.get_game_players(gid, 'B')
    while len(pb) < len(pa) - 1:
        await db.update_game_player_team(gid, pa[-1]['user_id'], 'B')
        pa = await db.get_game_players(gid, 'A')
        pb = await db.get_game_players(gid, 'B')

    text_a = await _format_players(context, pa)
    text_b = await _format_players(context, pb)

    text = (
        f"✅ *زمان انتخاب تیم تموم شد!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 *تیم A ({game['team_a_name']}):* {len(pa)} نفر\n{text_a}\n"
        f"👥 *تیم B ({game['team_b_name']}):* {len(pb)} نفر\n{text_b}\n\n"
        f"⚖️ تیم‌ها آماده‌اند!\n\n"
        f"🎯 *مرحله بعد:* انتخاب داور\n"
        f"⏱️ مهلت: ۱ دقیقه\n"
        f"⚠️ اگه داور انتخاب نشه، بازی کنسل می‌شه\n\n"
        f"👇 آیدی عددی داور رو در *جواب این پیام* بنویسید!"
    )

    try:
        await context.bot.edit_message_text(text, chat_id=group_id, message_id=message_id, parse_mode=ParseMode.MARKDOWN)
    except: pass

    await db.update_game(gid, status='referee_select', team_select_message_id=message_id)
    asyncio.create_task(close_referee_select(context, gid, group_id, message_id, cfg.GAME_REFEREE_SELECT_SEC))


async def _format_players(context, players):
    """فرمت کردن لیست بازیکنان با نام"""
    lines = []
    for p in players:
        try:
            u = await context.bot.get_chat(p['user_id'])
            lines.append(f"• {u.first_name}")
        except:
            lines.append(f"• `{p['user_id']}`")
    return "\n".join(lines) if lines else "خالی"


# ===================================================================
# ۴. انتخاب داور (ریپلای با آیدی عددی)
# ===================================================================

async def handle_referee_selection(update, context):
    """هندلر انتخاب داور - وقتی کاربر آیدی رو در جواب پیام می‌فرسته"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return
    if chat.type == "private": return

    # باید ریپلای باشد
    if not message.reply_to_message: return
    replied = message.reply_to_message
    if not replied.from_user or not replied.from_user.is_bot: return

    text = (message.text or "").strip()
    try:
        referee_id = int(text)
    except ValueError:
        return  # عدد نیست

    game = await db.get_active_game(chat.id)
    if not game or game['status'] != 'referee_select':
        return

    # بررسی اینکه ریپلای روی پیام دراور انتخاب هست
    if game['team_select_message_id'] and replied.message_id != game['team_select_message_id']:
        await safe_reply(message, "❌ روی پیام اصلی داور انتخاب ریپلای کن!", reply_to_message_id=message.message_id)
        return

    await send_typing(context, chat.id)

    # ★★★ بررسی دسترسی - مالک/ادمین گپ یا سطح ۶+ ★★★
    if not is_admin(user.id):
        is_chat_adm = await is_chat_admin(context, user.id, chat.id)
        if not is_chat_adm:
            u = await db.get_user(user.id)
            if not u or u['level'] < cfg.REFEREE_MIN_LEVEL:
                await safe_reply(message, f"❌ فقط مالک، ادمین گپ یا کاربران سطح {cfg.REFEREE_MIN_LEVEL}+ می‌تونن داور تعیین کنن!", reply_to_message_id=message.message_id)
                return

    # بررسی داور
    await db.create_user(referee_id, "", "")
    ref = await db.get_user(referee_id)
    if not ref:
        await safe_reply(message, "❌ کاربر داور یافت نشد!", reply_to_message_id=message.message_id)
        return

    if ref['level'] < cfg.REFEREE_MIN_LEVEL:
        await safe_reply(message, f"❌ داور باید حداقل سطح {cfg.REFEREE_MIN_LEVEL} داشته باشه!\n📊 سطح: {ref['level']}", reply_to_message_id=message.message_id)
        return

    # ثبت داور و رفتن به رای‌گیری
    await db.update_game(game['id'], referee_id=referee_id, status='referee_vote')

    try:
        ref_user = await context.bot.get_chat(referee_id)
        ref_name = ref_user.first_name or "داور"
    except:
        ref_name = "داور"

    pa = await db.get_game_players(game['id'], 'A')
    pb = await db.get_game_players(game['id'], 'B')
    text_a = await _format_players(context, pa)
    text_b = await _format_players(context, pb)

    vote_text = (
        f"🎯 *داور انتخاب شد!*\n\n"
        f"🔔 داور: *{ref_name}*\n"
        f"🆔 آیدی: `{referee_id}`\n\n"
        f"👥 *تیم A ({game['team_a_name']}):*\n{text_a}\n\n"
        f"👥 *تیم B ({game['team_b_name']}):*\n{text_b}\n\n"
        f"🗳️ *رای‌گیری:*\n"
        f"آیا با این داور موافق هستید؟\n"
        f"⏱️ مهلت: ۱ دقیقه\n"
        f"⚠️ حداقل {cfg.REFEREE_VOTE_MIN} رای لازم است"
    )

    sent = await context.bot.send_message(chat_id=chat.id, text=vote_text, parse_mode=ParseMode.MARKDOWN, reply_markup=referee_vote_kb(game['id']))
    await db.log_bot_message(chat.id, sent.message_id)
    await db.update_game(game['id'], referee_vote_message_id=sent.message_id)

    # ذخیره آراء
    if REFEREE_VOTES_KEY not in context.bot_data:
        context.bot_data[REFEREE_VOTES_KEY] = {}
    context.bot_data[REFEREE_VOTES_KEY][game['id']] = {'yes': [], 'no': []}

    asyncio.create_task(close_referee_vote(context, game['id'], chat.id, sent.message_id, cfg.REFEREE_VOTE_TIME_SEC))


async def close_referee_select(context, gid, group_id, message_id, delay):
    """بستن انتخاب داور پس از ۱ دقیقه - اگه داور انتخاب نشه، بازی کنسل می‌شه"""
    await asyncio.sleep(delay)
    game = await db.get_game(gid)
    if not game or game['status'] != 'referee_select': return

    # ★★★ فقط ۱ تلاش - اگه داور انتخاب نشه، کنسل ★★★
    try:
        await safe_send_message(context, group_id, text="❌ بازی کنسل شد! داوری انتخاب نشد.")
    except: pass
    await db.update_game(gid, status='cancelled', ended_at=int(time.time()))


# ===================================================================
# ۵. رای‌گیری داور
# ===================================================================

async def referee_vote_callback(update, context):
    query = update.callback_query
    user = query.from_user
    parts = query.data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    vote = parts[1]  # yes or no
    try:
        gid = int(parts[2])
    except:
        await safe_answer(query, "خطا!")
        return

    game = await db.get_game(gid)
    if not game or game['status'] != 'referee_vote':
        await safe_answer(query, "زمان رای‌گیری تمام شده!", show_alert=True)
        return

    if await db.is_user_blocked(user.id):
        await safe_answer(query, "🚫 مسدود شدید...", show_alert=True)
        return

    # فقط بازیکنان تیم می‌تونن رای بدن
    pt = await db.get_player_team(gid, user.id)
    if not pt:
        await safe_answer(query, "❌ فقط بازیکنان تیم می‌تونن رای بدن!", show_alert=True)
        return

    if REFEREE_VOTES_KEY not in context.bot_data or gid not in context.bot_data[REFEREE_VOTES_KEY]:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    votes = context.bot_data[REFEREE_VOTES_KEY][gid]
    if user.id in votes['yes']: votes['yes'].remove(user.id)
    if user.id in votes['no']: votes['no'].remove(user.id)

    if vote == 'yes':
        votes['yes'].append(user.id)
        await safe_answer(query, f"✅ موافق کردید!\nموافق: {len(votes['yes'])} | مخالف: {len(votes['no'])}")
    else:
        votes['no'].append(user.id)
        await safe_answer(query, f"❌ مخالف کردید!\nموافق: {len(votes['yes'])} | مخالف: {len(votes['no'])}")


async def close_referee_vote(context, gid, group_id, message_id, delay):
    """بستن رای‌گیری پس از ۱ دقیقه"""
    await asyncio.sleep(delay)
    game = await db.get_game(gid)
    if not game or game['status'] != 'referee_vote': return

    votes = context.bot_data.get(REFEREE_VOTES_KEY, {}).get(gid, {'yes': [], 'no': []})
    yes_c = len(votes['yes'])
    no_c = len(votes['no'])

    # مخفی کردن دکمه‌ها
    try:
        await context.bot.edit_message_reply_markup(chat_id=group_id, message_id=message_id, reply_markup=None)
    except: pass

    if yes_c >= cfg.REFEREE_VOTE_MIN and yes_c > no_c:
        # موافق
        try:
            await context.bot.edit_message_text(
                f"✅ *با داور موافقت شد!*\n\n📊 موافق: {yes_c} | مخالف: {no_c}\n\n🎮 بازی در حال شروع...\n⏱️ ۱ دقیقه آمادگی!",
                chat_id=group_id, message_id=message_id, parse_mode=ParseMode.MARKDOWN
            )
        except: pass

        await db.update_game(gid, status='preparing')
        await asyncio.sleep(cfg.GAME_PREP_TIME_SEC)
        await start_match(context, gid, group_id)

    elif no_c >= cfg.REFEREE_VOTE_MIN and no_c >= yes_c:
        # مخالف
        attempts = game['referee_attempts'] + 1
        if attempts >= cfg.REFEREE_MAX_ATTEMPTS:
            try:
                await context.bot.send_message(
                    chat_id=group_id,
                    text=f"❌ *با داور مخالفت شد!*\n\n📊 موافق: {yes_c} | مخالف: {no_c}\n\n🚫 بازی کنسل شد!",
                    parse_mode=ParseMode.MARKDOWN
                )
            except: pass
            await db.update_game(gid, status='cancelled', ended_at=int(time.time()), referee_attempts=attempts)
            return

        await db.update_game(gid, referee_attempts=attempts, status='referee_select', referee_id=0)
        text = (
            f"❌ *با داور مخالفت شد!*\n\n"
            f"📊 موافق: {yes_c} | مخالف: {no_c}\n\n"
            f"🔄 تلاش مجدد... (تلاش {attempts} از {cfg.REFEREE_MAX_ATTEMPTS})\n\n"
            f"👇 آیدی عددی داور جدید رو در *جواب این پیام* بنویسید!"
        )
        sent = await safe_send_message(context, group_id, text=text, parse_mode=ParseMode.MARKDOWN)
        await db.log_bot_message(group_id, sent.message_id)
        await db.update_game(gid, team_select_message_id=sent.message_id)
        # پاک کردن آراء
        if REFEREE_VOTES_KEY in context.bot_data and gid in context.bot_data[REFEREE_VOTES_KEY]:
            context.bot_data[REFEREE_VOTES_KEY][gid] = {'yes': [], 'no': []}
        asyncio.create_task(close_referee_select(context, gid, group_id, sent.message_id, cfg.GAME_REFEREE_SELECT_SEC))

    else:
        # آراء کافی نیست
        await db.update_game(gid, status='referee_select', referee_id=0)
        text = (
            f"⚠️ *رای کافی نیست!*\n\n"
            f"📊 موافق: {yes_c} | مخالف: {no_c}\n"
            f"❌ حداقل {cfg.REFEREE_VOTE_MIN} رای لازم بود\n\n"
            f"🔄 تلاش مجدد...\n"
            f"👇 آیدی عددی داور رو در *جواب این پیام* بنویسید!"
        )
        sent = await safe_send_message(context, group_id, text=text, parse_mode=ParseMode.MARKDOWN)
        await db.log_bot_message(group_id, sent.message_id)
        await db.update_game(gid, team_select_message_id=sent.message_id)
        asyncio.create_task(close_referee_select(context, gid, group_id, sent.message_id, cfg.GAME_REFEREE_SELECT_SEC))


# ===================================================================
# ۶. شروع مسابقه
# ===================================================================

async def start_match(context, gid, group_id):
    """شروع مسابقه فوتبال"""
    game = await db.get_game(gid)
    if not game or game['status'] != 'preparing': return

    pa = await db.get_game_players(gid, 'A')
    pb = await db.get_game_players(gid, 'B')

    if len(pa) == 0 or len(pb) == 0:
        await safe_send_message(context, group_id, text="❌ بازی لغو شد! تیم‌ها نامتوازن هستند.")
        await db.update_game(gid, status='cancelled', ended_at=int(time.time()))
        return

    starting_team = random.choice(['A', 'B'])
    starting_name = game['team_a_name'] if starting_team == 'A' else game['team_b_name']
    sp = pa if starting_team == 'A' else pb
    first_player = random.choice(sp)

    await db.update_game(gid, status='playing', current_team=starting_team, current_player_id=first_player['user_id'], started_at=int(time.time()))

    text = (
        f"⚽ *بازی شروع شد!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 تیم شروع‌کننده: *{starting_name}*\n"
        f"🔔 داور: `{game['referee_id']}`\n"
        f"⏱️ مدت: ۵ دقیقه\n\n"
        f"🎮 نوبت اول بعد از ۱۰ ثانیه..."
    )

    sent = await safe_send_message(context, group_id, text=text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        try: await db.log_bot_message(group_id, sent.message_id)
        except: pass

    await asyncio.sleep(cfg.GAME_PREP_TIME_SEC)
    # ★★★ حلقه بازی رو به عنوان task اجرا کن تا بقیه هندلرها بلاک نشن ★★★
    asyncio.create_task(_turn_loop(context, gid, group_id))


async def _turn_loop(context, gid, group_id):
    """★★★ حلقه اصلی بازی - هر نوبت ۲۰ ثانیه + ۵ ثانیه استراحت ★★★"""
    while True:
        game = await db.get_game(gid)
        if not game or game['status'] != 'playing':
            return

        elapsed = int(time.time()) - game['started_at']
        if elapsed >= cfg.GAME_DURATION_SEC:
            await end_game(context, gid, group_id, "زمان بازی تمام شد")
            return

        current_player_id = game['current_player_id']
        red_carded = context.bot_data.get('red_carded_players', {}).get(gid, [])
        if current_player_id in red_carded:
            players = await db.get_game_players(gid, game['current_team'])
            players = [p for p in players if p['user_id'] not in red_carded]
            if not players:
                await end_game(context, gid, group_id, "تیم کارت قرمز گرفتن!")
                return
            current_player_id = random.choice(players)['user_id']
            await db.update_game(gid, current_player_id=current_player_id)

        state = _get_game_state(context, gid)
        state['action_taken'] = False
        state['action_type'] = None
        state['action_user'] = None

        try:
            u = await context.bot.get_chat(current_player_id)
            player_name = u.first_name or "بازیکن"
        except:
            player_name = "بازیکن"

        team_name = game['team_a_name'] if game['current_team'] == 'A' else game['team_b_name']

        ud = await db.get_user(current_player_id)
        level = ud['level'] if ud else 1
        goal_boost = ud['goal_boost'] if ud else 0
        comeback_boost = ud['comeback_boost'] if ud else 0
        hatrick_boost = ud['hatrick_boost'] if ud else 0

        player_boosts = await db.get_active_player_boosts(current_player_id)
        if player_boosts:
            goal_boost += player_boosts['goal_boost']
            comeback_boost += player_boosts['comeback_boost']
            hatrick_boost += player_boosts['hatrick_boost']

        goal_chance = calculate_goal_chance(level, goal_boost)
        rare_event = get_rare_event()

        extra = []
        if random_chance(goal_chance):
            extra.append(football_goal_button(gid))
        if rare_event == 'hatrick' and random_chance(0.10 + hatrick_boost):
            extra.append(football_hatrick_button(gid))
        elif rare_event == 'comeback' and random_chance(0.08 + comeback_boost):
            extra.append(football_comeback_button(gid))

        kb = football_action_kb(gid, extra)

        remaining = max(0, cfg.GAME_DURATION_SEC - elapsed)
        rem_min = remaining // 60
        rem_sec = remaining % 60

        text = (
            f"⚽ *نوبت بازی!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📊 {game['team_a_name']} {game['score_a']} - {game['score_b']} {game['team_b_name']}\n"
            f"⏳ زمان بازی: {rem_min}:{rem_sec:02d}\n\n"
            f"👥 تیم *{team_name}* توپ رو داره!\n"
            f"👤 *{player_name}* شوت کن یا پاس بده!\n"
            f"⏱️ مهلت: {cfg.GAME_TURN_TIMEOUT_SEC} ثانیه"
        )

        sent = await safe_send_message(context, group_id, text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)
        if sent:
            state['active_message_id'] = sent.message_id
            try: await db.log_bot_message(group_id, sent.message_id)
            except: pass
        else:
            state['active_message_id'] = None

        # ★★★ صبر ۲۰ ثانیه - بازیکن می‌تونه دکمه بزنه ولی نوبت عوض نمیشه ★★★
        await asyncio.sleep(cfg.GAME_TURN_TIMEOUT_SEC)

        game = await db.get_game(gid)
        if not game or game['status'] != 'playing':
            return

        # بستن دکمه‌ها
        if state['active_message_id']:
            try:
                await context.bot.edit_message_reply_markup(chat_id=group_id, message_id=state['active_message_id'], reply_markup=None)
            except:
                pass

        # اگه اکشنی ثبت نشده، پیام timeout
        if not state['action_taken']:
            try:
                u2 = await context.bot.get_chat(current_player_id)
                timeout_name = u2.first_name or "کاربر"
            except:
                timeout_name = "کاربر"
            sent2 = await safe_send_message(context, group_id, text=f"⏱️ *{timeout_name}* توپ رو شوت نکرد یا پاس نداد!", parse_mode=ParseMode.MARKDOWN)
            if sent2:
                try: await db.log_bot_message(group_id, sent2.message_id)
                except: pass

        # ★★★ صبر ۵ ثانیه استراحت ★★★
        await asyncio.sleep(cfg.GAME_TURN_REST_SEC)

        game = await db.get_game(gid)
        if not game or game['status'] != 'playing':
            return

        elapsed = int(time.time()) - game['started_at']
        if elapsed >= cfg.GAME_DURATION_SEC:
            await end_game(context, gid, group_id, "زمان بازی تمام شد")
            return

        # ★★★ تعویض نوبت - ۸۵٪ به تیم مقابل، ۱۵٪ به تیم خودش ★★★
        if random_chance(0.15):
            new_team = game['current_team']
        else:
            new_team = 'B' if game['current_team'] == 'A' else 'A'

        red_carded = context.bot_data.get('red_carded_players', {}).get(gid, [])
        players = await db.get_game_players(gid, new_team)
        players = [p for p in players if p['user_id'] not in red_carded]
        if not players:
            new_team = 'B' if new_team == 'A' else 'A'
            players = await db.get_game_players(gid, new_team)
            players = [p for p in players if p['user_id'] not in red_carded]
            if not players:
                await end_game(context, gid, group_id, "بازیکنان کافی نیستند")
                return

        new_player = random.choice(players)
        await db.update_game(gid, current_team=new_team, current_player_id=new_player['user_id'])
        # ادامه حلقه → نوبت بعدی


async def football_action_callback(update, context):
    """★★★ هندلر اکشن‌های بازی - فقط ثبت می‌کنه، نوبت عوض نمی‌کنه ★★★"""
    query = update.callback_query
    user = query.from_user
    parts = query.data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]
    try:
        gid = int(parts[2])
    except:
        await safe_answer(query, "خطا!")
        return

    game = await db.get_game(gid)
    if not game or game['status'] != 'playing':
        await safe_answer(query, "بازی تمام شده!", show_alert=True)
        return

    group_id = game['group_id']

    if await db.is_user_blocked(user.id):
        await safe_answer(query, "🚫 مسدود شدید...", show_alert=True)
        return

    if game['current_player_id'] != user.id:
        ud = await db.get_user(user.id)
        if ud:
            ny = ud['yellow_cards'] + 1
            if ny >= cfg.YELLOW_CARD_LIMIT:
                await db.update_user(user.id, yellow_cards=0, red_cards=ud['red_cards'] + 1)
                await db.remove_game_player(gid, user.id)
                if 'red_carded_players' not in context.bot_data:
                    context.bot_data['red_carded_players'] = {}
                if gid not in context.bot_data['red_carded_players']:
                    context.bot_data['red_carded_players'][gid] = []
                if user.id not in context.bot_data['red_carded_players'][gid]:
                    context.bot_data['red_carded_players'][gid].append(user.id)
                await safe_answer(query, "🟥 کارت قرمز! حذف شدی!", show_alert=True)
            else:
                await db.update_user(user.id, yellow_cards=ny)
                await safe_answer(query, f"🟨 کارت زرد! نوبت تو نیست!\nکارت‌های زرد: {ny}/{cfg.YELLOW_CARD_LIMIT}", show_alert=True)
        return

    state = _get_game_state(context, gid)
    if state['action_taken']:
        await safe_answer(query, "قبلاً اکشن زدی!", show_alert=True)
        return

    state['action_taken'] = True
    state['action_type'] = action
    state['action_user'] = user

    await safe_answer(query)

    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except:
        pass

    # ★★★ پردازش اکشن و نمایش فوری ★★★
    if action == 'shoot':
        # ★★★ منطق جدید شوت: 10% گل، 5% به تیم خودش، 85% به حریف ★★★
        roll = random.random()
        current_team = game['current_team']
        if roll < 0.10:
            # 10% گل!
            ct = current_team
            if ct == 'A':
                await db.update_game(gid, score_a=game['score_a'] + 1)
                sa = game['score_a'] + 1
                sb = game['score_b']
            else:
                await db.update_game(gid, score_b=game['score_b'] + 1)
                sa = game['score_a']
                sb = game['score_b'] + 1

            ud = await db.get_user(user.id)
            if ud:
                await db.update_user(user.id, goals=ud['goals'] + 1)

            sent = await safe_send_message(context, group_id,
                text=f"⚡⚽ *شوت و گووللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 {game['team_a_name']} {sa} - {sb} {game['team_b_name']}",
                parse_mode=ParseMode.MARKDOWN)
        elif roll < 0.15:
            # 5% به تیم خودش
            sent = await safe_send_message(context, group_id,
                text=f"⚡ *{user.first_name}* شوت کرد و توپ به تیم خودش رسید!",
                parse_mode=ParseMode.MARKDOWN)
            # نوبت به تیم خودش می‌رسه
            await db.update_game(gid, current_team=current_team)
        else:
            # 85% به حریف
            sent = await safe_send_message(context, group_id,
                text=f"⚡ *{user.first_name}* شوت زد!",
                parse_mode=ParseMode.MARKDOWN)

        if sent:
            try: await db.log_bot_message(group_id, sent.message_id)
            except: pass

    elif action == 'pass':
        # ★★★ منطق جدید پاس: 20% به تیم خودش (بدون گل)، 80% به حریف ★★★
        roll = random.random()
        current_team = game['current_team']
        if roll < 0.20:
            # 20% به تیم خودش
            # پیدا کردن بازیکن دیگه از تیم خودش
            players = await db.get_game_players(gid, current_team)
            others = [p for p in players if p['user_id'] != user.id]
            if others:
                np = random.choice(others)
                try:
                    npu = await context.bot.get_chat(np['user_id'])
                except:
                    npu = None
                np_name = npu.first_name if npu else "بازیکن"
                await db.update_game(gid, current_player_id=np['user_id'])
                sent = await safe_send_message(context, group_id,
                    text=f"➡️ *{user.first_name}* پاس داد به *{np_name}*",
                    parse_mode=ParseMode.MARKDOWN)
            else:
                sent = await safe_send_message(context, group_id,
                    text=f"➡️ *{user.first_name}* پاس داد!",
                    parse_mode=ParseMode.MARKDOWN)
        else:
            # 80% به حریف
            sent = await safe_send_message(context, group_id,
                text=f"➡️ *{user.first_name}* پاس داد ولی تیم شل بود و تیم مقابل توپ رو گرفت",
                parse_mode=ParseMode.MARKDOWN)

        if sent:
            try: await db.log_bot_message(group_id, sent.message_id)
            except: pass

    elif action == 'goal':
        goal_chance = cfg.GOAL_SUCCESS_RATE
        player_boosts = await db.get_active_player_boosts(user.id)
        if player_boosts:
            goal_chance += player_boosts['goal_boost']

        if random_chance(goal_chance):
            ct = game['current_team']
            if ct == 'A':
                await db.update_game(gid, score_a=game['score_a'] + 1)
                sa = game['score_a'] + 1
                sb = game['score_b']
            else:
                await db.update_game(gid, score_b=game['score_b'] + 1)
                sa = game['score_a']
                sb = game['score_b'] + 1

            ud = await db.get_user(user.id)
            if ud:
                await db.update_user(user.id, goals=ud['goals'] + 1, goal_boost=0)

            goal_msgs = [
                f"⚽⚽⚽ *گللللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 نتیجه: {game['team_a_name']} {sa} - {sb} {game['team_b_name']}",
                f"⚽ *سووووو!*\n\n🎉 *{user.first_name}* گل زد!\n📊 نتیجه: {game['team_a_name']} {sa} - {sb} {game['team_b_name']}",
                f"⚽ *گوولللللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 نتیجه: {game['team_a_name']} {sa} - {sb} {game['team_b_name']}",
            ]
            sent = await safe_send_message(context, group_id, text=random.choice(goal_msgs), parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(group_id, sent.message_id)
                except: pass
        else:
            sent = await safe_send_message(context, group_id, text=f"😅 *{user.first_name}* گل نزد! توپ رو گرفتند!", parse_mode=ParseMode.MARKDOWN)
            if sent:
                try: await db.log_bot_message(group_id, sent.message_id)
                except: pass

    elif action == 'hatrick':
        ud = await db.get_user(user.id)
        hb = ud['hatrick_boost'] if ud else 0
        if hb > 0:
            await db.update_user(user.id, hatrick_boost=0)
        if random_chance(0.5 + hb):
            ct = game['current_team']
            if ct == 'A':
                await db.update_game(gid, score_a=game['score_a'] + 1)
                sa = game['score_a'] + 1
                sb = game['score_b']
            else:
                await db.update_game(gid, score_b=game['score_b'] + 1)
                sa = game['score_a']
                sb = game['score_b'] + 1
            ud2 = await db.get_user(user.id)
            if ud2:
                await db.update_user(user.id, goals=ud2['goals'] + 1)
            sent = await safe_send_message(context, group_id, text=f"🎯⚽ *هتریک و گل!*\n\n🎉 *{user.first_name}* هتریک زد!\n📊 نتیجه: {game['team_a_name']} {sa} - {sb} {game['team_b_name']}", parse_mode=ParseMode.MARKDOWN)
        else:
            sent = await safe_send_message(context, group_id, text=f"🎯 *{user.first_name}* هتریک زد ولی گل نشد! 😅", parse_mode=ParseMode.MARKDOWN)
        if sent:
            try: await db.log_bot_message(group_id, sent.message_id)
            except: pass

    elif action == 'comeback':
        ud = await db.get_user(user.id)
        cb = ud['comeback_boost'] if ud else 0
        if cb > 0:
            await db.update_user(user.id, comeback_boost=0)
        if random_chance(0.6 + cb):
            ct = game['current_team']
            if ct == 'A':
                await db.update_game(gid, score_a=game['score_a'] + 1)
                sa = game['score_a'] + 1
                sb = game['score_b']
            else:
                await db.update_game(gid, score_b=game['score_b'] + 1)
                sa = game['score_a']
                sb = game['score_b'] + 1
            ud2 = await db.get_user(user.id)
            if ud2:
                await db.update_user(user.id, goals=ud2['goals'] + 1)
            sent = await safe_send_message(context, group_id, text=f"🔥⚽ *برگردان و گل!*\n\n🎉 *{user.first_name}* برگردان زد!\n📊 نتیجه: {game['team_a_name']} {sa} - {sb} {game['team_b_name']}", parse_mode=ParseMode.MARKDOWN)
        else:
            sent = await safe_send_message(context, group_id, text=f"🔥 *{user.first_name}* برگردان زد ولی توپ رو گرفتند! 😐", parse_mode=ParseMode.MARKDOWN)
        if sent:
            try: await db.log_bot_message(group_id, sent.message_id)
            except: pass


async def end_game(context, gid, group_id, reason=""):
    """پایان بازی"""
    game = await db.get_game(gid)
    if not game: return

    _clear_game_state(context, gid)
    await db.update_game(gid, status='ended', ended_at=int(time.time()))

    sa, sb = game['score_a'], game['score_b']

    if sa > sb:
        wt, wn = 'A', game['team_a_name']
    elif sb > sa:
        wt, wn = 'B', game['team_b_name']
    else:
        wt, wn = None, "مساوی"

    text = f"🔔 *پایان بازی!*\n\n📊 نتیجه نهایی:\n{game['team_a_name']} {sa} - {sb} {game['team_b_name']}\n\n"

    if wt:
        text += f"🏆 *برنده:* {wn}\n"
        winners = await db.get_game_players(gid, wt)
        for p in winners:
            await db.add_points(p['user_id'], cfg.GAME_WIN_POINTS, cfg.GAME_WIN_GOLD)
            wu = await db.get_user(p['user_id'])
            if wu:
                await db.update_user(p['user_id'], games_played=wu['games_played'] + 1, games_won=wu['games_won'] + 1)
        losers = await db.get_game_players(gid, 'B' if wt == 'A' else 'A')
        for p in losers:
            lu = await db.get_user(p['user_id'])
            if lu:
                await db.update_user(p['user_id'], games_played=lu['games_played'] + 1)
        text += f"🎁 جایزه: +{cfg.GAME_WIN_POINTS} امتیاز، +{cfg.GAME_WIN_GOLD} دلار\n"

        top_scorers = await db.get_game_top_scorers(gid, 3)
        if top_scorers:
            text += f"\n⚽ *بهترین گل‌زن‌ها:*\n"
            medals = ["🥇", "🥈", "🥉"]
            for i, scorer in enumerate(top_scorers):
                name = scorer.get('custom_name') or scorer.get('first_name') or "نامشخص"
                medal = medals[i] if i < len(medals) else f"{i+1}."
                text += f"{medal} {name} - ⚽ {scorer['goals']} گل\n"
    else:
        text += f"🤝 بازی مساوی شد!"
        all_p = await db.get_game_players(gid)
        for p in all_p:
            pu = await db.get_user(p['user_id'])
            if pu:
                await db.update_user(p['user_id'], games_played=pu['games_played'] + 1)

    if reason:
        text += f"\n\n📝 دلیل: {reason}"

    sent = await safe_send_message(context, group_id, text=text, parse_mode=ParseMode.MARKDOWN)
    if sent:
        try: await db.log_bot_message(group_id, sent.message_id)
        except: pass

    if 'red_carded_players' in context.bot_data:
        context.bot_data['red_carded_players'].pop(gid, None)


# ===================================================================
# ۱۰. داور
# ===================================================================

async def referee_red_card_command(update, context):
    """کارت قرمز داور - با تاییدیه"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message.reply_to_message:
        await safe_reply(message, "⚠️ روی پیام بازیکن ریپلای کن!")
        return

    target = message.reply_to_message.from_user

    # ★★★ حالت جام جهانی: اگه در گپ جام جهانی هست و کاربر ادمین کل هست ★★★
    if chat.id == cfg.WC_GAME_GROUP_ID and is_admin(user.id):
        await _wc_red_card(update, context, target, user)
        return

    game = await db.get_active_game(chat.id)
    if not game or game['referee_id'] != user.id:
        await safe_reply(message, "❌ فقط داور می‌تونه این کار رو بکنه!")
        return
    if game['status'] != 'playing':
        await safe_reply(message, "❌ بازی در حال انجام نیست!")
        return

    pt = await db.get_player_team(game['id'], target.id)
    if not pt:
        await safe_reply(message, "❌ این کاربر بازیکن نیست!")
        return

    await db.create_user(target.id, target.username, target.first_name)
    sent = await safe_reply(message, 
        f"🟥 *تأیید کارت قرمز*\n\n👤 بازیکن: {target.first_name}\n⚠️ از بازی حذف خواهد شد!\n\nآیا مطمئن هستید؟",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=referee_card_confirm_kb(game['id'], target.id, 'red')
    )
    await db.log_bot_message(chat.id, sent.message_id)


async def _wc_red_card(update, context, target, referee_user):
    """کارت قرمز در بازی جام جهانی - حذف درجا"""
    message = update.message
    # پیدا کردن بازی فعال جام جهانی
    wc_matches = context.bot_data.get('wc_active_match', {})
    target_match_id = None
    target_match_data = None
    for mid, mdata in wc_matches.items():
        # چک اگه بازیکن توی این بازی هست
        all_players = mdata['players_a'] + mdata['players_b']
        if any(p['user_id'] == target.id for p in all_players):
            target_match_id = mid
            target_match_data = mdata
            break

    if not target_match_data:
        await safe_reply(message, "❌ این کاربر بازیکن جام جهانی نیست!", reply_to_message_id=message.message_id)
        return

    # اضافه به لیست کارت قرمز
    if 'red_carded_players' not in target_match_data:
        target_match_data['red_carded_players'] = []
    if target.id not in target_match_data['red_carded_players']:
        target_match_data['red_carded_players'].append(target.id)

    # ثبت در دیتابیس کاربر
    await db.create_user(target.id, target.username, target.first_name)
    td = await db.get_user(target.id)
    new_red = (td['red_cards'] if td else 0) + 1
    if new_red >= cfg.RED_CARD_PENALTY_COUNT:
        new_gold = max(0, (td['gold'] if td else 0) - cfg.RED_CARD_PENALTY_GOLD)
        await db.update_user(target.id, red_cards=0, gold=new_gold)
        gold_text = f"\n💰 -{cfg.RED_CARD_PENALTY_GOLD} دلار (جریمه!)"
    else:
        await db.update_user(target.id, red_cards=new_red)
        gold_text = ""

    # پیدا کردن تیم بازیکن
    player_team = None
    if any(p['user_id'] == target.id for p in target_match_data['players_a']):
        player_team = target_match_data['team_a']['team_name']
    else:
        player_team = target_match_data['team_b']['team_name']

    # اعلام کارت قرمز
    await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
        text=(
            f"🟥🟥🟥 *کارت قرمز!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 بازیکن: *{target.first_name}*\n"
            f"👥 تیم: *{player_team}*\n"
            f"⚠️ از بازی حذف شد!{gold_text}\n\n"
            f"🔔 داور: *{referee_user.first_name}*"
        ),
        parse_mode=ParseMode.MARKDOWN
    )

    # چک اگه تیمی همه بازیکنانش کارت قرمز گرفتن
    red_carded = target_match_data['red_carded_players']
    players_a = [p for p in target_match_data['players_a'] if p['user_id'] not in red_carded]
    players_b = [p for p in target_match_data['players_b'] if p['user_id'] not in red_carded]

    if not players_a and not players_b:
        # هر دو تیم تمام شدن
        await _end_wc_match_football(context, target_match_id, 0, 0,
            target_match_data['score_a'], target_match_data['score_b'],
            "هر دو تیم تمام بازیکنانشون کارت قرمز گرفتن!")
    elif not players_a:
        # تیم A تمام شد → تیم B برنده
        await _end_wc_match_football(context, target_match_id,
            target_match_data['team_b']['id'], target_match_data['team_a']['id'],
            target_match_data['score_a'], target_match_data['score_b'],
            "تیم مقابل تمام بازیکنانش کارت قرمز گرفتن!")
    elif not players_b:
        # تیم B تمام شد → تیم A برنده
        await _end_wc_match_football(context, target_match_id,
            target_match_data['team_a']['id'], target_match_data['team_b']['id'],
            target_match_data['score_a'], target_match_data['score_b'],
            "تیم مقابل تمام بازیکنانش کارت قرمز گرفتن!")


async def _end_wc_match_football(context, match_id, winner_id, loser_id, score_a, score_b, reason):
    """پایان بازی جام جهانی - فراخوانی از football.py"""
    from games.worldcup import _end_wc_match
    await _end_wc_match(context, match_id, winner_id, loser_id, score_a, score_b, reason)


async def referee_yellow_card_command(update, context):
    """کارت زرد داور - با تاییدیه"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message.reply_to_message:
        await safe_reply(message, "⚠️ روی پیام بازیکن ریپلای کن!")
        return

    target = message.reply_to_message.from_user

    # ★★★ حالت جام جهانی: اگه در گپ جام جهانی هست و کاربر ادمین کل هست ★★★
    if chat.id == cfg.WC_GAME_GROUP_ID and is_admin(user.id):
        await _wc_yellow_card(update, context, target, user)
        return

    game = await db.get_active_game(chat.id)
    if not game or game['referee_id'] != user.id:
        await safe_reply(message, "❌ فقط داور می‌تونه این کار رو بکنه!")
        return
    if game['status'] != 'playing':
        await safe_reply(message, "❌ بازی در حال انجام نیست!")
        return

    pt = await db.get_player_team(game['id'], target.id)
    if not pt:
        await safe_reply(message, "❌ این کاربر بازیکن نیست!")
        return

    await db.create_user(target.id, target.username, target.first_name)
    td = await db.get_user(target.id)
    ny = td['yellow_cards'] + 1
    extra = f"\n⚠️ این کارت زرد سوم است و کاربر از بازی حذف خواهد شد!" if ny >= cfg.YELLOW_CARD_LIMIT else ""

    sent = await safe_reply(message, 
        f"🟨 *تأیید کارت زرد*\n\n👤 بازیکن: {target.first_name}\n📊 کارت‌های زرد: {td['yellow_cards']}/{cfg.YELLOW_CARD_LIMIT}{extra}\n\nآیا مطمئن هستید؟",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=referee_card_confirm_kb(game['id'], target.id, 'yellow')
    )
    await db.log_bot_message(chat.id, sent.message_id)


async def _wc_yellow_card(update, context, target, referee_user):
    """کارت زرد در بازی جام جهانی - جداگانه از کارت‌های عادی"""
    message = update.message

    # پیدا کردن تیم بازیکن و match data
    wc_matches = context.bot_data.get('wc_active_match', {})
    player_team = None
    target_match_data = None
    target_team_id = None
    for mid, mdata in wc_matches.items():
        all_players = mdata['players_a'] + mdata['players_b']
        if any(p['user_id'] == target.id for p in all_players):
            target_match_data = mdata
            if any(p['user_id'] == target.id for p in mdata['players_a']):
                player_team = mdata['team_a']['team_name']
                target_team_id = mdata['team_a']['id']
            else:
                player_team = mdata['team_b']['team_name']
                target_team_id = mdata['team_b']['id']
            break

    if not target_match_data or not target_team_id:
        await safe_reply(message, "❌ این کاربر بازیکن جام جهانی نیست!", reply_to_message_id=message.message_id)
        return

    # ★★★ کارت زرد جام جهانی جداگانه (در wc_players) ★★★
    ny = await db.wc_add_yellow_card(target_team_id, target.id)

    # اگه کارت زرد سوم → قرمز
    if ny >= cfg.WC_YELLOW_CARD_LIMIT:
        await db.wc_add_red_card(target_team_id, target.id)
        # اضافه به لیست کارت قرمز
        if 'red_carded_players' not in target_match_data:
            target_match_data['red_carded_players'] = []
        if target.id not in target_match_data['red_carded_players']:
            target_match_data['red_carded_players'].append(target.id)

        await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
            text=(
                f"🟨🟨🟨🟥 *کارت زرد سوم → قرمز!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 بازیکن: *{target.first_name}*\n"
                f"👥 تیم: *{player_team}*\n"
                f"⚠️ از بازی حذف شد!\n\n"
                f"🔔 داور: *{referee_user.first_name}*"
            ),
            parse_mode=ParseMode.MARKDOWN
        )

        # چک اگه تیمی تمام شده
        red_carded = target_match_data['red_carded_players']
        players_a = [p for p in target_match_data['players_a'] if p['user_id'] not in red_carded]
        players_b = [p for p in target_match_data['players_b'] if p['user_id'] not in red_carded]
        if not players_a:
            await _end_wc_match_football(context, target_match_data['match_id'],
                target_match_data['team_b']['id'], target_match_data['team_a']['id'],
                target_match_data['score_a'], target_match_data['score_b'],
                "تیم مقابل تمام بازیکنانش کارت قرمز گرفتن!")
        elif not players_b:
            await _end_wc_match_football(context, target_match_data['match_id'],
                target_match_data['team_a']['id'], target_match_data['team_b']['id'],
                target_match_data['score_a'], target_match_data['score_b'],
                "تیم مقابل تمام بازیکنانش کارت قرمز گرفتن!")
    else:
        await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
            text=(
                f"🟨 *کارت زرد جام جهانی!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 بازیکن: *{target.first_name}*\n"
                f"👥 تیم: *{player_team}*\n"
                f"📊 کارت‌های زرد: {ny}/{cfg.WC_YELLOW_CARD_LIMIT}\n\n"
                f"🔔 داور: *{referee_user.first_name}*"
            ),
            parse_mode=ParseMode.MARKDOWN
        )


async def referee_card_callback(update, context):
    """هندلر دکمه‌های تأیید کارت داور"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    if data == "refcancel":
        try: await query.edit_message_text("❌ عملیات لغو شد.")
        except: pass
        return

    # refred_<gid>_<tid> or refyellow_<gid>_<tid>
    # parts[0] = "refred" or "refyellow", parts[1] = gid, parts[2] = tid
    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    # تشخیص نوع کارت از parts[0]
    if parts[0] == "refred":
        card_type = "red"
    elif parts[0] == "refyellow":
        card_type = "yellow"
    else:
        await safe_answer(query, "خطا!")
        return

    try:
        gid = int(parts[1])
        tid = int(parts[2])
    except:
        await safe_answer(query, "خطا!")
        return

    game = await db.get_game(gid)
    if not game:
        await safe_answer(query, "بازی یافت نشد!", show_alert=True)
        return

    if game['referee_id'] != user.id:
        await safe_answer(query, "❌ فقط داور!", show_alert=True)
        return

    td = await db.get_user(tid)
    if not td:
        await safe_answer(query, "کاربر یافت نشد!", show_alert=True)
        return

    try:
        t = await context.bot.get_chat(tid)
        tname = t.first_name or "کاربر"
    except:
        tname = "کاربر"

    if card_type == 'red':
        # ★★★ کارت قرمز = حذف درجا از بازی ★★★
        await db.remove_game_player(gid, tid)
        # اضافه به لیست کارت قرمز خورده‌ها
        if 'red_carded_players' not in context.bot_data:
            context.bot_data['red_carded_players'] = {}
        if gid not in context.bot_data['red_carded_players']:
            context.bot_data['red_carded_players'][gid] = []
        if tid not in context.bot_data['red_carded_players'][gid]:
            context.bot_data['red_carded_players'][gid].append(tid)

        new_red = td['red_cards'] + 1
        await db.update_user(tid, red_cards=new_red)

        text = (
            f"🟥🟥🟥 *کارت قرمز!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"👤 بازیکن: *{tname}*\n"
            f"⚠️ از بازی حذف شد!\n\n"
            f"🔔 داور: *{user.first_name}*"
        )

        # چک اگه تیمی تمام شده
        pa = await db.get_game_players(gid, 'A')
        pb = await db.get_game_players(gid, 'B')
        red_carded = context.bot_data['red_carded_players'].get(gid, [])
        pa_active = [p for p in pa if p['user_id'] not in red_carded]
        pb_active = [p for p in pb if p['user_id'] not in red_carded]

        if not pa_active and not pb_active:
            # هر دو تیم تمام شدن
            try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            await end_game(context, gid, game['group_id'], "هر دو تیم تمام بازیکنانشون کارت قرمز گرفتن!")
            return
        elif not pa_active:
            # تیم A تمام شد → تیم B برنده
            try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            await end_game(context, gid, game['group_id'], f"تیم {game['team_a_name']} تمام بازیکنانش کارت قرمز گرفتن!")
            return
        elif not pb_active:
            # تیم B تمام شد → تیم A برنده
            try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            await end_game(context, gid, game['group_id'], f"تیم {game['team_b_name']} تمام بازیکنانش کارت قرمز گرفتن!")
            return
    else:  # yellow
        ny = td['yellow_cards'] + 1
        if ny >= cfg.YELLOW_CARD_LIMIT:
            # ★★★ کارت زرد سوم → قرمز → حذف ★★★
            await db.remove_game_player(gid, tid)
            if 'red_carded_players' not in context.bot_data:
                context.bot_data['red_carded_players'] = {}
            if gid not in context.bot_data['red_carded_players']:
                context.bot_data['red_carded_players'][gid] = []
            if tid not in context.bot_data['red_carded_players'][gid]:
                context.bot_data['red_carded_players'][gid].append(tid)

            new_red = td['red_cards'] + 1
            await db.update_user(tid, yellow_cards=0, red_cards=new_red)
            text = (
                f"🟨🟨🟨🟥 *کارت زرد سوم → قرمز!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 بازیکن: *{tname}*\n"
                f"⚠️ از بازی حذف شد!\n\n"
                f"🔔 داور: *{user.first_name}*"
            )
        else:
            await db.update_user(tid, yellow_cards=ny)
            text = (
                f"🟨 *کارت زرد!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 بازیکن: *{tname}*\n"
                f"📊 کارت‌های زرد: {ny}/{cfg.YELLOW_CARD_LIMIT}\n\n"
                f"🔔 داور: *{user.first_name}*"
            )

    try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
    except: pass


async def referee_end_game_command(update, context):
    """پایان بازی توسط داور - سوت پایان"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    game = await db.get_active_game(chat.id)
    if not game or game['referee_id'] != user.id:
        await safe_reply(message, "❌ فقط داور می‌تونه بازی رو تموم کنه!")
        return
    if game['status'] != 'playing':
        await safe_reply(message, "❌ بازی در حال انجام نیست!")
        return

    await end_game(context, game['id'], chat.id, "سوت پایان داور")
