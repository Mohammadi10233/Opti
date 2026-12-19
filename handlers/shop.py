# -*- coding: utf-8 -*-
"""فروشگاه v16"""
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
import asyncio
import config as cfg
import core.database as db
from core.helpers import send_typing, check_user_level, check_channel_membership, safe_answer, safe_reply
from core.keyboards import shop_kb, shop_category_kb, shop_confirm_kb


async def _revert_message(query, original_text, original_kb, delay):
    """بازگشت پیام به حالت قبلی بعد از delay ثانیه"""
    await asyncio.sleep(delay)
    try:
        await query.edit_message_text(original_text, parse_mode=ParseMode.MARKDOWN, reply_markup=original_kb)
    except:
        pass


async def _revert_to_main_shop(query, delay):
    """بازگشت به صفحه اصلی فروشگاه بعد از delay ثانیه"""
    await asyncio.sleep(delay)
    await db.create_user(query.from_user.id, query.from_user.username, query.from_user.first_name)
    ud = await db.get_user(query.from_user.id)
    ball_info = cfg.BALL_TYPES.get(ud['ball_type'], cfg.BALL_TYPES[0])
    text = (
        f"🛒 *فروشگاه فوتبالی*\n\n"
        f"💰 دلار شما: `{ud['gold']}`\n"
        f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n\n"
        f"👇 یک دسته را انتخاب کنید:"
    )
    try:
        await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=shop_kb())
    except:
        pass


async def shop_command(update, context):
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


    if not await check_user_level(user.id, cfg.SHOP_MIN_LEVEL):
        ud = await db.get_user(user.id)
        await safe_reply(message, f"❌ فروشگاه فقط برای سطح {cfg.SHOP_MIN_LEVEL}+!\n📊 سطح: {ud['level'] if ud else 1}", reply_to_message_id=message.message_id)
        return

    ud = await db.get_user(user.id)
    ball_info = cfg.BALL_TYPES.get(ud['ball_type'], cfg.BALL_TYPES[0])

    text = (
        f"🛒 *فروشگاه فوتبالی*\n\n"
        f"💰 دلار شما: `{ud['gold']}`\n"
        f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n\n"
        f"👇 یک دسته را انتخاب کنید:"
    )
    sent = await safe_reply(message, text, parse_mode=ParseMode.MARKDOWN, reply_markup=shop_kb(), reply_to_message_id=message.message_id)
    # ★★★ ثبت مالک فروشگاه ★★★
    context.user_data['shop_owner'] = user.id
    if update.effective_chat.type != "private":
        await db.log_bot_message(chat_id, sent.message_id)


