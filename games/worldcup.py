# -*- coding: utf-8 -*-
"""
جام جهانی فوتبال v25
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio, random, time, logging
import config as cfg
import core.database as db
from core.helpers import send_typing, safe_answer, safe_send_message, safe_reply, is_admin, is_group_owner
from core.keyboards import btn, kb as make_kb

# state های ثبت‌نام تیم
WC_STATES = {}  # group_id -> {'state': ..., 'data': {}}


async def wc_command(update, context):
    """دستور جام جهانی - برای کاربران"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید...")
        return

    wc = await db.get_active_worldcup()
    if not wc:
        await safe_reply(message, 
            "🏆 *جام جهانی فعال نیست*\n\n⏳ منتظر باشید تا ادمین جام جهانی جدید بسازد!",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # اطلاعات جام جهانی
    if wc['status'] == 'announcement':
        remaining = wc['start_time'] - int(time.time())
        days = remaining // 86400
        hours = (remaining % 86400) // 3600
        mins = (remaining % 3600) // 60
        text = (
            f"🏆🏆 *جام جهانی فوتبال!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"⏳ شروع ثبت‌نام: {days} روز و {hours} ساعت و {mins} دقیقه دیگه!\n\n"
            f"👥 حداکثر {cfg.WC_MAX_TEAMS} تیم\n"
            f"🎮 {cfg.WC_MIN_PLAYERS}-{cfg.WC_MAX_PLAYERS} بازیکن هر تیم\n"
            f"🏆 حداقل سطح گپ: {cfg.WC_MIN_GROUP_LEVEL}\n"
            f"📅 {cfg.WC_DURATION_DAYS} روز مسابقه\n\n"
            f"🏟️ گپ جام جهانی:\n"
            f"📎 {cfg.WC_GAME_GROUP_LINK}\n\n"
            f"⏰ وقتی ثبت‌نام شروع شد، مالک یا ادمین گپ دستور `ثبت نام جام جهانی` رو بزنه!"
        )
    elif wc['status'] == 'registration':
        teams_count = await db.wc_count_teams(wc['id'])
        remaining = wc['registration_end'] - int(time.time())
        team = await db.wc_get_team_by_group(wc['id'], chat.id) if chat.type != "private" else None
        # ★★★ اگه مهلت ثبت‌نام تموم شده، پیام مناسب نشون بده (نه زمان منفی) ★★★
        # وضعیت به active توسط زمان‌بند خودکار تغییر می‌کنه - اینجا فقط پیام نشون می‌دیم
        if remaining <= 0:
            text = (
                f"🏆 *جام جهانی شروع شده!*\n\n"
                f"📝 مهلت ثبت‌نام به پایان رسید.\n"
                f"👥 تیم‌های ثبت شده: {teams_count}/{cfg.WC_MAX_TEAMS}\n\n"
                f"👇 برای مشاهده بازی‌ها برید در گپ زیر:\n"
                f"📎 {cfg.WC_GAME_GROUP_LINK}\n\n"
                f"⏳ در حال انتقال به مرحله بازی‌ها... (چند ثانیه صبر کنید و دوباره تلاش کنید)"
            )
        else:
            hours = remaining // 3600
            mins = (remaining % 3600) // 60
            text = (
                f"🏆 *جام جهانی - ثبت‌نام فعال!*\n\n"
                f"👥 تیم‌های ثبت شده: {teams_count}/{cfg.WC_MAX_TEAMS}\n"
                f"⏳ مهلت: {hours} ساعت و {mins} دقیقه\n"
                f"🏆 حداقل سطح گپ برای ثبت‌نام: {cfg.WC_MIN_GROUP_LEVEL}\n"
                f"🏟️ گپ جام جهانی:\n"
                f"📎 {cfg.WC_GAME_GROUP_LINK}\n\n"
            )
            if team:
                players = await db.wc_get_team_players(team['id'])
                text += f"✅ گپ شما ثبت شده!\n👥 نام تیم: {team['team_name']}\n🎮 بازیکنان: {len(players)} نفر"
                if team['confirmed']:
                    text += "\n✅ تأیید شده!"
                else:
                    text += "\n⏳ در انتظار تأیید..."
            else:
                text += "👇 مالک یا ادمین گپ برای ثبت‌نام، همین دستور رو در گپ بزنه!"
    elif wc['status'] == 'active':
        teams = await db.wc_get_confirmed_teams(wc['id'])
        matches = await db.wc_get_all_matches(wc['id'])
        text = (
            f"🏆🔴 *جام جهانی - در حال برگزاری!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📅 روز: {wc['current_day']}/{cfg.WC_DURATION_DAYS}\n"
            f"👥 تیم‌های باقی‌مانده: {len(teams)}\n\n"
        )
        if matches:
            text += "📊 *بازی‌ها:*\n"
            for m in matches:
                ta = await db.wc_get_team(m['team_a_id']) if m['team_a_id'] else None
                tb = await db.wc_get_team(m['team_b_id']) if m['team_b_id'] else None
                ta_name = ta['team_name'] if ta else "؟"
                tb_name = tb['team_name'] if tb else "؟"
                final_mark = " 🏆" if m.get('is_final') else ""
                if m['status'] == 'ended':
                    text += f"✅ روز {m['match_day']}{final_mark}: {ta_name} {m['score_a']}-{m['score_b']} {tb_name}\n"
                elif m['status'] == 'playing':
                    text += f"🔴 روز {m['match_day']}{final_mark}: {ta_name} vs {tb_name} (در حال بازی)\n"
                else:
                    # نمایش زمان بازی‌های scheduled
                    if m.get('match_time'):
                        from datetime import datetime
                        from zoneinfo import ZoneInfo
                        tz = ZoneInfo("Asia/Tehran")
                        mt = datetime.fromtimestamp(m['match_time'], tz)
                        time_str = mt.strftime("%H:%M")
                        text += f"⏳ روز {m['match_day']}{final_mark}: {ta_name} vs {tb_name} (ساعت {time_str})\n"
                    else:
                        text += f"⏳ روز {m['match_day']}{final_mark}: {ta_name} vs {tb_name}\n"
        text += f"\n🏟️ گپ جام جهانی:\n📎 {cfg.WC_GAME_GROUP_LINK}"
    else:
        text = "🏆 *جام جهانی فعال نیست*"

    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)


async def wc_stats_command(update, context):
    """دستور آمار جام جهانی"""
    message = update.message
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    wc = await db.get_active_worldcup()
    if not wc or wc['status'] != 'active':
        await safe_reply(message, "🏆 جام جهانی فعال نیست!", reply_to_message_id=message.message_id)
        return

    teams = await db.wc_get_confirmed_teams(wc['id'])
    top_scorers = await db.wc_get_top_scorers(wc['id'], 10)
    matches = await db.wc_get_all_matches(wc['id'])

    text = f"🏆 *آمار جام جهانی*\n\n📅 روز: {wc['current_day']}/{cfg.WC_DURATION_DAYS}\n👥 تیم‌ها: {len(teams)}\n\n"

    if top_scorers:
        text += "⚽ *برترین گل‌زن‌ها:*\n"
        medals = ["🥇", "🥈", "🥉"]
        for i, sc in enumerate(top_scorers):
            name = sc.get('custom_name') or sc.get('first_name') or "نامشخص"
            medal = medals[i] if i < 3 else f"{i+1}."
            text += f"{medal} {name} - ⚽ {sc['goals']} گل\n"

    ended_matches = [m for m in matches if m['status'] == 'ended']
    if ended_matches:
        text += f"\n📊 *بازی‌های انجام شده:* {len(ended_matches)}\n"

    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)


