# -*- coding: utf-8 -*-
"""توابع کمکی پاتبال v5"""
import re, time, random
import config as cfg
import core.database as db


async def send_typing(context, chat_id):
    try: await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    except: pass

def is_sooo_message(text):
    if not text: return False
    return bool(re.match(r'^\s*سو{3,}\s*$', text.strip()))

def is_basketball_emoji(text):
    return bool(text and cfg.BALL_TYPES[1]["emoji"] in text.strip())  # 🏀

def is_football_emoji(text):
    if not text: return False
    # ⚽ ولی نه وقتی که توپ بازی نیست
    return "⚽" in text.strip()

def format_time(seconds):
    if seconds < 0: seconds = 0
    return f"{seconds//60:02d}:{seconds%60:02d}"

def format_remaining_time(until):
    diff = until - int(time.time())
    if diff <= 0: return "0 دقیقه"
    d, h, m = diff//86400, (diff%86400)//3600, (diff%3600)//60
    parts = []
    if d: parts.append(f"{d} روز")
    if h: parts.append(f"{h} ساعت")
    if m and not d: parts.append(f"{m} دقیقه")
    return " ".join(parts) if parts else "کمتر از یک دقیقه"

def get_cooldown_remaining(last_time, cooldown_min):
    return max(0, cooldown_min*60 - (int(time.time()) - last_time))

def random_chance(p): return random.random() < p
def get_random_range(a, b): return random.randint(a, b)

def calculate_goal_chance(level, boost=0):
    return min(level*0.03 + boost, 0.8)

def get_rare_event():
    return random.choices(['injury','hard_foul','hatrick','comeback','none'], weights=[5,5,10,8,72], k=1)[0]

def is_admin(user_id): return user_id == cfg.ADMIN_ID

async def is_group_owner(user_id, group_id):
    g = await db.get_group(group_id)
    return bool(g and g['owner_id'] == user_id)

async def is_chat_admin(context, user_id, chat_id):
    """چک می‌کنه آیا کاربر ادمین یا مالک گپ تلگرام هست"""
    # ادمین کل همیشه True
    if user_id == cfg.ADMIN_ID:
        return True
    try:
        mi = await context.bot.get_chat_member(chat_id, user_id)
        return mi.status in ['administrator', 'creator']
    except:
        return False

async def check_user_level(user_id, min_level):
    u = await db.get_user(user_id)
    return bool(u and u['level'] >= min_level)

def get_next_level_info(level, points):
    if level >= 10:
        return {'is_max':True, 'progress_pct':100.0, 'next_level':10, 'next_threshold':points, 'remaining':0}
    nl = level + 1
    nt = cfg.LEVEL_THRESHOLDS.get(nl, 0)
    ct = cfg.LEVEL_THRESHOLDS.get(level, 0)
    total = nt - ct
    pct = ((points - ct) / total * 100) if total > 0 else 0
    return {'is_max':False, 'next_level':nl, 'next_threshold':nt, 'current_threshold':ct, 'remaining':nt-points, 'progress_pct':max(0, min(100, pct))}

def get_next_group_level_info(level, count):
    if level >= 10:
        return {'is_max':True, 'progress_pct':100.0, 'next_level':10, 'next_threshold':count, 'remaining':0}
    nl = level + 1
    nt = cfg.GROUP_LEVEL_THRESHOLDS.get(nl, 0)
    ct = cfg.GROUP_LEVEL_THRESHOLDS.get(level, 0)
    total = nt - ct
    pct = ((count - ct) / total * 100) if total > 0 else 0
    return {'is_max':False, 'next_level':nl, 'next_threshold':nt, 'current_threshold':ct, 'remaining':nt-count, 'progress_pct':max(0, min(100, pct))}

def make_progress_bar(pct, length=10):
    pct = max(0, min(100, pct))
    f = int(pct/100*length)
    return f"[{'█'*f}{'░'*(length-f)}] {pct:.1f}%"

def sanitize_team_name(name):
    name = name.strip()
    if len(name) < 5: return None, "نام تیم باید حداقل ۵ کاراکتر باشد"
    if len(name) > 30: return None, "نام تیم باید حداکثر ۳۰ کاراکتر باشد"
    return name, None

def get_ball_info(ball_type):
    return cfg.BALL_TYPES.get(ball_type, cfg.BALL_TYPES[0])

def get_ball_cooldown(ball_type):
    return get_ball_info(ball_type)['cooldown_min']


