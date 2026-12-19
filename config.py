# -*- coding: utf-8 -*-
"""تنظیمات ربات پاتبال v5"""
import os

# ★★★ توکن از متغیر محیطی خوانده می‌شود (در گیت‌هاب: GitHub Secrets) ★★★
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise RuntimeError(
        "❌ توکن بات پیدا نشد! متغیر محیطی BOT_TOKEN را تنظیم کن.\n"
        "   مثال:  export BOT_TOKEN='123456:ABC-xyz'  و بعد python main.py"
    )

ADMIN_ID = 8221980557
ADMIN_NAME = "Elon musk"
BOT_VERSION = "v49.0"

DB_PATH = "data/potbal.db"

ADMIN_DEFAULT_LEVEL = 10
ADMIN_DEFAULT_POINTS = 29000
ADMIN_DEFAULT_GOLD = 999999

# سوووو
SOOO_COOLDOWN_MIN = 7
SOOO_POINTS_MIN = 1
SOOO_POINTS_MAX = 3
SOOO_GOLD_MIN = 2
SOOO_GOLD_MAX = 5

SOOO_MESSAGES = [
    "🎉 سووو گفتی لینول رونالدو حال کرد :)\nبابتش {gold} دلار و {points} امتیاز گرفتی...\nدفعه بعدی(: {time} دقیقه بعد...",
    "🔥 بنازوم کریستیانو مسی عشق کرد بهت :)\nقهرمان! {gold} دلار و {points} امتیاز گرفتی...\nدفعه بعدی(: {time} دقیقه بعد...",
]

# بازی فوتبال (همیشگی - با دستور شروع بازی)
MAX_TEAM_MEMBERS = 10
GAME_TEAM_SELECT_SEC = 60     # ۱ دقیقه انتخاب تیم
GAME_REFEREE_SELECT_SEC = 60  # ۱ دقیقه انتخاب داور
GAME_PREP_TIME_SEC = 10       # ۱۰ ثانیه آمادگی
GAME_TURN_TIMEOUT_SEC = 20    # هر نوبت ۲۰ ثانیه
GAME_TURN_REST_SEC = 5        # ۵ ثانیه استراحت بین نوبت‌ها
GAME_DURATION_SEC = 420       # مدت کل بازی ۷ دقیقه
GAME_MIN_LEVEL = 3            # حداقل سطح برای بازی فوتبال

# داور
REFEREE_VOTE_TIME_SEC = 60
REFEREE_VOTE_MIN = 2
REFEREE_MIN_LEVEL = 6
REFEREE_MAX_ATTEMPTS = 1      # فقط ۱ تلاش - اگه داور انتخاب نشه، کنسل
# ★★★ کارت زرد: ۳ تا → قرمز (جام جهانی جداگانه) ★★★
YELLOW_CARD_LIMIT = 3         # ۳ کارت زرد → قرمز
WC_YELLOW_CARD_LIMIT = 3      # ۳ کارت زرد در جام جهانی → قرمز

# دوئل فوتبالی
DUEL_PREP_TIME_SEC = 10       # ۱۰ ثانیه آمادگی
DUEL_TURN_TIMEOUT_SEC = 15    # هر نوبت ۱۵ ثانیه
DUEL_TURN_REST_SEC = 5        # ۵ ثانیه استراحت
DUEL_DURATION_SEC = 360       # مدت کل ۶ دقیقه
DUEL_MIN_LEVEL = 3

# بسکتبال
BASKETBALL_MIN_LEVEL = 4
BASKETBALL_COOLDOWN_HOURS = 1
BASKETBALL_WIN_POINTS = 7
BASKETBALL_WIN_GOLD = 10
BASKETBALL_LOSE_POINTS = -2
BASKETBALL_LOSE_GOLD = -2
BASKETBALL_SOLO_WIN_POINTS = 5
BASKETBALL_SOLO_WIN_GOLD = 7