async def wc_live_command(update, context):
    """دستور لایو زنده جام جهانی"""
    message = update.message
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    wc = await db.get_active_worldcup()

    if not wc:
        await safe_reply(message, "🏆 جام جهانی فعال نیست!", reply_to_message_id=message.message_id)
        return

    link = cfg.WC_GAME_GROUP_LINK
    text = (
        f"🔴 *لایو جام جهانی!*\n\n"
        f"🏟️ گپ جام جهانی:\n"
        f"📎 {link}\n\n"
        f"👇 برای تماشای بازی‌ها و چت، به گپ جام جهانی بپیوندید!"
    )
    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)


# ============================================================
# ثبت‌نام تیم (مالک/ادمین گپ)
# ============================================================

async def wc_register_callback(update, context):
    """هندلر دکمه ثبت‌نام جام جهانی - فقط مالک/ادمین/سطح ۷+"""
    query = update.callback_query
    user = query.from_user
    chat_id = query.message.chat_id

    await safe_answer(query)

    wc = await db.get_active_worldcup()
    if not wc or wc['status'] != 'registration':
        await safe_answer(query, "❌ ثبت‌نام فعال نیست!", show_alert=True)
        return

    # ★★★ چک زمان ثبت‌نام - اگه تموم شده دیگه نباید ثبت‌نام کرد ★★★
    if wc['registration_end'] and int(time.time()) > wc['registration_end']:
        await safe_answer(query, f"❌ مهلت ثبت‌نام تموم شده!\n\n🏟️ گپ جام جهانی:\n📎 {cfg.WC_GAME_GROUP_LINK}", show_alert=True)
        return

    # فقط مالک/ادمین/سطح ۷+
    if not is_admin(user.id):
        group = await db.get_group(chat_id)
        if not group or group['owner_id'] != user.id:
            from core.helpers import check_user_level
            if not await check_user_level(user.id, 7):
                await safe_answer(query, "❌ فقط مالک، ادمین یا سطح ۷+!", show_alert=True)
                return

    # ★★★ چک سطح گپ - فقط گپ‌های سطح ۵+ می‌تونن ثبت‌نام کنن ★★★
    # اگه گپ در دیتابیس نیست، اول ایجادش کن (با اطلاعات مالک فعلی)
    group = await db.get_group(chat_id)
    if not group:
        # ایجاد گروه در دیتابیس
        try:
            chat_info = await context.bot.get_chat(chat_id)
            group = await db.create_group(chat_id, chat_info.title or "", user.id)
        except:
            group = await db.create_group(chat_id, "", user.id)
    group_level = group.get('group_level', 1) or 1
    if group_level < cfg.WC_MIN_GROUP_LEVEL and not is_admin(user.id):
        await safe_answer(
            query,
            f"❌ سطح گپ شما ({group_level}) کافی نیست!\n\n"
            f"🏆 برای ثبت‌نام در جام جهانی، گپ باید حداقل سطح {cfg.WC_MIN_GROUP_LEVEL} باشه!\n\n"
            f"💡 با امتیاز دادن بیشتر (سووووو) سطح گپ رو بالا ببرید!",
            show_alert=True
        )
        return

    # چک اگه قبلاً ثبت شده
    existing = await db.wc_get_team_by_group(wc['id'], chat_id)
    if existing:
        await safe_answer(query, "✅ گپ شما قبلاً ثبت شده!", show_alert=True)
        return

    # شروع ثبت‌نام - ذخیره state
    WC_STATES[chat_id] = {'state': 'team_name', 'wc_id': wc['id'], 'user_id': user.id}

    # ارسال پیام در گپ
    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                f"📝 *ثبت‌نام جام جهانی - مرحله ۱*\n\n"
                f"👤 {user.first_name} ثبت‌نام رو شروع کرد!\n\n"
                f"👥 نام تیم خود را بنویسید (۵-۳۰ کاراکتر):"
            ),
            parse_mode=ParseMode.MARKDOWN
        )
    except:
        pass