async def is_member_of_channel(context, user_id, channel_id):
    """بررسی عضویت کاربر در کانال"""
    try:
        member = await context.bot.get_chat_member(chat_id=channel_id, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False


async def check_channel_membership(update, context):
    """چک عضویت در کانال الزامی - سخت‌گیرانه"""
    user = update.effective_user
    if not user:
        return True
    if is_admin(user.id):
        return True  # ادمین معاف

    is_member = await is_member_of_channel(context, user.id, cfg.REQUIRED_CHANNEL)
    if not is_member:
        channel_link = f"https://t.me/c/{str(cfg.REQUIRED_CHANNEL)[4:]}" if str(cfg.REQUIRED_CHANNEL).startswith('-100') else f"https://t.me/{cfg.REQUIRED_CHANNEL}"
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("📢 عضویت در کانال", url=channel_link),
            InlineKeyboardButton("✅ عضو شدم", callback_data="verify_channel")
        ]])
        if update.message:
            await safe_reply(update.message,
                f"📢 *عضویت در کانال الزامی است!*\n\n"
                f"برای استفاده از ربات، اول باید در کانال ما عضو بشی!\n\n"
                f"👇 روی دکمه زیر بزن و عضو شو، بعد دکمه «عضو شدم» رو بزن:",
                parse_mode='Markdown',
                reply_markup=kb,
                reply_to_message_id=update.message.message_id
            )
        return False
    return True


async def verify_channel_callback(update, context):
    """هندلر دکمه تأیید عضویت"""
    query = update.callback_query
    user = query.from_user

    await safe_answer(query)

    is_member = await is_member_of_channel(context, user.id, cfg.REQUIRED_CHANNEL)
    if is_member:
        await safe_edit(query,
            "✅ *عضویت شما تأیید شد!*\n\nحالا می‌تونی از ربات استفاده کنی! 🎉",
            parse_mode='Markdown'
        )
    else:
        await safe_answer(query, "❌ هنوز عضو نشدی! اول عضو شو!", show_alert=True)


async def safe_answer(query, text=None, show_alert=False):
    """پاسخ امن به callback query - retry در صورت timeout"""
    for attempt in range(3):
        try:
            await query.answer(text, show_alert=show_alert)
            return True
        except Exception as e:
            if "Query is too old" in str(e):
                return False  # دیگه فایده نداره
            if "Timed out" in str(e) or "timeout" in str(e).lower():
                import asyncio
                await asyncio.sleep(1)
                continue
            return False
    return False


async def safe_send_message(context, chat_id, text, **kwargs):
    """ارسال امن پیام - retry در صورت timeout، هیچوقت crash نمی‌کنه"""
    for attempt in range(3):
        try:
            return await context.bot.send_message(chat_id=chat_id, text=text, **kwargs)
        except Exception as e:
            if "Timed out" in str(e) or "timeout" in str(e).lower():
                import asyncio
                await asyncio.sleep(2)
                continue
            # هر خطای دیگه - return None به جای raise
            return None
    return None


async def safe_edit(query, text, **kwargs):
    """ویرایش امن پیام - retry در صورت timeout، هیچوقت crash نمی‌کنه"""
    for attempt in range(3):
        try:
            return await query.edit_message_text(text, **kwargs)
        except Exception as e:
            if "Message is not modified" in str(e):
                return None
            if "Timed out" in str(e) or "timeout" in str(e).lower():
                import asyncio
                await asyncio.sleep(2)
                continue
            return None
    return None


async def safe_reply(message, text, **kwargs):
    """پاسخ امن به پیام - retry در صورت timeout، هیچوقت crash نمی‌کنه"""
    for attempt in range(3):
        try:
            return await message.reply_text(text, **kwargs)
        except Exception as e:
            if "Timed out" in str(e) or "timeout" in str(e).lower():
                import asyncio
                await asyncio.sleep(2)
                continue
            # هر خطای دیگه - return None به جای raise
            return None
    return None


async def safe_delete_message(context, chat_id, message_id):
    """حذف امن پیام - retry در صورت timeout"""
    for attempt in range(3):
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
            return True
        except Exception as e:
            err = str(e)
            if "Timed out" in err or "timeout" in err.lower():
                import asyncio
                await asyncio.sleep(2)
                continue
            # خطاهایی که قابل حل نیستن (مثلاً پیام پیدا نشد)
            return False
    return False


async def send_and_log(context, chat_id, text, **kwargs):
    """ارسال پیام و ثبت در لاگ - امن"""
    sent = await safe_send_message(context, chat_id, text, **kwargs)
    if sent:
        try:
            import core.database as db
            await db.log_bot_message(chat_id, sent.message_id)
        except:
            pass
    return sent