# تایپیست فوتبالی
TYPIST_MIN_LEVEL = 3
TYPIST_COOLDOWN_SEC = 120       # 2 دقیقه cooldown
TYPIST_PREP_SEC = 5             # 5 ثانیه آمادگی (جمله نشون داده نمیشه)
TYPIST_TIME_SEC = 10            # 10 ثانیه مهلت تایپ
TYPIST_MIN_LEN = 8              # حداقل طول جمله
TYPIST_MAX_LEN = 25             # حداکثر طول جمله
TYPIST_WIN_GOLD_MIN = 6
TYPIST_WIN_GOLD_MAX = 10
TYPIST_WIN_POINTS_MIN = 2
TYPIST_WIN_POINTS_MAX = 5
TYPIST_LOSE_GOLD_MIN = 4
TYPIST_LOSE_GOLD_MAX = 8
TYPIST_LOSE_POINTS_MIN = 1
TYPIST_LOSE_POINTS_MAX = 3
# 120 جمله انگلیسی برای تایپ (8-25 کاراکتر)
TYPIST_SENTENCES = [
    "Ronaldo scores", "Messi dribbles", "Pele was king", "Maradona goal",
    "Zidane volley", "Beckham bends", "Neymar tricks", "Suarez bites",
    "Iniesta pass", "Xavi control", "Robben cuts", "Lewandowski",
    "Mbappe runs", "Haaland power", "Kane shoots", "Salah sprints",
    "Modric magic", "Verratti skill", "Ronaldinho joy", "Cruyff turn",
    "Pirlo passes", "Buffon saves", "Casillas dive", "Neuer sweep",
    "Ramos header", "Pique block", "Puyol captain", "Terry leader",
    "Lampard shot", "Gerrard pass", "Scholes pass", "Giggs run",
    "Henry finish", "Drogba strong", "Rooney shot", "Owen speed",
    "Villa strike", "Torres goal", "Muller smart", "Klose header",
    "Kroos passes", "Ozil vision", "Reus speed", "Gotze skill",
    "Lukaku power", "Hazard dribble", "De Bruyne pass", "Sterling fast",
    "Rashford fast", "Sancho skill", "Foden talent", "Greenwood shot",
    "Vinicius skill", "Rodri pass", "Pedri talent", "Gavi young",
    "Camavinga strong", "Valverde run", "Bellingham star", "Musiala talent",
    "Saka skill", "Martinelli fast", "Isak speed", "Nunez strong",
    "Gakpo skill", "Depay shot", "Lewa goal", "Muller pass",
    "Kimmich pass", "Goretzka shot", "Sane fast", "Coman skill",
    "Davies speed", "Hernandez strong", "Upamecano block", "Kounde fast",
    "Mbappe speed", "Dembele skill", "Griezmann smart", "Giroud header",
    "Pogba skill", "Rabiot pass", "Griezmann pass", "Lloris save",
    "Henderson pass", "Foden skill", "Bellingham pass", "Saka fast",
    "Kane pass", "Sterling run", "Grealish skill", "Rashford shot",
    "Sancho fast", "Bellingham goal", "Vinicius goal", "Rodri goal",
    "Pedri goal", "Gavi goal", "Lewa shot", "Muller goal",
    "Messi goal", "Ronaldo goal", "Neymar goal", "Mbappe goal",
    "Haaland goal", "Kane goal", "Salah goal", "Mane goal",
    "Firmino goal", "Jota goal", "Diaz goal", "Nunez goal",
    "Gakpo goal", "Depay goal", "Dembele goal", "Griezmann goal",
    "Giroud goal", "Mbappe shot", "Benzema goal", "Vini goal",
]

# توپ بازی
BALLGAME_MIN_LEVEL = 2
BALLGAME_WIN_GOLD_MIN = 50
BALLGAME_WIN_GOLD_MAX = 70
BALLGAME_WIN_POINTS_MIN = 4
BALLGAME_WIN_POINTS_MAX = 7
BALLGAME_SUCCESS_RATE = 0.55

# پاداش
GAME_WIN_POINTS = 5
GAME_WIN_GOLD = 10
LEVEL_UP_GOLD_REWARD = 20
DAILY_REWARD_GOLD = 15

# سطح کاربر
LEVEL_THRESHOLDS = {1:0, 2:15, 3:50, 4:125, 5:275, 6:521, 7:1022, 8:2300, 9:5000, 10:13680}