async def wc_register_command(update, context):
    """ثبت‌نام تیم در جام جهانی - فقط مالک/ادمین"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private":
        await safe_reply(message, "❌ این دستور فقط در گپ کار می‌کنه!", reply_to_message_id=message.message_id)
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
        await safe_reply(message, "❌ فقط مالک گپ یا ادمین کل!", reply_to_message_id=message.message_id)
        return

    wc = await db.get_active_worldcup()
    if not wc or wc['status'] != 'registration':
        await safe_reply(message, "❌ ثبت‌نام جام جهانی فعال نیست!", reply_to_message_id=message.message_id)
        return

    # ★★★ چک زمان ثبت‌نام - اگه تموم شده دیگه نباید ثبت‌نام کرد ★★★
    if wc['registration_end'] and int(time.time()) > wc['registration_end']:
        await safe_reply(
            message,
            f"❌ *مهلت ثبت‌نام تموم شده!*\n\n"
            f"🏆 *جام جهانی شروع شده!*\n\n"
            f"👇 برای مشاهده بازی‌ها برید در گپ زیر:\n"
            f"📎 {cfg.WC_GAME_GROUP_LINK}",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # ★★★ چک سطح گپ - فقط گپ‌های سطح ۵+ می‌تونن ثبت‌نام کنن ★★★
    # اگه گپ در دیتابیس نیست، اول ایجادش کن
    group = await db.get_group(chat.id)
    if not group:
        group = await db.create_group(chat.id, chat.title or "", user.id)
    group_level = group.get('group_level', 1) or 1
    if group_level < cfg.WC_MIN_GROUP_LEVEL and not is_admin(user.id):
        await safe_reply(
            message,
            f"❌ *سطح گپ شما کافی نیست!*\n\n"
            f"📊 سطح فعلی گپ: {group_level}\n"
            f"🏆 سطح مورد نیاز: {cfg.WC_MIN_GROUP_LEVEL}\n\n"
            f"💡 با امتیاز دادن بیشتر (سووووو) سطح گپ رو بالا ببرید!",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )
        return

    # چک اگه قبلاً ثبت شده
    existing = await db.wc_get_team_by_group(wc['id'], chat.id)
    if existing:
        players = await db.wc_get_team_players(existing['id'])
        status = "✅ تأیید شده" if existing['confirmed'] else "⏳ در انتظار تأیید"
        text = (
            f"✅ گپ شما قبلاً ثبت شده!\n\n"
            f"👥 نام تیم: {existing['team_name']}\n"
            f"🎮 بازیکنان: {len(players)} نفر\n"
            f"📊 وضعیت: {status}"
        )
        await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
        return

    # شروع ثبت‌نام - مرحله ۱: اسم تیم
    WC_STATES[chat.id] = {'state': 'team_name', 'wc_id': wc['id'], 'user_id': user.id}
    await safe_reply(message, 
        f"📝 *ثبت‌نام جام جهانی - مرحله ۱*\n\n"
        f"👥 نام تیم خود را بنویسید (۵-۳۰ کاراکتر):",
        parse_mode=ParseMode.MARKDOWN,
        reply_to_message_id=message.message_id
    )


async def handle_wc_registration(update, context):
    """هندلر پیام‌های ثبت‌نام جام جهانی"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if not message or not user or not chat:
        return

    if chat.type == "private":
        return

    state = WC_STATES.get(chat.id)
    if not state:
        return

    # فقط کسی که ثبت‌نام رو شروع کرده
    if user.id != state.get('user_id'):
        return

    text = (message.text or "").strip()
    if not text:
        return

    # ★★★ جلوگیری از اینکه دستورات به عنوان ورودی ثبت بشن ★★★
    # اگه متن یکی از دستورات معروف هست، return کن
    # نکته: «تغییر اسم تیم جام جهانی» و «حذف بازیکن» اینجا return نمی‌شن چون باید هندل بشن
    IGNORE_COMMANDS = [
        'ثبت نام در جام جهانی', 'ثبت نام جام جهانی',
        'جام جهانی', 'آمار جام جهانی', 'لایو زنده جام جهانی',
        'دستورات', 'کمک', 'فوتبالی',
        'سووووو', 'پروفایل فوتبالم', 'فروشگاه فوتبالی',
        'توپ بازی', 'توپ دزدی', 'بترک فوتبالی',
        'دوئل فوتبالی', 'چی فوتبالی', 'بسکتبال بازی',
        'جایزه روزانه', 'آمار پیشرفته فوتبالی',
        'برترین های فوتبالی', 'شروع بازی',
        'بازی رقابتی فوتبالی', 'سپرده گذاری فوتبالی',
    ]
    if text in IGNORE_COMMANDS:
        return
    # سووووو
    import re
    if re.match(r'^\s*سو{3,}\s*$', text):
        return
    # هدیه فوتبالی
    if text.startswith('هدیه فوتبالی'):
        return
    # اسم گذاری
    if text.startswith('اسم گذاری'):
        return
    # تغییر نام تیم (فوتبالی)
    if text.startswith('تغییر نام تیم') and not text.startswith('تغییر اسم تیم جام جهانی'):
        return
    # سپرده گذاری
    if text.startswith('سپرده گذاری'):
        return
    # قرعه کشی
    if text.startswith('قرعه کشی'):
        return

    wc_id = state['wc_id']

    # ★★★ تغییر اسم تیم (فقط قبل از تأیید) ★★★
    if text.startswith('تغییر اسم تیم جام جهانی'):
        if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
            await safe_reply(message, "❌ فقط مالک یا ادمین!", reply_to_message_id=message.message_id)
            return
        new_name = text.replace('تغییر اسم تیم جام جهانی', '').strip()
        if not new_name:
            # اگه فقط دستور زده، چک کن تیم ثبت شده یا نه
            wc = await db.get_active_worldcup()
            if wc:
                team = await db.wc_get_team_by_group(wc['id'], chat.id)
                if team and not team['confirmed']:
                    await safe_reply(message, 
                        f"📝 اسم فعلی: *{team['team_name']}*\n\nبرای تغییر:\n`تغییر اسم تیم جام جهانی اسم جدید`",
                        parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id
                    )
                    return
                elif team and team['confirmed']:
                    await safe_reply(message, "❌ تیم تأیید شده! نمی‌تونی تغییر بدی!", reply_to_message_id=message.message_id)
                    return
            await safe_reply(message, "❌ تیمی ثبت نشده!", reply_to_message_id=message.message_id)
            return
        if len(new_name) < 5 or len(new_name) > 30:
            await safe_reply(message, "❌ نام باید ۵-۳۰ کاراکتر باشد!", reply_to_message_id=message.message_id)
            return
        # اگه در مرحله ثبت‌نام هست (هنوز تأیید نکرده)
        if state['state'] == 'players':
            state['team_name'] = new_name
            await safe_reply(message, f"✅ اسم تیم تغییر کرد: *{new_name}*", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
            return
        # اگه تیم ثبت شده ولی تأیید نشده
        wc = await db.get_active_worldcup()
        if wc:
            team = await db.wc_get_team_by_group(wc['id'], chat.id)
            if team and not team['confirmed']:
                # آپدیت در دیتابیس
                db_conn = db.get_db()
                await db_conn.execute("UPDATE wc_teams SET team_name=? WHERE id=?", (new_name, team['id']))
                await db_conn.commit()
                await safe_reply(message, f"✅ اسم تیم تغییر کرد: *{new_name}*", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
                return
        await safe_reply(message, "❌ امکان تغییر نیست!", reply_to_message_id=message.message_id)
        return

    # ★★★ حذف بازیکن (فقط قبل از تأیید) ★★★
    if text.startswith('حذف بازیکن'):
        if not is_admin(user.id) and not await is_group_owner(user.id, chat.id):
            await safe_reply(message, "❌ فقط مالک یا ادمین!", reply_to_message_id=message.message_id)
            return
        target_id_str = text.replace('حذف بازیکن', '').strip().replace(" ", "").replace("-", "")
        try:
            target_id = int(target_id_str)
        except ValueError:
            await safe_reply(message, "❌ آیدی عددی معتبر بفرست!\nمثال: `حذف بازیکن 123456789`", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
            return

        # اگه در مرحله ثبت‌نام هست
        if state['state'] == 'players':
            if target_id in state['players']:
                state['players'].remove(target_id)
                await safe_reply(message, f"✅ بازیکن `{target_id}` حذف شد!\n📊 بازیکنان: {len(state['players'])}/{cfg.WC_MAX_PLAYERS}", parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
            else:
                await safe_reply(message, "❌ این بازیکن در لیست نیست!", reply_to_message_id=message.message_id)
            return
        await safe_reply(message, "❌ در این مرحله نمی‌تونی حذف کنی!", reply_to_message_id=message.message_id)
        return

    if state['state'] == 'team_name':
        # مرحله ۱: اسم تیم
        # ★★★ لغو ثبت نام ★★★
        if text == 'لغو ثبت نام':
            WC_STATES.pop(chat.id, None)
            await safe_reply(message, "❌ ثبت‌نام لغو شد!", reply_to_message_id=message.message_id)
            return

        if len(text) < 5 or len(text) > 30:
            await safe_reply(message, "❌ نام باید ۵-۳۰ کاراکتر باشد!", reply_to_message_id=message.message_id)
            return

        state['team_name'] = text
        state['state'] = 'players'
        state['players'] = []
        await safe_reply(message, 
            f"✅ نام تیم: *{text}*\n\n"
            f"📝 *مرحله ۲: ثبت بازیکنان*\n\n"
            f"👤 آیدی عددی بازیکنان را یکی یکی بفرستید (حداقل {cfg.WC_MIN_PLAYERS}، حداکثر {cfg.WC_MAX_PLAYERS} نفر)\n"
            f"💡 می‌تونی روی پیام بازیکن ریپلای کنی یا آیدی رو بنویسی\n"
            f"⚠️ ربات‌ها نمی‌تونن بازی کنن!\n\n"
            f"📊 بازیکنان ثبت شده: 0\n"
            f"✅ وقتی تمام شد، بنویسید: `تأیید`\n"
            f"❌ برای لغو: `لغو ثبت نام`",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )

    elif state['state'] == 'players':
        # مرحله ۲: بازیکنان

        # ★★★ لغو ثبت نام ★★★
        if text == 'لغو ثبت نام':
            WC_STATES.pop(chat.id, None)
            await safe_reply(message, "❌ ثبت‌نام لغو شد!", reply_to_message_id=message.message_id)
            return

        if text == 'تأیید':
            if len(state['players']) < cfg.WC_MIN_PLAYERS:
                await safe_reply(message, 
                    f"❌ حداقل {cfg.WC_MIN_PLAYERS} بازیکن لازم است!\n📊 شما: {len(state['players'])} نفر",
                    reply_to_message_id=message.message_id
                )
                return

            # ثبت نهایی
            team_id = await db.wc_register_team(wc_id, chat.id, state['team_name'])
            if not team_id:
                # قبلاً ثبت شده
                await safe_reply(message, "❌ این گپ قبلاً در جام جهانی ثبت‌نام کرده!", reply_to_message_id=message.message_id)
                WC_STATES.pop(chat.id, None)
                return
            for pid in state['players']:
                await db.wc_add_player(team_id, pid)

            players = state['players']
            text_result = (
                f"✅ *ثبت‌نام کامل شد!*\n\n"
                f"👥 تیم: *{state['team_name']}*\n"
                f"🎮 بازیکنان: {len(players)} نفر\n\n"
                f"📋 *لیست بازیکنان:*\n"
            )
            for i, pid in enumerate(players, 1):
                text_result += f"{i}. `{pid}`\n"
            text_result += f"\n⏳ منتظر تأیید ادمین کل..."

            await safe_reply(message, text_result, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)

            # اعلام به ادمین (با دکمه‌های تأیید/رد)
            try:
                # ساخت لیست بازیکنان برای نمایش به ادمین
                players_list = ""
                for i, pid in enumerate(players, 1):
                    players_list += f"{i}. `{pid}`\n"

                admin_kb = make_kb([[
                    btn(f"✅ تأیید تیم", f"wc_confirm_team_{team_id}", style="success"),
                    btn(f"❌ رد تیم", f"wc_reject_team_{team_id}", style="danger"),
                ]])
                await context.bot.send_message(
                    chat_id=cfg.ADMIN_ID,
                    text=(
                        f"🏆 *تیم جدید در جام جهانی!*\n\n"
                        f"👥 تیم: *{state['team_name']}*\n"
                        f"🆔 تیم: `{team_id}`\n"
                        f"🆔 گپ: `{chat.id}`\n"
                        f"📝 نام گپ: {chat.title}\n"
                        f"🎮 بازیکنان: {len(players)} نفر\n\n"
                        f"📋 *لیست بازیکنان:*\n"
                        f"{players_list}\n"
                        f"⏳ منتظر تصمیم شما..."
                    ),
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=admin_kb
                )
            except:
                pass

            WC_STATES.pop(chat.id, None)
            return

        # ★★★ دریافت آیدی بازیکن - فقط با ریپلای + «اضافه» یا آیدی عددی ★★★
        player_id = None

        # روش ۱: ریپلای روی پیام بازیکن + نوشتن «اضافه»
        if message.reply_to_message and text == 'اضافه':
            replied_user = message.reply_to_message.from_user
            if replied_user:
                player_id = replied_user.id
                if replied_user.is_bot:
                    await safe_reply(message, "❌ ربات‌ها نمی‌تونن بازی کنن!", reply_to_message_id=message.message_id)
                    return

        # روش ۲: آیدی عددی در متن
        if player_id is None:
            # حذف فاصله‌ها و کاراکترهای اضافی
            clean_text = text.replace(" ", "").replace("-", "").replace("_", "").replace("/", "").replace("\\", "")
            # فقط اگه تماماً عدد باشه
            if clean_text.isdigit():
                player_id = int(clean_text)
            else:
                # اگه ریپلای کرده ولی «اضافه» ننوشته
                if message.reply_to_message:
                    await safe_reply(message, 
                        "💡 برای اضافه کردن بازیکن:\nروی پیام بازیکن ریپلای کن و بنویس: `اضافه`\n\nیا آیدی عددی رو بنویس",
                        parse_mode=ParseMode.MARKDOWN,
                        reply_to_message_id=message.message_id
                    )
                else:
                    await safe_reply(message, 
                        "❌ آیدی عددی معتبر نیست!\n\n💡 برای اضافه کردن:\n۱. آیدی عددی بازیکن رو بنویس\n۲. یا روی پیام بازیکن ریپلای کن و بنویس `اضافه`",
                        parse_mode=ParseMode.MARKDOWN,
                        reply_to_message_id=message.message_id
                    )
                return

        if player_id in state['players']:
            await safe_reply(message, "❌ این بازیکن قبلاً اضافه شده!", reply_to_message_id=message.message_id)
            return

        if len(state['players']) >= cfg.WC_MAX_PLAYERS:
            await safe_reply(message, f"❌ حداکثر {cfg.WC_MAX_PLAYERS} بازیکن!", reply_to_message_id=message.message_id)
            return

        # ★★★ چک عضویت کاربر در گپ ★★★
        try:
            member = await context.bot.get_chat_member(chat_id=chat.id, user_id=player_id)
            if member.status in ['left', 'kicked']:
                await safe_reply(message, 
                    "❌ این کاربر عضو گپ نیست!\n💡 اول بفرستش تو گپ بعد اضافه کن!",
                    reply_to_message_id=message.message_id
                )
                return
        except Exception as e:
            await safe_reply(message, 
                f"❌ خطا در بررسی عضویت کاربر!\n📝 دلیل: {str(e)[:100]}",
                reply_to_message_id=message.message_id
            )
            return

        # چک ربات بودن (اگه از متن اومده)
        if not message.reply_to_message:
            try:
                user_info = await context.bot.get_chat(player_id)
                if user_info.is_bot:
                    await safe_reply(message, "❌ ربات‌ها نمی‌تونن بازی کنن!", reply_to_message_id=message.message_id)
                    return
            except Exception as e:
                await safe_reply(message, 
                    f"❌ کاربر یافت نشد!\n📝 دلیل: {str(e)[:100]}\n\n💡 مطمئن شو آیدی درست هست",
                    reply_to_message_id=message.message_id
                )
                return

        # گرفتن نام بازیکن
        try:
            player_user = await context.bot.get_chat(player_id)
            player_name = player_user.first_name or "بازیکن"
        except:
            player_name = "بازیکن"

        state['players'].append(player_id)
        await safe_reply(message, 
            f"✅ بازیکن اضافه شد!\n👤 {player_name} (`{player_id}`)\n📊 بازیکنان: {len(state['players'])}/{cfg.WC_MAX_PLAYERS}\n\n"
            f"✅ برای تأیید نهایی بنویس: `تأیید`\n❌ برای لغو بنویس: `لغو ثبت نام`",
            parse_mode=ParseMode.MARKDOWN,
            reply_to_message_id=message.message_id
        )


# ============================================================
# شروع جام جهانی - اعلام به همه گپ‌ها
# ============================================================

async def announce_worldcup(context, wc_id):
    """اعلام شروع جام جهانی به همه گپ‌ها"""
    wc = await db.get_worldcup(wc_id)
    if not wc:
        return

    remaining = wc['start_time'] - int(time.time())
    days = remaining // 86400
    hours = (remaining % 86400) // 3600
    mins = (remaining % 3600) // 60

    link = cfg.WC_GAME_GROUP_LINK

    text = (
        f"🏆🏆🏆 *جام جهانی فوتبال!*\n\n"
        f"⚽ بزرگترین رویداد فوتبالی شروع می‌شه!\n\n"
        f"⏳ شروع: {days} روز و {hours} ساعت و {mins} دقیقه دیگه!\n\n"
        f"👥 حداکثر {cfg.WC_MAX_TEAMS} تیم\n"
        f"🎮 {cfg.WC_MIN_PLAYERS}-{cfg.WC_MAX_PLAYERS} بازیکن هر تیم\n"
        f"📅 {cfg.WC_DURATION_DAYS} روز مسابقه\n"
        f"🏆 *شرط شرکت:* گپ سطح {cfg.WC_MIN_GROUP_LEVEL} به بالا\n\n"
        f"🏟️ گپ جام جهانی:\n"
        f"📎 {link}\n\n"
        f"👇 وقتی شروع شد، مالک یا ادمین گپ دستور `جام جهانی` رو بزنه!"
    )

    groups = await db.get_all_groups()
    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass


async def start_registration(context, wc_id):
    """شروع ثبت‌نام"""
    wc = await db.get_worldcup(wc_id)
    if not wc:
        return

    await db.update_worldcup(wc_id, status='registration')

    link = cfg.WC_GAME_GROUP_LINK

    # محاسبه زمان باقی‌مانده ثبت‌نام
    remaining = wc['registration_end'] - int(time.time())
    days = remaining // 86400
    hours = (remaining % 86400) // 3600
    mins = (remaining % 3600) // 60

    text = (
        f"🏆 *ثبت‌نام جام جهانی شروع شد!*\n\n"
        f"⏳ مهلت ثبت‌نام: {days} روز و {hours} ساعت و {mins} دقیقه\n\n"
        f"🏆 *شرط شرکت:* فقط گپ‌های سطح {cfg.WC_MIN_GROUP_LEVEL} به بالا!\n"
        f"👥 مالک یا ادمین گپ برای ثبت‌نام:\n"
        f"👇 روی دکمه زیر بزنید!\n\n"
        f"🏟️ گپ جام جهانی:\n"
        f"📎 {link}"
    )

    # دکمه ثبت‌نام
    register_kb = InlineKeyboardMarkup([[
        btn("📝 ثبت نام جام جهانی", "wc_register", style="success"),
    ]])

    groups = await db.get_all_groups()
    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=register_kb)
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass


async def start_worldcup(context, wc_id):
    """شروع جام جهانی"""
    wc = await db.get_worldcup(wc_id)
    if not wc:
        return

    # ★★★ اگه قبلاً شروع شده یا لغو شده، دیگه کاری نکن ★★★
    if wc['status'] in ('active', 'cancelled', 'ended'):
        return

    teams = await db.wc_get_confirmed_teams(wc['id'])
    if len(teams) < 2:
        # اگه کمتر از ۲ تیم، لغو
        await db.update_worldcup(wc_id, status='cancelled')
        groups = await db.get_all_groups()
        for g in groups:
            try:
                await context.bot.send_message(
                    chat_id=g['group_id'],
                    text=(
                        f"❌ *جام جهانی لغو شد!*\n\n"
                        f"📝 دلیل: تیم کافی ثبت‌نام نکرد\n"
                        f"👥 تیم‌های تأیید شده: {len(teams)} (حداقل ۲ تا لازم بود)"
                    ),
                    parse_mode=ParseMode.MARKDOWN
                )
                await asyncio.sleep(0.5)
            except:
                pass
        return

    await db.update_worldcup(wc_id, status='active', current_day=1)

    text = (
        f"🏆⚽ *جام جهانی شروع شد!*\n\n"
        f"👥 تیم‌های شرکت کننده: {len(teams)}\n\n"
        f"📋 *لیست تیم‌ها:*\n"
    )
    for i, t in enumerate(teams, 1):
        text += f"{i}. {t['team_name']}\n"

    text += (
        f"\n📅 روز اول: ادمین بازی‌ها رو مشخص می‌کنه!\n"
        f"⏰ هر شب ساعت ۱۰ شب!\n\n"
        f"🏟️ گپ جام جهانی:\n"
        f"📎 {cfg.WC_GAME_GROUP_LINK}"
    )

    # اعلام در همه گپ‌ها
    groups = await db.get_all_groups()
    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass

    # اعلام در گپ جام جهانی
    try:
        await context.bot.send_message(chat_id=cfg.WC_GAME_GROUP_ID, text=text, parse_mode=ParseMode.MARKDOWN)
    except:
        pass


# ============================================================
# بازی جام جهانی
# ============================================================

async def announce_wc_match(context, match_id):
    """اعلام ۱۵ دقیقه قبل از بازی"""
    match = await db.wc_get_match(match_id)
    if not match or match['status'] != 'scheduled':
        return

    wc = await db.get_worldcup(match['wc_id'])
    if not wc:
        return

    ta = await db.wc_get_team(match['team_a_id']) if match['team_a_id'] else None
    tb = await db.wc_get_team(match['team_b_id']) if match['team_b_id'] else None

    if not ta or not tb:
        return

    link = cfg.WC_GAME_GROUP_LINK

    final_text = " 🏆 فینال!" if match.get('is_final') else ""
    text = (
        f"🏆 *بازی جام جهانی!*\n\n"
        f"📅 روز {match['match_day']}{final_text}\n"
        f"⚽ {ta['team_name']} 🆚 {tb['team_name']}\n"
        f"⏰ شروع: ۱۰ شب!\n\n"
        f"👇 حتماً بیاید تماشا کنید!\n"
        f"📎 {link}"
    )

    # اعلام در همه گپ‌ها
    groups = await db.get_all_groups()
    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass


async def start_wc_match(context, match_id):
    """شروع بازی جام جهانی - با راند.groupduel style"""
    match = await db.wc_get_match(match_id)
    if not match or match['status'] != 'scheduled':
        return

    # ★★★ idempotent: اگه قبلاً شروع شده، خروج ★★★
    if 'wc_active_match' in context.bot_data and match_id in context.bot_data['wc_active_match']:
        return

    wc = await db.get_worldcup(match['wc_id'])
    if not wc:
        return

    ta = await db.wc_get_team(match['team_a_id'])
    tb = await db.wc_get_team(match['team_b_id'])

    if not ta or not tb:
        return

    await db.wc_update_match(match_id, status='playing', played_at=int(time.time()))

    # گرفتن بازیکنان
    players_a = await db.wc_get_team_players(ta['id'])
    players_b = await db.wc_get_team_players(tb['id'])

    if not players_a and not players_b:
        # هر دو تیم نیامدن - لغو
        await db.wc_update_match(match_id, status='ended', score_a=0, score_b=0, winner_id=0)
        await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
            text=f"❌ *بازی لغو شد!*\n\n👥 هر دو تیم حضور نداشتند!",
            parse_mode=ParseMode.MARKDOWN)
        return

    if not players_a:
        # تیم A نیامد - تیم B برنده
        await _end_wc_match(context, match_id, tb['id'], ta['id'], 0, 0, "تیم مقابل حضور نداشت!")
        return

    if not players_b:
        await _end_wc_match(context, match_id, ta['id'], tb['id'], 0, 0, "تیم مقابل حضور نداشت!")
        return

    # پیام آمادگی در گپ جام جهانی
    final_text = " 🏆 فینال!" if match.get('is_final') else ""
    text = (
        f"🏟️🏆 *بازی جام جهانی شروع می‌شه!{final_text}*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"⚽ {ta['team_name']} 🆚 {tb['team_name']}\n"
        f"📅 روز {match['match_day']}\n"
        f"🔔 داور: ادمین کل (شما)\n\n"
        f"🎮 *بازیکنان تیم {ta['team_name']}:*\n"
    )
    for p in players_a:
        try:
            u = await context.bot.get_chat(p['user_id'])
            text += f"• {u.first_name}\n"
        except:
            text += f"• `{p['user_id']}`\n"

    text += f"\n🎮 *بازیکنان تیم {tb['team_name']}:*\n"
    for p in players_b:
        try:
            u = await context.bot.get_chat(p['user_id'])
            text += f"• {u.first_name}\n"
        except:
            text += f"• `{p['user_id']}`\n"

    text += (
        f"\n⏱️ {cfg.WC_PREP_TIME_SEC_SHORT} ثانیه آمادگی...\n"
        f"⏰ هر نوبت: {cfg.WC_TURN_TIMEOUT_SEC} ثانیه\n"
        f"😴 استراحت بین نوبت: {cfg.WC_TURN_REST_SEC} ثانیه\n"
        f"⏳ مدت کل بازی: {cfg.WC_DURATION_SEC // 60} دقیقه\n\n"
        f"🔔 *قوانین:*\n"
        f"• داور (ادمین) می‌تونه کارت قرمز/زرد بده\n"
        f"• کارت قرمز = حذف درجا از بازی\n"
        f"• اگه ۱ نفر بمونه و کارت قرمز بخوره، بازی تموم می‌شه"
    )

    await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=text, parse_mode=ParseMode.MARKDOWN)

    # ذخیره در bot_data - فقط یک بار
    if 'wc_active_match' not in context.bot_data:
        context.bot_data['wc_active_match'] = {}
    context.bot_data['wc_active_match'][match_id] = {
        'team_a': ta,
        'team_b': tb,
        'players_a': players_a,
        'players_b': players_b,
        'score_a': 0,
        'score_b': 0,
        'current_team': 'A',
        'current_player_id': random.choice(players_a)['user_id'],
        'match_id': match_id,
        'is_penalty': False,
        'penalty_score_a': 0,
        'penalty_score_b': 0,
        'started_at': int(time.time()),
        'active_message_id': None,
        'red_carded_players': [],  # بازیکنانی که کارت قرمز گرفتن
    }

    # ★★★ زمان آمادگی کوتاه (۲۰ ثانیه مثل groupduel) ★★★
    await asyncio.sleep(cfg.WC_PREP_TIME_SEC_SHORT)
    # ★★★ حلقه بازی رو به عنوان task اجرا کن تا بقیه هندلرها بلاک نشن ★★★
    asyncio.create_task(_wc_turn(context, match_id))


async def _wc_turn(context, match_id):
    """★★★ حلقه اصلی بازی جام جهانی - هر نوبت ۲۰ ثانیه + ۵ ثانیه استراحت ★★★"""
    while True:
        match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
        if not match_data:
            return

        match = await db.wc_get_match(match_id)
        if not match or match['status'] != 'playing':
            return

        elapsed = int(time.time()) - match_data['started_at']
        if elapsed >= cfg.WC_DURATION_SEC:
            await _check_wc_match_end(context, match_id)
            return

        current_team = match_data['current_team']
        players = match_data['players_a'] if current_team == 'A' else match_data['players_b']

        red_carded = match_data.get('red_carded_players', [])
        players = [p for p in players if p['user_id'] not in red_carded]

        if not players:
            other_team = 'B' if current_team == 'A' else 'A'
            winner_id = match_data['team_a']['id'] if other_team == 'A' else match_data['team_b']['id']
            loser_id = match_data['team_b']['id'] if other_team == 'A' else match_data['team_a']['id']
            await _end_wc_match(context, match_id, winner_id, loser_id,
                               match_data['score_a'], match_data['score_b'],
                               "همه بازیکنان تیم کارت قرمز گرفتن!")
            return

        current_player_id = match_data['current_player_id']
        if current_player_id in red_carded or current_player_id not in [p['user_id'] for p in players]:
            current_player_id = random.choice(players)['user_id']
            match_data['current_player_id'] = current_player_id

        try:
            u = await context.bot.get_chat(current_player_id)
            player_name = u.first_name or "بازیکن"
        except:
            player_name = "بازیکن"

        team_name = match_data['team_a']['team_name'] if current_team == 'A' else match_data['team_b']['team_name']
        score_a = match_data['score_a']
        score_b = match_data['score_b']

        # دکمه‌ها
        extra = []
        if random.random() < 0.15:
            extra.append(btn(f"{cfg.BALL_TYPES[1]['emoji']} گل!", f"wcm_goal_{match_id}", style="success"))

        row = [
            btn("⚡ شوت", f"wcm_shoot_{match_id}", style="primary"),
            btn("➡️ پاس", f"wcm_pass_{match_id}", style="primary"),
        ]
        if extra:
            row.extend(extra)
        active_kb = make_kb([row])

        remaining = max(0, cfg.WC_DURATION_SEC - elapsed)
        rem_min = remaining // 60
        rem_sec = remaining % 60

        text = (
            f"🏟️ *نوبت بازی!*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"📊 {match_data['team_a']['team_name']} {score_a} - {score_b} {match_data['team_b']['team_name']}\n"
            f"⏳ زمان بازی: {rem_min}:{rem_sec:02d}\n\n"
            f"👥 تیم *{team_name}* توپ رو داره!\n"
            f"👤 *{player_name}* شوت کن یا پاس بده!\n"
            f"⏱️ مهلت: {cfg.WC_TURN_TIMEOUT_SEC} ثانیه"
        )

        sent = await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=text, parse_mode=ParseMode.MARKDOWN, reply_markup=active_kb)
        if sent:
            match_data['active_message_id'] = sent.message_id
        else:
            match_data['active_message_id'] = None

        # ★★★ ریست اکشن ★★★
        match_data['action_taken'] = False
        match_data['action_type'] = None

        # ★★★ صبر ۲۰ ثانیه ★★★
        await asyncio.sleep(cfg.WC_TURN_TIMEOUT_SEC)

        match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
        if not match_data:
            return

        match = await db.wc_get_match(match_id)
        if not match or match['status'] != 'playing':
            return

        # بستن دکمه‌ها
        if match_data.get('active_message_id'):
            try:
                await context.bot.edit_message_reply_markup(chat_id=cfg.WC_GAME_GROUP_ID, message_id=match_data['active_message_id'], reply_markup=None)
            except:
                pass

        # اگه اکشنی ثبت نشده، پیام timeout
        if not match_data.get('action_taken'):
            try:
                u2 = await context.bot.get_chat(current_player_id)
                name = u2.first_name or "کاربر"
            except:
                name = "کاربر"
            await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=f"⏱️ *{name}* توپ رو شوت نکرد یا پاس نداد!", parse_mode=ParseMode.MARKDOWN)

        # ★★★ صبر ۵ ثانیه استراحت ★★★
        await asyncio.sleep(cfg.WC_TURN_REST_SEC)

        match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
        if not match_data:
            return

        match = await db.wc_get_match(match_id)
        if not match or match['status'] != 'playing':
            return

        elapsed = int(time.time()) - match_data['started_at']
        if elapsed >= cfg.WC_DURATION_SEC:
            await _check_wc_match_end(context, match_id)
            return

        # ★★★ ۸۵٪ به تیم مقابل، ۱۵٪ به تیم خودش ★★★
        if random.random() < 0.15:
            pass
        else:
            match_data['current_team'] = 'B' if match_data['current_team'] == 'A' else 'A'

        current_team = match_data['current_team']
        players = match_data['players_a'] if current_team == 'A' else match_data['players_b']
        red_carded = match_data.get('red_carded_players', [])
        players = [p for p in players if p['user_id'] not in red_carded]
        if players:
            match_data['current_player_id'] = random.choice(players)['user_id']
        # ادامه حلقه → نوبت بعدی


