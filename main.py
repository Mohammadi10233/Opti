# -*- coding: utf-8 -*-
"""
ربات پاتبال v9 - عضویت اجباری کانال + بازی شبانه جدید + توپ دزدی پیشرفته
"""
import logging
import sys
import traceback
from pathlib import Path

# ===== فقط error.log + ارور در ترمینال =====
error_handler = logging.FileHandler('error.log', encoding='utf-8')
error_handler.setLevel(logging.ERROR)
error_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s\n%(exc_info)s'))

# ارور در ترمینال هم نمایش داده بشه
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.ERROR)
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

root_logger = logging.getLogger()
root_logger.setLevel(logging.ERROR)
root_logger.addHandler(error_handler)
root_logger.addHandler(console_handler)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters,
)
from telegram.constants import ParseMode

import config as cfg
import core.database as db
from handlers.start import start_command, help_command, add_to_group_callback, blocked_user_message, feedback_callback, feedback_cancel_callback, handle_feedback_message
from core.helpers import verify_channel_callback
from handlers.score import handle_sooo
from handlers.profile import profile_command, profile_other_command
from handlers.groups import on_group_join, change_team_name_command, set_group_owner
from handlers.shop import shop_command, shop_callback
from handlers.daily import daily_reward_command
from handlers.stats import advanced_stats_command, group_stats_command, top_players_command
from handlers.admin import admin_callback, admin_message
from handlers.naming import name_setting_command, profile_by_name_command
from handlers.lottery import lottery_command, lottery_admin_create, lottery_join_callback
from handlers.gift import gift_command
from handlers.deposit import deposit_command
from handlers.field import field_command, field_callback  # field حذف شد ولی نگه داشتیم تا ارور import نده
from handlers.cleanup_cmd import private_chat_gate, delete_messages_command
from handlers.typist import typist_command, handle_typist_answer

from games.football import (
    start_game_command, football_action_callback, join_team_callback,
    referee_red_card_command, referee_yellow_card_command,
    handle_referee_selection, referee_vote_callback, referee_card_callback,
    referee_end_game_command,
)
from games.basketball import basketball_command, basketball_mode_callback, basketball_action_callback
from games.ballgame import ball_game_command, ball_game_action_callback
from games.balltheft import ball_theft_command
from games.duel import duel_challenge_command, duel_callback, duel_action_callback
from games.breakball import break_ball_command, break_ball_callback
from games.groupduel import group_duel_command, group_duel_callback, group_duel_action_callback, handle_group_duel_target, handle_referee_selection as handle_group_duel_referee
from games.riddle import riddle_command, handle_riddle_answer
from games.worldcup import (
    wc_command, wc_stats_command, wc_live_command,
    wc_register_command, handle_wc_registration,
    wc_action_callback, wc_register_callback,
    announce_worldcup, start_registration, start_worldcup,
    announce_wc_match, start_wc_match,
)