# سطح گپ
GROUP_LEVEL_THRESHOLDS = {1:0, 2:200, 3:500, 4:1000, 5:2100, 6:4100, 7:5400, 8:7200, 9:8600, 10:11234}

YELLOW_CARD_LIMIT = 5
INJURY_BAN_DAYS = 3
HARD_FOUL_BAN_DAYS = 2

# فروشگاه
SHOP_MIN_LEVEL = 2
SHOP_ITEMS = {
    "goal_3": {"name":"افزایش ۳٪ گل","emoji":"⚽","price":50,"type":"goal_boost","value":0.03,"desc":"۱ بار مصرف","category":"chance"},
    "goal_7": {"name":"افزایش ۷٪ گل","emoji":"⚽","price":100,"type":"goal_boost","value":0.07,"desc":"۱ بار مصرف","category":"chance"},
    "comeback_8": {"name":"افزایش ۸٪ برگردان","emoji":"🔥","price":110,"type":"comeback_boost","value":0.08,"desc":"۱ بار مصرف","category":"chance"},
    "hatrick_9": {"name":"افزایش ۹٪ هتریک","emoji":"🎯","price":120,"type":"hatrick_boost","value":0.09,"desc":"۱ بار مصرف","category":"chance"},
    "ball_simple": {"name":"توپ ساده","emoji":"⚽","price":300,"type":"ball","value":1,"cooldown_min":40,"desc":"کاول دون ۴۰ دقیقه","category":"ball"},
    "ball_silver": {"name":"توپ نقره‌ای","emoji":"🪙","price":700,"type":"ball","value":2,"cooldown_min":35,"desc":"کاول دون ۳۵ دقیقه","category":"ball"},
    "ball_gold": {"name":"توپ طلایی","emoji":"🏆","price":1900,"type":"ball","value":3,"cooldown_min":30,"desc":"کاول دون ۳۰ دقیقه","category":"ball"},
    "ball_magic": {"name":"توپ جادویی","emoji":"✨","price":5400,"type":"ball","value":4,"cooldown_min":25,"desc":"کاول دون ۲۵ دقیقه","category":"ball"},
    # ===== بازیکنان =====
    "player_ronaldo": {
        "name":"کریستیانو رونالدو","emoji":"🐐","price":3500,"type":"player","value":"ronaldo",
        "goal_boost":0.15,"comeback_boost":0.18,"hatrick_boost":0.23,
        "duration_days":15,"desc":"۱۵ روز - گل: ۱۵٪ | برگردان: ۱۸٪ | هتریک: ۲۳٪","category":"player"
    },
    "player_messi": {
        "name":"لینول مسی","emoji":"🦁","price":3300,"type":"player","value":"messi",
        "goal_boost":0.16,"comeback_boost":0.14,"hatrick_boost":0.21,
        "duration_days":14,"desc":"۱۴ روز - گل: ۱۶٪ | برگردان: ۱۴٪ | هتریک: ۲۱٪","category":"player"
    },
    "player_mbappe": {
        "name":"کیلیان امباپه","emoji":"⚡","price":3000,"type":"player","value":"mbappe",
        "goal_boost":0.12,"comeback_boost":0.10,"hatrick_boost":0.20,
        "duration_days":13,"duration_hours":12,"desc":"۱۳ روز و ۱۲ ساعت - گل: ۱۲٪ | برگردان: ۱۰٪ | هتریک: ۲۰٪","category":"player"
    },
    "player_yamal": {
        "name":"لامین یامال","emoji":"🌟","price":2800,"type":"player","value":"yamal",
        "goal_boost":0.08,"comeback_boost":0.11,"hatrick_boost":0.22,
        "duration_days":12,"duration_hours":6,"desc":"۱۲ روز و ۶ ساعت - گل: ۸٪ | برگردان: ۱۱٪ | هتریک: ۲۲٪","category":"player"
    },
    "player_dembélé": {
        "name":"عثمان دمبله","emoji":"🎯","price":2550,"type":"player","value":"dembele",
        "goal_boost":0.12,"comeback_boost":0.15,"hatrick_boost":0.16,
        "duration_days":12,"desc":"۱۲ روز - گل: ۱۲٪ | برگردان: ۱۵٪ | هتریک: ۱۶٪","category":"player"
    },
}
BALL_TYPES = {
    0: {"name":"بدون توپ","emoji":"🚫","cooldown_min":0},
    1: {"name":"توپ ساده","emoji":"⚽","cooldown_min":40},
    2: {"name":"توپ نقره‌ای","emoji":"🪙","cooldown_min":35},
    3: {"name":"توپ طلایی","emoji":"🏆","cooldown_min":30},
    4: {"name":"توپ جادویی","emoji":"✨","cooldown_min":25},
}