async def wc_action_callback(update, context):
    """★★★ هندلر اکشن‌های بازی جام جهانی - فقط ثبت می‌کنه، نوبت عوض نمی‌کنه ★★★"""
    query = update.callback_query
    user = query.from_user
    data = query.data

    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!")
        return

    action = parts[1]
    match_id = int(parts[2])

    match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
    if not match_data:
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    match = await db.wc_get_match(match_id)
    if not match or match['status'] != 'playing':
        await safe_answer(query, "❌ بازی تموم شده!", show_alert=True)
        return

    red_carded = match_data.get('red_carded_players', [])
    if user.id in red_carded:
        await safe_answer(query, "🟥 تو کارت قرمز گرفتی! حذف شدی!", show_alert=True)
        return

    if match_data['current_player_id'] != user.id:
        await safe_answer(query, "🟨 نوبت تو نیست!", show_alert=True)
        return

    # ★★★ چک اگه قبلاً اکشن زده ★★★
    if match_data.get('action_taken'):
        await safe_answer(query, "قبلاً اکشن زدی!", show_alert=True)
        return

    match_data['action_taken'] = True
    match_data['action_type'] = action

    await safe_answer(query)

    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except:
        pass

    # ★★★ پردازش اکشن و نمایش فوری ★★★
    if action == 'shoot':
        if random.random() < 0.15:
            if random.random() < cfg.GOAL_SUCCESS_RATE:
                if match_data['current_team'] == 'A':
                    match_data['score_a'] += 1
                else:
                    match_data['score_b'] += 1
                players = match_data['players_a'] if match_data['current_team'] == 'A' else match_data['players_b']
                for p in players:
                    if p['user_id'] == user.id:
                        await db.wc_add_player_goal(p['id'])
                        break
                sa = match_data['score_a']
                sb = match_data['score_b']
                await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
                    text=f"⚡⚽ *شوت و گووللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 {match_data['team_a']['team_name']} {sa} - {sb} {match_data['team_b']['team_name']}",
                    parse_mode=ParseMode.MARKDOWN)
            else:
                await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
                    text=f"⚡ *{user.first_name}* شوت زد ولی توپ رو نداد!",
                    parse_mode=ParseMode.MARKDOWN)
        else:
            await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
                text=f"⚡ *{user.first_name}* شوت زد!",
                parse_mode=ParseMode.MARKDOWN)

    elif action == 'pass':
        await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
            text=f"➡️ *{user.first_name}* پاس داد!",
            parse_mode=ParseMode.MARKDOWN)

    elif action == 'goal':
        if random.random() < cfg.GOAL_SUCCESS_RATE:
            if match_data['current_team'] == 'A':
                match_data['score_a'] += 1
                sa = match_data['score_a']
                sb = match_data['score_b']
            else:
                match_data['score_b'] += 1
                sa = match_data['score_a']
                sb = match_data['score_b']

            players = match_data['players_a'] if match_data['current_team'] == 'A' else match_data['players_b']
            for p in players:
                if p['user_id'] == user.id:
                    await db.wc_add_player_goal(p['id'])
                    break

            goal_msgs = [
                f"⚽⚽⚽ *گللللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 {match_data['team_a']['team_name']} {sa} - {sb} {match_data['team_b']['team_name']}",
                f"⚽ *سووووو!*\n\n🎉 *{user.first_name}* گل زد!\n📊 {match_data['team_a']['team_name']} {sa} - {sb} {match_data['team_b']['team_name']}",
                f"⚽ *گوولللل!*\n\n🎉 *{user.first_name}* گل زد!\n📊 {match_data['team_a']['team_name']} {sa} - {sb} {match_data['team_b']['team_name']}",
            ]
            await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=random.choice(goal_msgs), parse_mode=ParseMode.MARKDOWN)
        else:
            await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=f"😅 *{user.first_name}* گل نزد!", parse_mode=ParseMode.MARKDOWN)

    # ★★★ نوبت عوض نمی‌شه - حلقه اصلی ۲۰ ثانیه صبر می‌کنه ★★★