async def post_init(application):
    Path("data").mkdir(exist_ok=True)
    await db.init_db()
    logger.info("Database initialized")
    from core.scheduler import setup_scheduler
    await setup_scheduler(application)
    logger.info("Scheduler setup done")

    # ★★★ ثبت error handler سراسری ★★★
    async def error_handler(update, context):
        """ذخیره خطاها در فایل لاگ - بدون اسپم به ادمین"""
        error_str = str(context.error)

        # خطاهایی که نباید به ادمین ارسال بشن (خیلی زیاد و غیرمهم)
        IGNORE_ERRORS = [
            "'NoneType' object has no attribute 'text'",
            "'NoneType' object has no attribute 'reply_to_message'",
            "Query is too old",
            "Timed out",
            "Flood control",
            "Message is not modified",
            "Message to edit not found",
            "Chat not found",
            "Bad Request: message is not modified",
            "httpx.ReadError",
            "httpx.ConnectError",
            "httpcore.ConnectError",
            "httpcore.ConnectTimeout",
        ]

        # فقط در لاگ ذخیره کن
        error_msg = f"❌ ERROR: {error_str}\n"
        error_msg += f"Traceback:\n{traceback.format_exc()}\n"
        error_msg += "=" * 50 + "\n"
        logger.error(error_msg)

        # فقط خطاهای مهم به ادمین
        should_ignore = any(err in error_str for err in IGNORE_ERRORS)
        if not should_ignore:
            try:
                await context.bot.send_message(
                    chat_id=cfg.ADMIN_ID,
                    text=f"❌ *خطا در ربات!*\n\n```\n{error_str[:500]}\n```",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass

    application.add_error_handler(error_handler)

    try:
        await application.bot.send_message(
            chat_id=cfg.ADMIN_ID,
            text=f"🤖 *ربات پاتبال {cfg.BOT_VERSION} راه‌اندازی شد!*\n\n✅ بازی همیشگی فوتبال\n✅ دوئل فوتبالی\n✅ جام جهانی\n✅ توپ دزدی پیشرفته\n✅ اسم گذاری فوتبالی\n✅ قرعه کشی فوتبالی\n✅ دکمه‌های رنگی\n✅ فایل لاگ کامل\n\n👑 /start رو بزن!",
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        logger.warning(f"startup msg: {e}")
    print("✓ Started Bot...")


def main():
    application = Application.builder().token(cfg.BOT_TOKEN).post_init(post_init).build()

    # ===== فرمان‌ها =====
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))

    # ===== کاربران مسدود (اولویت بالا) =====
    application.add_handler(MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, blocked_user_message), group=-3)

    # ★★★ گیت پیوی - فقط /start و /help در پیوی کار می‌کنه - در group=-2 (بعد از blocked، قبل از admin) ★★★
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & (filters.TEXT | filters.COMMAND), private_chat_gate), group=-2)

    # ★★★ هندلر پیام ادمین (Global State) - در group=-1 ★★★
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_message), group=-1)

    # ★★★ هندلر پیام نظردهی - در group=2 ★★★
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_feedback_message), group=2)
    # ★★★ هندلر پیام ثبت‌نام جام جهانی - در group=3 ★★★
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT & ~filters.COMMAND, handle_wc_registration), group=3)

    # ===== پیام‌ها =====
    # ★★★ دستور اصلی: فوتبالی (زمین بازی) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^فوتبالی$'), field_command))
    application.add_handler(MessageHandler(filters.Regex(r'^\s*سو{3,}\s*$'), handle_sooo))
    application.add_handler(MessageHandler(filters.Regex(r'^پروفایل فوتبالم$'), profile_command))
    application.add_handler(MessageHandler(filters.Regex(r'^پروفایل$'), profile_command))
    application.add_handler(MessageHandler(filters.Regex(r'^پروفایل فوتبالی اش$'), profile_other_command))
    application.add_handler(MessageHandler(filters.Regex(r'^دستورات$'), help_command))
    application.add_handler(MessageHandler(filters.Regex(r'^کمک$'), help_command))
    application.add_handler(MessageHandler(filters.Regex(r'^تغییر نام تیم\b'), change_team_name_command))

    # ★★★ شروع بازی جدید (مالک گپ بین ۲۱:۲۰ تا ۲۲:۰۰) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^شروع بازی$'), start_game_command))

    # ★★★ دوئل فوتبالی (ریپلای + دوئل فوتبالی) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^دوئل فوتبالی$'), duel_challenge_command))

    # ★★★ اسم گذاری فوتبالی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^اسم گذاری فوتبالی\b'), name_setting_command))

    # ★★★ هدیه فوتبالی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^هدیه فوتبالی\s+\d+\s*دلار$'), gift_command))

    # ★★★ سپرده گذاری فوتبالی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^سپرده گذاری فوتبالی\b'), deposit_command))

    # ★★★ قرعه کشی فوتبالی ★★★
    # اگه ادمین با عدد بفرسته: قرعه کشی فوتبالی 2
    application.add_handler(MessageHandler(filters.Regex(r'^قرعه کشی فوتبالی\s+\d+$'), lottery_admin_create))
    # اگه فقط دستور: قرعه کشی فوتبالی
    application.add_handler(MessageHandler(filters.Regex(r'^قرعه کشی فوتبالی$'), lottery_command))
    application.add_handler(MessageHandler(filters.Regex(r'^قرعه کشی$'), lottery_command))

    application.add_handler(MessageHandler(filters.Regex(r'^بسکتبال بازی$'), basketball_command))
    application.add_handler(MessageHandler(filters.Regex(r'^توپ بازی$'), ball_game_command))
    application.add_handler(MessageHandler(filters.Regex(r'^توپ دزدی$'), ball_theft_command))
    # ★★★ بترک فوتبالی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^بترک فوتبالی$'), break_ball_command))

    # ★★★ چی فوتبالی (چیستان ایموجی) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^چی فوتبالی$'), riddle_command))

    # ★★★ جام جهانی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^جام جهانی$'), wc_command))
    application.add_handler(MessageHandler(filters.Regex(r'^جام جهانی فوتبال$'), wc_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار جام جهانی$'), wc_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^لایو زنده جام جهانی$'), wc_live_command))
    application.add_handler(MessageHandler(filters.Regex(r'^لایو جام جهانی$'), wc_live_command))
    # ثبت‌نام تیم در جام جهانی (در گپ)
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.Regex(r'^ثبت نام جام جهانی$'), wc_register_command))
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.Regex(r'^ثبت نام در جام جهانی$'), wc_register_command))

    # ★★★ بازی رقابتی فوتبالی (گپ vs گپ) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^بازی رقابتی فوتبالی$'), group_duel_command))
    # هندلر دریافت آیدی گپ حریف (ریپلای با آیدی عددی)
    application.add_handler(MessageHandler(
        filters.ChatType.GROUPS & filters.TEXT & filters.Regex(r'^-\d{5,15}$') & filters.REPLY,
        handle_group_duel_target
    ))
    application.add_handler(MessageHandler(filters.Regex(r'^فروشگاه فوتبالی$'), shop_command))
    application.add_handler(MessageHandler(filters.Regex(r'^جایزه روزانه$'), daily_reward_command))

    # ★★★ حذف تعداد X پیام (مالک/ادمین گپ) ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^حذف\s+تعداد\s+\d+\s+پیام\s*$'), delete_messages_command))

    # ★★★ تایپیست فوتبالی ★★★
    application.add_handler(MessageHandler(filters.Regex(r'^تایپیست فوتبالی$'), typist_command))
    # هندلر جواب تایپیست (ریپلای روی پیام تایپیست)
    application.add_handler(MessageHandler(filters.TEXT & filters.REPLY, handle_typist_answer), group=4)

    application.add_handler(MessageHandler(filters.Regex(r'^آمار پیشرفته فوتبالی$'), advanced_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار پیشرفته$'), advanced_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار فوتبالی گروپ$'), group_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار گروپ$'), group_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار گپ فوتبالی$'), group_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^آمار گپ$'), group_stats_command))
    application.add_handler(MessageHandler(filters.Regex(r'^برترین های فوتبالی$'), top_players_command))
    application.add_handler(MessageHandler(filters.Regex(r'^برترین ها$'), top_players_command))
    application.add_handler(MessageHandler(filters.Regex(r'^جام جهانی فوتبال$'), wc_command))
    application.add_handler(MessageHandler(filters.Regex(r'^جام جهانی$'), wc_command))

    # ★★★ جستجوی پروفایل با اسم (آخرین اولویت) ★★★
    # این هندلر هر متن ۳-۳۵ کاراکتری رو چک می‌کنه
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.Regex(r'^.{3,35}$'),
        profile_by_name_command
    ), group=1)

    # ===== داور =====
    application.add_handler(MessageHandler(filters.Regex(r'^کارت قرمز$'), referee_red_card_command))
    application.add_handler(MessageHandler(filters.Regex(r'^کارت زرد$'), referee_yellow_card_command))
    application.add_handler(MessageHandler(filters.Regex(r'^سوت پایان$'), referee_end_game_command))
    application.add_handler(MessageHandler(filters.Regex(r'^پایان بازی$'), referee_end_game_command))

    # ★★★ هندلر مشترک انتخاب داور (رقابتی + شبانه) ★★★
    async def handle_referee_both(update, context):
        """هندلر مشترک - اول چک رقابتی، بعد فوتبال شبانه"""
        # چک بازی رقابتی
        gid_str = str(update.effective_chat.id)
        pending = context.bot_data.get('pending_referee', {})
        if gid_str in pending:
            await handle_group_duel_referee(update, context)
            return
        # چک فوتبال شبانه
        await handle_referee_selection(update, context)

    application.add_handler(MessageHandler(
        filters.ChatType.GROUPS & filters.TEXT & filters.Regex(r'^\d{5,15}$') & filters.REPLY,
        handle_referee_both
    ))

    # ★★★ هندلر جواب چیستان (ریپلای روی پیام ربات) ★★★
    application.add_handler(MessageHandler(
        filters.TEXT & filters.REPLY,
        handle_riddle_answer
    ))

    # ===== Callback ها =====
    # ★★★ تأیید عضویت در کانال ★★★
    application.add_handler(CallbackQueryHandler(verify_channel_callback, pattern='^verify_channel$'))
    application.add_handler(CallbackQueryHandler(admin_callback, pattern='^admin_|^lb_|^pen_|^bc_|^cleanup_|^uedit_|^wc_create$|^wc_current$|^wc_history$|^wc_teams$|^wc_matches$|^wc_delete$|^wc_delete_yes$|^wc_confirm_team_|^wc_reject_team_|^wc_set_match$|^wc_match_a_|^wc_match_b_'))
    application.add_handler(CallbackQueryHandler(add_to_group_callback, pattern='^add_to_group$'))
    # ★★★ نظردهی ★★★
    application.add_handler(CallbackQueryHandler(feedback_callback, pattern='^feedback$'))
    application.add_handler(CallbackQueryHandler(feedback_cancel_callback, pattern='^feedback_cancel$'))
    # ★★★ زمین بازی ★★★
    application.add_handler(CallbackQueryHandler(field_callback, pattern='^field_'))
    # ★★★ جام جهانی - اکشن‌های بازی ★★★
    application.add_handler(CallbackQueryHandler(wc_action_callback, pattern='^wcm_'))
    # ★★★ دکمه ثبت‌نام جام جهانی ★★★
    application.add_handler(CallbackQueryHandler(wc_register_callback, pattern='^wc_register$'))
    application.add_handler(CallbackQueryHandler(join_team_callback, pattern='^join_team_'))
    application.add_handler(CallbackQueryHandler(football_action_callback, pattern='^fa_'))
    application.add_handler(CallbackQueryHandler(referee_vote_callback, pattern='^refvote_'))
    application.add_handler(CallbackQueryHandler(referee_card_callback, pattern='^refred_|^refyellow_|^refcancel$'))
    application.add_handler(CallbackQueryHandler(basketball_mode_callback, pattern='^bb_solo_|^bb_duo_|^bb_cancel$'))
    application.add_handler(CallbackQueryHandler(basketball_action_callback, pattern='^bb_shoot_|^bb_ready_|^bb_join_'))
    application.add_handler(CallbackQueryHandler(ball_game_action_callback, pattern='^bg_shoot_'))
    application.add_handler(CallbackQueryHandler(shop_callback, pattern='^shop_'))
    # ★★★ دوئل ★★★
    application.add_handler(CallbackQueryHandler(duel_callback, pattern='^duel_accept_|^duel_reject_'))
    application.add_handler(CallbackQueryHandler(duel_action_callback, pattern='^duel_shoot_|^duel_pass_|^duel_goal_|^duel_hatrick_|^duel_comeback_'))
    # ★★★ توپ را بترکون ★★★
    application.add_handler(CallbackQueryHandler(break_ball_callback, pattern='^breakconfirm_|^breakcancel$'))
    # ★★★ بازی رقابتی فوتبالی ★★★
    application.add_handler(CallbackQueryHandler(group_duel_callback, pattern='^gduel_accept_|^gduel_reject_'))
    application.add_handler(CallbackQueryHandler(group_duel_action_callback, pattern='^gd_shoot_|^gd_pass_|^gd_goal_|^gd_hatrick_|^gd_comeback_'))
    # ★★★ قرعه کشی ★★★
    application.add_handler(CallbackQueryHandler(lottery_join_callback, pattern='^lottery_join_'))

    # ===== عضویت در گروه =====
    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, on_group_join))

    # ===== تنظیم مالک گروه =====
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT, set_group_owner), group=0)

    # ===== راه‌اندازی =====
    logger.info("Starting Potbal bot v8...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