# استهلاک توپ‌ها (حداقل-حداکثر تعداد بازی قبل از خرابی)
BALL_DURABILITY = {
    1: (7, 20),    # توپ ساده
    2: (15, 27),   # توپ نقره‌ای
    3: (33, 54),   # توپ طلایی
    4: (55, 100),  # توپ جادویی
}
MAX_BALL_PURCHASES = 3  # حداکثر خرید توپ (بعد از خرابی ریست میشه)

# دزدی توپ
THEFT_MIN_LEVEL = 4
THEFT_COST = 10
THEFT_SUCCESS_RATE = 0.45  # ۴۵٪ موفقیت
THEFT_COOLDOWN_HOURS = 4  # هر ۴ ساعت یک بار
THEFT_RESULT_DELAY_SEC = 60  # نتیجه بعد از ۱ دقیقه
THEFT_MAX_BALLS = 3  # اگه ۳ توپ یا بیشتر داشت نمی‌تونه بدزده

# دوئل ۱v۱
DUEL_MIN_LEVEL = 3
DUEL_WIN_POINTS = 8
DUEL_WIN_GOLD = 12
DUEL_LOSE_POINTS = 2  # کم می‌شه
DUEL_MAX_DAILY = 4  # حداکثر ۴ چالش در روز
DUEL_COOLDOWN_MIN = 5  # بین دو چالش حداقل ۵ دقیقه
DUEL_ACCEPT_TIME_SEC = 30  # مهلت قبول
DUEL_MAX_DURATION_SEC = 240  # حداکثر ۴ دقیقه
DUEL_WIN_GOALS = 3  # اولین نفری که ۳ گل بزنه برنده
DUEL_TURN_TIMEOUT_SEC = 30
DUEL_NEXT_TURN_DELAY_SEC = 10

# پنالتی
PENALTY_EXTRA_TIME_MIN = 2  # ۱-۳ دقیقه اضافی
PENALTY_EXTRA_TIME_MAX = 3
PENALTY_WIN_GOALS = 5  # در پنالتی ۵ گل

# بازی فوتبال
GOAL_SUCCESS_RATE = 0.5  # ۵۰٪ احتمال گل شدن وقتی دکمه گل میاد
EXTRA_TIME_MIN_MIN = 1  # وقت اضافی ۱-۳ دقیقه
EXTRA_TIME_MAX_MIN = 3

# عواقب کارت
YELLOW_CARD_PENALTY_COUNT = 10  # هر ۱۰ کارت زرد
YELLOW_CARD_PENALTY_GOLD = 5    # ۵ دلار کم می‌شه
RED_CARD_PENALTY_COUNT = 5      # هر ۵ کارت قرمز
RED_CARD_PENALTY_GOLD = 20      # ۲۰ دلار کم می‌شه

# بازی رقابتی فوتبالی (گپ vs گپ)
GROUP_DUEL_MIN_GROUP_LEVEL = 3
GROUP_DUEL_ACCEPT_TIME_SEC = 300  # ۵ دقیقه مهلت قبول
GROUP_DUEL_ACCEPT_MIN_LEVEL = 7   # فقط سطح ۷+ می‌تونن قبول کنن
GROUP_DUEL_REFEREE_TIME_SEC = 60  # ۱ دقیقه مهلت انتخاب داور
GROUP_DUEL_PREP_TIME_SEC = 20     # ۲۰ ثانیه اعلام آمادگی
GROUP_DUEL_TURN_TIME_SEC = 20     # هر نوبت ۲۰ ثانیه
GROUP_DUEL_REST_TIME_SEC = 5      # ۵ ثانیه استراحت بین نوبت‌ها
GROUP_DUEL_DURATION_SEC = 480     # مدت کل بازی ۸ دقیقه
GAME_CLEANUP_DELAY_SEC = 60      # پاکسازی پیام‌های بازی بعد از ۱ دقیقه