async def _check_wc_match_end(context, match_id):
    """چک پایان بازی - اگه مساوی شد، هر دو تیم حذف می‌شن (بدون پنالتی)"""
    match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
    if not match_data:
        return

    sa = match_data['score_a']
    sb = match_data['score_b']

    if sa > sb:
        winner_id = match_data['team_a']['id']
        loser_id = match_data['team_b']['id']
        await _end_wc_match(context, match_id, winner_id, loser_id, sa, sb, "برد در زمان قانونی!")
    elif sb > sa:
        winner_id = match_data['team_b']['id']
        loser_id = match_data['team_a']['id']
        await _end_wc_match(context, match_id, winner_id, loser_id, sa, sb, "برد در زمان قانونی!")
    else:
        # ★★★ مساوی → هر دو تیم حذف می‌شن (بدون پنالتی، بدون حلقه بی‌نهایت) ★★★
        await safe_send_message(context, cfg.WC_GAME_GROUP_ID,
            text=(
                f"🤝 *بازی مساوی شد!*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"📊 {match_data['team_a']['team_name']} {sa} - {sb} {match_data['team_b']['team_name']}\n\n"
                f"💔 هر دو تیم حذف می‌شن!"
            ),
            parse_mode=ParseMode.MARKDOWN
        )
        # هر دو تیم حذف می‌شن - برنده نداره (winner_id=0)
        await _end_wc_match(context, match_id, 0, 0, sa, sb, "بازی مساوی شد - هر دو تیم حذف شدند")


