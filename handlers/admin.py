# -*- coding: utf-8 -*-
"""
پنل ادمین کل v7 - با Global State Dictionary
★★★ 100% مطمئن - بدون ConversationHandler ★★★
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ApplicationHandlerStop
from telegram.constants import ParseMode
import asyncio, time, random
import config as cfg
import core.database as db
from core.helpers import is_admin, send_typing, format_remaining_time, safe_answer, safe_send_message, safe_reply, safe_edit
from core.keyboards import (
    admin_main_kb, admin_users_kb, admin_teams_kb, admin_leaderboard_kb,
    admin_penalties_kb, admin_broadcast_kb,
    admin_stats_kb, back_only_kb, cancel_kb, leaderboard_pagination_kb,
    admin_user_edit_kb, broadcast_confirm_kb, confirm_kb, admin_worldcup_kb,
    btn, kb as make_kb,
    STYLE_PRIMARY, STYLE_SUCCESS, STYLE_DANGER,
)

# ============================================================
# ★★★ Global State Dictionary ★★★
# به جای ConversationHandler از یک دیکشنری سراسری استفاده می‌کنیم
# که 100% مطمئن هست و هیچ مشکلی با PTB نداره
# ============================================================

_pending_admin = {}  # admin_id -> {'state': ..., 'action': ..., 'data': {}}


def _set_state(admin_id, state, action=None, data=None):
    """تنظیم state ادمین"""
    _pending_admin[admin_id] = {
        'state': state,
        'action': action,
        'data': data or {}
    }


def _get_state(admin_id):
    """گرفتن state ادمین"""
    return _pending_admin.get(admin_id)


def _clear_state(admin_id):
    """پاک کردن state ادمین"""
    _pending_admin.pop(admin_id, None)


def check_admin(user_id):
    return user_id == cfg.ADMIN_ID


# Note: safe_edit, safe_answer, safe_reply are imported from core.helpers
# These wrappers handle Timed out / Message is not modified gracefully with retries


# ============================================================
# ★★★ هندلر پیام ادمین ★★★
# این تابع در group=-1 ثبت میشه و همه پیام‌های متنی ادمین رو می‌گیره
# ============================================================

async def admin_message(update, context):
    """هندلر پیام‌های متنی ادمین - بر اساس state فعال"""
    user = update.effective_user
    if not user or not check_admin(user.id):
        return  # ادمین نیست

    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()

    # لغو
    if text == "لغو" or text == "/cancel":
        _clear_state(user.id)
        await safe_reply(update.message, "❌ عملیات لغو شد.", reply_markup=admin_main_kb())
        raise ApplicationHandlerStop

    # ★★★ دستور سریع: تعیین بازی امشب جام جهانی ★★★
    # ادمین می‌تونه مستقیم تایپ کنه تا اگه دکمه کار نکرد از دستور هم بتونه استفاده کنه
    if text == "بازی امشب جام جهانی":
        # ★★★ پاک کردن state قبلی (اگه از نسخه قدیمی باقی مونده) ★★★
        _clear_state(user.id)
        wc = await db.get_active_worldcup()
        if not wc:
            await safe_reply(update.message, "❌ جام جهانی فعالی نیست!", reply_markup=cancel_kb())
            raise ApplicationHandlerStop
        if wc['status'] != 'active':
            await safe_reply(update.message, f"❌ جام جهانی در حالت '{wc['status']}' است! باید فعال باشه.", reply_markup=cancel_kb())
            raise ApplicationHandlerStop
        # ★★★ نمایش لیست تیم‌های تأیید شده به صورت دکمه ★★★
        await _show_wc_match_team_select(update.message, wc, 'a')
        raise ApplicationHandlerStop

    state_info = _get_state(user.id)
    if not state_info:
        return  # state فعالی نیست، بذار بقیه هندلرها اجرا بشن

    state = state_info['state']
    action = state_info['action']
    sdata = state_info['data']

    await send_typing(context, update.effective_chat.id)

    # ===== مسیریابی بر اساس state =====
    if state == 'wait_user_id':
        await _handle_user_id(update, context, text, action)
    elif state == 'wait_points':
        await _handle_points(update, context, text, action, sdata)
    elif state == 'wait_gold':
        await _handle_gold(update, context, text, sdata)
    elif state == 'wait_level':
        await _handle_level(update, context, text, sdata)
    elif state == 'wait_goals':
        await _handle_goals(update, context, text, sdata)
    elif state == 'wait_block_reason':
        await _handle_block_reason(update, context, text, sdata)
    elif state == 'wait_ban_days':
        await _handle_ban_days(update, context, text, sdata)
    elif state == 'wait_team_group':
        await _handle_team_group(update, context, text, action)
    elif state == 'wait_team_name':
        await _handle_team_name(update, context, text, sdata)
    elif state == 'wait_team_level':
        await _handle_team_level(update, context, text, sdata)
    elif state == 'wait_game_group':
        await _handle_game_group(update, context, text, action)
    elif state == 'wait_broadcast':
        await _handle_broadcast(update, context, text, action)
    elif state == 'wait_wc_days':
        # ★★★ ساخت جام جهانی ★★★
        import re
        text = text.strip()
        days = 0
        hours = 0
        match_d = re.search(r'(\d+)\s*روز', text)
        match_h = re.search(r'(\d+)\s*ساعت', text)
        if match_d:
            days = int(match_d.group(1))
        if match_h:
            hours = int(match_h.group(1))
        if days == 0 and hours == 0:
            await safe_reply(update.message, "❌ فرمت اشتباه!\nمثال: `1 روز 3 ساعت`", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
            raise ApplicationHandlerStop

        # ★★★ زمان ورودی = مدت ثبت‌نام، بعدش جام شروع می‌شه ★★★
        now = int(time.time())
        registration_end = now + days * 86400 + hours * 3600
        start_time = registration_end  # شروع جام بعد از ثبت‌نام

        wc_id = await db.create_worldcup(start_time, registration_end)
        _clear_state(update.effective_user.id)

        await safe_reply(update.message, 
            f"✅ *جام جهانی ساخته شد!*\n\n"
            f"📝 مهلت ثبت‌نام: {days} روز و {hours} ساعت\n"
            f"🏆 شروع جام: بعد از اتمام ثبت‌نام\n\n"
            f"📢 به همه گپ‌ها اعلام شد!",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=back_only_kb("admin_worldcup")
        )

        # اعلام به همه گپ‌ها
        from games.worldcup import announce_worldcup, start_registration, start_worldcup
        asyncio.create_task(announce_worldcup(context, wc_id))
        # زمان‌بند: اعلام → شروع ثبت‌نام → شروع جام
        asyncio.create_task(_delayed_wc_start(context, wc_id, start_time, registration_end))
    elif state == 'wait_wc_match_team_a':
        # ★★★ حالت قدیمی - حالا به جای تایپ آیدی، دکمه نشون می‌دیم ★★★
        _clear_state(update.effective_user.id)
        wc = await db.get_active_worldcup()
        if not wc or wc['status'] != 'active':
            await safe_reply(update.message, "❌ جام جهانی فعال نیست!", reply_markup=cancel_kb())
            raise ApplicationHandlerStop
        await safe_reply(update.message,
            "💡 *راهنما:* دیگر نیازی به تایپ آیدی نیست!\n\n👇 تیم‌ها را از دکمه‌های زیر انتخاب کنید:",
            parse_mode=ParseMode.MARKDOWN
        )
        await _show_wc_match_team_select(update.message, wc, 'a')
        raise ApplicationHandlerStop
    elif state == 'wait_wc_match_team_b':
        # ★★★ حالت قدیمی - حالا به جای تایپ آیدی، دکمه نشون می‌دیم ★★★
        team_a_id = sdata.get('team_a_id')
        _clear_state(update.effective_user.id)
        wc = await db.get_active_worldcup()
        if not wc or wc['status'] != 'active':
            await safe_reply(update.message, "❌ جام جهانی فعال نیست!", reply_markup=cancel_kb())
            raise ApplicationHandlerStop
        await safe_reply(update.message,
            "💡 *راهنما:* دیگر نیازی به تایپ آیدی نیست!\n\n👇 تیم دوم را از دکمه‌های زیر انتخاب کنید:",
            parse_mode=ParseMode.MARKDOWN
        )
        await _show_wc_match_team_select(update.message, wc, 'b', team_a_id)
        raise ApplicationHandlerStop
    elif state == 'wait_field_level':
        # ★★★ زمین بازی حذف شد ★★★
        _clear_state(update.effective_user.id)
        await safe_reply(update.message, "ℹ️ زمین بازی حذف شده و دیگه لازم نیست!", reply_markup=back_only_kb("admin_users"))
        raise ApplicationHandlerStop
    elif state == 'wait_group_duel_target':
        # ★★★ هندل بازی رقابتی فوتبالی ★★★
        _clear_state(update.effective_user.id)
        try:
            target_group_id = int(text)
        except ValueError:
            await safe_reply(update.message, "❌ آیدی عددی معتبر!", reply_markup=admin_main_kb())
            raise ApplicationHandlerStop
            return
        from games.groupduel import _start_group_duel
        source_group = sdata.get('source_group', update.effective_chat.id)
        source_group_data = await db.get_group(source_group)
        if source_group_data:
            await _start_group_duel(context, source_group, target_group_id, update.effective_user.id, source_group_data)
        else:
            await safe_reply(update.message, "❌ خطا! گپ یافت نشد.", reply_markup=admin_main_kb())

    # ★★★ توقف پردازش بقیه هندلرها ★★★
    raise ApplicationHandlerStop


# ============================================================
# ★★★ هندلر Callback ادمین ★★★
# ============================================================

async def admin_callback(update, context):
    """هندلر دکمه‌های ادمین"""
    query = update.callback_query
    user = query.from_user

    if not check_admin(user.id):
        await safe_answer(query, "❌ فقط ادمین!", show_alert=True)
        return

    await safe_answer(query)
    data = query.data
    # پاک کردن state در منوهای اصلی
    if data in ['admin_main', 'admin_users', 'admin_teams', 'admin_leaderboard',
                'admin_penalties', 'admin_broadcast', 'admin_stats']:
        _clear_state(user.id)

    # ===== منوهای اصلی =====
    if data == 'admin_main':
        await _show_main(query)
    elif data == 'admin_users':
        await _show_users(query)
    elif data == 'admin_teams':
        await _show_teams(query)
    elif data == 'admin_leaderboard':
        await _show_leaderboard(query)
    elif data == 'admin_penalties':
        await _show_penalties(query)
    elif data == 'admin_broadcast':
        await _show_broadcast(query)
    elif data == 'admin_stats':
        await _show_stats(query)
    elif data == 'admin_cleanup':
        await _show_cleanup(query)

    # ===== جام جهانی =====
    elif data == 'admin_worldcup':
        await _show_worldcup_menu(query)
    elif data == 'wc_create':
        _set_state(user.id, 'wait_wc_days', 'wc_create')
        await safe_edit(query, "🏆 *ساخت جام جهانی*\n\n📝 چند روز و چند ساعت بعد شروع بشه؟\nمثال: `1 روز 3 ساعت`", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'wc_current':
        await _show_wc_current(query)
    elif data == 'wc_history':
        await _show_wc_history(query)
    elif data == 'wc_teams':
        await _show_wc_teams(query)
    elif data == 'wc_matches':
        await _show_wc_matches(query)
    elif data == 'wc_delete':
        # حذف جام جهانی با تأییدیه
        await safe_edit(query, "⚠️ *حذف جام جهانی*\n\nآیا مطمئن هستید؟\n❌ این عمل غیرقابل بازگشت است!", parse_mode=ParseMode.MARKDOWN, reply_markup=confirm_kb("wc_delete_yes", "admin_worldcup"))
    elif data == 'wc_delete_yes':
        wc = await db.get_active_worldcup()
        if wc:
            await db.update_worldcup(wc['id'], status='cancelled')
        await safe_edit(query, "✅ جام جهانی لغو شد!", reply_markup=back_only_kb("admin_worldcup"))
    # ★★★ تأیید/رد تیم‌های جام جهانی ★★★
    elif data.startswith('wc_confirm_team_'):
        try:
            team_id = int(data.replace('wc_confirm_team_', ''))
        except:
            await safe_answer(query, "خطا!", show_alert=True)
            return
        await db.wc_confirm_team(team_id)
        team = await db.wc_get_team(team_id)
        players = await db.wc_get_team_players(team_id)
        team_name = team['team_name'] if team else "نامشخص"
        await safe_edit(query, f"✅ تیم *{team_name}* تأیید شد!\n🎮 بازیکنان: {len(players)} نفر", parse_mode=ParseMode.MARKDOWN)
        # اعلام به گپ
        if team:
            try:
                await context.bot.send_message(
                    chat_id=team['group_id'],
                    text=f"✅ تیم شما در جام جهانی تأیید شد!\n👥 نام تیم: *{team_name}*",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
    elif data.startswith('wc_reject_team_'):
        try:
            team_id = int(data.replace('wc_reject_team_', ''))
        except:
            await safe_answer(query, "خطا!", show_alert=True)
            return
        team = await db.wc_get_team(team_id)
        team_name = team['team_name'] if team else "نامشخص"
        # حذف تیم
        conn = db.get_db()
        await conn.execute("DELETE FROM wc_players WHERE team_id=?", (team_id,))
        await conn.execute("DELETE FROM wc_teams WHERE id=?", (team_id,))
        await conn.commit()
        await safe_edit(query, f"❌ تیم *{team_name}* رد شد!", parse_mode=ParseMode.MARKDOWN)
        if team:
            try:
                await context.bot.send_message(
                    chat_id=team['group_id'],
                    text=f"❌ تیم شما در جام جهانی رد شد!\n💡 می‌تونی دوباره ثبت‌نام کنی!",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
    # ★★★ تعیین بازی امشب ★★★
    elif data == 'wc_set_match':
        wc = await db.get_active_worldcup()
        if not wc:
            await safe_edit(query, "❌ جام جهانی فعالی نیست!", reply_markup=back_only_kb("admin_worldcup"))
            return
        if wc['status'] != 'active':
            await safe_edit(query, f"❌ جام جهانی در حالت '{wc['status']}' است! باید فعال باشه.", reply_markup=back_only_kb("admin_worldcup"))
            return
        # ★★★ نمایش لیست تیم‌های تأیید شده به صورت دکمه ★★★
        await _show_wc_match_team_select_edit(query, wc, 'a')

    # ★★★ انتخاب تیم اول (دکمه شیشه‌ای) ★★★
    elif data.startswith('wc_match_a_'):
        try:
            team_a_id = int(data.replace('wc_match_a_', ''))
        except:
            await safe_answer(query, "خطا!", show_alert=True)
            return
        team_a = await db.wc_get_team(team_a_id)
        if not team_a or not team_a['confirmed'] or team_a['eliminated']:
            await safe_answer(query, "❌ تیم معتبر نیست!", show_alert=True)
            return
        wc = await db.get_active_worldcup()
        if not wc:
            await safe_answer(query, "❌ جام جهانی فعال نیست!", show_alert=True)
            return
        # ذخیره team_a_id در state
        _set_state(user.id, 'wait_wc_match_team_b', 'wc_set_match', {'team_a_id': team_a_id})
        # نمایش لیست تیم‌های دیگر برای انتخاب تیم دوم
        await _show_wc_match_team_select_edit(query, wc, 'b', team_a_id)

    # ★★★ انتخاب تیم دوم (دکمه شیشه‌ای) ★★★
    elif data.startswith('wc_match_b_'):
        try:
            team_b_id = int(data.replace('wc_match_b_', ''))
        except:
            await safe_answer(query, "خطا!", show_alert=True)
            return
        team_b = await db.wc_get_team(team_b_id)
        if not team_b or not team_b['confirmed'] or team_b['eliminated']:
            await safe_answer(query, "❌ تیم معتبر نیست!", show_alert=True)
            return
        state_info = _get_state(user.id)
        if not state_info or 'team_a_id' not in state_info.get('data', {}):
            await safe_answer(query, "❌ ابتدا تیم اول را انتخاب کنید!", show_alert=True)
            return
        team_a_id = state_info['data']['team_a_id']
        team_a = await db.wc_get_team(team_a_id)
        if not team_a:
            await safe_answer(query, "❌ تیم اول یافت نشد!", show_alert=True)
            return
        if team_a_id == team_b_id:
            await safe_answer(query, "❌ تیم اول و دوم یکسان هستند!", show_alert=True)
            return

        wc = await db.get_active_worldcup()
        if not wc:
            await safe_answer(query, "❌ جام جهانی فعال نیست!", show_alert=True)
            return

        # چک اگه فینال هست (۲ تیم مونده)
        remaining = await db.wc_get_confirmed_teams(wc['id'])
        is_final = 1 if len(remaining) == 2 else 0

        # ★★★ تعیین زمان شروع: ساعت ۲۲:۰۰ امشب به وقت تهران ★★★
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Asia/Tehran")
        now_tehran = datetime.now(tz)
        # ساعت ۲۲:۰۰ امشب
        match_datetime = now_tehran.replace(hour=cfg.WC_MATCH_HOUR, minute=0, second=0, microsecond=0)
        # اگه الان بعد از ۲۲:۰۰ هست، بره برای فردا شب
        if now_tehran.hour >= cfg.WC_MATCH_HOUR:
            match_datetime += timedelta(days=1)
        match_time = int(match_datetime.timestamp())
        # اگه زمان شروع کمتر از ۱ دقیقه دیگه هست، ۱ دقیقه بعد از الان
        if match_time - int(time.time()) < 60:
            match_time = int(time.time()) + 60

        match_day = wc['current_day']
        match_id = await db.wc_create_match(wc['id'], match_day, team_a_id, team_b_id, match_time, is_final)

        _clear_state(user.id)

        # محاسبه زمان شروع برای نمایش
        delay_sec = match_time - int(time.time())
        delay_hours = delay_sec // 3600
        delay_mins = (delay_sec % 3600) // 60
        if delay_hours > 0:
            time_str = f"{delay_hours} ساعت و {delay_mins} دقیقه دیگه"
        else:
            time_str = f"{delay_mins} دقیقه دیگه"

        final_text = " 🏆 فینال!" if is_final else ""
        await safe_answer(query, "✅ بازی تعیین شد!")
        await safe_edit(query,
            f"✅ *بازی امشب تعیین شد!{final_text}*\n\n"
            f"⚽ {team_a['team_name']} 🆚 {team_b['team_name']}\n"
            f"📅 روز {match_day}\n"
            f"⏰ شروع: ساعت {cfg.WC_MATCH_HOUR}:۰۰ به وقت تهران\n"
            f"⏳ زمان باقی‌مانده: {time_str}\n\n"
            f"🏟️ گپ جام جهانی:\n"
            f"📎 {cfg.WC_GAME_GROUP_LINK}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=back_only_kb("admin_worldcup")
        )

        # اعلام به گپ‌های تیم‌ها
        for team, opponent in [(team_a, team_b), (team_b, team_a)]:
            try:
                await context.bot.send_message(
                    chat_id=team['group_id'],
                    text=(
                        f"⚽ *بازی جام جهانی امشب!{final_text}*\n\n"
                        f"👥 تیم شما: *{team['team_name']}*\n"
                        f"👥 حریف: *{opponent['team_name']}*\n\n"
                        f"⏰ شروع: ساعت {cfg.WC_MATCH_HOUR}:۰۰ به وقت تهران\n"
                        f"⏳ زمان باقی‌مانده: {time_str}\n\n"
                        f"🏟️ گپ جام جهانی:\n"
                        f"📎 {cfg.WC_GAME_GROUP_LINK}\n\n"
                        f"⚠️ حتماً حضور پیدا کنید!"
                    ),
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass

        # ★★★ زمان‌بند شروع بازی در زمان مقرر ★★★
        delay_to_start = match_time - int(time.time())
        if delay_to_start > 0:
            asyncio.create_task(_delayed_wc_match_start(context, match_id, delay_to_start))

    # ===== کاربران =====
    elif data == 'admin_user_edit':
        _set_state(user.id, 'wait_user_id', 'user_edit')
        await safe_edit(query, "✏️ *ویرایش کاربر*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_info':
        _set_state(user.id, 'wait_user_id', 'user_info')
        await safe_edit(query, "ℹ️ *اطلاعات کاربر*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_unblock':
        _set_state(user.id, 'wait_user_id', 'unblock')
        await safe_edit(query, "✅ *آزادسازی*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_delete':
        _set_state(user.id, 'wait_user_id', 'delete')
        await safe_edit(query, "🗑️ *حذف کاربر*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_level':
        _set_state(user.id, 'wait_user_id', 'level')
        await safe_edit(query, "📈 *تغییر سطح*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_gold':
        _set_state(user.id, 'wait_user_id', 'gold')
        await safe_edit(query, "💰 *تغییر طلا*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_add_points':
        _set_state(user.id, 'wait_user_id', 'add_points')
        await safe_edit(query, "➕ *افزایش امتیاز*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_sub_points':
        _set_state(user.id, 'wait_user_id', 'sub_points')
        await safe_edit(query, "➖ *کاهش امتیاز*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_user_goals':
        _set_state(user.id, 'wait_user_id', 'goals')
        await safe_edit(query, "⚽ *تغییر گل‌ها*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())

    # ===== ویرایش کاربر خاص =====
    elif data.startswith('uedit_'):
        await _handle_uedit(update, context, data, user.id)

    # ===== تیم‌ها =====
    elif data == 'admin_team_add':
        _set_state(user.id, 'wait_team_group', 'team_add')
        await safe_edit(query, "➕ *افزودن تیم*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_team_remove':
        _set_state(user.id, 'wait_team_group', 'team_remove')
        await safe_edit(query, "➖ *حذف تیم*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_team_rename':
        _set_state(user.id, 'wait_team_group', 'team_rename')
        await safe_edit(query, "✏️ *تغییر نام تیم*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_team_list':
        await _show_team_list(query)
    elif data == 'admin_team_members':
        _set_state(user.id, 'wait_team_group', 'team_members')
        await safe_edit(query, "👥 *اعضای تیم*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_team_level':
        _set_state(user.id, 'wait_team_group', 'team_level')
        await safe_edit(query, "⭐ *تغییر سطح گپ*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())

    # ===== لیدربورد =====
    elif data.startswith('lb_users_'):
        await _show_lb_users(query, int(data.split('_')[-1]))
    elif data.startswith('lb_teams_'):
        await _show_lb_teams(query, int(data.split('_')[-1]))
    elif data.startswith('lb_goals_'):
        await _show_lb_goals(query, int(data.split('_')[-1]))
    elif data.startswith('lb_gold_'):
        await _show_lb_gold(query, int(data.split('_')[-1]))

    # ===== بازی‌ها =====
    elif data == 'admin_game_start':
        _set_state(user.id, 'wait_game_group', 'game_start')
        await safe_edit(query, "🎮 *شروع بازی دلخواه*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_game_stop':
        _set_state(user.id, 'wait_game_group', 'game_stop')
        await safe_edit(query, "❌ *توقف بازی*\n\n🆔 آیدی عددی گروپ:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'admin_game_active':
        await _show_active_games(query)
    elif data == 'admin_game_history':
        await _show_game_history(query)

    # ===== مجازات‌ها =====
    elif data == 'pen_free_all':
        await _free_all_penalties(query)
    elif data == 'pen_list':
        await _show_pen_list(query)
    elif data == 'pen_clear':
        _set_state(user.id, 'wait_user_id', 'pen_clear')
        await safe_edit(query, "🗑️ *پاکسازی مجازات*\n\n🆔 آیدی عددی کاربر:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())

    # ===== همگانی =====
    elif data == 'bc_users':
        _set_state(user.id, 'wait_broadcast', 'bc_users')
        await safe_edit(query, "📢 *پیام به همه کاربران*\n\n📝 پیام خود را بفرستید:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'bc_groups':
        _set_state(user.id, 'wait_broadcast', 'bc_groups')
        await safe_edit(query, "📢 *پیام به همه گروپ‌ها*\n\n📝 پیام خود را بفرستید:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data == 'bc_both':
        _set_state(user.id, 'wait_broadcast', 'bc_both')
        await safe_edit(query, "📢 *پیام مشترک*\n\n📝 پیام خود را بفرستید:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif data.startswith('bc_send_'):
        await _send_broadcast(update, context, data.replace('bc_send_', ''), user.id)
    elif data == 'bc_cancel':
        _clear_state(user.id)
        await safe_edit(query, "❌ ارسال لغو شد.", reply_markup=admin_broadcast_kb())

    # ===== تنظیمات =====
    elif data == 'set_info':
        await _show_set_info(query)
    elif data == 'set_game':
        await _show_set_game(query)
    elif data == 'set_points':
        await _show_set_points(query)

    # ===== پاکسازی =====
    elif data == 'cleanup_yes':
        from core.cleanup import cleanup_all_groups
        await cleanup_all_groups(context)
        await safe_edit(query, "✅ پیام‌های ربات پاک شد!", reply_markup=back_only_kb("admin_main"))


# ============================================================
# هندلرهای ورودی (State Handlers)
# ============================================================

async def _handle_user_id(update, context, text, action):
    try:
        user_id = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ آیدی عددی معتبر بفرستید!", reply_markup=cancel_kb())
        return

    ud = await db.get_user(user_id)
    if not ud:
        await safe_reply(update.message, "❌ کاربر یافت نشد!", reply_markup=cancel_kb())
        _clear_state(update.effective_user.id)
        return

    admin_id = update.effective_user.id
    sdata = {'target_user_id': user_id}

    if action in ['user_info', 'user_search']:
        await _show_user_info(update, ud)
        _clear_state(admin_id)
    elif action == 'user_edit':
        await _show_user_edit_menu(update, ud)
        _clear_state(admin_id)
    elif action == 'add_points':
        _set_state(admin_id, 'wait_points', 'add_points', sdata)
        await safe_reply(update.message, f"➕ *افزایش امتیاز*\n\n🆔 `{user_id}`\n📝 مقدار:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'sub_points':
        _set_state(admin_id, 'wait_points', 'sub_points', sdata)
        await safe_reply(update.message, f"➖ *کاهش امتیاز*\n\n🆔 `{user_id}`\n📝 مقدار:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'gold':
        _set_state(admin_id, 'wait_gold', 'gold', sdata)
        await safe_reply(update.message, f"💰 *تغییر طلا*\n\n🆔 `{user_id}`\n📝 مقدار (مثبت/منفی):", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'level':
        _set_state(admin_id, 'wait_level', 'level', sdata)
        await safe_reply(update.message, f"📈 *تغییر سطح*\n\n🆔 `{user_id}`\n📝 سطح جدید (۱-۱۰):", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'goals':
        _set_state(admin_id, 'wait_goals', 'goals', sdata)
        await safe_reply(update.message, f"⚽ *تغییر گل‌ها*\n\n🆔 `{user_id}`\n📝 تعداد:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'block':
        _set_state(admin_id, 'wait_block_reason', 'block', sdata)
        await safe_reply(update.message, f"🚫 *مسدودسازی*\n\n🆔 `{user_id}`\n📝 دلیل:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'ban_time':
        _set_state(admin_id, 'wait_ban_days', 'ban_time', sdata)
        await safe_reply(update.message, f"🔒 *محرومیت زمانی*\n\n🆔 `{user_id}`\n📝 تعداد روز:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'unblock':
        await db.unblock_user(user_id)
        await db.clear_penalties(user_id)
        await _notify_user(context, user_id, "✅ آزاد شدی! همه مجازات‌ها پاک شد.")
        await safe_reply(update.message, f"✅ کاربر `{user_id}` آزاد شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
        _clear_state(admin_id)
    elif action == 'delete':
        conn = db.get_db()
        await conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
        await conn.commit()
        await safe_reply(update.message, f"🗑️ کاربر `{user_id}` حذف شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
        _clear_state(admin_id)
    elif action == 'pen_clear':
        await db.clear_penalties(user_id)
        await db.unblock_user(user_id)
        await _notify_user(context, user_id, "✅ همه مجازات‌هایت پاک شد!")
        await safe_reply(update.message, f"✅ مجازات‌های `{user_id}` پاک شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_penalties"))
        _clear_state(admin_id)
    elif action == 'field':
        # ★★★ زمین بازی حذف شد ★★★
        _clear_state(admin_id)
        await safe_reply(update.message, "ℹ️ زمین بازی حذف شده و دیگه لازم نیست!", reply_markup=back_only_kb("admin_users"))


async def _handle_points(update, context, text, action, sdata):
    try:
        points = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return

    user_id = sdata['target_user_id']
    if action == 'add_points':
        result = await db.add_points(user_id, points, 0)
        await _notify_user(context, user_id, f"➕ {points} امتیاز اضافه شد")
        await safe_reply(update.message, f"✅ +{points} امتیاز!\n⭐ جدید: `{result['new_points']}`", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    elif action == 'sub_points':
        result = await db.add_points(user_id, -points, 0)
        await _notify_user(context, user_id, f"➖ {points} امتیاز کم شد")
        await safe_reply(update.message, f"✅ -{points} امتیاز!\n⭐ جدید: `{result['new_points']}`", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_gold(update, context, text, sdata):
    try:
        gold = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return
    user_id = sdata['target_user_id']
    ud = await db.get_user(user_id)
    new_gold = max(0, ud['gold'] + gold)
    await db.update_user(user_id, gold=new_gold)
    sign = "+" if gold >= 0 else ""
    await _notify_user(context, user_id, f"💰 {sign}{gold} دلار تغییر کرد")
    await safe_reply(update.message, f"✅ طلا تغییر کرد!\n💰 جدید: `{new_gold}`", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_level(update, context, text, sdata):
    try:
        level = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return
    if level < 1 or level > 10:
        await safe_reply(update.message, "❌ سطح ۱-۱۰!", reply_markup=cancel_kb())
        return
    user_id = sdata['target_user_id']
    await db.set_level(user_id, level)
    ud = await db.get_user(user_id)
    await _notify_user(context, user_id, f"📈 سطحت به {level} تغییر کرد\n⭐ امتیاز: {ud['points']}")
    await safe_reply(update.message, f"✅ سطح: {level}\n⭐ امتیاز: `{ud['points']}`", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_goals(update, context, text, sdata):
    try:
        goals = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return
    user_id = sdata['target_user_id']
    await db.update_user(user_id, goals=max(0, goals))
    await _notify_user(context, user_id, f"⚽ گل‌هایت به {goals} تغییر کرد")
    await safe_reply(update.message, f"✅ گل‌ها: {goals}", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_block_reason(update, context, text, sdata):
    user_id = sdata['target_user_id']
    await db.block_user(user_id, text, 0)
    await _notify_user(context, user_id, f"🚫 مسدود شدی!\n📝 دلیل: {text}")
    await safe_reply(update.message, f"✅ مسدود شد!\n📝 دلیل: {text}", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_ban_days(update, context, text, sdata):
    try:
        days = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return
    user_id = sdata['target_user_id']
    until = int(time.time()) + days * 86400
    await db.block_user(user_id, f"محرومیت {days} روزه", until)
    await _notify_user(context, user_id, f"🔒 محروم شدی!\n⏳ مدت: {days} روز")
    await safe_reply(update.message, f"✅ محروم شد!\n⏳ {days} روز", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
    _clear_state(update.effective_user.id)


async def _handle_team_group(update, context, text, action):
    try:
        group_id = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ آیدی عددی معتبر!", reply_markup=cancel_kb())
        return

    admin_id = update.effective_user.id

    if action == 'team_add':
        await db.create_group(group_id, "گروه جدید", cfg.ADMIN_ID)
        await safe_reply(update.message, f"✅ گروه `{group_id}` اضافه شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))
        _clear_state(admin_id)
    elif action == 'team_remove':
        await db.update_group(group_id, is_active=0)
        await safe_reply(update.message, f"✅ گروه `{group_id}` غیرفعال شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))
        _clear_state(admin_id)
    elif action == 'team_rename':
        _set_state(admin_id, 'wait_team_name', 'team_rename', {'target_group_id': group_id})
        await safe_reply(update.message, "📝 نام جدید تیم (۵-۳۰ کاراکتر):", reply_markup=cancel_kb())
    elif action == 'team_members':
        await _show_team_members(update, group_id)
        _clear_state(admin_id)
    elif action == 'team_level':
        _set_state(admin_id, 'wait_team_level', 'team_level', {'target_group_id': group_id})
        await safe_reply(update.message, "📈 سطح جدید گپ (۱-۱۰):", reply_markup=cancel_kb())


async def _handle_team_name(update, context, text, sdata):
    name = text.strip()
    if len(name) < 5 or len(name) > 30:
        await safe_reply(update.message, "❌ نام ۵-۳۰ کاراکتر!", reply_markup=cancel_kb())
        return
    group_id = sdata['target_group_id']
    await db.update_group(group_id, team_name=name)
    await safe_reply(update.message, f"✅ نام تیم: *{name}*", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))
    _clear_state(update.effective_user.id)


async def _handle_team_level(update, context, text, sdata):
    try:
        level = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ عدد معتبر!", reply_markup=cancel_kb())
        return
    if level < 1 or level > 10:
        await safe_reply(update.message, "❌ سطح ۱-۱۰!", reply_markup=cancel_kb())
        return
    group_id = sdata['target_group_id']
    group = await db.get_group(group_id)
    old = group['group_level'] if group else 0
    await db.set_group_level(group_id, level)
    try:
        await context.bot.send_message(chat_id=group_id, text=f"📢 *اعلامیه از ادمین:*\n\n📈 سطح گپ تغییر کرد!\n📊 از {old} → {level}", parse_mode=ParseMode.MARKDOWN)
    except: pass
    await safe_reply(update.message, f"✅ سطح گپ `{group_id}` به {level} تغییر کرد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))
    _clear_state(update.effective_user.id)


async def _handle_game_group(update, context, text, action):
    try:
        group_id = int(text)
    except ValueError:
        await safe_reply(update.message, "❌ آیدی عددی معتبر!", reply_markup=cancel_kb())
        return

    admin_id = update.effective_user.id

    if action == 'game_start':
        # ★★★ ایجاد بازی در گروپ ★★★
        gid = await db.create_game(group_id, cfg.ADMIN_ID, is_custom=True, duration_min=15)
        await db.update_game(gid, team_a_name="تیم A", team_b_name="تیم B")
        from core.keyboards import team_select_kb
        try:
            sent = await context.bot.send_message(
                chat_id=group_id,
                text="🎮 *بازی دلخواه فعال شد!*\n\n👑 توسط ادمین کل فعال شد\n⏱️ مدت: ۱۵ دقیقه\n\n👇 برای پیوستن به تیم، روی دکمه‌ها بزنید!",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=team_select_kb("تیم A", "تیم B")
            )
            await db.log_bot_message(group_id, sent.message_id)
            await db.update_game(gid, message_id=sent.message_id, team_select_message_id=sent.message_id)
            await safe_reply(update.message, f"✅ بازی در گروه `{group_id}` فعال شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_games"))
            asyncio.create_task(_close_admin_team_selection(context, gid, group_id, sent.message_id, 300))
        except Exception as e:
            await safe_reply(update.message, f"❌ خطا: {e}", reply_markup=back_only_kb("admin_games"))

    elif action == 'game_stop':
        active = await db.get_active_game(group_id)
        if active:
            await db.update_game(active['id'], status='ended', ended_at=int(time.time()))
            try:
                await context.bot.send_message(chat_id=group_id, text="🛑 بازی توسط ادمین کل متوقف شد!")
            except: pass
            await safe_reply(update.message, f"✅ بازی در `{group_id}` متوقف شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_games"))
        else:
            await safe_reply(update.message, "❌ بازی فعالی نیست!", reply_markup=back_only_kb("admin_games"))

    _clear_state(admin_id)


async def _handle_broadcast(update, context, text, action):
    target = action.replace('bc_', '')
    target_names = {'users': 'همه کاربران', 'groups': 'همه گروپ‌ها', 'both': 'مشترک'}
    target_name = target_names.get(target, target)

    if target == 'users':
        count = await db.count_users()
    elif target == 'groups':
        groups = await db.get_all_groups()
        count = len(groups)
    else:
        cu = await db.count_users()
        groups = await db.get_all_groups()
        count = cu + len(groups)

    preview = text[:500] + ("..." if len(text) > 500 else "")
    await safe_reply(update.message, 
        f"📢 *تأیید پیام همگانی*\n\n🎯 مخاطب: {target_name}\n📊 تعداد: `{count}`\n\n📝 *پیش‌نمایش:*\n\n{preview}\n\n⚠️ مطمئن هستی؟",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=broadcast_confirm_kb(target)
    )
    # ذخیره پیام در state
    _set_state(update.effective_user.id, 'wait_broadcast', action, {'msg': text, 'target': target})


# ============================================================
# uedit callback
# ============================================================

async def _handle_uedit(update, context, data, admin_id):
    query = update.callback_query
    parts = data.split("_")
    if len(parts) < 3:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    action_map = {'addpts': 'add_points', 'subpts': 'sub_points', 'gold': 'gold', 'level': 'level', 'goals': 'goals', 'block': 'block', 'bantime': 'ban_time', 'unblock': 'unblock', 'delete': 'delete'}
    action_key = parts[1]
    try:
        target_uid = int(parts[2])
    except:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    action = action_map.get(action_key)
    if not action:
        await safe_answer(query, "خطا!", show_alert=True)
        return

    sdata = {'target_user_id': target_uid}

    if action in ['add_points', 'sub_points']:
        sign = "+" if action == 'add_points' else "-"
        label = "افزایش" if action == 'add_points' else "کاهش"
        _set_state(admin_id, 'wait_points', action, sdata)
        await safe_edit(query, f"{sign} *{label} امتیاز*\n\n🆔 `{target_uid}`\n📝 مقدار:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'gold':
        _set_state(admin_id, 'wait_gold', 'gold', sdata)
        await safe_edit(query, f"💰 *تغییر طلا*\n\n🆔 `{target_uid}`\n📝 مقدار (مثبت/منفی):", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'level':
        _set_state(admin_id, 'wait_level', 'level', sdata)
        await safe_edit(query, f"📈 *تغییر سطح*\n\n🆔 `{target_uid}`\n📝 سطح (۱-۱۰):", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'goals':
        _set_state(admin_id, 'wait_goals', 'goals', sdata)
        await safe_edit(query, f"⚽ *تغییر گل‌ها*\n\n🆔 `{target_uid}`\n📝 تعداد:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'block':
        _set_state(admin_id, 'wait_block_reason', 'block', sdata)
        await safe_edit(query, f"🚫 *مسدودسازی*\n\n🆔 `{target_uid}`\n📝 دلیل:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'ban_time':
        _set_state(admin_id, 'wait_ban_days', 'ban_time', sdata)
        await safe_edit(query, f"🔒 *محرومیت زمانی*\n\n🆔 `{target_uid}`\n📝 تعداد روز:", parse_mode=ParseMode.MARKDOWN, reply_markup=cancel_kb())
    elif action == 'unblock':
        await db.unblock_user(target_uid)
        await db.clear_penalties(target_uid)
        await _notify_user(context, target_uid, "✅ آزاد شدی! همه مجازات‌ها پاک شد.")
        await safe_edit(query, f"✅ کاربر `{target_uid}` آزاد شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
        _clear_state(admin_id)
    elif action == 'delete':
        conn = db.get_db()
        await conn.execute("DELETE FROM users WHERE user_id = ?", (target_uid,))
        await conn.commit()
        await safe_edit(query, f"🗑️ کاربر `{target_uid}` حذف شد!", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))
        _clear_state(admin_id)


# ============================================================
# ارسال پیام همگانی
# ============================================================

async def _send_broadcast(update, context, target, admin_id):
    query = update.callback_query
    state_info = _get_state(admin_id)
    if not state_info or 'msg' not in state_info['data']:
        await safe_edit(query, "❌ خطا! پیام یافت نشد.", reply_markup=admin_broadcast_kb())
        _clear_state(admin_id)
        return

    msg = state_info['data']['msg']
    sent_count = 0
    fail_count = 0
    await safe_edit(query, f"📢 *در حال ارسال...*\n\n🎯 {target}\n⏳ صبر کنید...", parse_mode=ParseMode.MARKDOWN)

    if target in ['users', 'both']:
        users = await db.get_all_users()
        for u in users:
            try:
                await context.bot.send_message(chat_id=u['user_id'], text=f"📢 *پیام از ادمین:*\n\n{msg}", parse_mode=ParseMode.MARKDOWN)
                sent_count += 1
                await asyncio.sleep(0.05)
            except:
                fail_count += 1

    if target in ['groups', 'both']:
        groups = await db.get_all_groups()
        for g in groups:
            try:
                sent = await context.bot.send_message(chat_id=g['group_id'], text=f"📢 *پیام از ادمین:*\n\n{msg}", parse_mode=ParseMode.MARKDOWN)
                await db.log_bot_message(g['group_id'], sent.message_id)
                sent_count += 1
                await asyncio.sleep(0.05)
            except:
                fail_count += 1

    await safe_edit(query, f"✅ *ارسال شد!*\n\n📤 موفق: `{sent_count}`\n❌ ناموفق: `{fail_count}`", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_broadcast"))
    _clear_state(admin_id)


# ============================================================
# توابع نمایش
# ============================================================

async def _show_main(query):
    text = f"👑 *پنل ادمین کل*\n\n👤 ادمین: {cfg.ADMIN_NAME}\n🆔 آیدی: `{cfg.ADMIN_ID}`\n🤖 نسخه: {cfg.BOT_VERSION}\n\n⚙️ یک گزینه:"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=admin_main_kb())

async def _show_users(query):
    await safe_edit(query, "👤 *مدیریت کاربران*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_users_kb())

async def _show_teams(query):
    await safe_edit(query, "👥 *مدیریت تیم‌ها*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_teams_kb())

async def _show_leaderboard(query):
    await safe_edit(query, "📊 *لیدربورد*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_leaderboard_kb())

async def _show_games(query):
    await safe_edit(query, "🎮 *مدیریت بازی‌ها*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_games_kb())

async def _show_penalties(query):
    await safe_edit(query, "🚫 *مدیریت مجازات‌ها*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_penalties_kb())

async def _show_broadcast(query):
    await safe_edit(query, "📢 *پیام همگانی*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_broadcast_kb())

async def _show_settings(query):
    await safe_edit(query, "⚙️ *تنظیمات*", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_settings_kb())

async def _show_stats(query):
    uc = await db.count_users()
    groups = await db.get_all_groups()
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) as c FROM users WHERE is_blocked = 1") as c:
        r = await c.fetchone()
        bc = r['c'] if r else 0
    tg = await db.get_total_goals()
    ts = await db.get_total_sooo()
    tgp = await db.get_total_games_played()
    text = (f"📊 *آمار ربات*\n\n👥 کاربران: `{uc}`\n👥 گروپ‌ها: `{len(groups)}`\n🚫 مسدود: `{bc}`\n"
            f"⚽ گل‌ها: `{tg}`\n🎮 بازی‌ها: `{tgp}`\n⭐ سووو: `{ts}`\n🤖 نسخه: `{cfg.BOT_VERSION}`")
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=admin_stats_kb())

async def _show_cleanup(query):
    await safe_edit(query, "🗑️ *پاکسازی*\n\nمطمئن هستید؟", parse_mode=ParseMode.MARKDOWN, reply_markup=confirm_kb("cleanup_yes", "admin_main"))

async def _show_user_info(update, ud):
    rank = await _calc_rank(ud['user_id'])
    team = "بدون تیم"
    if ud['team_id']:
        g = await db.get_group(ud['team_id'])
        if g: team = g['team_name'] or "بدون نام"
    text = (f"👤 *اطلاعات کاربر*\n\n🆔: `{ud['user_id']}`\n📝: `{ud['first_name']}`\n👤: @{ud['username']}\n"
            f"📈 سطح: {ud['level']}\n⭐ امتیاز: `{ud['points']}`\n💰 طلا: `{ud['gold']}`\n"
            f"🟥 قرمز: `{ud['red_cards']}`\n🟨 زرد: `{ud['yellow_cards']}`\n⚽ گل: `{ud['goals']}`\n"
            f"🏆 رتبه: `{rank}`\n👥 تیم: `{team}`\n🎮 بازی: `{ud['games_played']}`\n"
            f"🏆 برد: `{ud['games_won']}`\n🛒 خرید: `{ud['shop_purchases']}`\n"
            f"⚽ توپ: `{ud['ball_type']}` (استهلاک: `{ud['ball_durability']}`)\n"
            f"🚫 مسدود: {'بله' if ud['is_blocked'] else 'خیر'}\n")
    if ud['is_blocked'] and ud['blocked_until']:
        text += f"⏳ تا: {format_remaining_time(ud['blocked_until'])}\n"
    await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_users"))

async def _show_user_edit_menu(update, ud):
    kb = admin_user_edit_kb(ud['user_id'])
    text = (f"✏️ *ویرایش کاربر*\n\n🆔 `{ud['user_id']}`\n📝 {ud['first_name']}\n"
            f"📈 سطح: {ud['level']} | ⭐ امتیاز: {ud['points']}\n"
            f"💰 طلا: {ud['gold']} | ⚽ گل: {ud['goals']}\n\n👉 یک گزینه:")
    await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)

async def _show_team_list(query):
    groups = await db.get_all_groups()
    text = "👥 *لیست تیم‌ها:*\n\n" if groups else "❌ هیچ تیمی ثبت نشده!"
    for g in groups[:40]:
        text += f"• {g['team_name'] or 'بدون نام'} - `{g['group_id']}`\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))

async def _show_team_members(update, group_id):
    group = await db.get_group(group_id)
    if not group:
        await safe_reply(update.message, "❌ گروه یافت نشد!", reply_markup=back_only_kb("admin_teams"))
        return
    conn = db.get_db()
    async with conn.execute("SELECT * FROM users WHERE team_id = ?", (group_id,)) as c:
        members = [dict(r) for r in await c.fetchall()]
    text = f"👥 *اعضای تیم {group['team_name'] or 'بدون نام'}:*\n\n" if members else "❌ هیچ عضوی"
    for m in members[:40]:
        text += f"• {m['first_name']} - `{m['user_id']}`\n"
    await safe_reply(update.message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_teams"))

async def _show_lb_users(query, page=0):
    per_page = 40
    total = await db.count_users()
    users = await db.get_top_users(limit=per_page, offset=page * per_page)
    text = f"📊 *لیدربورد کاربران* (صفحه {page + 1})\n\n" if users else "❌ کاربری یافت نشد!"
    for i, u in enumerate(users, start=page * per_page + 1):
        text += f"{i}. {u['first_name']} - `{u['user_id']}`\n   ⭐ {u['points']} | 💰 {u['gold']}\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=leaderboard_pagination_kb("lb_users", page, total, per_page))

async def _show_lb_teams(query, page=0):
    per_page = 40
    groups = await db.get_all_groups()
    total = len(groups)
    pg = groups[page * per_page:(page + 1) * per_page]
    text = f"📊 *لیدربورد تیم‌ها* (صفحه {page + 1})\n\n" if pg else "❌ تیمی یافت نشد!"
    for i, g in enumerate(pg, start=page * per_page + 1):
        text += f"{i}. {g['team_name'] or 'بدون نام'}\n   🆔 `{g['group_id']}`\n\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=leaderboard_pagination_kb("lb_teams", page, total, per_page))

async def _show_lb_goals(query, page=0):
    per_page = 40
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) as c FROM users WHERE goals > 0") as c:
        r = await c.fetchone()
        total = r['c'] if r else 0
    async with conn.execute("SELECT * FROM users WHERE goals > 0 ORDER BY goals DESC LIMIT ? OFFSET ?", (per_page, page * per_page)) as c:
        users = [dict(r) for r in await c.fetchall()]
    text = f"⚽ *برترین گل‌زن‌ها* (صفحه {page + 1})\n\n" if users else "❌ کسی گل نزده!"
    for i, u in enumerate(users, start=page * per_page + 1):
        text += f"{i}. {u['first_name']} - ⚽ {u['goals']} گل\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=leaderboard_pagination_kb("lb_goals", page, total, per_page))

async def _show_lb_gold(query, page=0):
    per_page = 40
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) as c FROM users WHERE gold > 0") as c:
        r = await c.fetchone()
        total = r['c'] if r else 0
    async with conn.execute("SELECT * FROM users WHERE gold > 0 ORDER BY gold DESC LIMIT ? OFFSET ?", (per_page, page * per_page)) as c:
        users = [dict(r) for r in await c.fetchall()]
    text = f"💰 *ثروتمندترین‌ها* (صفحه {page + 1})\n\n" if users else "❌ کسی طلا ندارد!"
    for i, u in enumerate(users, start=page * per_page + 1):
        text += f"{i}. {u['first_name']} - 💰 {u['gold']} دلار\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=leaderboard_pagination_kb("lb_gold", page, total, per_page))

async def _show_active_games(query):
    conn = db.get_db()
    async with conn.execute("SELECT * FROM games WHERE status IN ('team_select','referee_select','referee_vote','preparing','playing') ORDER BY id DESC") as c:
        games = [dict(r) for r in await c.fetchall()]
    text = "🎮 *بازی‌های فعال:*\n\n" if games else "❌ بازی فعلی نیست!"
    for g in games:
        text += f"• گروپ: `{g['group_id']}`\n  وضعیت: {g['status']}\n  امتیاز: {g['score_a']}-{g['score_b']}\n\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_games"))

async def _show_game_history(query):
    conn = db.get_db()
    async with conn.execute("SELECT * FROM games WHERE status = 'ended' ORDER BY id DESC LIMIT 20") as c:
        games = [dict(r) for r in await c.fetchall()]
    text = "📜 *تاریخچه:*\n\n" if games else "❌ بازی‌ای ثبت نشده!"
    for g in games:
        text += f"• `{g['group_id']}`: {g['team_a_name']} {g['score_a']}-{g['score_b']} {g['team_b_name']}\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_games"))

async def _free_all_penalties(query):
    conn = db.get_db()
    await conn.execute("UPDATE users SET is_blocked = 0, blocked_until = 0, block_reason = ''")
    await conn.execute("DELETE FROM penalties")
    await conn.commit()
    await safe_edit(query, "✅ همه مجازات‌ها پاک شد!", reply_markup=back_only_kb("admin_penalties"))

async def _show_pen_list(query):
    conn = db.get_db()
    async with conn.execute("SELECT * FROM users WHERE is_blocked = 1 LIMIT 40") as c:
        users = [dict(r) for r in await c.fetchall()]
    text = "🚫 *کاربران مسدود:*\n\n" if users else "✅ هیچ کاربر مسدودی نیست!"
    for u in users:
        text += f"• {u['first_name']} - `{u['user_id']}`\n  📝 {u['block_reason'] or 'نامشخص'}\n"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_penalties"))

async def _show_set_info(query):
    text = f"ℹ️ *اطلاعات ربات*\n\n🤖 نام: پاتبال\n📋 نسخه: {cfg.BOT_VERSION}\n👤 ادمین: {cfg.ADMIN_NAME}\n🆔: `{cfg.ADMIN_ID}`"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_settings"))

async def _show_set_game(query):
    text = (
        f"⚙️ *تنظیمات بازی*\n\n"
        f"⏱️ مدت بازی: {cfg.GAME_DURATION_SEC // 60} دقیقه\n"
        f"⏱️ هر نوبت: {cfg.GAME_TURN_TIMEOUT_SEC} ثانیه\n"
        f"😴 استراحت بین نوبت: {cfg.GAME_TURN_REST_SEC} ثانیه\n"
        f"👥 حداکثر اعضا: {cfg.MAX_TEAM_MEMBERS}\n"
        f"📈 حداقل سطح: {cfg.GAME_MIN_LEVEL}\n"
        f"⏱️ انتخاب تیم: {cfg.GAME_TEAM_SELECT_SEC} ثانیه\n"
        f"⏱️ انتخاب داور: {cfg.GAME_REFEREE_SELECT_SEC} ثانیه"
    )
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_settings"))

async def _show_set_points(query):
    text = "📈 *سطح‌ها:*\n\n"
    for lv in range(1, 11):
        text += f"سطح {lv}: {cfg.LEVEL_THRESHOLDS.get(lv, 0)} امتیاز\n"
    text += f"\n🎁 پاداش ارتقا: {cfg.LEVEL_UP_GOLD_REWARD} دلار"
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_settings"))

async def _calc_rank(user_id):
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) + 1 as rank FROM users WHERE points > (SELECT points FROM users WHERE user_id = ?)", (user_id,)) as c:
        r = await c.fetchone()
        return r['rank'] if r else 0

async def _notify_user(context, user_id, message):
    try:
        await context.bot.send_message(chat_id=user_id, text=f"📢 *اعلامیه از ادمین:*\n\n{message}", parse_mode=ParseMode.MARKDOWN)
    except: pass

async def _close_admin_team_selection(context, gid, group_id, message_id, delay):
    await asyncio.sleep(delay)
    from games.football import proceed_to_referee_selection
    await proceed_to_referee_selection(context, gid, group_id, message_id)


# ============================================================
# توابع جام جهانی
# ============================================================

async def _delayed_wc_start(context, wc_id, start_time, registration_end):
    """زمان‌بند شروع جام جهانی - بلافاصله ثبت‌نام، بعد از مدت ثبت‌نام جام فعال می‌شه"""
    from games.worldcup import start_registration, start_worldcup

    # ★★★ بلافاصله شروع ثبت‌نام ★★★
    await start_registration(context, wc_id)

    # صبر تا پایان ثبت‌نام
    reg_delay = registration_end - int(time.time())
    if reg_delay > 0:
        await asyncio.sleep(reg_delay)

    # شروع جام (وضعیت به active تغییر می‌کنه)
    await start_worldcup(context, wc_id)

    # ★★★ بعد از این، ادمین باید بازی‌ها رو تعیین کنه ★★★
    # بازی‌ها به طور خودکار شروع نمی‌شن - ادمین باید از پنل «تعیین بازی امشب» بزنه


async def _delayed_wc_match_start(context, match_id, delay):
    """زمان‌بند شروع بازی جام جهانی در زمان مقرر"""
    if delay > 0:
        await asyncio.sleep(delay)
    from games.worldcup import start_wc_match
    await start_wc_match(context, match_id)


async def _show_worldcup_menu(query):
    await safe_edit(query, "🏆 *مدیریت جام جهانی*\n\nیک گزینه را انتخاب کنید:", parse_mode=ParseMode.MARKDOWN, reply_markup=admin_worldcup_kb())


async def _show_wc_current(query):
    wc = await db.get_active_worldcup()
    if not wc:
        await safe_edit(query, "❌ جام جهانی فعالی نیست!", reply_markup=back_only_kb("admin_worldcup"))
        return

    status_names = {
        'created': 'ساخته شده',
        'announcement': 'اعلام شده',
        'registration': 'ثبت‌نام فعال',
        'active': 'در حال برگزاری',
        'ended': 'تمام شده',
        'cancelled': 'لغو شده',
    }
    status = status_names.get(wc['status'], wc['status'])

    text = f"🏆 *جام جهانی فعلی*\n\n📊 وضعیت: {status}\n"

    if wc['status'] == 'announcement':
        remaining = wc['start_time'] - int(time.time())
        days = remaining // 86400
        hours = (remaining % 86400) // 3600
        text += f"⏳ شروع: {days} روز و {hours} ساعت\n"
    elif wc['status'] == 'registration':
        teams = await db.wc_get_all_teams(wc['id'])
        confirmed = [t for t in teams if t['confirmed']]
        text += f"👥 تیم‌های ثبت شده: {len(teams)}\n"
        text += f"✅ تأیید شده: {len(confirmed)}\n"
    elif wc['status'] == 'active':
        teams = await db.wc_get_confirmed_teams(wc['id'])
        text += f"📅 روز: {wc['current_day']}/{cfg.WC_DURATION_DAYS}\n"
        text += f"👥 تیم‌های باقی‌مانده: {len(teams)}\n"
    elif wc['status'] == 'ended':
        text += f"👑 قهرمان: {wc.get('champion_name', 'نامشخص')}\n"

    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_worldcup"))


async def _show_wc_history(query):
    conn = db.get_db()
    async with conn.execute("SELECT * FROM worldcups ORDER BY id DESC LIMIT 10") as c:
        rows = await c.fetchall()
        wcs = [dict(r) for r in rows]

    if not wcs:
        await safe_edit(query, "❌ هیچ جام جهانی ساخته نشده!", reply_markup=back_only_kb("admin_worldcup"))
        return

    text = "📜 *تاریخچه جام جهانی:*\n\n"
    for w in wcs:
        status_names = {'ended': '✅', 'active': '🔴', 'cancelled': '❌', 'registration': '📝', 'announcement': '⏳'}
        status_emoji = status_names.get(w['status'], '❓')
        champion = f"👑 {w['champion_name']}" if w.get('champion_name') else ""
        text += f"{status_emoji} جام #{w['id']} {champion}\n"

    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_worldcup"))


async def _show_wc_teams(query):
    wc = await db.get_active_worldcup()
    if not wc:
        await safe_edit(query, "❌ جام جهانی فعالی نیست!", reply_markup=back_only_kb("admin_worldcup"))
        return

    teams = await db.wc_get_all_teams(wc['id'])
    if not teams:
        await safe_edit(query, "❌ تیمی ثبت نشده!", reply_markup=back_only_kb("admin_worldcup"))
        return

    text = "👥 *تیم‌های جام جهانی:*\n\n"
    buttons = []
    for i, t in enumerate(teams, 1):
        players = await db.wc_get_team_players(t['id'])
        status = "✅" if t['confirmed'] else "⏳"
        elim = "❌ حذف شده" if t['eliminated'] else ""
        text += f"{i}. {status} *{t['team_name']}* ({len(players)} نفر) {elim}\n"
        text += f"   🆔 گپ: `{t['group_id']}`\n"
        text += f"   🆔 تیم: `{t['id']}`\n"
        # دکمه‌های تأیید/رد برای تیم‌های تأیید نشده
        if not t['confirmed'] and not t['eliminated']:
            buttons.append([
                btn(f"✅ تأیید {t['team_name']}", f"wc_confirm_team_{t['id']}", style=STYLE_SUCCESS),
                btn(f"❌ رد {t['team_name']}", f"wc_reject_team_{t['id']}", style=STYLE_DANGER),
            ])

    # دکمه تعیین بازی امشب (اگه جام فعال باشه)
    if wc['status'] == 'active':
        buttons.append([btn("⚽ تعیین بازی امشب", "wc_set_match", style=STYLE_SUCCESS)])
    buttons.append([btn("🔙 بازگشت", "admin_worldcup", style=STYLE_DANGER)])

    kb = make_kb(buttons)
    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)


async def _show_wc_matches(query):
    wc = await db.get_active_worldcup()
    if not wc:
        await safe_edit(query, "❌ جام جهانی فعالی نیست!", reply_markup=back_only_kb("admin_worldcup"))
        return

    matches = await db.wc_get_all_matches(wc['id'])
    if not matches:
        await safe_edit(query, "❝ مسابقه‌ای تنظیم نشده!\n\n💡 ادمین باید مسابقات رو تنظیم کنه.", parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_worldcup"))
        return

    text = "⚽ *مسابقات جام جهانی:*\n\n"
    for m in matches:
        ta = await db.wc_get_team(m['team_a_id']) if m['team_a_id'] else None
        tb = await db.wc_get_team(m['team_b_id']) if m['team_b_id'] else None
        ta_name = ta['team_name'] if ta else "؟"
        tb_name = tb['team_name'] if tb else "؟"
        final = " 🏆" if m.get('is_final') else ""

        if m['status'] == 'ended':
            text += f"✅ روز {m['match_day']}{final}: {ta_name} {m['score_a']}-{m['score_b']} {tb_name}\n"
        elif m['status'] == 'playing':
            text += f"🔴 روز {m['match_day']}{final}: {ta_name} vs {tb_name}\n"
        else:
            text += f"⏳ روز {m['match_day']}{final}: {ta_name} vs {tb_name}\n"

    await safe_edit(query, text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_only_kb("admin_worldcup"))


# ============================================================
# ★★★ توابع کمکی برای انتخاب تیم (دکمه شیشه‌ای) ★★★
# ============================================================

async def _show_wc_match_team_select(message, wc, side='a', exclude_team_id=None):
    """نمایش لیست تیم‌های تأیید شده به صورت دکمه (برای message جدید)"""
    teams = await db.wc_get_confirmed_teams(wc['id'])
    if exclude_team_id:
        teams = [t for t in teams if t['id'] != exclude_team_id]

    if len(teams) < 1:
        await safe_reply(message,
            "❌ *تیم تأیید شده‌ای وجود ندارد!*\n\n"
            "💡 ابتدا تیم‌ها را در پنل «👥 تیم‌ها» تأیید کنید.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=back_only_kb("admin_worldcup")
        )
        return

    if side == 'a':
        title = "⚽ *تعیین بازی امشب جام جهانی*\n\n📝 تیم اول را انتخاب کنید:"
    else:
        title = "⚽ *تعیین بازی امشب*\n\n✅ تیم اول انتخاب شد\n📝 حالا تیم دوم را انتخاب کنید:"

    # ساخت دکمه‌ها
    buttons = []
    for t in teams:
        players = await db.wc_get_team_players(t['id'])
        btn_text = f"👥 {t['team_name']} ({len(players)} نفر)"
        buttons.append([btn(btn_text, f"wc_match_{side}_{t['id']}", style=STYLE_PRIMARY)])

    buttons.append([btn("❌ لغو", "admin_worldcup", style=STYLE_DANGER)])
    kb = make_kb(buttons)

    await safe_reply(message, title, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)


async def _show_wc_match_team_select_edit(query, wc, side='a', exclude_team_id=None):
    """نمایش لیست تیم‌های تأیید شده به صورت دکمه (برای edit_message)"""
    teams = await db.wc_get_confirmed_teams(wc['id'])
    if exclude_team_id:
        teams = [t for t in teams if t['id'] != exclude_team_id]

    if side == 'a':
        # چک اگه حداقل ۲ تیم هست
        all_teams = await db.wc_get_confirmed_teams(wc['id'])
        if len(all_teams) < 2:
            await safe_edit(query,
                "❌ *تیم کافی نیست!*\n\n"
                f"📊 تیم‌های تأیید شده: {len(all_teams)}\n"
                "💡 حداقل ۲ تیم تأیید شده لازم است.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=back_only_kb("admin_worldcup")
            )
            return
        title = "⚽ *تعیین بازی امشب جام جهانی*\n\n📝 تیم اول را انتخاب کنید:"
    else:
        # اگه فقط ۱ تیم مونده (بعد از exclude)، یعنی همون تیم اول هست
        if len(teams) < 1:
            await safe_edit(query,
                "❌ *تیم دیگری برای انتخاب نیست!*\n\n💡 حداقل ۲ تیم نیاز است.",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=back_only_kb("admin_worldcup")
            )
            return
        title = "⚽ *تعیین بازی امشب*\n\n✅ تیم اول انتخاب شد\n📝 حالا تیم دوم را انتخاب کنید:"

    # ساخت دکمه‌ها
    buttons = []
    for t in teams:
        players = await db.wc_get_team_players(t['id'])
        btn_text = f"👥 {t['team_name']} ({len(players)} نفر)"
        buttons.append([btn(btn_text, f"wc_match_{side}_{t['id']}", style=STYLE_PRIMARY)])

    buttons.append([btn("❌ لغو", "admin_worldcup", style=STYLE_DANGER)])
    kb = make_kb(buttons)

    await safe_edit(query, title, parse_mode=ParseMode.MARKDOWN, reply_markup=kb)