# چیستان با ایموجی
RIDDLE_MIN_LEVEL = 4
RIDDLE_COOLDOWN_MIN = 20  # ۲۰ دقیقه
RIDDLE_TIME_SEC = 60  # ۱ دقیقه مهلت
RIDDLE_MAX_TIMEOUTS = 3  # حداکثر timeout های پشت سر هم قبل از پایان بازی
# سطوح سختی چیستان
RIDDLE_DIFFICULTY_EASY_GOLD = (8, 18)      # (min, max)
RIDDLE_DIFFICULTY_EASY_POINTS = (1, 2)
RIDDLE_DIFFICULTY_MEDIUM_GOLD = (12, 25)
RIDDLE_DIFFICULTY_MEDIUM_POINTS = (1, 3)
RIDDLE_DIFFICULTY_HARD_GOLD = (16, 38)
RIDDLE_DIFFICULTY_HARD_POINTS = (2, 5)
RIDDLE_DIFFICULTY_LEVELS = {
    'easy': {'gold': RIDDLE_DIFFICULTY_EASY_GOLD, 'points': RIDDLE_DIFFICULTY_EASY_POINTS, 'name': 'آسان', 'emoji': '🟢'},
    'medium': {'gold': RIDDLE_DIFFICULTY_MEDIUM_GOLD, 'points': RIDDLE_DIFFICULTY_MEDIUM_POINTS, 'name': 'متوسط', 'emoji': '🟡'},
    'hard': {'gold': RIDDLE_DIFFICULTY_HARD_GOLD, 'points': RIDDLE_DIFFICULTY_HARD_POINTS, 'name': 'سخت', 'emoji': '🔴'},
}

# زمین بازی فوتبال
FIELD_LEVELS = {
    1: {"price": 0, "build_hours": 48, "max_ball": 1, "name": "زمین ساده"},
    2: {"price": 500, "build_hours": 175, "max_ball": 2, "name": "زمین نقره‌ای"},
    3: {"price": 1000, "build_hours": 352, "max_ball": 3, "name": "زمین طلایی"},
    4: {"price": 5000, "build_hours": 562, "max_ball": 4, "name": "زمین جادویی"},
}
FIELD_COMPLETE_GOLD = 25
FIELD_COMPLETE_POINTS = 10

# جام جهانی فوتبال
WC_GAME_GROUP_ID = -1003929861970  # گپ جام جهانی
WC_GAME_GROUP_LINK = "https://t.me/Fotballisoooooo"  # لینک گپ جام جهانی
WC_MAX_TEAMS = 12
WC_MIN_PLAYERS = 2
WC_MAX_PLAYERS = 8
WC_DURATION_DAYS = 7
WC_INTERVAL_MONTHS = 3
WC_MATCH_HOUR = 22  # ساعت ۱۰ شب (۲۲:۰۰ به وقت تهران)
WC_MATCH_ANNOUNCE_MIN = 15  # ۱۵ دقیقه قبل اعلام
WC_MIN_GROUP_LEVEL = 5  # ★★★ فقط گپ‌های سطح ۵+ می‌تونن ثبت‌نام کنن ★★★
WC_PREP_TIME_SEC = 60  # ۱ دقیقه آمادگی
WC_FIRST_HALF_SEC = 480  # ۸ دقیقه نیمه اول
WC_BREAK_SEC = 120  # ۲ دقیقه استراحت
WC_SECOND_HALF_SEC = 540  # ۹ دقیقه نیمه دوم
WC_EXTRA_TIME_MIN = 1
WC_EXTRA_TIME_MAX = 3
WC_PENALTY_WIN_GOALS = 3
# جوایز شب عادی
WC_WIN_GOLD = 200
WC_WIN_POINTS = 10
WC_LOSE_GOLD = 10
# جوایز فینال
WC_FINAL_WIN_GOLD = 5000
WC_FINAL_WIN_POINTS = 500
WC_FINAL_LOSE_GOLD = 500
WC_FINAL_LOSE_POINTS = 20
WC_TURN_TIMEOUT_SEC = 20  # هر نوبت ۲۰ ثانیه (عین بازی رقابتی)
WC_TURN_REST_SEC = 5     # ۵ ثانیه استراحت بین نوبت‌ها (عین بازی رقابتی)
WC_DURATION_SEC = 720    # مدت کل بازی ۱۲ دقیقه (جام جهانی)
WC_PREP_TIME_SEC_SHORT = 20  # ۲۰ ثانیه آمادگی قبل از بازی