async def shop_callback(update, context):
    query = update.callback_query
    user = query.from_user
    data = query.data

    # ★★★ مالکیت پیام: فقط کسی که فروشگاه رو باز کرده ★★★
    shop_owner = context.user_data.get('shop_owner')
    if shop_owner and shop_owner != user.id:
        await safe_answer(query, "❌ این فروشگاه برای شما نیست!", show_alert=True)
        return

    await safe_answer(query)

    if data == "shop_close":
        try: await query.edit_message_text("🛒 فروشگاه بسته شد.")
        except: pass
        return

    if data == "shop_cancel":
        try:
            await query.edit_message_text("❌ خرید لغو شد.")
        except: pass
        return

    if data == "shop_main":
        await db.create_user(user.id, user.username, user.first_name)
        ud = await db.get_user(user.id)
        ball_info = cfg.BALL_TYPES.get(ud['ball_type'], cfg.BALL_TYPES[0])
        text = (
            f"🛒 *فروشگاه فوتبالی*\n\n"
            f"💰 دلار شما: `{ud['gold']}`\n"
            f"⚽ توپ فعلی: {ball_info['emoji']} {ball_info['name']}\n\n"
            f"👇 یک دسته را انتخاب کنید:"
        )
        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=shop_kb())
        except: pass
        return

    if data.startswith("shop_cat_"):
        category = data.replace("shop_cat_", "")
        cat_names = {'chance': 'شانس‌ها', 'ball': 'توپ‌ها', 'player': 'بازیکنان'}
        await db.create_user(user.id, user.username, user.first_name)
        ud = await db.get_user(user.id)

        text = f"🛒 *فروشگاه - {cat_names.get(category, category)}*\n\n💰 دلار شما: `{ud['gold']}`\n\n"
        if category == 'chance':
            text += "🎯 *شانس‌ها (۱ بار مصرف):*\n\n"
        elif category == 'ball':
            text += "⚽ *توپ‌ها:*\n\n"
            ball_info = cfg.BALL_TYPES.get(ud['ball_type'], cfg.BALL_TYPES[0])
            text += f"📦 توپ فعلی: {ball_info['emoji']} {ball_info['name']}"
            if ud['ball_type'] > 0:
                text += f"\n📊 استهلاک: {ud['ball_durability']} بازی دیگه"
            text += f"\n🛍️ تعداد خرید: {ud['ball_purchases']}/{cfg.MAX_BALL_PURCHASES}\n\n"
        elif category == 'player':
            text += "⚽ *بازیکنان (تأثیر دائمی در مدت زمان):*\n\n"
            # نمایش بازیکن فعلی اگه داره
            player_boosts = await db.get_active_player_boosts(user.id)
            if player_boosts:
                import time as _t
                remaining = player_boosts['until'] - int(_t.time())
                days = remaining // 86400
                hours = (remaining % 86400) // 3600
                text += f"⭐ بازیکن فعلی: *{player_boosts['name']}*\n"
                text += f"⏳ زمان باقی‌مانده: {days} روز و {hours} ساعت\n\n"
            else:
                text += "❌ شما بازیکن فعلی ندارید\n\n"

        for key, item in cfg.SHOP_ITEMS.items():
            if item.get('category') == category:
                text += f"{item['emoji']} *{item['name']}* - `{item['price']}` دلار\n   {item['desc']}\n"
                if item.get('category') == 'ball':
                    dur_range = cfg.BALL_DURABILITY.get(item['value'], (10, 20))
                    text += f"   📊 استهلاک: {dur_range[0]}-{dur_range[1]} بازی\n"
                text += "\n"
        text += "👇 برای خرید روی دکمه مورد نظر بزن:"

        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=shop_category_kb(category))
        except: pass
        return

    if data.startswith("shop_buy_"):
        item_key = data.replace("shop_buy_", "")
        item = cfg.SHOP_ITEMS.get(item_key)
        if not item:
            await safe_answer(query, "آیتم یافت نشد!", show_alert=True)
            return

        await db.create_user(user.id, user.username, user.first_name)
        ud = await db.get_user(user.id)

        # ذخیره متن قبلی برای بازگشت (قبل از هر چک)
        original_text = query.message.text or ""
        original_kb = query.message.reply_markup

        # ★★★ زمین بازی حذف شد - همه می‌تونن همه توپ‌ها رو خریداری کنن ★★★

        # ★★★ چک پول - تغییر پیام به مدت ۵ ثانیه ★★★
        if ud['gold'] < item['price']:
            error_text = (
                f"😤 *پول نداری!*\n\n"
                f"💰 شما: `{ud['gold']}` دلار\n"
                f"💰 نیاز: `{item['price']}` دلار\n\n"
                f"💡 برو سوووو بگو و پول دربیار!"
            )
            try:
                await query.edit_message_text(error_text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            # بعد از ۵ ثانیه برگرد به صفحه قبلی
            asyncio.create_task(_revert_message(query, original_text, original_kb, 5))
            return

        # ★★★ محدودیت خرید توپ (حداکثر ۳ تا) ★★★
        if item['type'] == 'ball':
            if ud['ball_purchases'] >= cfg.MAX_BALL_PURCHASES:
                error_text = (
                    f"😤 *محدودیت خرید!*\n\n"
                    f"🛍️ شما {cfg.MAX_BALL_PURCHASES} تا توپ خریدی!\n"
                    f"صبر کن تا بشکنن!\n\n"
                    f"💡 برو توپ بازی کن!"
                )
                try:
                    await query.edit_message_text(error_text, parse_mode=ParseMode.MARKDOWN)
                except: pass
                asyncio.create_task(_revert_message(query, original_text, original_kb, 5))
                return
            if ud['ball_type'] == item['value']:
                error_text = "😤 این توپ رو خودت داری!"
                try:
                    await query.edit_message_text(error_text, parse_mode=ParseMode.MARKDOWN)
                except: pass
                asyncio.create_task(_revert_message(query, original_text, original_kb, 5))
                return

        # ★★★ محدودیت خرید بازیکن (فقط یکی) ★★★
        if item['type'] == 'player':
            player_boosts = await db.get_active_player_boosts(user.id)
            if player_boosts:
                error_text = (
                    f"😤 *شما قبلاً بازیکن خریدی!*\n\n"
                    f"⭐ {player_boosts['name']}\n"
                    f"صبر کن تا تموم شه!"
                )
                try:
                    await query.edit_message_text(error_text, parse_mode=ParseMode.MARKDOWN)
                except: pass
                asyncio.create_task(_revert_message(query, original_text, original_kb, 5))
                return

        text = (
            f"🛒 *تأیید خرید*\n\n"
            f"{item['emoji']} *{item['name']}*\n"
            f"📝 {item['desc']}\n"
            f"💰 قیمت: `{item['price']}` دلار\n"
            f"💰 طلا شما: `{ud['gold']}`\n"
            f"💰 طلا بعد از خرید: `{ud['gold'] - item['price']}`\n\n"
        )
        if item['type'] == 'ball':
            dur_range = cfg.BALL_DURABILITY.get(item['value'], (10, 20))
            text += f"📊 استهلاک: بین {dur_range[0]} تا {dur_range[1]} بازی\n\n"
        elif item['type'] == 'player':
            text += f"⚽ گل: +{item['goal_boost']*100:.0f}%\n"
            text += f"🔥 برگردان: +{item['comeback_boost']*100:.0f}%\n"
            text += f"🎯 هتریک: +{item['hatrick_boost']*100:.0f}%\n\n"
        text += "⚠️ آیا مطمئن هستید؟"

        try: await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=shop_confirm_kb(item_key))
        except: pass
        return

    if data.startswith("shop_confirm_"):
        item_key = data.replace("shop_confirm_", "")
        item = cfg.SHOP_ITEMS.get(item_key)
        if not item:
            await safe_answer(query, "آیتم یافت نشد!", show_alert=True)
            return

        await db.create_user(user.id, user.username, user.first_name)
        ud = await db.get_user(user.id)
        if ud['gold'] < item['price']:
            await safe_answer(query,
                f"❌ پول کافی نداری!\n💰 شما: {ud['gold']} | نیاز: {item['price']}\n💡 برو سوووو بگو و پول دربیار!",
                show_alert=True
            )
            return

        # ★★★ چک محدودیت خرید شانس: فقط ۱ عدد از هر نوع ★★★
        if item['type'] in ('goal_boost', 'comeback_boost', 'hatrick_boost'):
            # اگه کاربر قبلاً این شانس رو داره و هنوز مصرف نشده
            current_boost = ud.get(item['type'], 0)
            if current_boost > 0:
                await safe_answer(query,
                    f"❌ شما قبلاً این شانس رو خریدی!\n💡 اول مصرفش کن، بعد دوباره بخر.",
                    show_alert=True
                )
                return

        success, msg = await db.purchase_shop_item(user.id, item_key, item['price'], item['type'], item['value'], item)

        if success:
            if item['type'] == 'ball':
                text = (
                    f"✅ *خرید موفق!*\n\n"
                    f"{item['emoji']} *{item['name']}*\n"
                    f"💰 کسر شد: `{item['price']}` دلار\n"
                    f"📝 {item['desc']}\n\n"
                    f"🎯 توپ جدید شما فعال شد!\n"
                    f"👇 حالا می‌تونی با دستور «توپ بازی» بازی کنی!"
                )
            elif item['type'] == 'player':
                text = (
                    f"✅ *خرید موفق!*\n\n"
                    f"{item['emoji']} *{item['name']}*\n"
                    f"💰 کسر شد: `{item['price']}` دلار\n"
                    f"📝 {item['desc']}\n\n"
                    f"⭐ بازیکن شما فعال شد!\n"
                    f"⚽ گل: +{item['goal_boost']*100:.0f}%\n"
                    f"🔥 برگردان: +{item['comeback_boost']*100:.0f}%\n"
                    f"🎯 هتریک: +{item['hatrick_boost']*100:.0f}%"
                )
            else:
                text = (
                    f"✅ *خرید موفق!*\n\n"
                    f"{item['emoji']} *{item['name']}*\n"
                    f"💰 کسر شد: `{item['price']}` دلار\n"
                    f"📝 {item['desc']}\n\n"
                    f"🎯 شانس شما در بازی بعدی فعال خواهد شد!"
                )
            # ★★★ بازگشت خودکار به صفحه قبلی بعد از ۱۰ ثانیه ★★★
            # ★★★ بازگشت به صفحه اصلی فروشگاه بعد از ۱۰ ثانیه ★★★
            try:
                await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            asyncio.create_task(_revert_to_main_shop(query, 10))
        else:
            text = f"❌ خرید ناموفق!\n📝 {msg}"
            original_text = query.message.text or ""
            original_kb = query.message.reply_markup
            try:
                await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN)
            except: pass
            asyncio.create_task(_revert_message(query, original_text, original_kb, 5))
