# -*- coding: utf-8 -*-
"""دیتابیس ربات پاتبال v5"""
import aiosqlite
import time
import config as cfg

_db = None

# ===== وضعیت‌های فعال بازی =====
ACTIVE_GAME_STATUSES = ('team_select', 'referee_select', 'referee_vote', 'preparing', 'playing')


async def init_db():
    global _db
    _db = await aiosqlite.connect(cfg.DB_PATH)
    _db.row_factory = aiosqlite.Row

    await _db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT, first_name TEXT, custom_name TEXT,
        level INTEGER DEFAULT 1, points INTEGER DEFAULT 0, gold INTEGER DEFAULT 0,
        red_cards INTEGER DEFAULT 0, yellow_cards INTEGER DEFAULT 0, goals INTEGER DEFAULT 0,
        team_id INTEGER, is_blocked INTEGER DEFAULT 0, blocked_until INTEGER DEFAULT 0, block_reason TEXT,
        last_sooo_time INTEGER DEFAULT 0, last_basketball_time INTEGER DEFAULT 0,
        last_ballgame_time INTEGER DEFAULT 0, ball_type INTEGER DEFAULT 0,
        ball_durability INTEGER DEFAULT 0, ball_purchases INTEGER DEFAULT 0,
        last_theft_time INTEGER DEFAULT 0, last_duel_time INTEGER DEFAULT 0,
        duel_count_today INTEGER DEFAULT 0, duel_date TEXT,
        duels_played INTEGER DEFAULT 0, duels_won INTEGER DEFAULT 0,
        last_riddle_time INTEGER DEFAULT 0,
        last_daily_reward_date TEXT,
        goal_boost REAL DEFAULT 0, comeback_boost REAL DEFAULT 0, hatrick_boost REAL DEFAULT 0,
        player_name TEXT, player_until INTEGER DEFAULT 0,
        player_goal_boost REAL DEFAULT 0, player_comeback_boost REAL DEFAULT 0, player_hatrick_boost REAL DEFAULT 0,
        stolen_balls TEXT DEFAULT '',  -- JSON: [{type, durability}, ...]
        field_level INTEGER DEFAULT 0, field_started_at INTEGER DEFAULT 0, field_complete_at INTEGER DEFAULT 0,
        games_played INTEGER DEFAULT 0, games_won INTEGER DEFAULT 0,
        shop_purchases INTEGER DEFAULT 0, sooo_count INTEGER DEFAULT 0,
        created_at INTEGER DEFAULT 0, updated_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS groups (
        group_id INTEGER PRIMARY KEY, title TEXT, owner_id INTEGER,
        team_name TEXT, team_emoji TEXT, is_active INTEGER DEFAULT 1,
        sooo_count INTEGER DEFAULT 0, group_level INTEGER DEFAULT 1, created_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS games (
        id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER,
        status TEXT DEFAULT 'team_select',
        started_at INTEGER DEFAULT 0, ended_at INTEGER DEFAULT 0, duration_min INTEGER DEFAULT 0,
        team_a_name TEXT, team_b_name TEXT,
        score_a INTEGER DEFAULT 0, score_b INTEGER DEFAULT 0,
        current_team TEXT DEFAULT 'A', current_player_id INTEGER,
        referee_id INTEGER DEFAULT 0, is_custom INTEGER DEFAULT 0,
        message_id INTEGER DEFAULT 0, current_turn_message_id INTEGER DEFAULT 0,
        referee_attempts INTEGER DEFAULT 0,
        team_select_message_id INTEGER DEFAULT 0, referee_vote_message_id INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS game_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT, game_id INTEGER, user_id INTEGER, team TEXT, joined_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS bot_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER, message_id INTEGER, created_at INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS penalties (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, type TEXT, reason TEXT, days INTEGER, until INTEGER, created_at INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS shop_purchases (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, item_key TEXT, price INTEGER, purchased_at INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS lotteries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admin_id INTEGER,
        scheduled_time INTEGER,
        status TEXT DEFAULT 'active',
        winners TEXT,
        created_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS lottery_participants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lottery_id INTEGER,
        user_id INTEGER,
        joined_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS worldcups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        status TEXT DEFAULT 'created',
        start_time INTEGER DEFAULT 0,
        registration_end INTEGER DEFAULT 0,
        created_at INTEGER DEFAULT 0,
        winner_group_id INTEGER DEFAULT 0,
        champion_name TEXT DEFAULT '',
        current_day INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS wc_teams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wc_id INTEGER,
        group_id INTEGER,
        team_name TEXT,
        confirmed INTEGER DEFAULT 0,
        eliminated INTEGER DEFAULT 0,
        registered_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS wc_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        team_id INTEGER,
        user_id INTEGER,
        goals INTEGER DEFAULT 0,
        cards_yellow INTEGER DEFAULT 0,
        cards_red INTEGER DEFAULT 0,
        registered_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS wc_matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        wc_id INTEGER,
        match_day INTEGER DEFAULT 0,
        team_a_id INTEGER DEFAULT 0,
        team_b_id INTEGER DEFAULT 0,
        status TEXT DEFAULT 'scheduled',
        score_a INTEGER DEFAULT 0,
        score_b INTEGER DEFAULT 0,
        winner_id INTEGER DEFAULT 0,
        match_time INTEGER DEFAULT 0,
        is_final INTEGER DEFAULT 0,
        played_at INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount INTEGER,
        return_amount INTEGER,
        deposit_time INTEGER,
        return_time INTEGER,
        status TEXT DEFAULT 'pending',
        deposit_date TEXT
    );
    """)

    # مهاجرت ستون‌ها
    for col, default in [('last_ballgame_time',0),('ball_type',0),('sooo_count',0),('games_played',0),('games_won',0),('shop_purchases',0),('goal_boost',0),('comeback_boost',0),('hatrick_boost',0),('last_daily_reward_date',''),('ball_durability',0),('ball_purchases',0),('last_theft_time',0),('last_duel_time',0),('duel_count_today',0),('duels_played',0),('duels_won',0),('last_riddle_time',0),('last_typist_time',0)]:
        try:
            if col == 'last_daily_reward_date':
                await _db.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT ''")
            else:
                await _db.execute(f"ALTER TABLE users ADD COLUMN {col} INTEGER DEFAULT {default}")
        except: pass
    # custom_name
    try: await _db.execute("ALTER TABLE users ADD COLUMN custom_name TEXT DEFAULT ''")
    except: pass
    try: await _db.execute("ALTER TABLE users ADD COLUMN duel_date TEXT DEFAULT ''")
    except: pass
    # فیلدهای بازیکن
    for col, default in [('player_name', "''"), ('player_until', 0), ('player_goal_boost', 0), ('player_comeback_boost', 0), ('player_hatrick_boost', 0), ('stolen_balls', "''"), ('field_level', 0), ('field_started_at', 0), ('field_complete_at', 0)]:
        try:
            if col in ('player_name', 'stolen_balls'):
                await _db.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT ''")
            else:
                await _db.execute(f"ALTER TABLE users ADD COLUMN {col} {'REAL' if 'boost' in col else 'INTEGER'} DEFAULT {default}")
        except: pass
    for col in ['sooo_count','group_level']:
        try: await _db.execute(f"ALTER TABLE groups ADD COLUMN {col} INTEGER DEFAULT 0")
        except: pass
    for col in ['current_turn_message_id','referee_attempts','team_select_message_id','referee_vote_message_id','extra_time_done','penalty_done','timeout_count']:
        try: await _db.execute(f"ALTER TABLE games ADD COLUMN {col} INTEGER DEFAULT 0")
        except: pass

    await _db.commit()

    # ادمین - با زمین بازی کامل
    now = int(time.time())
    await _db.execute("INSERT OR IGNORE INTO users (user_id,username,first_name,level,points,gold,field_level,field_complete_at,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (cfg.ADMIN_ID,"elon_musk","Elon musk",cfg.ADMIN_DEFAULT_LEVEL,cfg.ADMIN_DEFAULT_POINTS,cfg.ADMIN_DEFAULT_GOLD,4,1,now,now))
    await _db.execute("UPDATE users SET level=?,points=?,gold=?,field_level=4,field_complete_at=1 WHERE user_id=?",
        (cfg.ADMIN_DEFAULT_LEVEL,cfg.ADMIN_DEFAULT_POINTS,cfg.ADMIN_DEFAULT_GOLD,cfg.ADMIN_ID))
    await _db.commit()


def get_db():
    return _db


# ===== کاربران =====
async def get_user(user_id):
    db = get_db()
    async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def create_user(user_id, username="", first_name=""):
    db = get_db()
    now = int(time.time())
    await db.execute("INSERT OR IGNORE INTO users (user_id,username,first_name,created_at,updated_at) VALUES (?,?,?,?,?)",
        (user_id, username or "", first_name or "", now, now))
    await db.commit()
    return await get_user(user_id)

async def update_user(user_id, **kw):
    db = get_db()
    kw['updated_at'] = int(time.time())
    s = ", ".join(f"{k}=?" for k in kw)
    v = list(kw.values()) + [user_id]
    await db.execute(f"UPDATE users SET {s} WHERE user_id=?", v)
    await db.commit()

async def add_points(user_id, points, gold=0):
    u = await get_user(user_id)
    if not u: return None
    np = max(0, u['points'] + points)
    ng = max(0, u['gold'] + gold)
    nl = calculate_level(np)
    ol = u['level']
    await update_user(user_id, points=np, gold=ng, level=nl)
    return {'leveled_up': nl>ol, 'old_level':ol, 'new_level':nl, 'points_gained':points, 'gold_gained':gold, 'new_points':np, 'new_gold':ng}

def calculate_level(points):
    lv = 1
    for l, t in sorted(cfg.LEVEL_THRESHOLDS.items()):
        if points >= t: lv = l
        else: break
    return min(lv, 10)

def calculate_group_level(sooo):
    lv = 1
    for l, t in sorted(cfg.GROUP_LEVEL_THRESHOLDS.items()):
        if sooo >= t: lv = l
        else: break
    return min(lv, 10)

async def set_level(user_id, level):
    level = max(1, min(10, level))
    await update_user(user_id, level=level, points=cfg.LEVEL_THRESHOLDS.get(level, 0))

async def is_user_blocked(user_id):
    u = await get_user(user_id)
    if not u or not u['is_blocked']: return False
    if u['blocked_until'] == 0: return True
    if u['blocked_until'] > int(time.time()): return True
    await update_user(user_id, is_blocked=0, blocked_until=0, block_reason="")
    return False

async def block_user(user_id, reason="", until=0):
    await update_user(user_id, is_blocked=1, blocked_until=until, block_reason=reason)

async def unblock_user(user_id):
    await update_user(user_id, is_blocked=0, blocked_until=0, block_reason="")


# ===== گروه‌ها =====
async def get_group(group_id):
    db = get_db()
    async with db.execute("SELECT * FROM groups WHERE group_id=?", (group_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def create_group(group_id, title="", owner_id=0):
    db = get_db()
    now = int(time.time())
    await db.execute("INSERT OR IGNORE INTO groups (group_id,title,owner_id,created_at) VALUES (?,?,?,?)",
        (group_id, title, owner_id, now))
    await db.commit()
    return await get_group(group_id)

async def update_group(group_id, **kw):
    db = get_db()
    s = ", ".join(f"{k}=?" for k in kw)
    v = list(kw.values()) + [group_id]
    await db.execute(f"UPDATE groups SET {s} WHERE group_id=?", v)
    await db.commit()

async def get_all_groups():
    db = get_db()
    async with db.execute("SELECT * FROM groups WHERE is_active=1") as c:
        return [dict(r) for r in await c.fetchall()]

async def increment_group_sooo(group_id):
    g = await get_group(group_id)
    if not g: return None
    nc = g['sooo_count'] + 1
    nl = calculate_group_level(nc)
    ol = g['group_level']
    await update_group(group_id, sooo_count=nc, group_level=nl)
    return {'leveled_up': nl>ol, 'old_level':ol, 'new_level':nl, 'new_count':nc}

async def set_group_level(group_id, level):
    level = max(1, min(10, level))
    await update_group(group_id, group_level=level, sooo_count=cfg.GROUP_LEVEL_THRESHOLDS.get(level, 0))


# ===== بازی‌ها =====
async def create_game(group_id, referee_id=0, is_custom=False, duration_min=0):
    db = get_db()
    now = int(time.time())
    cur = await db.execute(
        "INSERT INTO games (group_id, status, started_at, duration_min, referee_id, is_custom) VALUES (?, 'team_select', ?, ?, ?, ?)",
        (group_id, now, duration_min, referee_id, 1 if is_custom else 0)
    )
    await db.commit()
    return cur.lastrowid

async def get_game(game_id):
    db = get_db()
    async with db.execute("SELECT * FROM games WHERE id=?", (game_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def get_active_game(group_id):
    """★★★ تابع اصلی - شامل همه وضعیت‌های فعال ★★★"""
    db = get_db()
    placeholders = ",".join("?" * len(ACTIVE_GAME_STATUSES))
    async with db.execute(
        f"SELECT * FROM games WHERE group_id=? AND status IN ({placeholders}) ORDER BY id DESC LIMIT 1",
        (group_id, *ACTIVE_GAME_STATUSES)
    ) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def update_game(game_id, **kw):
    db = get_db()
    s = ", ".join(f"{k}=?" for k in kw)
    v = list(kw.values()) + [game_id]
    await db.execute(f"UPDATE games SET {s} WHERE id=?", v)
    await db.commit()

async def add_game_player(game_id, user_id, team):
    db = get_db()
    await db.execute("INSERT INTO game_players (game_id,user_id,team,joined_at) VALUES (?,?,?,?)",
        (game_id, user_id, team, int(time.time())))
    await db.commit()

async def remove_game_player(game_id, user_id):
    db = get_db()
    await db.execute("DELETE FROM game_players WHERE game_id=? AND user_id=?", (game_id, user_id))
    await db.commit()

async def update_game_player_team(game_id, user_id, team):
    db = get_db()
    await db.execute("UPDATE game_players SET team=? WHERE game_id=? AND user_id=?", (team, game_id, user_id))
    await db.commit()

async def get_game_players(game_id, team=None):
    db = get_db()
    if team:
        async with db.execute("SELECT * FROM game_players WHERE game_id=? AND team=?", (game_id, team)) as c:
            return [dict(r) for r in await c.fetchall()]
    async with db.execute("SELECT * FROM game_players WHERE game_id=?", (game_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def get_player_team(game_id, user_id):
    db = get_db()
    async with db.execute("SELECT * FROM game_players WHERE game_id=? AND user_id=?", (game_id, user_id)) as c:
        r = await c.fetchone()
        return dict(r) if r else None


# ===== لیدربورد =====
async def get_top_users(limit=40, offset=0):
    db = get_db()
    async with db.execute("SELECT * FROM users WHERE is_blocked=0 ORDER BY points DESC, gold DESC LIMIT ? OFFSET ?", (limit, offset)) as c:
        return [dict(r) for r in await c.fetchall()]

async def count_users():
    db = get_db()
    async with db.execute("SELECT COUNT(*) as c FROM users") as c:
        r = await c.fetchone()
        return r['c'] if r else 0

async def get_all_users():
    db = get_db()
    async with db.execute("SELECT * FROM users ORDER BY user_id") as c:
        return [dict(r) for r in await c.fetchall()]


# ===== پیام‌های ربات =====
async def log_bot_message(group_id, message_id):
    db = get_db()
    await db.execute("INSERT INTO bot_messages (group_id,message_id,created_at) VALUES (?,?,?)", (group_id, message_id, int(time.time())))
    await db.commit()

async def get_bot_messages(group_id, max_age_hours=24):
    db = get_db()
    cutoff = int(time.time()) - max_age_hours * 3600
    async with db.execute("SELECT message_id FROM bot_messages WHERE group_id=? AND created_at>? ORDER BY id", (group_id, cutoff)) as c:
        return [r['message_id'] for r in await c.fetchall()]

async def clear_bot_messages(group_id):
    db = get_db()
    await db.execute("DELETE FROM bot_messages WHERE group_id=?", (group_id,))
    await db.commit()


# ===== مجازات =====
async def clear_penalties(user_id):
    db = get_db()
    await db.execute("DELETE FROM penalties WHERE user_id=?", (user_id,))
    await db.commit()


# ===== فروشگاه =====
async def purchase_shop_item(user_id, item_key, price, item_type, item_value, item=None):
    """خرید آیتم فروشگاه"""
    import random as _r
    u = await get_user(user_id)
    if not u: return False, "کاربر یافت نشد"
    if u['gold'] < price: return False, "طلا کافی نیست"
    ng = u['gold'] - price
    db = get_db()
    await db.execute("INSERT INTO shop_purchases (user_id,item_key,price,purchased_at) VALUES (?,?,?,?)",
        (user_id, item_key, price, int(time.time())))

    if item_type == 'ball':
        # ★★★ فقط ۱ توپ - اگه توپ داره نمی‌تونه بخره ★★★
        if u['ball_type'] > 0:
            return False, "شما قبلاً توپ خریدی! صبر کن تا بشکنه یا دزدیده بشه!"
        dur_range = cfg.BALL_DURABILITY.get(item_value, (10, 20))
        durability = _r.randint(dur_range[0], dur_range[1])
        await update_user(user_id, gold=ng, ball_type=item_value, ball_durability=durability,
                         ball_purchases=u['ball_purchases']+1, shop_purchases=u['shop_purchases']+1)
    elif item_type == 'player':
        # ★★★ خرید بازیکن ★★★
        # چک کردن اگه بازیکن فعلی داره
        if u.get('player_until', 0) and u['player_until'] > int(time.time()):
            return False, "شما قبلاً یه بازیکن خریدی! صبر کن تا تموم شه!"

        # محاسبه مدت زمان
        days = item.get('duration_days', 0)
        hours = item.get('duration_hours', 0)
        duration_sec = days * 86400 + hours * 3600
        until = int(time.time()) + duration_sec

        await update_user(user_id, gold=ng,
                         player_name=item_value,
                         player_until=until,
                         player_goal_boost=item.get('goal_boost', 0),
                         player_comeback_boost=item.get('comeback_boost', 0),
                         player_hatrick_boost=item.get('hatrick_boost', 0),
                         shop_purchases=u['shop_purchases']+1)
    else:
        cur = u.get(item_type, 0) or 0
        await update_user(user_id, gold=ng, **{item_type: cur + item_value}, shop_purchases=u['shop_purchases']+1)
    return True, "خرید موفق"


async def get_active_player_boosts(user_id):
    """گرفتن بوست‌های فعال بازیکن (اگه فعال باشه)"""
    u = await get_user(user_id)
    if not u: return None
    if not u.get('player_until', 0) or u['player_until'] <= int(time.time()):
        # بازیکن تموم شده
        if u.get('player_name'):
            await update_user(user_id, player_name='', player_until=0,
                            player_goal_boost=0, player_comeback_boost=0, player_hatrick_boost=0)
        return None
    return {
        'name': u['player_name'],
        'goal_boost': u.get('player_goal_boost', 0),
        'comeback_boost': u.get('player_comeback_boost', 0),
        'hatrick_boost': u.get('player_hatrick_boost', 0),
        'until': u['player_until'],
    }


async def decrement_ball_durability(user_id):
    """کاهش استهلاک توپ - اگه 0 شد توپ می‌شکنه و بهترین توپ دزدیده شده رو استفاده کنه"""
    u = await get_user(user_id)
    if not u or u['ball_type'] == 0:
        return None
    new_dur = u['ball_durability'] - 1
    if new_dur <= 0:
        # توپ شکست!
        old_ball = u['ball_type']
        await update_user(user_id, ball_type=0, ball_durability=0, ball_purchases=0)
        # ★★★ استفاده از بهترین توپ دزدیده شده ★★★
        best_stolen = await use_best_stolen_ball(user_id)
        if best_stolen:
            return {'broken': True, 'ball_type': old_ball, 'replaced': True, 'new_ball': best_stolen['type']}
        return {'broken': True, 'ball_type': old_ball, 'replaced': False}
    else:
        await update_user(user_id, ball_durability=new_dur)
        return {'broken': False, 'remaining': new_dur}


async def get_random_victim_with_ball(thief_id):
    """گرفتن یه کاربر تصادفی که توپ داره"""
    db = get_db()
    async with db.execute(
        "SELECT user_id, ball_type, ball_durability FROM users WHERE ball_type > 0 AND user_id != ? AND is_blocked = 0 ORDER BY RANDOM() LIMIT 1",
        (thief_id,)
    ) as c:
        r = await c.fetchone()
        return dict(r) if r else None


async def transfer_ball(from_id, to_id):
    """انتقال توپ از یک کاربر به دیگری (برای دزدی)
    اگه دزد توپ داره، توپ دزدیده شده به لیست اضافه می‌شه (حداکثر ۲ تا)
    اگه توپ نداره، مستقیم استفاده می‌کنه"""
    from_u = await get_user(from_id)
    if not from_u or from_u['ball_type'] == 0:
        return False
    ball_type = from_u['ball_type']
    durability = from_u['ball_durability']
    # قربانی توپش رو از دست می‌ده
    await update_user(from_id, ball_type=0, ball_durability=0, ball_purchases=0)
    # قربانی بهترین توپ دزدیده شده خودش رو استفاده کنه
    await use_best_stolen_ball(from_id)

    # دزد
    to_u = await get_user(to_id)
    if to_u:
        if to_u['ball_type'] == 0:
            # دزد توپ نداره → مستقیم استفاده کن
            await update_user(to_id, ball_type=ball_type, ball_durability=durability)
        else:
            # دزد توپ داره → به لیست دزدیده شده‌ها اضافه کن (حداکثر ۲)
            await add_stolen_ball(to_id, ball_type, durability)
    return True


# ===== جایزه روزانه =====
async def can_claim_daily(user_id):
    u = await get_user(user_id)
    if not u: return False
    return u['last_daily_reward_date'] != time.strftime("%Y-%m-%d")

async def claim_daily_reward(user_id, gold):
    u = await get_user(user_id)
    if not u: return False
    today = time.strftime("%Y-%m-%d")
    if u['last_daily_reward_date'] == today: return False
    await update_user(user_id, gold=u['gold']+gold, last_daily_reward_date=today)
    return True


# ===== آمار =====
async def get_total_goals():
    db = get_db()
    async with db.execute("SELECT SUM(goals) as t FROM users") as c:
        r = await c.fetchone()
        return r['t'] if r and r['t'] else 0

async def get_total_sooo():
    db = get_db()
    async with db.execute("SELECT SUM(sooo_count) as t FROM users") as c:
        r = await c.fetchone()
        return r['t'] if r and r['t'] else 0

async def get_total_games_played():
    db = get_db()
    async with db.execute("SELECT SUM(games_played) as t FROM users") as c:
        r = await c.fetchone()
        return r['t'] if r and r['t'] else 0

async def get_group_stats(group_id):
    g = await get_group(group_id)
    if not g: return None
    db = get_db()
    async with db.execute("SELECT COUNT(*) as c FROM users WHERE team_id=?", (group_id,)) as c:
        members = (await c.fetchone())['c']
    async with db.execute("SELECT SUM(points) as t FROM users WHERE team_id=?", (group_id,)) as c:
        tp = (await c.fetchone())['t'] or 0
    async with db.execute("SELECT SUM(goals) as t FROM users WHERE team_id=?", (group_id,)) as c:
        tg = (await c.fetchone())['t'] or 0
    async with db.execute("SELECT SUM(games_played) as t FROM users WHERE team_id=?", (group_id,)) as c:
        tgp = (await c.fetchone())['t'] or 0
    async with db.execute("SELECT SUM(sooo_count) as t FROM users WHERE team_id=?", (group_id,)) as c:
        ts = (await c.fetchone())['t'] or 0
    async with db.execute("SELECT COUNT(*) as c FROM games WHERE group_id=? AND status='ended'", (group_id,)) as c:
        gc = (await c.fetchone())['c']
    return {'group':g, 'members_count':members, 'total_points':tp, 'total_goals':tg, 'total_games':tgp, 'total_sooo':ts, 'games_count':gc}


# ===== قرعه کشی =====
async def create_lottery(admin_id, scheduled_time):
    db = get_db()
    now = int(time.time())
    cur = await db.execute("INSERT INTO lotteries (admin_id, scheduled_time, status, created_at) VALUES (?,?,?,?)",
        (admin_id, scheduled_time, 'active', now))
    await db.commit()
    return cur.lastrowid

async def get_active_lottery():
    db = get_db()
    async with db.execute("SELECT * FROM lotteries WHERE status='active' ORDER BY id DESC LIMIT 1") as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def join_lottery(lottery_id, user_id):
    db = get_db()
    # چک کردن قبلی
    async with db.execute("SELECT * FROM lottery_participants WHERE lottery_id=? AND user_id=?", (lottery_id, user_id)) as c:
        if await c.fetchone():
            return False
    await db.execute("INSERT INTO lottery_participants (lottery_id, user_id, joined_at) VALUES (?,?,?)",
        (lottery_id, user_id, int(time.time())))
    await db.commit()
    return True

async def get_lottery_participants(lottery_id):
    db = get_db()
    async with db.execute("SELECT * FROM lottery_participants WHERE lottery_id=?", (lottery_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def finish_lottery(lottery_id, winners):
    """winners: {1: user_id, 2: user_id, 3: user_id}"""
    import json
    db = get_db()
    await db.execute("UPDATE lotteries SET status='finished', winners=? WHERE id=?",
        (json.dumps(winners), lottery_id))
    await db.commit()

async def get_lottery(lottery_id):
    db = get_db()
    async with db.execute("SELECT * FROM lotteries WHERE id=?", (lottery_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None


# ===== تعداد اعضای واقعی گروپ (از دیتابیس) =====
async def get_group_member_count(group_id):
    """تعداد اعضایی که حداقل یک بار سووو گفتن"""
    db = get_db()
    async with db.execute("SELECT COUNT(DISTINCT user_id) as c FROM users WHERE team_id=?", (group_id,)) as c:
        r = await c.fetchone()
        return r['c'] if r else 0


# ===== توپ‌های خریداری شده =====
async def get_user_balls_info(user_id):
    """اطلاعات توپ‌های خریداری شده"""
    u = await get_user(user_id)
    if not u:
        return []
    db = get_db()
    async with db.execute(
        "SELECT item_key, COUNT(*) as count FROM shop_purchases WHERE user_id=? AND item_key LIKE 'ball_%' GROUP BY item_key",
        (user_id,)
    ) as c:
        rows = await c.fetchall()
    balls = []
    for r in rows:
        item = cfg.SHOP_ITEMS.get(r['item_key'])
        if item:
            balls.append({'name': item['name'], 'emoji': item['emoji'], 'count': r['count']})
    return balls



# ===== دوئل =====
async def can_duel(user_id):
    """بررسی آیا کاربر می‌تونه دوئل بده"""
    import time as _t
    u = await get_user(user_id)
    if not u: return False, "کاربر یافت نشد"
    today = _t.strftime("%Y-%m-%d")
    # ریست روزانه
    if u['duel_date'] != today:
        await update_user(user_id, duel_count_today=0, duel_date=today)
        u = await get_user(user_id)
    # چک تعداد
    if u['duel_count_today'] >= cfg.DUEL_MAX_DAILY:
        return False, f"😔 امروز {cfg.DUEL_MAX_DAILY} چالش دادی! فردا بیا!"
    # چک کاول دون
    remaining = _t.time() - u['last_duel_time']
    if remaining < cfg.DUEL_COOLDOWN_MIN * 60:
        mins = (cfg.DUEL_COOLDOWN_MIN * 60 - remaining) // 60
        secs = int((cfg.DUEL_COOLDOWN_MIN * 60 - remaining) % 60)
        return False, f"⏱️ هر {cfg.DUEL_COOLDOWN_MIN} دقیقه یک بار!\n⏳ {mins} دقیقه و {secs} ثانیه"
    return True, "OK"


async def increment_duel_count(user_id):
    """افزایش تعداد دوئل روزانه"""
    u = await get_user(user_id)
    if not u: return
    await update_user(user_id, duel_count_today=u['duel_count_today'] + 1, last_duel_time=int(time.time()))


async def record_duel_result(winner_id, loser_id):
    """ثبت نتیجه دوئل"""
    w = await get_user(winner_id)
    l = await get_user(loser_id)
    if w:
        await add_points(winner_id, cfg.DUEL_WIN_POINTS, cfg.DUEL_WIN_GOLD)
        await update_user(winner_id, duels_played=w['duels_played'] + 1, duels_won=w['duels_won'] + 1)
    if l:
        await add_points(loser_id, -cfg.DUEL_LOSE_POINTS, 0)
        await update_user(loser_id, duels_played=l['duels_played'] + 1)


# ===== توپ‌های دزدیده شده =====
import json as _json

async def add_stolen_ball(user_id, ball_type, durability):
    """اضافه کردن توپ دزدیده شده (حداکثر ۲ تا)"""
    u = await get_user(user_id)
    if not u:
        return False
    stolen = []
    try:
        stolen = _json.loads(u.get('stolen_balls', '') or '[]')
    except:
        stolen = []
    if len(stolen) >= 2:
        return False  #已达上限
    stolen.append({'type': ball_type, 'durability': durability})
    await update_user(user_id, stolen_balls=_json.dumps(stolen))
    return True


async def get_stolen_balls(user_id):
    """گرفتن لیست توپ‌های دزدیده شده"""
    u = await get_user(user_id)
    if not u:
        return []
    try:
        return _json.loads(u.get('stolen_balls', '') or '[]')
    except:
        return []


async def use_best_stolen_ball(user_id):
    """استفاده از بهترین توپ دزدیده شده (وقتی توپ فعلی شکست یا دزدیده شد)"""
    u = await get_user(user_id)
    if not u:
        return None
    stolen = []
    try:
        stolen = _json.loads(u.get('stolen_balls', '') or '[]')
    except:
        stolen = []
    if not stolen:
        return None
    # مرتب‌سازی بر اساس نوع توپ (بالاتر = بهتر)
    stolen.sort(key=lambda x: x['type'], reverse=True)
    best = stolen.pop(0)
    await update_user(user_id, ball_type=best['type'], ball_durability=best['durability'], stolen_balls=_json.dumps(stolen))
    return best


async def get_stolen_balls_count(user_id):
    """تعداد توپ‌های دزدیده شده"""
    stolen = await get_stolen_balls(user_id)
    return len(stolen)


# ===== بهترین گل‌زن‌های بازی =====
async def get_game_top_scorers(game_id, limit=3):
    """گرفتن بهترین گل‌زن‌های یک بازی"""
    conn = get_db()
    async with conn.execute(
        """SELECT gp.user_id, u.first_name, u.custom_name, u.goals
           FROM game_players gp
           JOIN users u ON gp.user_id = u.user_id
           WHERE gp.game_id = ?
           ORDER BY u.goals DESC
           LIMIT ?""",
        (game_id, limit)
    ) as c:
        rows = await c.fetchall()
        return [dict(r) for r in rows]


# ===== زمین بازی فوتبال =====
async def has_field(user_id):
    """آیا کاربر زمین بازی کامل داره؟ - همیشه True (زمین حذف شد)"""
    return True


async def get_field_info(user_id):
    """اطلاعات زمین بازی - همیشه کامل (زمین حذف شد)"""
    return {
        'level': 4,
        'started_at': 0,
        'complete_at': 1,
    }


async def start_field_construction(user_id, level):
    """شروع ساخت زمین بازی"""
    field_cfg = cfg.FIELD_LEVELS.get(level)
    if not field_cfg:
        return False
    now = int(time.time())
    complete_at = now + field_cfg['build_hours'] * 3600
    await update_user(user_id, field_level=level, field_started_at=now, field_complete_at=complete_at)
    return True


async def complete_field(user_id):
    """تکمیل زمین بازی (وقتی زمان ساخت تموم شد)"""
    u = await get_user(user_id)
    if not u:
        return False
    if u['field_complete_at'] == 1:
        return True  # قبلاً کامل شده
    if u['field_complete_at'] == 0 or u['field_level'] == 0:
        return False
    if u['field_complete_at'] > int(time.time()):
        return False  # هنوز زمان نرسیده
    await update_user(user_id, field_complete_at=1)
    return True


async def set_field(user_id, level, instant=True):
    """تنظیم زمین بازی (برای ادمین)"""
    if instant:
        await update_user(user_id, field_level=level, field_complete_at=1)
    else:
        await start_field_construction(user_id, level)
    return True


async def can_use_ball(user_id, ball_type):
    """آیا کاربر می‌تونه از این توپ استفاده کنه؟ (بر اساس سطح زمین)"""
    u = await get_user(user_id)
    if not u:
        return False
    if u['field_level'] == 0:
        return False
    field_cfg = cfg.FIELD_LEVELS.get(u['field_level'])
    if not field_cfg:
        return False
    return ball_type <= field_cfg['max_ball']


# ===== جام جهانی فوتبال =====
async def create_worldcup(start_time, registration_end):
    """ساخت جام جهانی جدید"""
    db = get_db()
    now = int(time.time())
    cur = await db.execute(
        "INSERT INTO worldcups (status, start_time, registration_end, created_at, current_day) VALUES ('announcement', ?, ?, ?, 0)",
        (start_time, registration_end, now)
    )
    await db.commit()
    return cur.lastrowid

async def get_active_worldcup():
    """گرفتن جام جهانی فعال"""
    db = get_db()
    async with db.execute("SELECT * FROM worldcups WHERE status IN ('announcement','registration','active') ORDER BY id DESC LIMIT 1") as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def get_worldcup(wc_id):
    db = get_db()
    async with db.execute("SELECT * FROM worldcups WHERE id=?", (wc_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def update_worldcup(wc_id, **kw):
    db = get_db()
    sets = ", ".join(f"{k}=?" for k in kw)
    vals = list(kw.values()) + [wc_id]
    await db.execute(f"UPDATE worldcups SET {sets} WHERE id=?", vals)
    await db.commit()

async def wc_register_team(wc_id, group_id, team_name):
    """ثبت تیم در جام جهانی"""
    db = get_db()
    now = int(time.time())
    # چک تکراری
    async with db.execute("SELECT * FROM wc_teams WHERE wc_id=? AND group_id=?", (wc_id, group_id)) as c:
        if await c.fetchone():
            return False
    cur = await db.execute(
        "INSERT INTO wc_teams (wc_id, group_id, team_name, registered_at) VALUES (?, ?, ?, ?)",
        (wc_id, group_id, team_name, now)
    )
    await db.commit()
    return cur.lastrowid

async def wc_add_player(team_id, user_id):
    """اضافه کردن بازیکن به تیم"""
    db = get_db()
    now = int(time.time())
    # چک تکراری
    async with db.execute("SELECT * FROM wc_players WHERE team_id=? AND user_id=?", (team_id, user_id)) as c:
        if await c.fetchone():
            return False
    await db.execute(
        "INSERT INTO wc_players (team_id, user_id, registered_at) VALUES (?, ?, ?)",
        (team_id, user_id, now)
    )
    await db.commit()
    return True

async def wc_get_team_by_group(wc_id, group_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_teams WHERE wc_id=? AND group_id=?", (wc_id, group_id)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def wc_get_team(team_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_teams WHERE id=?", (team_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def wc_get_team_players(team_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_players WHERE team_id=?", (team_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def wc_confirm_team(team_id):
    """تأیید نهایی تیم"""
    db = get_db()
    await db.execute("UPDATE wc_teams SET confirmed=1 WHERE id=?", (team_id,))
    await db.commit()

async def wc_get_all_teams(wc_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_teams WHERE wc_id=? ORDER BY registered_at", (wc_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def wc_get_confirmed_teams(wc_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_teams WHERE wc_id=? AND confirmed=1 AND eliminated=0 ORDER BY registered_at", (wc_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def wc_eliminate_team(team_id):
    db = get_db()
    await db.execute("UPDATE wc_teams SET eliminated=1 WHERE id=?", (team_id,))
    await db.commit()

async def wc_create_match(wc_id, match_day, team_a_id, team_b_id, match_time, is_final=0):
    db = get_db()
    cur = await db.execute(
        "INSERT INTO wc_matches (wc_id, match_day, team_a_id, team_b_id, match_time, is_final) VALUES (?, ?, ?, ?, ?, ?)",
        (wc_id, match_day, team_a_id, team_b_id, match_time, is_final)
    )
    await db.commit()
    return cur.lastrowid

async def wc_get_match(match_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_matches WHERE id=?", (match_id,)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def wc_get_today_match(wc_id, match_day):
    db = get_db()
    async with db.execute("SELECT * FROM wc_matches WHERE wc_id=? AND match_day=? AND status='scheduled' ORDER BY id LIMIT 1", (wc_id, match_day)) as c:
        r = await c.fetchone()
        return dict(r) if r else None

async def wc_update_match(match_id, **kw):
    db = get_db()
    sets = ", ".join(f"{k}=?" for k in kw)
    vals = list(kw.values()) + [match_id]
    await db.execute(f"UPDATE wc_matches SET {sets} WHERE id=?", vals)
    await db.commit()

async def wc_get_all_matches(wc_id):
    db = get_db()
    async with db.execute("SELECT * FROM wc_matches WHERE wc_id=? ORDER BY match_day", (wc_id,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def wc_get_top_scorers(wc_id, limit=10):
    """بهترین گل‌زن‌های جام"""
    db = get_db()
    async with db.execute(
        """SELECT wp.user_id, wp.goals, wp.cards_yellow, wp.cards_red,
                  t.team_name, u.first_name, u.custom_name
           FROM wc_players wp
           JOIN wc_teams t ON wp.team_id = t.id
           LEFT JOIN users u ON wp.user_id = u.user_id
           WHERE t.wc_id=? AND wp.goals > 0
           ORDER BY wp.goals DESC LIMIT ?""",
        (wc_id, limit)
    ) as c:
        return [dict(r) for r in await c.fetchall()]

async def wc_add_player_goal(player_id):
    """افزایش گل بازیکن"""
    db = get_db()
    await db.execute("UPDATE wc_players SET goals = goals + 1 WHERE id=?", (player_id,))
    await db.commit()

async def wc_add_yellow_card(team_id, user_id):
    """افزودن کارت زرد به بازیکن جام جهانی - برمی‌گردونه تعداد جدید"""
    db = get_db()
    await db.execute("UPDATE wc_players SET cards_yellow = cards_yellow + 1 WHERE team_id=? AND user_id=?", (team_id, user_id))
    await db.commit()
    async with db.execute("SELECT cards_yellow FROM wc_players WHERE team_id=? AND user_id=?", (team_id, user_id)) as c:
        r = await c.fetchone()
        return r['cards_yellow'] if r else 0

async def wc_reset_cards(team_id):
    """ریست کارت‌های زرد و قرمز تیم جام جهانی (بعد از پایان بازی)"""
    db = get_db()
    await db.execute("UPDATE wc_players SET cards_yellow=0, cards_red=0 WHERE team_id=?", (team_id,))
    await db.commit()

async def wc_add_red_card(team_id, user_id):
    """افزودن کارت قرمز به بازیکن جام جهانی"""
    db = get_db()
    await db.execute("UPDATE wc_players SET cards_red = cards_red + 1 WHERE team_id=? AND user_id=?", (team_id, user_id))
    await db.commit()

async def wc_count_teams(wc_id):
    db = get_db()
    async with db.execute("SELECT COUNT(*) as c FROM wc_teams WHERE wc_id=? AND confirmed=1", (wc_id,)) as c:
        r = await c.fetchone()
        return r['c'] if r else 0

async def wc_count_players(team_id):
    db = get_db()
    async with db.execute("SELECT COUNT(*) as c FROM wc_players WHERE team_id=?", (team_id,)) as c:
        r = await c.fetchone()
        return r['c'] if r else 0


# ===== سپرده گذاری =====
async def create_deposit(user_id, amount, return_amount, return_time):
    """ساخت سپرده جدید"""
    db = get_db()
    now = int(time.time())
    today = time.strftime("%Y-%m-%d")
    cur = await db.execute(
        "INSERT INTO deposits (user_id, amount, return_amount, deposit_time, return_time, status, deposit_date) VALUES (?, ?, ?, ?, ?, 'pending', ?)",
        (user_id, amount, return_amount, now, return_time, today)
    )
    await db.commit()
    return cur.lastrowid

async def get_deposit_count_today(user_id):
    """تعداد سپرده‌های امروز"""
    db = get_db()
    today = time.strftime("%Y-%m-%d")
    async with db.execute("SELECT COUNT(*) as c FROM deposits WHERE user_id=? AND deposit_date=?", (user_id, today)) as c:
        r = await c.fetchone()
        return r['c'] if r else 0

async def get_pending_deposits():
    """سپرده‌های در انتظار که زمانشون رسیده"""
    db = get_db()
    now = int(time.time())
    async with db.execute("SELECT * FROM deposits WHERE status='pending' AND return_time <= ?", (now,)) as c:
        return [dict(r) for r in await c.fetchall()]

async def complete_deposit(deposit_id):
    """تکمیل سپرده"""
    db = get_db()
    await db.execute("UPDATE deposits SET status='completed' WHERE id=?", (deposit_id,))
    await db.commit()

async def get_user_deposits(user_id, limit=10):
    """سپرده‌های کاربر"""
    db = get_db()
    async with db.execute("SELECT * FROM deposits WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)) as c:
        return [dict(r) for r in await c.fetchall()]