# سپرده گذاری
DEPOSIT_MULTIPLIER = 1.5  # ۱.۵ برابر
DEPOSIT_DURATION_HOURS = 24  # ۱ روز
DEPOSIT_MAX_PER_DAY = 2  # حداکثر ۲ بار در روز

# کانال الزامی
REQUIRED_CHANNEL = -1003896681633

# اسم گذاری
NAME_MIN_LENGTH = 3
NAME_MAX_LENGTH = 35

# قرعه کشی
LOTTERY_MIN_LEVEL = 2
LOTTERY_PRIZES = {1: 500, 2: 300, 3: 100}

# پیام انگیزشی (هر ۸ ساعت)
MOTIVATIONAL_INTERVAL_HOURS = 8
MOTIVATIONAL_MESSAGES = [
    "⚽ *«من به موفقیت‌هایم افتخار می‌کنم، اما به شکست‌هایم بیشتر افتخار می‌کنم.»*\n— *کریستیانو رونالدو* 🐐\n\n💪 برو `سووووو` بگو و امتیاز بگیر!",
    "⚽ *«استعداد ارزان است. من به کسی که استعداد داره اما تلاش نمی‌کنه اعتمادی ندارم.»*\n— *کریستیانو رونالدو* 🔥\n\n🎮 بازی کن و قهرمان شو!",
    "⚽ *«من به خاطر خودم بازی می‌کنم، نه به خاطر کسی دیگه.»*\n— *لیونل مسی* 🐐\n\n🏆 توپ دزدی کن و پولدار شو!",
    "⚽ *«هر بار که زمین می‌خورم، دوباره بلند می‌شم.»*\n— *لیونل مسی* 💪\n\n⚡ هر روز `جایزه روزانه` بگیر!",
    "⚽ *«موفقیت به خاطر شانس نیست. به خاطر تلاش و تمرینه.»*\n— *پله* 🌟\n\n🎮 `بازی رقابتی فوتبالی` کن!",
    "⚽ *«من همیشه به خودم می‌گم که بهترینم.»*\n— *زلاتان ابراهیموویچ* 😎\n\n🛒 `فروشگاه فوتبالی` رو امتحان کن!",
    "⚽ *«هیچ‌چیز غیرممکن نیست.»*\n— *پله* 🏆\n\n⚽ `دوئل فوتبالی` کن و ثابت کن بهترینی!",
    "⚽ *«من به آینده فکر می‌کنم، چون اونجاست که بقیه عمرم رو می‌گذرونم.»*\n— *رونالدینیو* 🎩\n\n🌟 `سپرده گذاری فوتبالی` کن و سود بگیر!",
    "⚽ *«تیم کار می‌کنه، من کار می‌کنم، همه کار می‌کنیم.»*\n— *دیگو مارادونا* 👑\n\n👥 `شروع بازی` بزن و تیمت رو جمع کن!",
    "⚽ *«من برای برنده شدن بازی می‌کنم، نه برای باختن.»*\n— *تیری آنری* ⚡\n\n🔥 بهترین باش و لیدربورد رو فتح کن!",
]

WORLD_CUP_INTERVAL_MONTHS = 4
WORLD_CUP_MIN_USER_LEVEL = 5
WORLD_CUP_MIN_GROUP_LEVEL = 5