async def _end_wc_match(context, match_id, winner_id, loser_id, score_a, score_b, reason):
    """پایان بازی جام جهانی"""
    match_data = context.bot_data.get('wc_active_match', {}).get(match_id)
    if not match_data:
        return

    match = await db.wc_get_match(match_id)
    if not match:
        return

    # ثبت نتیجه
    await db.wc_update_match(match_id, status='ended', score_a=score_a, score_b=score_b, winner_id=winner_id)

    # ★★★ ریست کارت‌های زرد و قرمز هر دو تیم (بعد از پایان بازی) ★★★
    try:
        await db.wc_reset_cards(match_data['team_a']['id'])
        await db.wc_reset_cards(match_data['team_b']['id'])
    except:
        pass

    final_text = " 🏆 فینال!" if match.get('is_final') else ""

    # ★★★ حالت مساوی: هر دو تیم حذف می‌شن ★★★
    if winner_id == 0 and loser_id == 0:
        # هر دو تیم حذف
        await db.wc_eliminate_team(match_data['team_a']['id'])
        await db.wc_eliminate_team(match_data['team_b']['id'])

        text = (
            f"🏁 *پایان بازی جام جهانی!{final_text}*\n\n"
            f"📊 {match_data['team_a']['team_name']} {score_a} - {score_b} {match_data['team_b']['team_name']}\n\n"
            f"🤝 بازی مساوی شد!\n"
            f"💔 هر دو تیم حذف شدند!\n"
            f"📝 دلیل: {reason}\n"
        )
    else:
        # حالت عادی - یک برنده و یک بازنده
        await db.wc_eliminate_team(loser_id)

        winner = await db.wc_get_team(winner_id)
        loser = await db.wc_get_team(loser_id)

        text = (
            f"🏁 *پایان بازی جام جهانی!{final_text}*\n\n"
            f"📊 {match_data['team_a']['team_name']} {score_a} - {score_b} {match_data['team_b']['team_name']}\n\n"
            f"🏆 برنده: *{winner['team_name']}*\n"
            f"💔 حذف شده: *{loser['team_name']}*\n"
            f"📝 دلیل: {reason}\n\n"
        )

    # پاداش - فقط اگه برنده وجود داره (نه مساوی)
    if winner_id != 0:
        winner_players = match_data['players_a'] if winner_id == match_data['team_a']['id'] else match_data['players_b']
        loser_players = match_data['players_b'] if winner_id == match_data['team_a']['id'] else match_data['players_a']

        is_final = match.get('is_final', 0)

        # ★★★ جوایز ★★★
        if is_final:
            # جوایز فینال
            win_gold = cfg.WC_FINAL_WIN_GOLD
            win_pts = cfg.WC_FINAL_WIN_POINTS
            lose_gold = cfg.WC_FINAL_LOSE_GOLD
            lose_pts = cfg.WC_FINAL_LOSE_POINTS
            text += "🏆 *جوایز فینال:*\n"
        else:
            # جوایز شب عادی
            win_gold = cfg.WC_WIN_GOLD
            win_pts = cfg.WC_WIN_POINTS
            lose_gold = cfg.WC_LOSE_GOLD
            lose_pts = 0
            text += "🎁 *پاداش:*\n"

        for p in winner_players:
            await db.add_points(p['user_id'], win_pts, win_gold)
            # در فینال: توپ جادویی
            if is_final:
                if p.get('ball_type', 0) == 0:
                    await db.update_user(p['user_id'], ball_type=4, ball_durability=80)
            text += f"• +{win_gold} دلار +{win_pts} امتیاز\n"
        if is_final:
            text += "⚽ +1 توپ جادویی برای هر بازیکن برنده!\n"

        for p in loser_players:
            await db.add_points(p['user_id'], lose_pts, lose_gold)
            # در فینال: توپ ساده
            if is_final:
                if p.get('ball_type', 0) == 0:
                    await db.update_user(p['user_id'], ball_type=1, ball_durability=15)

        text += f"\n💔 تیم بازنده: +{lose_gold} دلار"
        if lose_pts > 0:
            text += f" +{lose_pts} امتیاز"
        if is_final:
            text += " +1 توپ ساده"
        text += " هر بازیکن"

    # اعلام در گپ جام جهانی
    await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text=text, parse_mode=ParseMode.MARKDOWN)

    # اعلام در همه گپ‌ها
    groups = await db.get_all_groups()
    for g in groups:
        try:
            await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN)
            await asyncio.sleep(0.5)
        except:
            pass

    # اگه فینال بود و برنده داریم → مراسم اختتامیه
    if match.get('is_final') and winner_id != 0:
        winner = await db.wc_get_team(winner_id)
        if winner:
            await _wc_closing_ceremony(context, match['wc_id'], winner)
    else:
        # به‌روزرسانی روز
        wc = await db.get_worldcup(match['wc_id'])
        next_day = wc['current_day'] + 1
        await db.update_worldcup(match['wc_id'], current_day=next_day)

        # اگه ۲ تیم مونده → فینال
        remaining = await db.wc_get_confirmed_teams(match['wc_id'])
        if len(remaining) == 2:
            await safe_send_message(context, cfg.WC_GAME_GROUP_ID, text="🏆 *فینال!*", parse_mode=ParseMode.MARKDOWN)

    # پاکسازی
    context.bot_data.get('wc_active_match', {}).pop(match_id, None)


