# -*- coding: utf-8 -*-
"""
کیبوردهای شیشه‌ای پاتبال v5 - با استایل‌دهی رنگی
Telegram Bot API 9.4: primary (آبی) / success (سبز) / danger (قرمز)
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
import config as cfg

# ثابت‌های استایل
STYLE_PRIMARY = "primary"   # آبی - اقدامات اصلی
STYLE_SUCCESS = "success"   # سبز - تأیید و مثبت
STYLE_DANGER = "danger"     # قرمز - هشدار و مخرب


def btn(text, callback_data=None, url=None, style=None):
    """ساخت دکمه با استایل رنگی - استفاده از api_kwargs برای پشتیبانی واقعی"""
    kwargs = {"text": text}
    if url:
        kwargs["url"] = url
    else:
        kwargs["callback_data"] = callback_data
    if style:
        # ★★★ استفاده از api_kwargs برای style واقعی ★★★
        kwargs["api_kwargs"] = {"style": style}
    return InlineKeyboardButton(**kwargs)


def kb(rows):
    """ساخت کیبورد از لیست ردیف‌ها"""
    return InlineKeyboardMarkup(rows)


def grid(buttons, columns=2):
    """چیدمان شبکه‌ای"""
    rows = []
    for i in range(0, len(buttons), columns):
        rows.append(buttons[i:i+columns])
    return kb(rows)


# =============== کاربر عادی ===============

def start_user_kb():
    return kb([[
        btn(f"➕ افزودن به گروپ", "add_to_group", style=STYLE_PRIMARY),
        btn("💡 نظر دهی", "feedback", style=STYLE_SUCCESS),
    ]])


# =============== پنل ادمین (شبکه ۳x۳) ===============

def admin_main_kb():
    b = [
        btn("👤 کاربران", "admin_users", style=STYLE_PRIMARY),
        btn("👥 تیم‌ها", "admin_teams", style=STYLE_PRIMARY),
        btn("📊 لیدربورد", "admin_leaderboard", style=STYLE_PRIMARY),
        btn("📢 همگانی", "admin_broadcast", style=STYLE_PRIMARY),
        btn("ℹ️ آمار ربات", "admin_stats", style=STYLE_PRIMARY),
        btn("🏆 جام جهانی", "admin_worldcup", style=STYLE_PRIMARY),
        btn("🚫 مجازات‌ها", "admin_penalties", style=STYLE_DANGER),
        btn("🗑️ پاکسازی", "admin_cleanup", style=STYLE_DANGER),
    ]
    return grid(b, 3)


def admin_worldcup_kb():
    """منوی جام جهانی"""
    b = [
        btn("🏆 ساخت جام جهانی", "wc_create", style=STYLE_SUCCESS),
        btn("📊 جام فعلی", "wc_current", style=STYLE_PRIMARY),
        btn("📜 تاریخچه", "wc_history", style=STYLE_PRIMARY),
        btn("👥 تیم‌ها", "wc_teams", style=STYLE_PRIMARY),
        btn("⚽ مسابقات", "wc_matches", style=STYLE_PRIMARY),
        btn("🗑️ حذف جام جهانی", "wc_delete", style=STYLE_DANGER),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 2)


def admin_users_kb():
    b = [
        btn("✏️ ویرایش کاربر", "admin_user_edit", style=STYLE_PRIMARY),
        btn("ℹ️ جزئیات کاربر", "admin_user_info", style=STYLE_PRIMARY),
        btn("✅ آزادسازی", "admin_user_unblock", style=STYLE_SUCCESS),
        btn("🗑️ حذف کاربر", "admin_user_delete", style=STYLE_DANGER),
        btn("⭐ تغییر سطح", "admin_user_level", style=STYLE_PRIMARY),
        btn("💰 تغییر طلا", "admin_user_gold", style=STYLE_PRIMARY),
        btn("➕ افزایش امتیاز", "admin_user_add_points", style=STYLE_SUCCESS),
        btn("➖ کاهش امتیاز", "admin_user_sub_points", style=STYLE_DANGER),
        btn("⚽ تغییر گل‌ها", "admin_user_goals", style=STYLE_PRIMARY),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 3)


def admin_user_edit_kb(user_id):
    uid = str(user_id)
    b = [
        btn("➕ امتیاز", f"uedit_addpts_{uid}", style=STYLE_SUCCESS),
        btn("➖ امتیاز", f"uedit_subpts_{uid}", style=STYLE_DANGER),
        btn("💰 طلا", f"uedit_gold_{uid}", style=STYLE_PRIMARY),
        btn("⭐ سطح", f"uedit_level_{uid}", style=STYLE_PRIMARY),
        btn("⚽ گل‌ها", f"uedit_goals_{uid}", style=STYLE_PRIMARY),
        btn("🚫 مسدود", f"uedit_block_{uid}", style=STYLE_DANGER),
        btn("🔒 محروم", f"uedit_bantime_{uid}", style=STYLE_DANGER),
        btn("✅ آزاد", f"uedit_unblock_{uid}", style=STYLE_SUCCESS),
        btn("🗑️ حذف", f"uedit_delete_{uid}", style=STYLE_DANGER),
        btn("🔙 بازگشت", "admin_users", style=STYLE_DANGER),
    ]
    return grid(b, 3)


def admin_teams_kb():
    b = [
        btn("➕ افزودن تیم", "admin_team_add", style=STYLE_SUCCESS),
        btn("➖ حذف تیم", "admin_team_remove", style=STYLE_DANGER),
        btn("✏️ تغییر نام", "admin_team_rename", style=STYLE_PRIMARY),
        btn("ℹ️ لیست تیم‌ها", "admin_team_list", style=STYLE_PRIMARY),
        btn("👥 اعضای تیم", "admin_team_members", style=STYLE_PRIMARY),
        btn("⭐ تغییر سطح گپ", "admin_team_level", style=STYLE_PRIMARY),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 2)


def admin_leaderboard_kb():
    b = [
        btn("👤 کاربران", "lb_users_0", style=STYLE_PRIMARY),
        btn("👥 تیم‌ها", "lb_teams_0", style=STYLE_PRIMARY),
        btn("⚽ گل‌زن‌ها", "lb_goals_0", style=STYLE_PRIMARY),
        btn("💰 ثروتمندترین", "lb_gold_0", style=STYLE_PRIMARY),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 2)


def admin_games_kb():
    b = [
        btn("➕ شروع بازی", "admin_game_start", style=STYLE_SUCCESS),
        btn("❌ توقف بازی", "admin_game_stop", style=STYLE_DANGER),
        btn("ℹ️ بازی‌های فعال", "admin_game_active", style=STYLE_PRIMARY),
        btn("📊 تاریخچه", "admin_game_history", style=STYLE_PRIMARY),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 2)


def admin_penalties_kb():
    b = [
        btn("✅ آزادسازی همه", "pen_free_all", style=STYLE_SUCCESS),
        btn("ℹ️ لیست محروم‌ها", "pen_list", style=STYLE_PRIMARY),
        btn("🗑️ پاکسازی مجازات", "pen_clear", style=STYLE_DANGER),
        btn("🔙 بازگشت", "admin_main", style=STYLE_DANGER),
    ]
    return grid(b, 2)


def admin_broadcast_kb():
    b = [
        [btn("📢 پیام به همه کاربران", "bc_users", style=STYLE_PRIMARY)],
        [btn("📢 پیام به همه گروپ‌ها", "bc_groups", style=STYLE_PRIMARY)],
        [btn("📢 مشترک (کاربران + گروپ‌ها)", "bc_both", style=STYLE_PRIMARY)],
        [btn("🔙 بازگشت", "admin_main")],
    ]
    return kb(b)


def admin_settings_kb():
    b = [
        btn("ℹ️ اطلاعات ربات", "set_info"),
        btn("⚙️ تنظیمات بازی", "set_game"),
        btn("⚙️ تنظیمات امتیاز", "set_points"),
        btn("🔙 بازگشت", "admin_main"),
    ]
    return grid(b, 2)


def admin_stats_kb():
    return kb([[btn("🔙 بازگشت", "admin_main")]])


def back_only_kb(back_cb="admin_main"):
    return kb([[btn("🔙 بازگشت", back_cb)]])


def confirm_kb(yes_cb, no_cb):
    return kb([[
        btn("✅ بله", yes_cb, style=STYLE_SUCCESS),
        btn("❌ خیر", no_cb, style=STYLE_DANGER),
    ]])


def cancel_kb(cancel_cb="admin_main"):
    return kb([[btn("❌ لغو", cancel_cb, style=STYLE_DANGER)]])


# =============== بازی فوتبال ===============

def team_select_kb(team_a, team_b):
    return kb([[
        btn(f"👥 {team_a}", "join_team_A", style=STYLE_PRIMARY),
        btn(f"👥 {team_b}", "join_team_B", style=STYLE_PRIMARY),
    ]])


def referee_vote_kb(game_id):
    return kb([[
        btn("✅ با داور موافقم", f"refvote_yes_{game_id}", style=STYLE_SUCCESS),
        btn("❌ با داور موافق نیستم", f"refvote_no_{game_id}", style=STYLE_DANGER),
    ]])


def football_action_kb(game_id, extra=None):
    """دکمه‌های شوت/پاس + اضافی (با game_id)"""
    row = [
        btn("⚡ شوت", f"fa_shoot_{game_id}", style=STYLE_PRIMARY),
        btn("➡️ پاس", f"fa_pass_{game_id}", style=STYLE_PRIMARY),
    ]
    if extra:
        row.extend(extra)
    return kb([row])


def football_goal_button(game_id):
    return btn(f"{cfg.BALL_TYPES[1]['emoji']} گل!", f"fa_goal_{game_id}", style=STYLE_SUCCESS)


def football_hatrick_button(game_id):
    return btn("🎯 هتریک", f"fa_hatrick_{game_id}", style=STYLE_PRIMARY)


def football_comeback_button(game_id):
    return btn("🔥 برگردان", f"fa_comeback_{game_id}", style=STYLE_DANGER)


# =============== بسکتبال ===============

def basketball_mode_kb(user_id):
    return kb([[
        btn("👤 تک نفره", f"bb_solo_{user_id}", style=STYLE_PRIMARY),
        btn("👥 دونفره", f"bb_duo_{user_id}", style=STYLE_PRIMARY),
        btn("🔙 لغو", "bb_cancel", style=STYLE_DANGER),
    ]])


# =============== فروشگاه ===============

def shop_kb():
    b = [
        [btn("🎯 شانس‌ها", "shop_cat_chance", style=STYLE_PRIMARY)],
        [btn(f"{cfg.BALL_TYPES[1]['emoji']} توپ‌ها", "shop_cat_ball", style=STYLE_PRIMARY)],
        [btn("⚽ بازیکنان", "shop_cat_player", style=STYLE_PRIMARY)],
        [btn("🔙 بستن فروشگاه", "shop_close", style=STYLE_DANGER)],
    ]
    return kb(b)


def shop_category_kb(category):
    b = []
    for key, item in cfg.SHOP_ITEMS.items():
        if item.get('category') == category:
            b.append([btn(f"{item['emoji']} {item['name']} - {item['price']} 🪙", f"shop_buy_{key}", style=STYLE_PRIMARY)])
    b.append([btn("🔙 بازگشت به فروشگاه", "shop_main")])
    return kb(b)


def shop_confirm_kb(item_key):
    return kb([[
        btn("✅ تأیید خرید", f"shop_confirm_{item_key}", style=STYLE_SUCCESS),
        btn("❌ لغو", "shop_cancel", style=STYLE_DANGER),
    ]])


# =============== داور ===============

def referee_card_confirm_kb(game_id, target_id, card_type):
    """دکمه‌های تأیید کارت داور"""
    return kb([[
        btn("✅ تأیید", f"ref{card_type}_{game_id}_{target_id}", style=STYLE_SUCCESS),
        btn("❌ لغو", "refcancel", style=STYLE_DANGER),
    ]])


# =============== صفحه‌بندی ===============

def leaderboard_pagination_kb(prefix, current, total, per_page=40):
    b = []
    if current > 0:
        b.append(btn("⬅️ قبلی", f"{prefix}_{current-1}", style=STYLE_PRIMARY))
    if (current+1)*per_page < total:
        b.append(btn("➡️ بعدی", f"{prefix}_{current+1}", style=STYLE_PRIMARY))
    b.append(btn("🔙 بازگشت", "admin_leaderboard"))
    return kb([b])


def broadcast_confirm_kb(target):
    return kb([[
        btn("✅ تأیید و ارسال", f"bc_send_{target}", style=STYLE_SUCCESS),
        btn("❌ لغو", "bc_cancel", style=STYLE_DANGER),
    ]])


# =============== توپ را بترکون ===============

def break_ball_kb(ball_type):
    """دکمه انتخاب توپ برای شکستن"""
    ball_info = cfg.BALL_TYPES.get(ball_type, cfg.BALL_TYPES[0])
    return kb([[
        btn(f"{ball_info['emoji']} {ball_info['name']}", f"breakball_{ball_type}", style=STYLE_DANGER),
    ]])


def break_ball_confirm_kb(ball_type):
    """دکمه تأیید شکستن توپ"""
    return kb([[
        btn("✅ بله، بترکون", f"breakconfirm_{ball_type}", style=STYLE_DANGER),
        btn("❌ خیر", "breakcancel", style=STYLE_PRIMARY),
    ]])
