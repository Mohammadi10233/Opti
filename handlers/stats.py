# -*- coding: utf-8 -*-
"""آمار پیشرفته و آمار گپ v5"""
import time
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import config as cfg
import core.database as db
from core.helpers import send_typing, calculate_goal_chance, get_ball_info, get_next_group_level_info, make_progress_bar, safe_reply


async def _calculate_rank_in_field(user_id, field, descending=True):
    conn = db.get_db()
    if descending:
        q = f"SELECT COUNT(*) + 1 as rank FROM users WHERE {field} > (SELECT {field} FROM users WHERE user_id = ?) AND {field} > 0"
    else:
        q = f"SELECT COUNT(*) + 1 as rank FROM users WHERE {field} < (SELECT {field} FROM users WHERE user_id = ?) AND {field} > 0"
    async with conn.execute(q, (user_id,)) as c:
        r = await c.fetchone()
        return r['rank'] if r else 0


async def _calculate_user_rank(user_id):
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) + 1 as rank FROM users WHERE points > (SELECT points FROM users WHERE user_id = ?)", (user_id,)) as c:
        r = await c.fetchone()
        return r['rank'] if r else 0


async def advanced_stats_command(update, context):
    """آمار پیشرفته فوتبالی - با رتبه در هر بخش"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    from core.helpers import check_channel_membership

    ud = await db.get_user(user.id)
    rank = await _calculate_user_rank(user.id)

    base_goal = calculate_goal_chance(ud['level'], 0)
    total_goal = calculate_goal_chance(ud['level'], ud['goal_boost'])

    win_rate = (ud['games_won'] / ud['games_played'] * 100) if ud['games_played'] > 0 else 0
    avg_goals = (ud['goals'] / ud['games_played']) if ud['games_played'] > 0 else 0

    # رتبه در هر بخش
    r_points = await _calculate_rank_in_field(user.id, 'points')
    r_gold = await _calculate_rank_in_field(user.id, 'gold')
    r_goals = await _calculate_rank_in_field(user.id, 'goals')
    r_games = await _calculate_rank_in_field(user.id, 'games_played')
    r_wins = await _calculate_rank_in_field(user.id, 'games_won')
    r_sooo = await _calculate_rank_in_field(user.id, 'sooo_count')
    r_yellow = await _calculate_rank_in_field(user.id, 'yellow_cards')
    r_red = await _calculate_rank_in_field(user.id, 'red_cards')
    r_shop = await _calculate_rank_in_field(user.id, 'shop_purchases')

    ball_info = get_ball_info(ud['ball_type'])

    # ★★★ توپ‌های خریداری شده ★★★
    balls_info = await db.get_user_balls_info(user.id)

    text = (
        f"📊 *آمار پیشرفته فوتبالی*\n\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👤 *اطلاعات شخصی*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🆔 آیدی: `{user.id}`\n"
        f"📈 سطح: {ud['level']}\n"
        f"⭐ امتیاز: `{ud['points']}` | رتبه: `{r_points}`\n"
        f"💰 دلار: `{ud['gold']}` | رتبه: `{r_gold}`\n"
        f"🏆 رتبه کلی: `{rank}`\n"
        f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n\n"

        f"━━━━━━━━━━━━━━━\n"
        f"⚽ *آمار فوتبال*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"⚽ گل‌ها: `{ud['goals']}` | رتبه: `{r_goals}`\n"
        f"🎮 بازی‌ها: `{ud['games_played']}` | رتبه: `{r_games}`\n"
        f"🏆 برد‌ها: `{ud['games_won']}` | رتبه: `{r_wins}`\n"
        f"💔 باخت‌ها: `{ud['games_played'] - ud['games_won']}`\n"
        f"📊 نرخ برد: `{win_rate:.1f}%`\n"
        f"📈 میانگین گل/بازی: `{avg_goals:.2f}`\n\n"

        f"━━━━━━━━━━━━━━━\n"
        f"🟥🟨 *کارت‌ها*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🟥 کارت قرمز: `{ud['red_cards']}` | رتبه: `{r_red}`\n"
        f"🟨 کارت زرد: `{ud['yellow_cards']}` | رتبه: `{r_yellow}`\n\n"

        f"━━━━━━━━━━━━━━━\n"
        f"🎯 *شانس‌ها و بوست‌ها*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"⚽ شانس پایه گل: `{base_goal*100:.1f}%`\n"
        f"⚽ شانس فعلی گل: `{total_goal*100:.1f}%`\n"
        f"🔥 بوست برگردان: `+{ud['comeback_boost']*100:.0f}%`\n"
        f"🎯 بوست هتریک: `+{ud['hatrick_boost']*100:.0f}%`\n"
    )

    # ★★★ نمایش بازیکن خریداری شده و بوست‌های اون ★★★
    player_boosts = await db.get_active_player_boosts(user.id)
    if player_boosts:
        text += (
            f"\n⭐ *بازیکن فعال: {player_boosts['name']}*\n"
            f"⚽ بوست گل بازیکن: `+{player_boosts['goal_boost']*100:.0f}%`\n"
            f"🔥 بوست برگردان بازیکن: `+{player_boosts['comeback_boost']*100:.0f}%`\n"
            f"🎯 بوست هتریک بازیکن: `+{player_boosts['hatrick_boost']*100:.0f}%`\n"
        )
    else:
        text += "\n⭐ بازیکن فعال: *نداری* (از فروشگاه بخر)\n"

    text += (
        f"\n━━━━━━━━━━━━━━━\n"
        f"🛒 *فروشگاه و توپ‌ها*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🛒 تعداد خرید: `{ud['shop_purchases']}` | رتبه: `{r_shop}`\n"
        f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n"
    )

    if ud['ball_type'] > 0:
        text += f"📊 استهلاک: `{ud['ball_durability']}` بازی دیگه\n"
        text += f"🛍️ تعداد خرید توپ: `{ud['ball_purchases']}/{cfg.MAX_BALL_PURCHASES}`\n"

    if balls_info:
        text += f"\n📦 *توپ‌های خریداری شده:*\n"
        for b in balls_info:
            text += f"{b['emoji']} {b['name']}: `{b['count']}` عدد\n"

    text += (
        f"\n━━━━━━━━━━━━━━━\n"
        f"🎮 *سایر*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🎲 تعداد سووو: `{ud['sooo_count']}` | رتبه: `{r_sooo}`\n"
        f"👤 عضو از: `{time.strftime('%Y-%m-%d', time.localtime(ud['created_at']))}`"
    )

    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)


async def group_stats_command(update, context):
    """آمار گپ فوتبالی"""
    message = update.message
    user = update.effective_user
    chat = update.effective_chat

    if chat.type == "private":
        await safe_reply(message, "❌ این دستور فقط در گروپ کار می‌کنه!")
        return

    await send_typing(context, chat.id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    from core.helpers import check_channel_membership

    group = await db.create_group(chat.id, chat.title or "", user.id)
    stats = await db.get_group_stats(chat.id)
    if not stats:
        await safe_reply(message, "❌ اطلاعات گروپ یافت نشد!")
        return

    # ★★★ تعداد اعضای واقعی گروپ از تلگرام ★★★
    real_member_count = None
    try:
        real_member_count = await context.bot.get_chat_member_count(chat.id)
    except Exception:
        pass

    g = stats['group']
    gli = get_next_group_level_info(g['group_level'], g['sooo_count'])
    gp = make_progress_bar(gli['progress_pct'])

    # رتبه گروپ
    conn = db.get_db()
    async with conn.execute("SELECT COUNT(*) + 1 as rank FROM groups WHERE sooo_count > (SELECT sooo_count FROM groups WHERE group_id = ?) AND is_active = 1", (chat.id,)) as c:
        r = await c.fetchone()
        group_rank = r['rank'] if r else 0
    async with conn.execute("SELECT COUNT(*) as c FROM groups WHERE is_active = 1") as c:
        r = await c.fetchone()
        total_groups = r['c'] if r else 0

    text = (
        f"📊 *آمار فوتبالی گروپ*\n\n"
        f"━━━━━━━━━━━━━━━\n"
        f"👥 *اطلاعات گروپ*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"📝 نام گروپ: `{chat.title or 'بدون نام'}`\n"
        f"🆔 آیدی گروپ: `{chat.id}`\n"
        f"📈 سطح گروپ: {g['group_level']} {'⭐' * min(g['group_level'], 5)}\n"
        f"🏆 رتبه گروپ: `{group_rank}` از `{total_groups}`\n"
        f"👥 تیم: `{g['team_name'] or 'بدون نام'}`\n"
        f"👤 مالک: `{g['owner_id']}`\n"
        f"📅 عضو از: `{time.strftime('%Y-%m-%d', time.localtime(g['created_at']))}`\n\n"

        f"━━━━━━━━━━━━━━━\n"
        f"🎮 *آمار تیم*\n"
        f"━━━━━━━━━━━━━━━\n"
    )
    if real_member_count:
        text += f"👥 تعداد اعضای گروپ: `{real_member_count}`\n"
    text += (
        f"👥 اعضای فعال (سووو گفته): `{stats['members_count']}`\n"
        f"⚽ مجموع گل‌ها: `{stats['total_goals']}`\n"
        f"🎮 مجموع بازی‌ها: `{stats['total_games']}`\n"
        f"⭐ مجموع امتیاز: `{stats['total_points']}`\n"
        f"🎲 مجموع سووو اعضا: `{stats['total_sooo']}`\n"
        f"🏆 بازی‌های گروپ: `{stats['games_count']}`\n\n"

        f"━━━━━━━━━━━━━━━\n"
        f"📈 *پیشرفت سطح گروپ*\n"
        f"━━━━━━━━━━━━━━━\n"
        f"🎲 سوووو گروپ: `{g['sooo_count']}`\n"
    )

    if gli['is_max']:
        text += f"🏆 *سطح حداکثری!*\n{gp}"
    else:
        text += (
            f"{gp}\n"
            f"📈 سطح {g['group_level']} → سطح {gli['next_level']}\n"
            f"⭐ `{g['sooo_count']}` / `{gli['next_threshold']}`\n"
            f"🎯 `{gli['remaining']}` سوووو تا سطح بعدی"
        )

    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)


async def top_players_command(update, context):
    """برترین‌های فوتبالی"""
    message = update.message
    user = update.effective_user
    chat_id = update.effective_chat.id

    await send_typing(context, chat_id)
    await db.create_user(user.id, user.username, user.first_name)

    if await db.is_user_blocked(user.id):
        await safe_reply(message, "🚫 مسدود شدید... لطفاً صبر کنید شاید آزاد شوید")
        return

    from core.helpers import check_channel_membership

    ud = await db.get_user(user.id)
    if ud['level'] < 3:
        await safe_reply(message, f"❌ این دستور نیاز به سطح ۳ دارد!\n📊 سطح: {ud['level']}", reply_to_message_id=message.message_id)
        return

    top = await db.get_top_users(limit=10, offset=0)
    text = "🏆 *برترین‌های فوتبالی*\n\n"
    medals = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]

    for i, u in enumerate(top):
        medal = medals[i] if i < len(medals) else f"{i+1}."
        name = u['first_name'] or "نامشخص"
        if u['user_id'] == cfg.ADMIN_ID:
            name = f"👑 {name}"
        text += f"{medal} *{name}*\n   ⭐ {u['points']} | 💰 {u['gold']} | 📈 سطح {u['level']}\n\n"

    await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_to_message_id=message.message_id)