async def _wc_closing_ceremony(context, wc_id, champion):
    """مراسم اختتامیه"""
    await db.update_worldcup(wc_id, status='ended', winner_group_id=champion['group_id'], champion_name=champion['team_name'])

    top_scorers = await db.wc_get_top_scorers(wc_id, 5)

    text = (
        f"🏆🏆🏆 *مراسم اختتامیه جام جهانی!*\n\n"
        f"👑 *پادشاه فوتبال: {champion['team_name']}*\n\n"
        f"🎉 تبریک به قهرمان!\n\n"
    )

    if top_scorers:
        text += "⚽ *برترین گل‌زن‌ها:*\n"
        medals = ["🥇", "🥈", "🥉"]
        for i, sc in enumerate(top_scorers):
            name = sc.get('custom_name') or sc.get('first_name') or "نامشخص"
            medal = medals[i] if i < 3 else f"{i+1}."
            text += f"{medal} {name} - ⚽ {sc['goals']} گل\n"

    text += f"\n📅 تا جام بعدی ({cfg.WC_INTERVAL_MONTHS} ماه دیگر)..."

    # اعلام در همه گپ‌ها
    groups = await db.get_all_groups()
    for g in groups:
        try:
            sent = await context.bot.send_message(chat_id=g['group_id'], text=text, parse_mode=ParseMode.MARKDOWN)
            await db.log_bot_message(g['group_id'], sent.message_id)
            await asyncio.sleep(0.5)
        except:
            pass

    # اعلام در گپ جام جهانی
    try:
        await context.bot.send_message(chat_id=cfg.WC_GAME_GROUP_ID, text=text, parse_mode=ParseMode.MARKDOWN)
    except:
        pass
