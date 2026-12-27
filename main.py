import requests
import time
import json
import os
import sys
import sqlite3
import uuid
import threading
import asyncio
import random
import re
import html
import hashlib
import hmac
import copy as _copy
import shutil
import subprocess
from collections import Counter, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from urllib.parse import urljoin

# 🌟 লগ সাথে সাথে দেখানোর জন্য (buffering বন্ধ করে দিলাম)
# 🌟 Windows-এর ডিফল্ট console encoding (cp1252) emoji প্রিন্ট করতে পারে না বলে
# "UnicodeEncodeError: 'charmap' codec can't encode character..." এরর আসে —
# তাই console/log output জোর করে UTF-8 এ রিকনফিগার করে দিচ্ছি।
try:
    sys.stdout.reconfigure(line_buffering=True, encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(line_buffering=True, encoding="utf-8", errors="replace")
except Exception:
    pass

print("🟡 main.py script loaded, initializing...", flush=True)

# ==========================================
# Configuration (Token & Owner ID)
# ==========================================
# Firebase is not configured — all Firebase operations are guarded by `if db:`
db = None
firestore = None

_ENV_TOKEN = (os.environ.get("BOT_TOKEN") or "").strip().strip('"').strip("'")
_FILE_TOKEN = "8327233059:AAEzvqmTlLIHzKUkE8obo8aE7a5idphtC5s"
TOKEN = _ENV_TOKEN or _FILE_TOKEN
BASE_URL = f"https://api.telegram.org/bot{TOKEN}"

def _startup_token_check():
    """স্টার্টআপে টোকেন চেক: env টোকেন ফেল করলে ফাইলের টোকেন দিয়ে চেষ্টা করে, আর কনসোলে কারণ দেখায়"""
    global TOKEN, BASE_URL
    import requests as _rq
    def _try(tok):
        try:
            r = _rq.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=15).json()
            return bool(r.get("ok")), r
        except Exception as e:
            return None, {"error": str(e)}
    src = "BOT_TOKEN env variable" if _ENV_TOKEN else "main.py (file)"
    ok, r = _try(TOKEN)
    print(f"🔑 Token source: {src} | starts with: {TOKEN[:10]}... | length: {len(TOKEN)} | getMe: {r.get('result', {}).get('username') if ok else r}", flush=True)
    if ok is False and _ENV_TOKEN and _FILE_TOKEN != _ENV_TOKEN:
        ok2, r2 = _try(_FILE_TOKEN)
        if ok2:
            TOKEN = _FILE_TOKEN
            BASE_URL = f"https://api.telegram.org/bot{TOKEN}"
            print("⚠️ BOT_TOKEN env variable is INVALID (401). Using the token written in main.py instead. Fix or delete the BOT_TOKEN variable on your hosting.", flush=True)

try:
    _startup_token_check()
except Exception as _e:
    print(f"token check error: {_e}", flush=True)
FILE_URL = f"https://api.telegram.org/file/bot{TOKEN}/"

OWNER_ID = 7580982351
CONSOLE_FORWARD_GROUP = "-1004303897259" # Enter your console group ID here
SUPPORT_USERNAME = "@dxkajol"
# 🔒 BOT DEVELOPER (হার্ডকোডেড: অ্যাডমিন প্যানেল বা bot_settings থেকে বদলানো যায় না)
BOT_DEVELOPER_USERNAME = "dxkajol"
BOT_DEVELOPER_URL = "https://t.me/dxkajol"
OTP_GROUP = "https://t.me/otp_master_x"
BOT_USERNAME = "@EXPERT_X_OTP_BOT"
# 🌟 OTP গ্রুপে দেখানো "MAIN CHANNEL" / "NUMBER BOT" বাটন এই দুইটা লিংক থেকে বসে —
# এখান থেকে বদলালে বটের সব জায়গায় (কোড থেকেই, admin panel ছাড়া) একসাথে আপডেট হয়ে যাবে।
MAIN_CHANNEL_LINK = "https://t.me/expert_x_otp"
BOT_LINK = f"https://t.me/{BOT_USERNAME.lstrip('@')}"
# 🌟 কেউ OTP রিসিভ করলেই তার পূর্ণ ডিটেলস (ইউজারনেম, Chat ID, সার্ভিস, নাম্বার, OTP) এই
# গ্রুপ/চ্যানেলে চলে যাবে। এখানে আপনার নিজের গ্রুপ/চ্যানেলের Chat ID (যেমন "-100xxxxxxxxxx")
# বা @username বসান। ডিফল্টভাবে এটা CONSOLE_FORWARD_GROUP এর মতোই সেট করা আছে।
OTP_DETAILS_LOG_CHAT = "-1004304892128"
# 🌟 ডেটা ফোল্ডার: Railway-তে Volume মাউন্ট করে DATA_DIR=/data সেট করলে রিডিপ্লয়েও ডেটা থাকবে
DATA_DIR = os.environ.get("DATA_DIR") or "."
try: os.makedirs(DATA_DIR, exist_ok=True)
except Exception: DATA_DIR = "."
DB_FILE = os.path.join(DATA_DIR, "bot_data.json")
USERS_LIST_FILE = os.path.join(DATA_DIR, "users_list.json")

# 🌟 Referral OTP Bonus: রেফার করা ইউজার যতগুলো OTP পাবে, প্রতিটার জন্য রেফারার এই বোনাস পাবে
REF_OTP_BONUS = 0.1          # প্রতি OTP-তে রেফারার বোনাস (BDT)
REF_OTP_BONUS_LIMIT = 200    # একজন রেফারড ইউজারের কয়টা OTP পর্যন্ত বোনাস দেবে
# 🌟 Leaderboard প্রতি কয়দিনে রিসেট হবে
LB_PERIOD_DAYS = 7
# 🌟 OTP Design 1 / 2 এর বাটনের আগে বসানোর প্রিমিয়াম আইকন (শিল্ড / লক)। আইডি জানলে এখানে বসান, খালি থাকলে টেক্সট ইমোজি ব্যবহার হবে
OTP_D1_BTN_ICON_ID = ""
OTP_D2_BTN_ICON_ID = "4904500559203009298"
# 🌟 নাম্বার কত মিনিট একটিভ থাকবে (নাম্বার স্ক্রিনে "This Number Will Active For .. Min" লেখা আসে)
NUMBER_ACTIVE_MIN = 15
# 🌟 OTP কার্ডের টিক (নীল শিল্ড + সবুজ টিক) প্রিমিয়াম ইমোজি
OTP_SHIELD_EMOJI_ID = "6314537472076291328"
# 🌟 আপনার স্ক্রিনশট থেকে নেওয়া প্রিমিয়াম ইমোজি আইডি লাইব্রেরি (যেখানে দরকার সেখানে এই আইডি ব্যবহার করা যাবে)
PREMIUM_EMOJI_LIBRARY = {
    "shield_check": "6314537472076291328", "green_check": "6311983130471308119", "no_entry": "6312235051778056164",
    "cross": "6311965254817423602", "warning": "6314510813214284503", "new": "6312170893556587133",
    "live": "6312004025487204067", "star": "6312091488201218586", "crown": "6311888503751843904",
    "top": "6311802110484684838", "hundred": "6312139458690948101", "double_excl": "6312318958259150784",
    "heart": "6314167383334329685", "diamond": "6314583342327011784", "chart_up": "6311977787531997060",
    "money_bag": "6312104703815590263", "bottle": "6312090680747366910",
}
# 🌟 OTP Design 2: নাম্বারের পাশের টাকার প্রিমিয়াম ইমোজি
OTP_D2_MONEY_EMOJI_ID = "6102878885274195238"

# ==========================================
# 🌟 Sub-Admin Approval System (কোর হেল্পার)
# ==========================================
class ApprovalNeeded(BaseException):
    """সাব-অ্যাডমিন কোনো পরিবর্তন করতে গেলে এটা রেইজ হয়, Owner অ্যাপ্রুভ না করা পর্যন্ত পরিবর্তন আটকে থাকে"""
    pass

_sa_local = threading.local()
def _sa_active():
    return getattr(_sa_local, "active", False)

# ==========================================
# 🌟 TG Checker Config (নাম্বারে আগে থেকে Telegram একাউন্ট আছে কিনা চেক করার জন্য)
# ==========================================
# এই ফিচার Bot API দিয়ে হয় না — একটা রিয়েল Telegram ইউজার সেশন (MTProto) লাগে।
# my.telegram.org থেকে API_ID/API_HASH নিয়ে, একবার লগইন করে StringSession জেনারেট করে এখানে বসান।
# ফাঁকা রাখলে TG Checker স্বয়ংক্রিয়ভাবে বন্ধ থাকবে (নাম্বার নীল/primary রঙেই দেখাবে)।
TG_CHECK_API_ID = 0            # আপনার my.telegram.org API ID
TG_CHECK_API_HASH = ""         # আপনার my.telegram.org API HASH
TG_CHECK_SESSION = ""          # telethon StringSession (একবার লগইন করে জেনারেট করা)

# ==========================================
# Premium Emoji Database
# ==========================================
PEM = {
    "ok": '<tg-emoji emoji-id="5352694861990501856">✅</tg-emoji>',
    "no": '<tg-emoji emoji-id="5420130255174145507">❌</tg-emoji>',
    "warn": '<tg-emoji emoji-id="5336944168944047463">⚠️</tg-emoji>',
    "admin": '<tg-emoji emoji-id="5353032893096567467">📊</tg-emoji>',
    "user": '<tg-emoji emoji-id="5352861489541714456">👤</tg-emoji>',
    "file": '<tg-emoji emoji-id="5352721946054268944">📁</tg-emoji>',
    "rocket": '<tg-emoji emoji-id="5352597830089347330">🚀</tg-emoji>',
    "graph": '<tg-emoji emoji-id="5352877703043258544">📊</tg-emoji>',
    "money": '<tg-emoji emoji-id="5348469219761626211">💸</tg-emoji>',
    "gift": '<tg-emoji emoji-id="5420396762189831222">🎁</tg-emoji>',
    "msg": '<tg-emoji emoji-id="5337302974806922068">💬</tg-emoji>',
    "gear": '<tg-emoji emoji-id="5420155432272438703">⚙️</tg-emoji>',
    "link": '<tg-emoji emoji-id="5420517437885943844">🔗</tg-emoji>',
    "trash": '<tg-emoji emoji-id="5422557736330106570">🗑</tg-emoji>',
    "upload": '<tg-emoji emoji-id="5353001161878182134">📤</tg-emoji>',
    "world": '<tg-emoji emoji-id="5336972142066047577">🌐</tg-emoji>',
    "lock": '<tg-emoji emoji-id="5353022963132174959">🔐</tg-emoji>',
    "phone": '<tg-emoji emoji-id="5337132498965010628">📱</tg-emoji>',
    "num": '<tg-emoji emoji-id="5352862640592949843">🔢</tg-emoji>',
    "pin": '<tg-emoji emoji-id="5352922460897452503">📍</tg-emoji>',
    "star": '<tg-emoji emoji-id="5352552689983067014">✨</tg-emoji>',
    "hi": '<tg-emoji emoji-id="5353027129250453493">👋</tg-emoji>'
}

GLOBAL_BODY_EMOJIS = {
    "➖": "5870818207383686839", "🚫": "5334807341109908955", "😒": "5334763399299506604",
    "🖥": "5334880948259427772", "🌐": "5334590977837403844",
    "🕓": "5336983442125001376", "⌛": "5337172996211648018", "💬": "5337302974806922068",
    "🔐": "5337255927735163754", "🍏": "5337132498965010628", "❔": "5336850036145823599",
    "⚠️": "5336944168944047463", "🔥": "5337267511261960341", "💸": "5348469219761626211",
    "🥚": "5348390922507817684", "👨‍⚖": "5334763399299506604", "🐁": "5348494358205207761",
    "🧻": "5348486915026884464", "⚗": "5346311574221000149", "🛴": "5348075478634766440",
    "📊": "5353032893096567467", "🔢": "5352862640592949843", "👤": "5352861489541714456",
    "📁": "5352721946054268944", "🚀": "5352597830089347330", "💎": "5352838545826420397",
    "📍": "5352922460897452503", "👋": "5353027129250453493", "✅": "5352694861990501856",
    "1️⃣": "5352651766288652742", "2️⃣": "5355186458418257716", "3️⃣": "5352867219028091093",
    "4️⃣": "5352566657216714037", "5️⃣": "5353086880835474989", "6️⃣": "5354859211975071385",
    "7️⃣": "5352859127309707652", "8️⃣": "5352957533600389988", "9️⃣": "5353060913463204207",
    "🔤": "5352727417842606016", "📣": "5352980533150259581", "📤": "5353001161878182134",
    "✨": "5352552689983067014", "🔹": "5352638632278660622", "🎙": "5355102594886833928",
    "💴": "5352985330628730418", "📅": "5352585194295564660", "📴": "5352974971167611327",
    "✏️": "5395444784611480792", "📱": "5337132498965010628", "🔗": "5420517437885943844",
    "❌": "5420130255174145507", "⚙️": "5420155432272438703", "🫂": "5420145051336485498",
    "➕": "5420323438508155202", "🗑": "5422557736330106570", "🎁": "5420396762189831222",
    "➤": "5420618897898381296", "🏢": "5420156334215565595", "💳": "5190899075968441286",
    "📝": "5192739271886282680", "🛡": "5190447043545438788", "🤝": "5192805934073685937",
    "💰": "5190576863226933563", "👀": "5190645917711114179", "🕹": "5193100774988617665",
    "🟢": "5192812028632274956", "🧪": "5190781475468915802", "🎨": "5190751148704833975",
    "📂": "5257969839313526622", "🌍": "5780471598922337683", "📌": "5318986077455795572",
    "📢": "5789428375261023681", "🆔": "5352862640592949843", "📈": "5352877703043258544",
    "🔔": "5352980533150259581", "🏦": "5348469219761626211", "🧾": "5192739271886282680",
    "👨‍⚖️": "5334763399299506604", "🔍": "5463352748751753567",
    "🔑": "5197288647275071607"
}

DEFAULT_CUSTOM_MESSAGES = {
    "start": {"text": "╔═════════════════════════╗\n       📊 MASTER X  OTP EXPERT BOT\n╚═════════════════════════╝\n🚀 Welcome to Number & OTP Service\n━━━━━━━━━━━━\n✅ Choose an option below\nto continue using the bot.\n━━━━━━━━━━━━\n💎 Premium OTP Service", "buttons": []},
    "get_number": {"text": f"{PEM['pin']} Select a service:", "buttons": []},
    "select_country": {"text": f"📌 Select a country for {{service}}:", "buttons": []}, 
    "search_number": {"text": "╔═══════════╗\n     🔍 <b>SEARCH NUMBER</b>\n╚═══════════╝\n✅ Enter 3 to 9 digits  \nto search for a number.\n━━━━━━━━━━━━━\n📝 Example:\n➥ 880\n➥ 9227373\n━━━━━━━━━━━━━\n🔍 Fast Number Lookup System", "buttons": []},
    "traffic": {"text": f"{PEM['graph']} <b>Traffic Overview</b>\n\n{PEM['ok']} Available Numbers: {{avail}}\n{PEM['rocket']} Assigned Numbers: {{assigned}}", "buttons": []},
    "refer": {"text": f"➖➖➖➖➖➖➖\n« {PEM['gift']} REFER & EARN »\n➖➖➖➖➖➖➖\n{PEM['link']} YOUR LINK:\n<code>{{ref_link}}</code>\n➖➖➖➖➖➖➖\n{PEM['user']} TOTAL REFERS: <b>{{total_ref}}</b>\n➖➖➖➖➖➖➖\n{PEM['money']} PER REFER: <b>{{ref_reward}} TK</b>\n➖➖➖➖➖➖➖", "buttons": []},
    "withdrawal": {"text": "➖➖➖➖➖➖➖\n《 😒 WITHDRAWAL 》\n➖➖➖➖➖➖➖\n👋 Total Otp: {total_otp}\n➖➖➖➖➖➖➖\n🫂 Total Reffer :{total_ref}\n➖➖➖➖➖➖➖\n📅 BALANCE: {bal}৳\n➖➖➖➖➖➖➖\n🔐 MINIMUM: {min_w} ৳\n➖➖➖➖➖➖➖\nSELECT METHOD:", "buttons": []},
    "support": {"text": f"{PEM['msg']} Contact us for any help:", "buttons": []}
}

# ==========================================
# SQLite Database Setup
# ==========================================
SQLITE_DB = os.path.join(DATA_DIR, "bot.db")
_thread_local = threading.local()

class _GuardedConn(sqlite3.Connection):
    """সাব-অ্যাডমিনের অ্যাডমিন-অ্যাকশনের সময় ডাটাবেসে লেখা আটকে Owner-এর অনুমতির জন্য পাঠায়"""
    _WRITE = ("UPDATE", "INSERT", "DELETE", "REPLACE", "DROP", "ALTER", "CREATE")
    _HARMLESS = ("INTO USERS", "INTO OTP_LOG", "INTO GEN_LOG", "INTO LB_META")
    def execute(self, sql, *a, **k):
        if _sa_active():
            head = sql.lstrip().upper()
            if head.startswith(self._WRITE):
                if not (head.startswith("INSERT") and any(t in head for t in self._HARMLESS)):
                    if not getattr(_sa_local, "blocked", None):
                        _sa_local.blocked = "Database change: " + " ".join(sql.split())[:70]
                    raise ApprovalNeeded()
        return super().execute(sql, *a, **k)

def get_db_conn():
    if not hasattr(_thread_local, 'conn') or _thread_local.conn is None:
        conn = sqlite3.connect(SQLITE_DB, check_same_thread=False, timeout=30, factory=_GuardedConn)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=30000")
        _prev_active = getattr(_sa_local, "active", False)
        _sa_local.active = False   # স্কিমা তৈরি/মাইগ্রেশন যেন কখনো আটকে না যায়
        try: _init_db_schema(conn)
        finally: _sa_local.active = _prev_active
        _thread_local.conn = conn
    return _thread_local.conn

def _init_db_schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            balance REAL DEFAULT 0.0,
            total_refers INTEGER DEFAULT 0,
            total_otps INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0,
            verified INTEGER DEFAULT 0,
            referred_by TEXT DEFAULT NULL,
            ref_paid INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS withdrawals (
            req_id TEXT PRIMARY KEY,
            user_id TEXT,
            amount REAL,
            method TEXT,
            status TEXT DEFAULT 'pending',
            timestamp TEXT
        );
        CREATE TABLE IF NOT EXISTS bot_config (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS otp_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            reward REAL DEFAULT 0,
            ts REAL
        );
        CREATE INDEX IF NOT EXISTS idx_otp_log_ts ON otp_log(ts);
        CREATE INDEX IF NOT EXISTS idx_otp_log_user ON otp_log(user_id, ts);
        CREATE TABLE IF NOT EXISTS gen_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            ts REAL
        );
        CREATE INDEX IF NOT EXISTS idx_gen_log_ts ON gen_log(ts);
        CREATE INDEX IF NOT EXISTS idx_gen_log_user ON gen_log(user_id, ts);
        CREATE TABLE IF NOT EXISTS lb_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS subscriptions (
            req_id TEXT PRIMARY KEY,
            user_id TEXT,
            days INTEGER,
            price REAL,
            method TEXT,
            status TEXT DEFAULT 'pending',
            timestamp TEXT
        );
    """)
    conn.commit()
    # 🌟 পুরনো users টেবিলে subscription_expiry কলাম যোগ করা (আগে থেকে না থাকলে)
    try:
        conn.execute("ALTER TABLE users ADD COLUMN subscription_expiry TEXT")
        conn.commit()
    except Exception:
        pass
    # 🌟 ৫০+ নাম্বার নিয়ে ০ OTP পেলে অটো-ব্যানের জন্য কলাম
    for col_def in [
        "ALTER TABLE users ADD COLUMN daily_stats_date TEXT",
        "ALTER TABLE users ADD COLUMN daily_numbers_taken INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN daily_otps_received INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN ban_escalation_level INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN temp_ban_until TEXT",
        "ALTER TABLE users ADD COLUMN ref_bonus_count INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN display_name TEXT",
        "ALTER TABLE users ADD COLUMN tg_username TEXT",
        "ALTER TABLE users ADD COLUMN lang TEXT",
        "ALTER TABLE users ADD COLUMN last_active REAL",
        "ALTER TABLE otp_log ADD COLUMN num TEXT",
        "ALTER TABLE gen_log ADD COLUMN num TEXT",
    ]:
        try:
            conn.execute(col_def)
            conn.commit()
        except Exception:
            pass

# Initialize SQLite on startup
_init_db_schema(get_db_conn())
print("✅ SQLite Database Ready!")

bot_settings = {
    "admins": [OWNER_ID],
    "panels": [], 
    "fw_groups": [], 
    "otp_link": "https://t.me/+wXWEWy2uXyQ0MTA1",
    "withdraw_on": True,
    "min_withdraw": 30.0,
    "otp_reward": 0.1,
    "voltx_otp_reward": 0.1,
    "zenex_otp_reward": 0.1,
    "stex_otp_reward": 0.1,
    "bot_logo_emoji_id": "",
    "service_logo_emojis": {"voltx": "", "zenex": "", "stex": "", "manual": ""},
    "refer_reward": 0.2,
    "ref_need_otp": True,
    "otp_design": 4,
    "prefix_enabled": True,
    "maintenance": False,
    "number_screen_design": 2,
    "otp_bonus": {"enabled": True, "period": "daily", "tiers": []},
    "developer_btn_enabled": True,
    "ws_checker_enabled": True,   # 🌟 Ws Checker বাটন ON/OFF (Admin Panel > System)
    "traffic_scope": "bot",       # 🌟 Live Traffic সোর্স: "bot" = শুধু বটের ইউজার, "all" = পুরো প্যানেল
    "custom_otp_designs": {},
    "otp_custom_active": "",
    "group_custom_active": "",
    "group_design": 1,
    "group_title": "BEST OTP EXPERT",
    "service_reward_override": {},
    "ref_otp_bonus": REF_OTP_BONUS,
    "ref_otp_limit": REF_OTP_BONUS_LIMIT,
    "cooldown": 10,
    "num_req": 3,
    "num_share": 1, 
    "support_link": "https://t.me/dxkajol",
    "w_methods": ["bKash", "Nagad"],
    "w_group": "", 
    "proof_group": "", 
    "sub_on": False,
    "sub_plans": [],
    "sub_payment": {"bKash": "", "Nagad": "", "Binance": ""},
    
    "fj_on": False,
    "country_num_req": {},   # সার্ভিস|দেশ -> প্রতি ইউজার কয়টা নাম্বার
    "w_amounts": [],         # উইথড্র অ্যামাউন্ট বাটন
    "fj_channels": [], 
    "stex_keys": [], 
    "voltx_keys": [],
    "zenex_keys": [],
    "search_countries": [],
    "stex_services": {},
    "voltx_services": {},
    "zenex_services": {},
    "zenex_search_countries": [],
    "premium_flags": {
        "1": {"char": "🇺🇸", "iso": "US", "name": "United States", "id": "5913463998522592692"},
        "880": {"char": "🇧🇩", "iso": "BD", "name": "Bangladesh", "id": "5911365056594973179"},
        "91": {"char": "🇮🇳", "iso": "IN", "name": "India", "id": "5913754823643107921"},
        "92": {"char": "🇵🇰", "iso": "PK", "name": "Pakistan", "id": "5913705895375672082"},
        "44": {"char": "🇬🇧", "iso": "GB", "name": "United Kingdom", "id": "5913443365499703513"}
    },
    "premium_apps": {
        "FACEBOOK": {"char": "🚫", "id": "5334807341109908955", "name": "Facebook"},
        "WHATSAPP": {"char": "🚫", "id": "5334759662677957452", "name": "WhatsApp"}
    },
    "tg_check_api_id": 0,
    "tg_check_api_hash": "",
    "tg_check_session": "",
    # 🌟 আলাদা ON/OFF টগল -- session সেট করা থাকলেও এটা False হলে চেকার কাজ করবে না,
    # session/login মুছে ফেলতে হবে না, শুধু এই ফ্ল্যাগ দিয়েই বন্ধ-চালু করা যাবে।
    "tg_check_enabled": True,
    "custom_messages": DEFAULT_CUSTOM_MESSAGES.copy()
}

FS_KEYS = [
    "admins", "panels", "fw_groups", "otp_link", "withdraw_on", 
    "min_withdraw", "otp_reward", "refer_reward", "ref_need_otp", "otp_design", "prefix_enabled", "maintenance", "number_screen_design", "otp_bonus", "developer_btn_enabled", "ws_checker_enabled", "traffic_scope", "custom_otp_designs", "otp_custom_active", "group_custom_active", "group_design", "group_title", "service_reward_override", "ref_otp_bonus", "ref_otp_limit", "cooldown", 
    "num_req", "num_share", "support_link", "w_methods", "w_group", "proof_group", "voltx_otp_reward", "zenex_otp_reward", "stex_otp_reward", "bot_logo_emoji_id", "service_logo_emojis", "stex_keys", "voltx_keys", "zenex_keys", "search_countries", "stex_services", "voltx_services", "zenex_services", "zenex_search_countries",
    "lock_services", "lock_countries", "lock_svc_countries", "sf_crates", "iprn_base", "panel_rates", "voltx_deleted_srv", "zenex_deleted_srv", "live_traffic_on", "bulk_on", "bulk_numbers", "bulk_reqs", "otp_log_chat", "sf_panels", "sf_alias", "sf_rates", "sf_perms", "sf_log", "sf_stats", "sf_assigned", "sf_otp_reward", "panel_stats", "number_panel_map",
    "fj_on", "fj_channels", "sub_on", "sub_plans", "sub_payment", "country_num_req", "w_amounts"
]

number_batches = {}
# 🌟 FIX: নাম্বার আপলোড করার সময় সেট করা OTP price এই dict-এ persist করে রাখা হয় (clean_num -> price)।
# number_batches থেকে নাম্বার বের হয়ে গেলেও (assign/expire হয়ে গেলে) এখান থেকে price খুঁজে পাওয়া যাবে,
# তাই OTP আসার সময় ভুল করে Global Admin Panel-এর default reward বসে যাবে না।
manual_number_prices = {}
pending_admin_requests = {}
used_numbers_list = []
used_numbers_meta = {}   # clean_number -> service (কোন সার্ভিসের নাম্বার used হয়েছে)
stex_assigned_numbers = {} 
voltx_assigned_numbers = {}
zenex_assigned_numbers = {}
# 🌟 একটা নাম্বার একইসাথে দুইজন ইউজারকে অ্যাসাইন হয়ে না যায় তার জন্য লক — ৫০০ ওয়ার্কার থ্রেড
# একসাথে নাম্বার খুঁজে-নিয়ে-মার্ক-করার (read+claim) কাজটা এই লক ছাড়া atomic ছিল না।
_number_claim_lock = threading.Lock()
# 🌟 একাধিক থ্রেড (message handler + background SMS listener) একসাথে SQLite-এ write করলে
# "database is locked" এরর আসতে পারে — এই লক দিয়ে write গুলো সিরিয়ালাইজ করা হচ্ছে।
_db_write_lock = threading.Lock()
STEX_BASE_URL = "https://api.2oo9.cloud/MXS47FLFX0U/tness/@public/api"
VOLTX_BASE_URL = "https://api.2oo9.cloud/MXS47FLFX0U/tnevs/@public/api"
ZENEX_BASE_URL = "https://api.zenexnetwork.com"
total_uploaded_stats = 0
total_assigned_stats = 0
class _LRUSet:
    """set-এর মতো কাজ করে, কিন্তু সীমা পার হলে শুধু সবচেয়ে পুরনোগুলো বাদ দেয় (আগে clear() করলে পুরনো OTP আবার প্রসেস হতো)"""
    def __init__(self, maxlen=100000):
        from collections import OrderedDict
        self._d = OrderedDict()
        self._max = maxlen
        self._lock = threading.Lock()
    def __contains__(self, k):
        return k in self._d
    def add(self, k):
        with self._lock:
            self._d[k] = 1
            self._d.move_to_end(k)
            while len(self._d) > self._max:
                self._d.popitem(last=False)
    def discard(self, k):
        with self._lock:
            self._d.pop(k, None)
    def clear(self):
        with self._lock:
            self._d.clear()
    def __len__(self):
        return len(self._d)

processed_otps = _LRUSet()
recent_traffic = []
user_banned_cache = {}

# Active HTTP sessions for Auto Captcha Panels
panel_sessions = {}

# sAjaxSource (AJAX/DataTable) and Fallback HTML Parser Helper Function
def fetch_cpt_panel_cdrs(p, session, check_url):
    res = session.get(check_url, timeout=15)
    html_text = res.text
    
    # সেশন শেষ হয়েছে বা লগইন পেজে রিডাইরেক্ট করেছে কি না তা চেক করা
    if "login" in html_text.lower() or "signin" in html_text.lower() or any(x in html_text for x in ["Sign in to your account", "Please sign in", "Welcome back!"]):
        raise Exception("Session expired")
        
    soup = BeautifulSoup(html_text, 'html.parser')
    s_ajax_source = ""
    for script in soup.find_all("script"):
        script_text = script.string or ""
        match = re.search(r'sAjaxSource":\s*"([^"]+)"', script_text)
        if match:
            s_ajax_source = match.group(1)
            break
            
    results = []
    
    n_col_name = p.get("num_col_name", "number").lower()
    m_col_name = p.get("msg_col_name", "message").lower()
    n_idx = int(p.get("num_col_idx", 1)) - 1 if p.get("num_col_idx") else 1
    m_idx = int(p.get("msg_col_idx", 2)) - 1 if p.get("msg_col_idx") else 2

    # ৫.১ যদি sAjaxSource AJAX লিংক পাওয়া যায়
    if s_ajax_source:
        baseUrl = p.get("login_url", "").split("/client")[0].split("/login")[0].strip()
        if not baseUrl.startswith("http"):
            baseUrl = "http://" + baseUrl
            
        full_ajax_url = ""
        if s_ajax_source.startswith("http"):
            full_ajax_url = s_ajax_source
        elif s_ajax_source.startswith("/"):
            full_ajax_url = f"{baseUrl}{s_ajax_source}"
        else:
            last_slash_idx = check_url.rfind("/")
            current_dir = check_url[:last_slash_idx]
            full_ajax_url = f"{current_dir}/{s_ajax_source}"

        if "iDisplayLength" not in full_ajax_url:
            # 250 এর জায়গায় 10000 করে দেওয়া হলো যাতে সব মেসেজ ফেচ করতে পারে
            query_params = "sEcho=1&iColumns=7&iDisplayStart=0&iDisplayLength=10000&sSearch=&iSortingCols=1&iSortCol_0=0&sSortDir_0=desc"
            divider = "&" if "?" in full_ajax_url else "?"
            full_ajax_url += f"{divider}{query_params}"

        ajax_headers = {
            "Referer": check_url,
            "X-Requested-With": "XMLHttpRequest"
        }
        
        ajax_res = session.get(full_ajax_url, headers=ajax_headers, timeout=15)
        data_dict = ajax_res.json()
        rows = data_dict.get("aaData", [])
        for row_val in rows:
            if not isinstance(row_val, list):
                continue
                
            if len(row_val) < max(n_idx, m_idx) + 1:
                continue
                
            num_val = row_val[n_idx] if (0 <= n_idx < len(row_val)) else row_val[2]
            msg_val = row_val[m_idx] if (0 <= m_idx < len(row_val)) else row_val[4]
            
            clean_num = re.sub(r'\D', '', str(num_val))
            if clean_num and 5 <= len(clean_num) <= 18:
                otp = extract_otp_code(msg_val)
                if otp and len(msg_val) > 4:
                    results.append({"number": clean_num, "message": msg_val, "otp": otp, "ts": _row_ts(row_val)})
                    
    else:
        # 5.2 Fallback: read directly from HTML table
        tables = soup.find_all('table')
        for table in tables:
            rows = table.find_all('tr')
            if not rows: continue
            
            final_n_idx = n_idx
            final_m_idx = m_idx
            
            header_cells = rows[0].find_all(['th', 'td'])
            for i, cell in enumerate(header_cells):
                c_text = cell.get_text(strip=True).lower()
                if n_col_name in c_text: final_n_idx = i
                if m_col_name in c_text: final_m_idx = i

            for row in rows:
                cols = row.find_all(['td', 'th'])
                if all(c.name == 'th' for c in cols): continue
                
                if len(cols) > max(final_n_idx, final_m_idx):
                    num_text = cols[final_n_idx].get_text(separator=" ", strip=True)
                    msg_text = cols[final_m_idx].get_text(separator=" ", strip=True)
                    
                    clean_num = re.sub(r'\D', '', num_text)
                    if clean_num and 5 <= len(clean_num) <= 18:
                        otp = extract_otp_code(msg_text)
                        if otp and len(msg_text) > 4:
                            results.append({"number": clean_num, "message": msg_text, "otp": otp, "ts": _row_ts(cols)})
                            
    return results, html_text

# Track active number sessions to expire them automatically
# 🌟 নাম্বার চেঞ্জ করলেও পুরনো নাম্বারের OTP আগের ইউজারের কাছেই যাবে (RECENT_OWNER_TTL সেকেন্ড পর্যন্ত)
RECENT_OWNER_TTL = 30 * 60
recent_number_owners = {}  # clean_number -> (user_id, timestamp)

def _clean_num_key(n):
    return str(n).replace("+", "").replace(" ", "").replace("-", "").strip()

def remember_number_owner(uid, nums):
    now = time.time()
    for n in nums or []:
        k = _clean_num_key(n)
        if k: recent_number_owners[k] = (uid, now)
    if len(recent_number_owners) > 20000:
        for k in [k for k, v in recent_number_owners.items() if now - v[1] > RECENT_OWNER_TTL]:
            recent_number_owners.pop(k, None)

def find_recent_owner(clean_num):
    now = time.time()
    try:
        _bo = _bulk_owner(clean_num)
        if _bo: return _bo
        if len(clean_num) >= 8:
            for _k, _v in bot_settings.get("bulk_numbers", {}).items():
                if now - _v["t"] <= BULK_OWNER_TTL and len(_k) >= 8 and (_k.endswith(clean_num[-8:]) or clean_num.endswith(_k[-8:])): return _v["uid"]
    except Exception: pass
    hit = recent_number_owners.get(clean_num)
    if hit and now - hit[1] <= RECENT_OWNER_TTL:
        return hit[0]
    if len(clean_num) >= 8:
        for k, (uid, ts) in list(recent_number_owners.items()):
            if now - ts <= RECENT_OWNER_TTL and len(k) >= 8 and (k.endswith(clean_num[-8:]) or clean_num.endswith(k[-8:])):
                return uid
    return None

class _SessionDict(dict):
    """user_active_sessions: নাম্বার বদলালে/মুছলে পুরনো নাম্বারগুলো history-তে জমা রাখে"""
    def __setitem__(self, k, v):
        old = self.get(k)
        if old: remember_number_owner(k, old.get("nums"))
        if v: remember_number_owner(k, v.get("nums"))
        super().__setitem__(k, v)
    def __delitem__(self, k):
        old = self.get(k)
        if old: remember_number_owner(k, old.get("nums"))
        super().__delitem__(k)
    def pop(self, k, *a):
        old = self.get(k)
        if old: remember_number_owner(k, old.get("nums"))
        return super().pop(k, *a)

user_active_sessions = _SessionDict()

def load_db():
    global bot_settings, number_batches, manual_number_prices, used_numbers_list, used_numbers_meta, total_uploaded_stats, total_assigned_stats, recent_traffic, stex_assigned_numbers, voltx_assigned_numbers, zenex_assigned_numbers
    # Load FS_KEYS settings from SQLite bot_config table
    try:
        conn = get_db_conn()
        cursor = conn.execute("SELECT key, value FROM bot_config")
        rows = cursor.fetchall()
        if rows:
            for row in rows:
                k, v = row['key'], row['value']
                if k in FS_KEYS:
                    bot_settings[k] = json.loads(v)
            print("✅ Config loaded from SQLite!")
        else:
            # First run: save defaults to SQLite
            for k in [x for x in FS_KEYS if x in bot_settings]:
                conn.execute(
                    "INSERT OR REPLACE INTO bot_config (key, value) VALUES (?, ?)",
                    (k, json.dumps(bot_settings[k]))
                )
            conn.commit()
            print("✅ SQLite Config Initialized with defaults!")
    except Exception as e:
        print(f"❌ Error loading from SQLite: {e}")

    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding='utf-8') as f:
                data = json.load(f)
                saved_settings = data.get("bot_settings", {})
                for key, val in saved_settings.items():
                    if key not in FS_KEYS:
                        if key == "custom_messages":
                            for m_key, m_val in val.items():
                                bot_settings["custom_messages"][m_key] = m_val
                        else:
                            bot_settings[key] = val
                        
                for m_key, m_val in DEFAULT_CUSTOM_MESSAGES.items():
                    if m_key not in bot_settings["custom_messages"]:
                        bot_settings["custom_messages"][m_key] = m_val
                        
                number_batches = data.get("number_batches", {})
                manual_number_prices = data.get("manual_number_prices", {})
                used_numbers_list = data.get("used_numbers_list", [])
                used_numbers_meta = data.get("used_numbers_meta", {})
                total_uploaded_stats = data.get("total_uploaded_stats", 0)
                total_assigned_stats = data.get("total_assigned_stats", 0)
                recent_traffic = data.get("recent_traffic", [])
                stex_assigned_numbers = data.get("stex_assigned_numbers", {})
                voltx_assigned_numbers = data.get("voltx_assigned_numbers", {})
                zenex_assigned_numbers = data.get("zenex_assigned_numbers", {})
            print("✅ Local Stock/UI DB Loaded Successfully!")
        except Exception as e:
            print(f"❌ Error loading local DB: {e}")

_SA_IGNORE_PANEL_FIELDS = ("fail_count", "login_status", "alerted")

def _sa_norm(k, v):
    try:
        if k == "panels" and isinstance(v, list):
            v = [{kk: vv for kk, vv in p.items() if kk not in _SA_IGNORE_PANEL_FIELDS} if isinstance(p, dict) else p for p in v]
        return json.dumps(v, sort_keys=True, default=str)
    except Exception:
        return str(v)

def _sa_snapshot():
    return {k: (_copy.deepcopy(v), _sa_norm(k, v)) for k, v in list(bot_settings.items())}

def _sa_detect_and_revert():
    snap = getattr(_sa_local, "snap", None)
    if snap is None: return []
    changes = []
    for k, v in list(bot_settings.items()):
        old = snap.get(k)
        if old is None:
            changes.append((k, None, v))
        elif _sa_norm(k, v) != old[1]:
            changes.append((k, old[0], v))
    for k, old, new in changes:
        if k in snap: bot_settings[k] = snap[k][0]
        else: bot_settings.pop(k, None)
    return changes

def _sa_describe(changes):
    out = []
    for k, old, new in changes[:6]:
        def short(x):
            if isinstance(x, (str, int, float, bool)) or x is None:
                return str(x)[:40]
            if isinstance(x, (list, dict)): return f"{len(x)} items"
            return type(x).__name__
        out.append(f"{k}: {short(old)} → {short(new)}")
    return "; ".join(out)

def save_local_db():
    if _sa_active():
        _ch = _sa_detect_and_revert()
        if _ch:
            if not getattr(_sa_local, "blocked", None):
                _sa_local.blocked = "Settings change: " + _sa_describe(_ch)
            raise ApprovalNeeded()
    local_data = {
        "bot_settings": {k: v for k, v in bot_settings.items() if k not in FS_KEYS},
        "number_batches": number_batches,
        "manual_number_prices": manual_number_prices,
        "used_numbers_list": used_numbers_list,
        "total_uploaded_stats": total_uploaded_stats,
        "used_numbers_meta": used_numbers_meta,
        "total_assigned_stats": total_assigned_stats,
        "recent_traffic": recent_traffic,
        "stex_assigned_numbers": stex_assigned_numbers,
        "voltx_assigned_numbers": voltx_assigned_numbers,
        "zenex_assigned_numbers": zenex_assigned_numbers
    }
    try:
        with open(DB_FILE, "w", encoding='utf-8') as f:
            json.dump(local_data, f, indent=4)
    except Exception as e:
        pass

def _sync_fs():
    # Save FS_KEYS settings to SQLite bot_config table in background
    try:
        conn = get_db_conn()
        for k in FS_KEYS:
            if k in bot_settings:
                conn.execute(
                    "INSERT OR REPLACE INTO bot_config (key, value) VALUES (?, ?)",
                    (k, json.dumps(bot_settings[k]))
                )
        conn.commit()
    except: pass

def save_db():
    save_local_db()
    # Save config to SQLite in background so the bot is not slowed down
    threading.Thread(target=_sync_fs, daemon=True).start()

load_db()

# ==========================================================
# 🌟 EXPERT X: সার্ভিস লোগো (৬৩টা প্রিমিয়াম ইমোজি) সরাসরি কোডে
# প্রথমবার চালুর সময় শুধু যেগুলো এখনো নেই সেগুলো যোগ হয়; অ্যাডমিন আগে যা সেট করেছে তা বদলায় না।
# একবার যোগ হলে ফ্ল্যাগ সেভ হয়, তাই পরে অ্যাডমিন কিছু মুছলে সেটা আর ফিরে আসে না।
# ==========================================================
EXPERTX_PREMIUM_APPS = {
    "FACEBOOK": {"char": "📘", "id": "6204135273308102010", "name": "Facebook"},
    "WHATSAPP": {"char": "😎", "id": "6206060574002914922", "name": "WhatsApp"},
    "TELEGRAM": {"char": "😎", "id": "6208361482472661287", "name": "Telegram"},
    "WHATSAPP BUSINESSES": {"char": "🚫", "id": "6278545220934049948", "name": "WhatsApp Businesses"},
    "IMO": {"char": "💭", "id": "5296393407017556498", "name": "Imo"},
    "INSTAGRAM": {"char": "📸", "id": "6203919283697755275", "name": "Instagram"},
    "APPLE": {"char": "🍏", "id": "6269378983335303174", "name": "Apple"},
    "GOOGLE": {"char": "🍃", "id": "6194998963041476799", "name": "Google"},
    "MICROSOFT": {"char": "🪟", "id": "5334880948259427772", "name": "Microsoft"},
    "OTHER": {"char": "🛡", "id": "4956706659780003072", "name": "Other"},
    "TEAMS": {"char": "🧑‍🤝‍🧑", "id": "5334590977837403844", "name": "Teams"},
    "TIKTOK": {"char": "😎", "id": "6208237722990027906", "name": "Tiktok"},
    "BKASH": {"char": "💸", "id": "6276042225663090079", "name": "Bkash"},
    "ROCKET": {"char": "💸", "id": "6278396542051165838", "name": "Rocket"},
    "BYBIT": {"char": "📈", "id": "5348372939479751825", "name": "Bybit"},
    "BINANCE": {"char": "💸", "id": "6204122272442097907", "name": "Binance"},
    "MELBET": {"char": "🌟", "id": "5337102391244263212", "name": "Melbet"},
    "1XBET": {"char": "🤩", "id": "5294049995551428114", "name": "1xbet"},
    "SNAPCHAT": {"char": "👻", "id": "5359441366554255082", "name": "Snapchat"},
    "UBER": {"char": "🚗", "id": "5298715455316303708", "name": "Uber"},
    "PAYPAL": {"char": "💵", "id": "5776103539872896061", "name": "PayPal"},
    "DISCORD": {"char": "📱", "id": "6203913957938307600", "name": "Discord"},
    "AMAZON": {"char": "🌟", "id": "4995019580536524226", "name": "Amazon"},
    "VIBER": {"char": "💜", "id": "5463060437572528782", "name": "Viber"},
    "LINKEDIN": {"char": "💼", "id": "6224222994265279792", "name": "Linkedin"},
    "LINE": {"char": "🔒", "id": "5399818044866327279", "name": "Line"},
    "💜 WECHAT": {"char": "🌟", "id": "5782757599560602950", "name": "💜 Wechat"},
    "TWITTER": {"char": "🐦", "id": "5215726959056662534", "name": "Twitter"},
    "REDDIT": {"char": "👽", "id": "4992421103847604984", "name": "Reddit"},
    "PINTEREST": {"char": "📌", "id": "5346103513120258857", "name": "Pinterest"},
    "TWITCH": {"char": "🎮", "id": "5233333563306301418", "name": "Twitch"},
    "ZOOM": {"char": "📹", "id": "5881799193219043268", "name": "Zoom"},
    "SIGNAL": {"char": "💬", "id": "5293998404404272267", "name": "Signal"},
    "SLACK": {"char": "💻", "id": "4994972469040251302", "name": "Slack"},
    "SKYPE": {"char": "☎️", "id": "4992613535562334989", "name": "Skype"},
    "NETFLIX": {"char": "📱", "id": "6208295576199506306", "name": "Netflix"},
    "SPOTIFY": {"char": "🎵", "id": "5411392711146095115", "name": "Spotify"},
    "AMAZON PRIME": {"char": "📺", "id": "6111801057061374810", "name": "Amazon Prime"},
    "HOICHOI": {"char": "🍿", "id": "6104822598493801746", "name": "Hoichoi"},
    "DARAZ": {"char": "📦", "id": "5336879280578138635", "name": "Daraz"},
    "FOODPANDA": {"char": "🐼", "id": "5336879280578138635", "name": "Foodpanda"},
    "PATHAO": {"char": "🛵", "id": "5336879280578138635", "name": "Pathao"},
    "ALIEXPRESS": {"char": "🛒", "id": "5336879280578138635", "name": "AliExpress"},
    "SHOPEE": {"char": "🛍️", "id": "5373261557700509032", "name": "Shopee"},
    "PAYONEER": {"char": "💳", "id": "5336879280578138635", "name": "Payoneer"},
    "WISE": {"char": "🦉", "id": "5336879280578138635", "name": "Wise"},
    "CHATGPT": {"char": "🤖", "id": "5296516998996445955", "name": "ChatGPT"},
    "NOTION": {"char": "📓", "id": "5336879280578138635", "name": "Notion"},
    "GITHUB": {"char": "📱", "id": "6210703218901523677", "name": "GitHub"},
    "CANVA": {"char": "🖌️", "id": "5111661409008092227", "name": "Canva"},
    "FIGMA": {"char": "🎨", "id": "5336879280578138635", "name": "Figma"},
    "UPWORK": {"char": "💼", "id": "5336879280578138635", "name": "Upwork"},
    "FIVERR": {"char": "🟢", "id": "5336879280578138635", "name": "Fiverr"},
    "YAHOO": {"char": "🌐", "id": "5336879280578138635", "name": "Yahoo"},
    "DROPBOX": {"char": "☁️", "id": "5336879280578138635", "name": "Dropbox"},
    "COURSERA": {"char": "📚", "id": "5336879280578138635", "name": "Coursera"},
    "DUOLINGO": {"char": "🗣️", "id": "5336879280578138635", "name": "Duolingo"},
    "OTP WORK": {"char": "💼", "id": "6269317303309968384", "name": "OTP WORK"},
    "BOLT": {"char": "⚡", "id": "5343587658717219067", "name": "Bolt"},
    "EBAY": {"char": "📩", "id": "5294292974736253662", "name": "Ebay"},
    "DHL": {"char": "🔗", "id": "6116416836939557001", "name": "DHL"},
    "SHOP": {"char": "📱", "id": "5373261557700509032", "name": "SHOP"},
    "KITOPI": {"char": "📲", "id": "6323357462296535722", "name": "KITOPI"},
}

if not bot_settings.get("premium_apps_seeded_v1"):
    _pa = bot_settings.setdefault("premium_apps", {})
    _added = 0
    for _k, _v in EXPERTX_PREMIUM_APPS.items():
        if _k not in _pa:
            _pa[_k] = dict(_v); _added += 1
    bot_settings["premium_apps_seeded_v1"] = True
    try: save_db()
    except Exception as _e: print(f"premium apps seed save error: {_e}", flush=True)
    print(f"✅ Premium service logos seeded: +{_added} new", flush=True)

user_states = {}
temp_data = {}
support_relay_map = {}  # 🌟 Live Support: {admin-কে পাঠানো message_id -> user_chat_id}, রিপ্লাই ম্যাচ করার জন্য
user_cooldowns = {}
user_prefix_filter = {}  # 🌟 chat_id -> prefix (e.g. "2135654"); সেট থাকলে শুধু ওই prefix-এর নাম্বারই দেওয়া হবে
pending_withdrawals = {}
pending_subscriptions = {}

# ==========================================
# Telegram API & Helpers
# ==========================================
tg_session = requests.Session() # 🌟 Keep-Alive Connection (Makes bot 10x faster)

def api_call(method, payload=None):
    url = f"{BASE_URL}/{method}"
    try:
        # 🌟 Added timeout to prevent hanging!
        payload = _translate_payload(method, payload)
        res = tg_session.post(url, json=payload, timeout=15)
        return res.json()
    except Exception as e:
        return {}

def send_message(chat_id, text, reply_markup=None, parse_mode="HTML", effect_id=None):
    payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
    if reply_markup: payload["reply_markup"] = reply_markup
    if effect_id:
        payload["message_effect_id"] = str(effect_id)
    result = api_call("sendMessage", payload)
    if effect_id and not result.get("ok"):
        # ইফেক্ট সাপোর্ট না করলে (গ্রুপ/চ্যানেল বা ভুল ID) ইফেক্ট ছাড়াই আবার পাঠাও
        payload.pop("message_effect_id", None)
        result = api_call("sendMessage", payload)
    if not result.get("ok"):
        print(f"❌ sendMessage FAILED to {chat_id}: {result}")
    else:
        try: _cache_number_kb(chat_id, result.get("result", {}).get("message_id"), reply_markup)
        except Exception: pass
        print(f"✅ sendMessage OK to {chat_id}: msg_id={result.get('result',{}).get('message_id')}")
    return result

def send_photo(chat_id, photo_url_or_file_id, caption="", reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "photo": photo_url_or_file_id, "caption": caption, "parse_mode": parse_mode}
    if reply_markup: payload["reply_markup"] = reply_markup
    return api_call("sendPhoto", payload)

# ==========================================================================
# 🌟 [UPDATE] ভাষা সিস্টেম + User Control + নাম্বার আপলোড অপশন + OTP-details হেল্পার
# ==========================================================================
W_MONEY_ICON = "6339369117555891587"   # উইথড্র টাকার প্রিমিয়াম আইকন
LANG_REPROMPT_DAYS = 30   # এতদিন বটে কোনো কাজ না করে ফিরে /start দিলে আবার ভাষা জিজ্ঞেস করবে
LANGS = [("en", "English"), ("bn", "Bangla"), ("ur", "Urdu"), ("id", "Indonesia"), ("ar", "Arabic"), ("hi", "Hindi")]
LANG_CODES = [c for c, _ in LANGS]
_tl_ctx = threading.local()
_lang_cache = {}
_lang_pending = {}
_act_cache = {}
_lang_chosen = {}

# (English, Bangla, Urdu, Indonesian, Arabic, Hindi)
_TR_ROWS = [
    ("GET NUMBER", "নাম্বার নিন", "نمبر حاصل کریں", "AMBIL NOMOR", "احصل على رقم", "नंबर लें"),
    ("LIVE TRAFFIC", "লাইভ ট্রাফিক", "لائیو ٹریفک", "LALU LINTAS LIVE", "الحركة المباشرة", "लाइव ट्रैफिक"),
    ("MY ACCOUNT", "আমার অ্যাকাউন্ট", "میرا اکاؤنٹ", "AKUN SAYA", "حسابي", "मेरा अकाउंट"),
    ("LEADERBOARD", "লিডারবোর্ড", "لیڈر بورڈ", "PAPAN PERINGKAT", "لوحة المتصدرين", "लीडरबोर्ड"),
    ("SUPPORT", "সাপোর্ট", "سپورٹ", "DUKUNGAN", "الدعم", "सपोर्ट"),
    ("BOT DEVELOPER", "বট ডেভেলপার", "بوٹ ڈیولپر", "PENGEMBANG BOT", "مطور البوت", "बॉट डेवलपर"),
    ("Back", "পিছনে", "واپس", "Kembali", "رجوع", "वापस"),
    ("Cancel", "বাতিল", "منسوخ کریں", "Batal", "إلغاء", "रद्द करें"),
    ("History", "হিস্টোরি", "ہسٹری", "Riwayat", "السجل", "हिस्ट्री"),
    ("Withdraw", "উইথড্র", "رقم نکالیں", "Tarik Saldo", "سحب", "विड्रॉ"),
    ("Refer & Earn", "রেফার ও আয়", "ریفر کریں اور کمائیں", "Ajak & Dapatkan", "أحِل واربح", "रेफर करें और कमाएं"),
    ("COPY LINK", "লিংক কপি", "لنک کاپی کریں", "SALIN TAUTAN", "نسخ الرابط", "लिंक कॉपी करें"),
    ("Country", "দেশ", "ملک", "Negara", "الدولة", "देश"),
    ("Refresh", "রিফ্রেশ", "ریفریش", "Segarkan", "تحديث", "रिफ्रेश"),
    ("OTP Group", "OTP গ্রুপ", "OTP گروپ", "Grup OTP", "مجموعة OTP", "OTP ग्रुप"),
    ("Change Country", "দেশ পরিবর্তন", "ملک تبدیل کریں", "Ganti Negara", "تغيير الدولة", "देश बदलें"),
    ("Change Number", "নাম্বার পরিবর্তন", "نمبر تبدیل کریں", "Ganti Nomor", "تغيير الرقم", "नंबर बदलें"),
    ("View Otp", "OTP দেখুন", "OTP دیکھیں", "Lihat OTP", "عرض OTP", "OTP देखें"),
    ("Copy OTP", "OTP কপি", "OTP کاپی کریں", "Salin OTP", "نسخ OTP", "OTP कॉपी करें"),
    ("Join Channel", "চ্যানেল জয়েন করুন", "چینل جوائن کریں", "Gabung Channel", "انضم إلى القناة", "चैनल जॉइन करें"),
    ("Check Joined", "জয়েন চেক করুন", "جوائن چیک کریں", "Cek Gabung", "تحقق من الانضمام", "जॉइन चेक करें"),
    ("Please join our channels to use the bot!", "বট ব্যবহার করতে আমাদের চ্যানেলগুলোতে জয়েন করুন!",
     "بوٹ استعمال کرنے کے لیے ہمارے چینلز جوائن کریں!", "Silakan bergabung ke channel kami untuk menggunakan bot!",
     "يرجى الانضمام إلى قنواتنا لاستخدام البوت!", "बॉट इस्तेमाल करने के लिए हमारे चैनल जॉइन करें!"),
    ("Select a service:", "একটি সার্ভিস সিলেক্ট করুন:", "ایک سروس منتخب کریں:", "Pilih layanan:", "اختر خدمة:", "एक सर्विस चुनें:"),
    ("Contact us for any help:", "যেকোনো সাহায্যের জন্য আমাদের সাথে যোগাযোগ করুন:", "کسی بھی مدد کے لیے ہم سے رابطہ کریں:",
     "Hubungi kami untuk bantuan apa pun:", "تواصل معنا لأي مساعدة:", "किसी भी मदद के लिए हमसे संपर्क करें:"),
    ("Today's OTPs", "আজকের OTP", "آج کے OTP", "OTP Hari Ini", "رموز OTP اليوم", "आज के OTP"),
    ("Earn Per OTP", "প্রতি OTP আয়", "فی OTP کمائی", "Penghasilan per OTP", "الربح لكل OTP", "प्रति OTP कमाई"),
    ("Balance", "ব্যালেন্স", "بیلنس", "Saldo", "الرصيد", "बैलेंस"),
    ("Total OTPs", "মোট OTP", "کل OTP", "Total OTP", "إجمالي OTP", "कुल OTP"),
    ("Today", "আজ", "آج", "Hari Ini", "اليوم", "आज"),
    ("Last OTPs:", "সর্বশেষ OTP:", "آخری OTP:", "OTP Terakhir:", "آخر رموز OTP:", "पिछले OTP:"),
    ("Referral Overview", "রেফারেল ওভারভিউ", "ریفرل کا جائزہ", "Ikhtisar Referral", "نظرة عامة على الإحالات", "रेफरल ओवरव्यू"),
    ("Total Referrals", "মোট রেফারেল", "کل ریفرلز", "Total Referral", "إجمالي الإحالات", "कुल रेफरल"),
    ("Total Earnings", "মোট আয়", "کل کمائی", "Total Pendapatan", "إجمالي الأرباح", "कुल कमाई"),
    ("Reward per Referral", "প্রতি রেফারে রিওয়ার্ড", "فی ریفرل انعام", "Hadiah per Referral", "المكافأة لكل إحالة", "प्रति रेफरल रिवॉर्ड"),
    ("OTP Bonus", "OTP বোনাস", "OTP بونس", "Bonus OTP", "مكافأة OTP", "OTP बोनस"),
    ("Invite Link", "ইনভাইট লিংক", "دعوتی لنک", "Tautan Undangan", "رابط الدعوة", "इनवाइट लिंक"),
    ("per OTP", "প্রতি OTP", "فی OTP", "per OTP", "لكل OTP", "प्रति OTP"),
    ("Referral reward is added after your friend receives their first OTP.",
     "আপনার বন্ধু প্রথম OTP পাওয়ার পর রেফারেল রিওয়ার্ড যোগ হবে।",
     "آپ کے دوست کو پہلا OTP ملنے کے بعد ریفرل انعام شامل کیا جائے گا۔",
     "Hadiah referral ditambahkan setelah temanmu menerima OTP pertamanya.",
     "تتم إضافة مكافأة الإحالة بعد أن يستلم صديقك أول رمز OTP.",
     "आपके दोस्त को पहला OTP मिलने के बाद रेफरल रिवॉर्ड जुड़ेगा।"),
    ("TOP 10 USERS LEADERBOARD", "শীর্ষ ১০ ইউজার লিডারবোর্ড", "ٹاپ 10 صارفین لیڈر بورڈ", "PAPAN PERINGKAT 10 PENGGUNA TERATAS",
     "لوحة أفضل 10 مستخدمين", "टॉप 10 यूज़र लीडरबोर्ड"),
    ("Your Leaderboard Stats", "আপনার লিডারবোর্ড স্ট্যাটস", "آپ کے لیڈر بورڈ اعداد و شمار", "Statistik Papan Peringkatmu",
     "إحصائياتك في لوحة المتصدرين", "आपके लीडरबोर्ड स्टैट्स"),
    ("Rank", "র‍্যাংক", "رینک", "Peringkat", "الترتيب", "रैंक"),
    ("Earnings", "আয়", "کمائی", "Pendapatan", "الأرباح", "कमाई"),
    ("No OTPs received yet in this period.", "এই সময়ে এখনো কোনো OTP আসেনি।", "اس مدت میں ابھی تک کوئی OTP موصول نہیں ہوا۔",
     "Belum ada OTP yang diterima pada periode ini.", "لم يتم استلام أي OTP في هذه الفترة بعد.", "इस अवधि में अभी तक कोई OTP नहीं मिला।"),
    ("Be the first one!", "প্রথম হয়ে যান!", "پہلے بنیں!", "Jadilah yang pertama!", "كن الأول!", "पहले बनें!"),
    ("You haven't received any OTPs yet in this period", "এই সময়ে আপনি এখনো কোনো OTP পাননি",
     "اس مدت میں آپ کو ابھی تک کوئی OTP نہیں ملا", "Kamu belum menerima OTP apa pun pada periode ini",
     "لم تستلم أي OTP في هذه الفترة بعد", "इस अवधि में आपको अभी तक कोई OTP नहीं मिला"),
    ("New Referral !", "নতুন রেফারেল!", "نیا ریفرل!", "Referral Baru!", "إحالة جديدة!", "नया रेफरल!"),
    ("You Received", "আপনি পেয়েছেন", "آپ کو ملا", "Kamu Menerima", "لقد استلمت", "आपको मिला"),
    ("From User ID:", "ইউজার আইডি:", "یوزر آئی ڈی:", "Dari ID Pengguna:", "من معرّف المستخدم:", "यूज़र आईडी:"),
    ("New OTP Received", "নতুন OTP এসেছে", "نیا OTP موصول ہوا", "OTP Baru Diterima", "تم استلام OTP جديد", "नया OTP मिला"),
    ("Service", "সার্ভিস", "سروس", "Layanan", "الخدمة", "सर्विस"),
    ("Number", "নাম্বার", "نمبر", "Nomor", "الرقم", "नंबर"),
    ("Earned", "আয়", "کمایا", "Pendapatan", "المكسب", "कमाई"),
    ("Earn", "আয়", "کمائی", "Dapat", "الربح", "कमाई"),
    ("PRICE", "মূল্য", "قیمت", "HARGA", "السعر", "कीमत"),
    ("Price", "মূল্য", "قیمت", "Harga", "السعر", "कीमत"),
    ("Welcome to Number & OTP Service", "নাম্বার ও OTP সার্ভিসে স্বাগতম", "نمبر اور OTP سروس میں خوش آمدید",
     "Selamat datang di Layanan Nomor & OTP", "مرحبًا بك في خدمة الأرقام و OTP", "नंबर और OTP सर्विस में आपका स्वागत है"),
    ("Choose an option below\nto continue using the bot.", "বট ব্যবহার চালিয়ে যেতে\nনিচ থেকে একটি অপশন বেছে নিন।",
     "بوٹ کا استعمال جاری رکھنے کے لیے\nنیچے سے ایک آپشن منتخب کریں۔", "Pilih opsi di bawah\nuntuk melanjutkan menggunakan bot.",
     "اختر خيارًا أدناه\nلمتابعة استخدام البوت.", "बॉट का इस्तेमाल जारी रखने के लिए\nनीचे से एक विकल्प चुनें।"),
    ("Premium OTP Service", "প্রিমিয়াম OTP সার্ভিস", "پریمیم OTP سروس", "Layanan OTP Premium", "خدمة OTP المميزة", "प्रीमियम OTP सर्विस"),
    ("Number out of stock!", "নাম্বার স্টকে নেই!", "نمبر اسٹاک میں ختم ہے!", "Nomor habis stok!", "الأرقام غير متوفرة حاليًا!", "नंबर स्टॉक में नहीं है!"),
    ("You are banned from using this bot!", "আপনাকে এই বট ব্যবহার থেকে ব্যান করা হয়েছে!",
     "آپ پر اس بوٹ کے استعمال کی پابندی لگا دی گئی ہے!", "Kamu diblokir dari menggunakan bot ini!",
     "تم حظرك من استخدام هذا البوت!", "आपको इस बॉट का इस्तेमाल करने से बैन कर दिया गया है!"),
    ("If you think this is a mistake, please contact support.", "এটি ভুল মনে হলে অনুগ্রহ করে সাপোর্টে যোগাযোগ করুন।",
     "اگر آپ کو لگتا ہے کہ یہ غلطی ہے تو براہ کرم سپورٹ سے رابطہ کریں۔", "Jika kamu merasa ini kesalahan, silakan hubungi dukungan.",
     "إذا كنت تعتقد أن هذا خطأ، يرجى التواصل مع الدعم.", "अगर आपको लगता है कि यह गलती है, तो कृपया सपोर्ट से संपर्क करें।"),
    ("The bot is currently under maintenance.", "বটটি বর্তমানে রক্ষণাবেক্ষণের কাজে আছে।", "بوٹ فی الحال دیکھ بھال کے تحت ہے۔",
     "Bot sedang dalam pemeliharaan.", "البوت قيد الصيانة حاليًا.", "बॉट अभी रखरखाव में है।"),
    ("Please try again after some time.", "অনুগ্রহ করে কিছুক্ষণ পরে আবার চেষ্টা করুন।", "براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔",
     "Silakan coba lagi nanti.", "يرجى المحاولة مرة أخرى بعد قليل.", "कृपया कुछ देर बाद फिर कोशिश करें।"),
    ("Processing... Finding Number...", "প্রসেস হচ্ছে... নাম্বার খোঁজা হচ্ছে...", "پروسیسنگ جاری ہے... نمبر تلاش کیا جا رہا ہے...",
     "Memproses... Mencari nomor...", "جارٍ المعالجة... البحث عن رقم...", "प्रोसेस हो रहा है... नंबर खोजा जा रहा है..."),
    ("You have already taken all numbers or stock is empty!", "আপনি ইতিমধ্যে সব নাম্বার নিয়েছেন অথবা স্টক খালি!",
     "آپ پہلے ہی تمام نمبر لے چکے ہیں یا اسٹاک خالی ہے!", "Kamu sudah mengambil semua nomor atau stok kosong!",
     "لقد أخذت جميع الأرقام بالفعل أو المخزون فارغ!", "आप सभी नंबर ले चुके हैं या स्टॉक खाली है!"),
    ("Traffic Overview", "ট্রাফিক ওভারভিউ", "ٹریفک کا جائزہ", "Ikhtisar Lalu Lintas", "نظرة عامة على الحركة", "ट्रैफिक ओवरव्यू"),
    ("Available Numbers", "উপলব্ধ নাম্বার", "دستیاب نمبرز", "Nomor Tersedia", "الأرقام المتاحة", "उपलब्ध नंबर"),
    ("Assigned Numbers", "বরাদ্দকৃত নাম্বার", "تفویض کردہ نمبرز", "Nomor Terpakai", "الأرقام المخصصة", "आवंटित नंबर"),
    ("NEW NUMBERS", "নতুন নাম্বার", "نئے نمبرز", "NOMOR BARU", "أرقام جديدة", "नए नंबर"),
    ("OTP Price", "OTP মূল্য", "OTP قیمت", "Harga OTP", "سعر OTP", "OTP कीमत"),
    ("Total Added", "মোট যোগ হয়েছে", "کل شامل کیے گئے", "Total Ditambahkan", "إجمالي المضاف", "कुल जोड़े गए"),
    ("Use /start to get your numbers!", "আপনার নাম্বার পেতে /start দিন!", "اپنے نمبرز حاصل کرنے کے لیے /start دبائیں!",
     "Gunakan /start untuk mendapatkan nomormu!", "استخدم /start للحصول على أرقامك!", "अपने नंबर पाने के लिए /start करें!"),
    ("Select the withdraw amount:", "উইথড্রর পরিমাণ বেছে নিন:", "نکالنے کی رقم منتخب کریں:", "Pilih jumlah penarikan:", "اختر مبلغ السحب:", "विड्रॉ की राशि चुनें:"),
    ("WITHDRAWAL REQUEST SUBMITTED", "উইথড্র রিকোয়েস্ট জমা হয়েছে", "رقم نکالنے کی درخواست جمع ہو گئی", "PERMINTAAN PENARIKAN TERKIRIM", "تم إرسال طلب السحب", "विड्रॉ रिक्वेस्ट जमा हो गई"),
    ("Req ID", "রিকোয়েস্ট আইডি", "درخواست آئی ڈی", "ID Permintaan", "رقم الطلب", "रिक्वेस्ट आईडी"),
    ("Amount", "পরিমাণ", "رقم", "Jumlah", "المبلغ", "राशि"),
    ("Method", "মেথড", "طریقہ", "Metode", "الطريقة", "मेथड"),
    ("Status", "স্ট্যাটাস", "اسٹیٹس", "Status", "الحالة", "स्टेटस"),
    ("Pending review", "রিভিউয়ের অপেক্ষায়", "جائزے کا انتظار", "Menunggu peninjauan", "قيد المراجعة", "समीक्षा लंबित"),
    ("You will be notified once it is approved or rejected.", "অ্যাপ্রুভ বা রিজেক্ট হলে আপনাকে জানানো হবে।", "منظور یا مسترد ہونے پر آپ کو اطلاع دی جائے گی۔", "Kamu akan diberi tahu setelah disetujui atau ditolak.", "سيتم إعلامك عند الموافقة أو الرفض.", "अप्रूव या रिजेक्ट होने पर आपको सूचित किया जाएगा।"),
    ("Send your account number below:", "নিচে আপনার অ্যাকাউন্ট নাম্বার পাঠান:", "نیچے اپنا اکاؤنٹ نمبر بھیجیں:", "Kirim nomor akunmu di bawah:", "أرسل رقم حسابك أدناه:", "नीचे अपना अकाउंट नंबर भेजें:"),
    ("Close", "বন্ধ করুন", "بند کریں", "Tutup", "إغلاق", "बंद करें"),
]
_TR_RX_ROWS = [
    (r"Select a country for (.+?):",
     {"bn": r"\1-এর জন্য একটি দেশ সিলেক্ট করুন:", "ur": r"\1 کے لیے ملک منتخب کریں:", "id": r"Pilih negara untuk \1:",
      "ar": r"اختر دولة لـ \1:", "hi": r"\1 के लिए देश चुनें:"}),
    (r"\(first (\d+) OTPs of each friend\)",
     {"bn": r"(প্রতি বন্ধুর প্রথম \1টি OTP পর্যন্ত)", "ur": r"(ہر دوست کے پہلے \1 OTP تک)", "id": r"(untuk \1 OTP pertama dari setiap teman)",
      "ar": r"(لأول \1 رمز OTP لكل صديق)", "hi": r"(हर दोस्त के पहले \1 OTP तक)"}),
    (r"This Number Will Active For (\d+) Min",
     {"bn": r"এই নাম্বারটি \1 মিনিট সক্রিয় থাকবে", "ur": r"یہ نمبر \1 منٹ کے لیے فعال رہے گا", "id": r"Nomor ini aktif selama \1 menit",
      "ar": r"سيبقى هذا الرقم نشطًا لمدة \1 دقيقة", "hi": r"यह नंबर \1 मिनट तक सक्रिय रहेगा"}),
]
_TR_TABLES = {}
_TR_COMPILED = {}
_TR_RX = {}
_MENU_REV = {}


def _build_tr():
    cols = {"bn": 1, "ur": 2, "id": 3, "ar": 4, "hi": 5}
    for lg, ci in cols.items():
        table = {row[0]: row[ci] for row in _TR_ROWS}
        keys = sorted(table.keys(), key=len, reverse=True)
        pat = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(k) for k in keys) + r")(?![A-Za-z0-9_])")
        _TR_COMPILED[lg] = (pat, table)
        _TR_RX[lg] = [(re.compile(p), tpl[lg]) for p, tpl in _TR_RX_ROWS]
        for key in ("GET NUMBER", "LIVE TRAFFIC", "MY ACCOUNT", "LEADERBOARD", "SUPPORT", "BOT DEVELOPER"):
            _MENU_REV[table[key]] = key


_build_tr()
_TAG_SPLIT = re.compile(r"(<[^>]*>)")


def tr_text(text, lang):
    """ডিকশনারি-ভিত্তিক অনুবাদ: যা ডিকশনারিতে নেই সেটা অপরিবর্তিত (ইংরেজি) থাকে — কখনো উল্টাপাল্টা লেখা বানায় না।"""
    if not text or lang == "en" or lang not in _TR_COMPILED:
        return text
    pat, table = _TR_COMPILED[lang]
    out, in_code = [], False
    for p in _TAG_SPLIT.split(str(text)):
        if p.startswith("<"):
            low = p.lower()
            if low.startswith("<code") or low.startswith("<pre"): in_code = True
            elif low.startswith("</code") or low.startswith("</pre"): in_code = False
            out.append(p)
            continue
        if in_code:
            out.append(p)
            continue
        for rx, tpl in _TR_RX.get(lang, []):
            p = rx.sub(tpl, p)
        p = pat.sub(lambda m: table[m.group(0)], p)
        out.append(p)
    return "".join(out)


def tr_reverse_menu(text):
    """রিপ্লাই-কিবোর্ডের অনূদিত বাটনের লেখা ইউজার চাপলে সেটাকে আবার আসল (ইংরেজি) কমান্ডে ফিরিয়ে আনে"""
    return _MENU_REV.get((text or "").strip(), text)


def _lang_of(chat_id):
    try:
        cid = int(chat_id)
    except Exception:
        return "en"
    if cid <= 0:
        return "en"
    k = str(cid)
    if k in _lang_cache:
        return _lang_cache[k]
    lg = None
    try:
        row = get_db_conn().execute("SELECT lang FROM users WHERE user_id=?", (k,)).fetchone()
        lg = row["lang"] if row else None
    except Exception:
        lg = None
    lg = lg if lg in LANG_CODES else "en"
    _lang_cache[k] = lg
    return lg


def _tr_markup(rm, lang):
    if not isinstance(rm, dict):
        return rm
    rm = dict(rm)
    for key in ("inline_keyboard", "keyboard"):
        rows = rm.get(key)
        if isinstance(rows, list):
            new_rows = []
            for row in rows:
                new_row = []
                for b in row:
                    if isinstance(b, dict) and isinstance(b.get("text"), str):
                        b = dict(b); b["text"] = tr_text(b["text"], lang)
                    elif isinstance(b, str):
                        b = tr_text(b, lang)
                    new_row.append(b)
                new_rows.append(new_row)
            rm[key] = new_rows
    return rm


def _translate_payload(method, payload):
    try:
        if not payload or getattr(_tl_ctx, "skip", False):
            return payload
        if method in ("sendMessage", "editMessageText", "editMessageCaption", "sendPhoto", "sendDocument", "sendVideo", "editMessageReplyMarkup"):
            lang = _lang_of(payload.get("chat_id"))
        elif method == "answerCallbackQuery":
            lang = _lang_of(getattr(_tl_ctx, "cid", None))
        else:
            return payload
        if lang == "en":
            return payload
        p = dict(payload)
        for k in ("text", "caption"):
            if isinstance(p.get(k), str):
                p[k] = tr_text(p[k], lang)
        if "reply_markup" in p:
            p["reply_markup"] = _tr_markup(p["reply_markup"], lang)
        return p
    except Exception:
        return payload


LANG_DONE = {
    "en": "✅ Language set to <b>English</b>. Type /lang anytime to change it.",
    "bn": "✅ ভাষা সেট হয়েছে: <b>বাংলা</b>। যেকোনো সময় /lang লিখে ভাষা পরিবর্তন করতে পারবেন।",
    "ur": "✅ زبان <b>اردو</b> پر سیٹ ہو گئی۔ کسی بھی وقت /lang لکھ کر زبان تبدیل کریں۔",
    "id": "✅ Bahasa diatur ke <b>Indonesia</b>. Ketik /lang kapan saja untuk mengubahnya.",
    "ar": "✅ تم ضبط اللغة على <b>العربية</b>. اكتب /lang في أي وقت لتغييرها.",
    "hi": "✅ भाषा <b>हिंदी</b> पर सेट हो गई। कभी भी /lang लिखकर भाषा बदलें।",
}


def lang_picker_kb():
    rows, pair = [], []
    for code, name in LANGS:
        pair.append({"text": name, "callback_data": f"lang_set_{code}", "style": "primary"})
        if len(pair) == 2:
            rows.append(pair); pair = []
    if pair: rows.append(pair)
    return {"inline_keyboard": rows}


def lang_send_picker(chat_id, pending_start=False):
    _lang_pending[chat_id] = bool(pending_start)
    send_message(chat_id, render_body_text(f"{PEM['world']} <b>Select language</b>\n──────────────────\n<i>Choose your language to continue.</i>"),
                 reply_markup=lang_picker_kb())


def _db_quiet_exec(sql, args):
    """নিজের হালকা আপডেট (ভাষা/অ্যাক্টিভিটি) সাব-অ্যাডমিন অ্যাপ্রুভাল সিস্টেমে আটকে যাতে না যায়"""
    prev = getattr(_sa_local, "active", False)
    _sa_local.active = False
    try:
        conn = get_db_conn()
        with _db_write_lock:
            conn.execute(sql, args)
            conn.commit()
    finally:
        _sa_local.active = prev


def set_lang(uid, code):
    uid = str(uid)
    if code not in LANG_CODES: return
    _lang_cache[uid] = code
    _lang_chosen[uid] = time.time()
    try:
        get_user(uid)
        _db_quiet_exec("INSERT OR IGNORE INTO users (user_id, balance, total_refers, total_otps, banned, verified) VALUES (?, 0.0, 0, 0, 0, 0)", (uid,))
        _db_quiet_exec("UPDATE users SET lang=? WHERE user_id=?", (code, uid))
        if uid in user_cache: user_cache[uid]["lang"] = code
        row = get_db_conn().execute("SELECT lang FROM users WHERE user_id=?", (uid,)).fetchone()
        saved = row["lang"] if row else None
        if saved != code:
            print(f"⚠️ set_lang: DB shows {saved!r} after saving {code!r} for {uid}", flush=True)
    except Exception as e:
        print(f"set_lang error: {e}", flush=True)


def touch_activity(uid):
    uid = str(uid); now = time.time()
    if now - _act_cache.get(uid, 0) < 120: return
    _act_cache[uid] = now
    try:
        get_user(uid)
        _db_quiet_exec("UPDATE users SET last_active=? WHERE user_id=?", (now, uid))
    except Exception as e:
        print(f"touch_activity error: {e}", flush=True)


def lang_needs_prompt(chat_id, text):
    """নতুন ইউজার (ভাষা সেট নেই) অথবা অনেকদিন পর ফিরে আসা ইউজার /start দিলে true; বাকিদের জন্য কখনোই না"""
    if not (text or "").startswith("/start"):
        return False
    uid_ = str(chat_id); now_ = time.time()
    ch_ = _lang_chosen.get(uid_)
    if ch_:
        # এই সেশনে ভাষা বাছাই হয়ে গেছে: শুধু অনেকদিন নিষ্ক্রিয় থাকলেই আবার জিজ্ঞেস করবে
        return (now_ - _act_cache.get(uid_, ch_)) > LANG_REPROMPT_DAYS * 86400
    try:
        row = get_db_conn().execute("SELECT lang, last_active FROM users WHERE user_id=?", (str(chat_id),)).fetchone()
        lg = row["lang"] if row else None
        la = row["last_active"] if row else None
        if lg not in LANG_CODES:
            return True
        if la and time.time() - float(la) > LANG_REPROMPT_DAYS * 86400:
            return True
    except Exception as e:
        print(f"lang_needs_prompt error: {e}", flush=True)
    return False


def lang_handle_choice(call, chat_id, msg_id, data):
    code = data.replace("lang_set_", "", 1)
    if code not in LANG_CODES:
        return
    pending = _lang_pending.pop(chat_id, False)
    set_lang(chat_id, code)
    touch_activity(chat_id)
    answer_callback(call["id"])
    delete_message(chat_id, msg_id)
    if pending:
        send_message(chat_id, render_body_text(LANG_DONE[code]))
        handle_message({"message_id": 0, "date": int(time.time()), "chat": {"id": chat_id, "type": "private"},
                        "from": call.get("from") or {"id": chat_id}, "text": "/start"})
    else:
        send_message(chat_id, render_body_text(LANG_DONE[code]), reply_markup=main_menu(chat_id))


# ---------- নাম্বার/OTP হেল্পার ----------
def _bal_fmt(x):
    s = f"{float(x):.4f}"
    while s.endswith("0") and len(s.split(".")[1]) > 2:
        s = s[:-1]
    return s


def _clean_digits(num):
    d = re.sub(r"\D", "", str(num)) if num is not None else ""
    return d or None


def _otp_source_label(clean_num):
    try:
        k = str(clean_num)
        for nm, d in (("StexSMS", stex_assigned_numbers), ("VoltX", voltx_assigned_numbers), ("Zenex", zenex_assigned_numbers), ("ScarFace", bot_settings.get("sf_assigned", {}))):
            if k in d or ("+" + k) in d:
                return nm
    except Exception:
        pass
    return "Manual Upload"


def get_per_user_count(service, country):
    """এই সার্ভিস+দেশে প্রতি ইউজার কয়টা নাম্বার পাবে (সেট না থাকলে গ্লোবাল NUM/REQ)"""
    try:
        m = bot_settings.get("country_num_req") or {}
        v = m.get(f"{str(service).upper()}|{str(country).upper()}")
        if v and int(v) > 0:
            return int(v)
    except Exception:
        pass
    try:
        return max(1, int(bot_settings.get("num_req", 1) or 1))
    except Exception:
        return 1


def _pu_count(batch):
    return get_per_user_count((batch or {}).get("service"), (batch or {}).get("country"))


def sve_countries(name):
    cs = set()
    for b in number_batches.values():
        if str(b.get("service")) == name and b.get("country"):
            cs.add(str(b["country"]).upper())
    for tag in ("stex", "voltx", "zenex"):
        for c in (bot_settings.get(f"{tag}_services", {}).get(name, {}) or {}).keys():
            cs.add(str(c).upper())
    return sorted(cs)


def sve_perm_view(idx, name):
    cl = sve_countries(name)
    kb = []
    for ci, c in enumerate(cl):
        kb.append([{"text": f"{c} — {get_per_user_count(name, c)} / user", "icon_custom_emoji_id": "5431786620321817005", "callback_data": f"sve_c_{idx}_{ci}", "style": "primary"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"sve_p_{idx}", "style": "danger"}])
    txt = (f"👥 <b>Numbers per User — {html.escape(name)}</b>\n\nযে দেশের সংখ্যা বদলাতে চান সেটা সিলেক্ট করুন।\n"
           f"<i>সেট না থাকলে গ্লোবাল NUM/REQ ({int(bot_settings.get('num_req', 1) or 1)}) ব্যবহার হয়।</i>") if cl else \
          f"👥 <b>Numbers per User — {html.escape(name)}</b>\n\nএই সার্ভিসে এখনো কোনো দেশ নেই।"
    return render_body_text(txt), {"inline_keyboard": kb}


# ---------- User Control Center ----------
def um_find_user(q):
    q = (q or "").strip()
    if not q: return None
    conn = get_db_conn()
    if q.lstrip("-").isdigit():
        row = conn.execute("SELECT user_id FROM users WHERE user_id=?", (q,)).fetchone()
        return row["user_id"] if row else None
    uname = q.lstrip("@").strip().lower()
    if not uname: return None
    row = conn.execute("SELECT user_id FROM users WHERE lower(tg_username)=?", (uname,)).fetchone()
    return row["user_id"] if row else None


def um_success_stats(uid):
    """সাকসেস রেট = (যতগুলো নাম্বারে OTP এসেছে) ÷ (মোট নেওয়া নাম্বার) × 100"""
    conn = get_db_conn(); uid = str(uid)
    taken = conn.execute("SELECT COUNT(*) FROM gen_log WHERE user_id=?", (uid,)).fetchone()[0]
    got_n = conn.execute("SELECT COUNT(DISTINCT num) FROM otp_log WHERE user_id=? AND num IS NOT NULL AND num!=''", (uid,)).fetchone()[0]
    legacy = conn.execute("SELECT COUNT(*) FROM otp_log WHERE user_id=? AND (num IS NULL OR num='')", (uid,)).fetchone()[0]
    ok = got_n + legacy
    pct = 0.0 if taken <= 0 else min(100.0, ok * 100.0 / taken)
    return int(taken), int(ok), pct


def um_profile_view(uid):
    uid = str(uid); conn = get_db_conn(); ds = _day_start()
    u = conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
    if not u: return None, None
    keys = u.keys()
    taken, ok, pct = um_success_stats(uid)
    t_o = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(reward),0) AS s FROM otp_log WHERE user_id=? AND ts>=?", (uid, ds)).fetchone()
    t_g = conn.execute("SELECT COUNT(*) FROM gen_log WHERE user_id=? AND ts>=?", (uid, ds)).fetchone()[0]
    uname = f"@{html.escape(u['tg_username'])}" if ("tg_username" in keys and u["tg_username"]) else "Not Set"
    name = html.escape(str(u["display_name"] or "—")) if "display_name" in keys else "—"
    lang_nm = dict(LANGS).get(u["lang"] if "lang" in keys else None, "Not set")
    banned = bool(u["banned"])
    filled = int(round(pct / 10))
    bar = "▓" * filled + "░" * (10 - filled)
    la = u["last_active"] if "last_active" in keys else None
    last_txt = datetime.fromtimestamp(float(la)).strftime("%d %b %Y, %I:%M %p") if la else "—"
    txt = (f"🎛 <b>USER CONTROL</b>\n━━━━━━━━━━━━━━━━\n"
           f"🆔 Chat ID: <code>{uid}</code>\n"
           f"👤 Name: <b>{name}</b>\n"
           f"🔗 Username: {uname}\n"
           f"🌐 Language: <b>{lang_nm}</b>\n"
           f"🕓 Last Active: <b>{last_txt}</b>\n"
           f"━━━━━━━━━━━━━━━━\n"
           f"💰 Balance: <b>{float(u['balance'] or 0):.2f} ৳</b>\n"
           f"👥 Referrals: <b>{int(u['total_refers'] or 0)}</b>\n"
           f"📨 Total OTPs: <b>{int(u['total_otps'] or 0)}</b>\n"
           f"📱 Numbers Taken: <b>{taken}</b>\n"
           f"🎯 Success Rate: <b>{pct:.1f}%</b>  <code>{bar}</code>\n"
           f"━━━━━━━━━━━━━━━━\n"
           f"📅 <b>Today</b>: OTP <b>{int(t_o['c'])}</b> | Earned <b>{float(t_o['s']):.2f} ৳</b> | Numbers <b>{int(t_g)}</b>\n"
           f"🚦 Status: <b>{'🚫 BANNED' if banned else '✅ Active'}</b>")
    ban_btn = ({"text": "Unban User", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"um_c_unb_{uid}", "style": "success"} if banned
               else {"text": "Ban User", "icon_custom_emoji_id": "5334807341109908955", "callback_data": f"um_c_ban_{uid}", "style": "danger"})
    kb = {"inline_keyboard": [
        [{"text": "Add Balance", "icon_custom_emoji_id": "5348469219761626211", "callback_data": f"um_c_add_{uid}", "style": "success"},
         {"text": "Remove Balance", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"um_c_sub_{uid}", "style": "danger"}],
        [ban_btn],
        [{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"um_c_ref_{uid}", "style": "primary"},
         {"text": "Find Another", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "um_ctl", "style": "primary"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "user_management", "style": "danger"}]]}
    return render_body_text(txt), kb


def um_set_ban(uid, flag):
    uid = str(uid)
    conn = get_db_conn()
    conn.execute("UPDATE users SET banned=? WHERE user_id=?", (1 if flag else 0, uid))
    if not flag:
        conn.execute("UPDATE users SET temp_ban_until=NULL, ban_escalation_level=0 WHERE user_id=?", (uid,))
    conn.commit()
    if uid in user_cache:
        user_cache[uid]["banned"] = bool(flag)
        if not flag:
            user_cache[uid]["temp_ban_until"] = None
            user_cache[uid]["ban_escalation_level"] = 0
    user_banned_cache[int(uid)] = {"banned": bool(flag), "time": time.time()}


# ---------- নাম্বার আপলোড ফাইনালাইজ (ব্রডকাস্ট ON/OFF) ----------

# ===== Panel name tracking + universal number extraction =====
def extract_numbers_from_text(txt):
    out = []; seen = set()
    for chunk in re.split(r"[\n\r,;\t|]+", txt or ""):
        chunk = chunk.strip()
        if not chunk: continue
        toks = chunk.split()
        parts = [chunk]
        if len(toks) > 1 and all(len(re.sub(r"\D", "", t)) >= 8 for t in toks):
            parts = toks
        for part in parts:
            d = re.sub(r"\D", "", part)
            if 8 <= len(d) <= 15 and d not in seen:
                seen.add(d); out.append(d)
    return out

def extract_numbers_from_bytes(raw, filename=""):
    import zipfile, io
    texts = []
    try:
        if raw[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(raw))
            for nm in z.namelist():
                if nm.endswith(".xml") and ("sharedStrings" in nm or "worksheets" in nm or nm.endswith("document.xml")):
                    x = z.read(nm).decode("utf-8", "ignore")
                    texts.append(re.sub(r"<[^>]+>", "\n", x))
        else:
            texts.append(raw.decode("utf-8", "ignore") if b"\x00" not in raw[:2000] else raw.decode("utf-16", "ignore"))
    except Exception as e:
        print(f"extract numbers error: {e}", flush=True)
    return extract_numbers_from_text("\n".join(texts))

def _pn_today(): return datetime.now().strftime("%Y-%m-%d")
def _pn_clean(n): return re.sub(r"\D", "", str(n))

def panel_stat_add_upload(panel, count):
    st = bot_settings.setdefault("panel_stats", {}).setdefault(panel, {"up_total": 0, "up_day": {}, "otp_total": 0, "otp_day": {}})
    st["up_total"] += count
    st["up_day"][_pn_today()] = st["up_day"].get(_pn_today(), 0) + count

def panel_stat_otp(num):
    try:
        panel = bot_settings.get("number_panel_map", {}).get(_pn_clean(num))
        if not panel: return
        st = bot_settings.setdefault("panel_stats", {}).setdefault(panel, {"up_total": 0, "up_day": {}, "otp_total": 0, "otp_day": {}})
        st["otp_total"] += 1
        st["otp_day"][_pn_today()] = st["otp_day"].get(_pn_today(), 0) + 1
    except Exception as e:
        print(f"panel stat error: {e}", flush=True)

def panel_stats_text():
    t = _pn_today(); ps = bot_settings.get("panel_stats", {})
    if not ps: return "📊 <b>Panel Stats</b>\n\nNo panel data yet. Upload numbers with a panel name."
    lines = ["📊 <b>Panel Stats</b>\n"]
    tu = tt = to = ttot = 0
    for name, st in sorted(ps.items()):
        u_t = st.get("up_day", {}).get(t, 0); o_t = st.get("otp_day", {}).get(t, 0)
        lines.append(f"🏷 <b>{html.escape(name)}</b>\n   📤 Numbers: today <b>{u_t}</b> | total <b>{st.get('up_total',0)}</b>\n   ✅ OTP: today <b>{o_t}</b> | total <b>{st.get('otp_total',0)}</b>\n")
        tu += u_t; tt += st.get("up_total", 0); to += o_t; ttot += st.get("otp_total", 0)
    lines.append(f"➖➖➖➖\n<b>ALL PANELS</b>\n📤 Numbers: today <b>{tu}</b> | total <b>{tt}</b>\n✅ OTP: today <b>{to}</b> | total <b>{ttot}</b>")
    return "\n".join(lines)

def upload_finalize(chat_id, do_broadcast):
    global total_uploaded_stats
    td = temp_data.get(chat_id) or {}
    service = td.get("service"); country = td.get("country")
    price = td.get("batch_price"); raw_numbers = td.get("numbers", [])
    per_user = int(td.get("per_user", 0) or 0)
    if not service or country is None or price is None:
        send_message(chat_id, render_body_text("❌ Session expired. Please upload the file again."))
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        return
    clean_nums = []
    for num in raw_numbers:
        num = num.strip()
        if num:
            if not num.startswith("+"): num = "+" + num
            clean_nums.append(num)
    batch_id = str(uuid.uuid4())[:8]
    panel_name = (td.get("panel") or "Unknown").strip()[:40]
    number_batches[batch_id] = {"filename": td.get("filename"), "service": service, "country": country, "otp_price": price, "panel": panel_name,
                                "numbers": [{"num": n, "shares": 0, "used_by": []} for n in clean_nums]}
    for n in clean_nums:
        manual_number_prices[str(n).replace("+", "").replace(" ", "").replace("-", "").strip()] = price
    total_uploaded_stats += len(clean_nums)
    _npm = bot_settings.setdefault("number_panel_map", {})
    for n in clean_nums: _npm[_pn_clean(n)] = panel_name
    panel_stat_add_upload(panel_name, len(clean_nums))
    if per_user > 0:
        bot_settings.setdefault("country_num_req", {})[f"{str(service).upper()}|{str(country).upper()}"] = per_user
    save_db()

    app_full_name, prem_app_html = get_service_info_html(service)
    prem_flag_html = get_flag_info_html(clean_nums[0]) if clean_nums else f"{PEM['world']} "
    pu_now = get_per_user_count(service, country)
    summary = (f"{PEM['ok']} <b>Numbers added!</b>\n🛠 Service: <b>{html.escape(str(service))}</b>\n🌍 Country: <b>{html.escape(str(country))}</b>\n"
               f"🏷 Panel: <b>{html.escape(panel_name)}</b>\n📤 Total: <b>{len(clean_nums)}</b>\n💰 Price: <b>{price} ৳</b>\n👥 Per user: <b>{pu_now}</b>\n")
    if do_broadcast:
        broadcast_txt = render_body_text(
            f"➖➖➖➖➖➖➖➖\n《 NEW NUMBERS 》\n➖➖➖➖➖➖➖➖\n{prem_flag_html} {country} {prem_app_html} {service}\n"
            f"💰 OTP Price: {price} ৳\n➖➖➖➖➖➖➖➖\n📤 Total Added: <b>{len(clean_nums)}</b>\n➖➖➖➖➖➖➖➖\nUse /start to get your numbers!")

        def simple_broadcast(txt):
            b_session = requests.Session()
            url = f"{BASE_URL}/sendMessage"
            for u_id in list(all_known_users):
                try:
                    b_session.post(url, json={"chat_id": u_id, "text": tr_text(txt, _lang_of(u_id)), "parse_mode": "HTML", "disable_web_page_preview": True}, timeout=5)
                except Exception:
                    pass
                time.sleep(0.035)
        threading.Thread(target=simple_broadcast, args=(broadcast_txt,)).start()
        summary += "📢 Broadcast: <b>started</b>"
    else:
        summary += "🔕 Broadcast: <b>OFF</b> (silently added)"
    send_message(chat_id, render_body_text(summary))
    user_states.pop(chat_id, None); temp_data.pop(chat_id, None)


def send_otp_details_log(owner_id, service, iso, phone_number, otp, panel_username=None, reward=None):
    """কেউ OTP রিসিভ করলেই তার পূর্ণ ডিটেলস (প্যানেল+ইউজার+নাম্বার+OTP+প্রাইস+ব্যালেন্স) OTP_DETAILS_LOG_CHAT-এ ফরওয়ার্ড করে।"""
    _log_chat = bot_settings.get("otp_log_chat", OTP_DETAILS_LOG_CHAT)
    if not _log_chat:
        return
    try:
        import html as _html
        chat_info = api_call("getChat", {"chat_id": owner_id}).get("result", {})
        user_name = _html.escape(str(chat_info.get("first_name", "Unknown")))
        username = chat_info.get("username")
        username_txt = f"@{_html.escape(username)}" if username else "Not Set"
        clean_num = str(phone_number).replace("+", "")
        # 🌟 Panel Username: যে প্যানেল/সোর্স থেকে OTP এসেছে তার আসল নাম
        panel_username_txt = _html.escape(str(panel_username)) if panel_username else _html.escape(_otp_source_label(clean_num))

        country_name = _html.escape(str(get_flag_info_html(iso, return_full_name=True))) if iso else "Unknown"
        flag_html = get_flag_info_html(f"+{clean_num}") or (get_flag_info_html(iso) if iso else "")
        country_line = f"{flag_html} {country_name}".strip()

        try:
            svc_name, svc_icon = get_service_info_html(service)
        except Exception:
            svc_name, svc_icon = str(service), ""
        service_line = f"{svc_icon} {_html.escape(str(service))}".strip()

        # 🌟 OTP Price + ব্যালেন্স [আগে → পরে] + মোট ব্যালেন্স
        bal_after = float(get_user(owner_id).get("balance", 0.0))
        try: rw = float(reward) if reward is not None else None
        except Exception: rw = None
        extra = ""
        if rw is not None:
            extra += f"\n💰 OTP Price: {_bal_fmt(rw)} ৳"
            extra += f"\n💳 Balance: <code>[{_bal_fmt(bal_after - rw)} → {_bal_fmt(bal_after)}]</code>"
        extra += f"\n🏦 Total Balance: {_bal_fmt(bal_after)} ৳"

        log_msg = (
            f"👤 Panel Username: {panel_username_txt}\n"
            f"📱 Number: +{clean_num}\n"
            f"🛠 Service: {service_line}\n"
            f"🌍 Country: {country_line}\n"
            f"────────────────\n"
            f"👤 User Name: {user_name}\n"
            f"🔗 Username: {username_txt}\n"
            f"🆔 Chat ID: {owner_id}\n"
            f"💬 OTP Code: {otp}"
            f"{extra}"
        )
        res = send_message(_log_chat, render_body_text(log_msg))
        if not res.get("ok"):
            plain = re.sub(r'<tg-emoji emoji-id="\d+">(.*?)</tg-emoji>', r'\1', log_msg)
            send_message(_log_chat, plain)
    except Exception as e:
        print(f"❌ OTP details log failed: {e}", flush=True)


def edit_message(chat_id, message_id, text, reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
    if reply_markup: payload["reply_markup"] = reply_markup
    result = api_call("editMessageText", payload)
    if not result.get("ok"):
        print(f"❌ editMessageText FAILED for {chat_id}/{message_id}: {result}", flush=True)
    else:
        try: _cache_number_kb(chat_id, message_id, reply_markup)
        except Exception: pass
    return result

def edit_message_caption(chat_id, message_id, caption, reply_markup=None, parse_mode="HTML"):
    payload = {"chat_id": chat_id, "message_id": message_id, "caption": caption, "parse_mode": parse_mode}
    if reply_markup: payload["reply_markup"] = reply_markup
    return api_call("editMessageCaption", payload)

def delete_message(chat_id, message_id):
    return api_call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})

def answer_callback(callback_id, text="", show_alert=False):
    api_call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text, "show_alert": show_alert})

def send_document(chat_id, filename, text_content):
    url = f"{BASE_URL}/sendDocument"
    files = {'document': (filename, text_content)}
    data = {'chat_id': chat_id}
    try: requests.post(url, data=data, files=files)
    except: pass

# ==========================================
# 🌟 Backup / Restore (শুধু Owner): /backup, ডকুমেন্টে ক্যাপশন /restore, আর প্রতি ৬ ঘণ্টায় অটো-ব্যাকআপ
# ==========================================
BACKUP_INTERVAL_SEC = 6 * 3600

def _snapshot_files():
    out = []
    try:
        import tempfile
        tmp = os.path.join(tempfile.gettempdir(), "bot_backup_snapshot.db")
        src = sqlite3.connect(SQLITE_DB, timeout=30)
        dst = sqlite3.connect(tmp)
        src.backup(dst); dst.close(); src.close()
        with open(tmp, "rb") as f: out.append(("bot.db", f.read()))
    except Exception as e:
        print(f"backup sqlite error: {e}", flush=True)
    for path, name in ((DB_FILE, "bot_data.json"), (USERS_LIST_FILE, "users_list.json")):
        try:
            if os.path.exists(path):
                with open(path, "rb") as f: out.append((name, f.read()))
        except Exception as e:
            print(f"backup file error {name}: {e}", flush=True)
    return out

def send_backup(chat_id, auto=False):
    files = _snapshot_files()
    if not files:
        send_message(chat_id, "❌ ব্যাকআপ করার মতো ফাইল পাওয়া যায়নি।")
        return
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    send_message(chat_id, f"📦 <b>{'Auto ' if auto else ''}Backup</b> — {stamp}\nপুনরুদ্ধারে ফাইলটি পাঠিয়ে ক্যাপশনে <code>/restore</code> লিখুন।")
    for name, data in files:
        send_document(chat_id, name, data)

def restore_from_document(chat_id, doc):
    name = str(doc.get("file_name", ""))
    allowed = {"bot.db": SQLITE_DB, "bot_data.json": DB_FILE, "users_list.json": USERS_LIST_FILE}
    if name not in allowed:
        send_message(chat_id, "❌ ফাইলের নাম bot.db / bot_data.json / users_list.json-এর একটা হতে হবে।")
        return
    try:
        info = api_call("getFile", {"file_id": doc["file_id"]})
        fp = info["result"]["file_path"]
        data = requests.get(FILE_URL + fp, timeout=60).content
        if name == "bot.db" and not data.startswith(b"SQLite format 3"):
            send_message(chat_id, "❌ এটা সঠিক SQLite ফাইল না।")
            return
        tmp_path = allowed[name] + ".restore"
        with open(tmp_path, "wb") as f: f.write(data)
        os.replace(tmp_path, allowed[name])
        send_message(chat_id, f"✅ <b>{name}</b> রিস্টোর হয়েছে। বট ২ সেকেন্ডে রিস্টার্ট হবে (সব ফাইল পাঠানো শেষ হলে এটা ব্যবহার করুন)।")
        threading.Timer(2.0, lambda: os._exit(1)).start()
    except Exception as e:
        send_message(chat_id, f"❌ রিস্টোর ব্যর্থ: {e}")

def _auto_backup_loop():
    time.sleep(300)
    while True:
        try: send_backup(OWNER_ID, auto=True)
        except Exception as e: print(f"auto backup error: {e}", flush=True)
        time.sleep(BACKUP_INTERVAL_SEC)

threading.Thread(target=_auto_backup_loop, daemon=True).start()

# ==========================================
# 🌟 TG Checker (Telethon দিয়ে নাম্বারে Telegram একাউন্ট আছে কিনা চেক)
# ==========================================
# 🌟 কারণ: বটে ৫০০ ওয়ার্কার থ্রেড (ThreadPoolExecutor) মেসেজ হ্যান্ডল করে, তাই আলাদা
# আলাদা থ্রেড থেকে Telethon client কল হলে "asyncio event loop must not change after
# connection" এরর আসে (Telethon client যেই থ্রেডে connect হয়েছিল, শুধু সেই থ্রেড/লুপ
# থেকেই কল করা যায়)। সমাধান: Telethon-এর জন্য একটাই ডেডিকেটেড ব্যাকগ্রাউন্ড থ্রেড +
# event loop রাখা হচ্ছে, আর যেকোনো থ্রেড থেকে run_coroutine_threadsafe দিয়ে সেই একই
# লুপে কাজ পাঠানো হচ্ছে — client কখনো অন্য থ্রেড/লুপ থেকে সরাসরি কল হবে না।
_telethon_loop = None
_telethon_loop_ready = threading.Event()

def _telethon_loop_worker():
    global _telethon_loop
    _telethon_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_telethon_loop)
    _telethon_loop_ready.set()
    _telethon_loop.run_forever()

threading.Thread(target=_telethon_loop_worker, daemon=True, name="telethon-loop").start()
_telethon_loop_ready.wait()

def run_on_telethon_loop(coro, timeout=30):
    """যেকোনো থ্রেড থেকে সেফলি কল করা যায় — আসলে কাজ হয় ডেডিকেটেড telethon loop-এ।"""
    future = asyncio.run_coroutine_threadsafe(coro, _telethon_loop)
    return future.result(timeout=timeout)

_tg_check_client = None
_tg_check_lock = threading.Lock()
# আগে এটা একটা স্থায়ী (permanent) True/False ফ্ল্যাগ ছিল -- যেকোনো একটা ভুল/টাইমআউট হলেই
# চেকার চিরস্থায়ীভাবে বন্ধ হয়ে যেত (বট রিস্টার্ট না করা পর্যন্ত), যেটা "চেকার অটোমেটিক অফ হয়ে
# যাচ্ছে" সমস্যার মূল কারণ। এখন এটা একটা cooldown timestamp -- সাময়িক এরর হলে অল্প সময় (৩০-৬০ সেকেন্ড)
# বন্ধ থাকবে, তারপর নিজে থেকেই আবার চালু হয়ে যাবে।
_tg_check_disabled_until = 0.0
_TG_CHECK_TRANSIENT_COOLDOWN = 30  # সেকেন্ড
_TG_CHECK_FLOOD_MIN_COOLDOWN = 60  # সেকেন্ড (FloodWaitError হলে কমপক্ষে এতক্ষণ অপেক্ষা)

def reset_tg_check_client():
    """নতুন session সেট করার পর পুরনো client cache মুছে দেয়, যাতে নতুন session দিয়ে reconnect হয়।"""
    global _tg_check_client, _tg_check_disabled_until
    with _tg_check_lock:
        old_client = _tg_check_client
        _tg_check_client = None
        _tg_check_disabled_until = 0.0
    if old_client is not None:
        try:
            run_on_telethon_loop(old_client.disconnect())
        except Exception:
            pass

async def _ensure_tg_check_client_async(api_id, api_hash, session_str):
    global _tg_check_client
    if _tg_check_client is not None and not _tg_check_client.is_connected():
        # কানেকশন কোনো কারণে ছুটে গেলে পুরনো client ফেলে দিয়ে নতুন করে কানেক্ট করবে
        _tg_check_client = None
    if _tg_check_client is None:
        from telethon import TelegramClient
        from telethon.sessions import StringSession
        client = TelegramClient(StringSession(session_str), int(api_id), api_hash, loop=_telethon_loop)
        await client.connect()
        _tg_check_client = client
    return _tg_check_client

def _get_tg_check_client():
    global _tg_check_disabled_until
    # 🌟 ম্যানুয়ালি বন্ধ করা থাকলে সাথে সাথেই None রিটার্ন -- session/login টাচ করে না,
    # পরে আবার ON করলে সাথে সাথেই আগের session দিয়ে কাজ শুরু করবে।
    if not bot_settings.get("tg_check_enabled", True):
        return None
    now = time.time()
    if now < _tg_check_disabled_until:
        return None
    api_id = bot_settings.get("tg_check_api_id") or TG_CHECK_API_ID
    api_hash = bot_settings.get("tg_check_api_hash") or TG_CHECK_API_HASH
    session_str = bot_settings.get("tg_check_session") or TG_CHECK_SESSION
    if not (api_id and api_hash and session_str):
        # সেটাপ করা নেই -- এটা transient না, তাই লম্বা সময়ের জন্য বন্ধ রাখা যুক্তিসঙ্গত
        _tg_check_disabled_until = now + 300
        return None
    try:
        return run_on_telethon_loop(_ensure_tg_check_client_async(api_id, api_hash, session_str))
    except Exception as e:
        print(f"TG Checker client init failed: {e}", flush=True)
        _tg_check_disabled_until = now + _TG_CHECK_TRANSIENT_COOLDOWN
        return None

async def _check_number_has_telegram_async(client, phone_number):
    from telethon.tl.functions.contacts import ImportContactsRequest, DeleteContactsRequest
    from telethon.tl.types import InputPhoneContact
    clean_phone = "+" + str(phone_number).replace("+", "").strip()
    contact = InputPhoneContact(client_id=random.randint(1, 999999999), phone=clean_phone, first_name="Chk", last_name="")
    result = await client(ImportContactsRequest([contact]))
    found = len(result.users) > 0
    user_info = None
    if result.users:
        u = result.users[0]
        # 🌟 আগে শুধু True/False রাখা হতো, একাউন্টের নাম/ইউজারনেম/আইডি ফেলে দেওয়া হতো।
        # এখন number.py এর মতোই এই ডিটেলসগুলো ধরে রাখা হচ্ছে, যাতে "red" (already-registered)
        # নাম্বার পেলে কার একাউন্ট সেটা লগে দেখা যায়।
        user_info = {"id": u.id, "first_name": u.first_name, "username": u.username}
        print(f"🔴 TG Checker: {clean_phone} already has a Telegram account -> "
              f"Name: {u.first_name}, Username: @{u.username if u.username else 'N/A'}, User ID: {u.id}", flush=True)
        try:
            await client(DeleteContactsRequest(id=[u.id for u in result.users]))
        except Exception:
            pass
    return found, user_info

_tg_check_last_found = {}  # 🌟 phone -> {"id", "first_name", "username"} — যেই নাম্বারে account পাওয়া গেছে তার ডিটেলস

def check_number_has_telegram(phone_number):
    """
    রিটার্ন করে:
      True  -> এই নাম্বারে আগে থেকেই Telegram একাউন্ট আছে (খারাপ/রেড নাম্বার, কেউ ইউজ করছে)
              (একাউন্টের নাম/ইউজারনেম/আইডি _tg_check_last_found[clean_phone] এ পাওয়া যাবে)
      False -> এই নাম্বারে কোনো Telegram একাউন্ট নেই (ভালো/গ্রিন, ফ্রেশ নাম্বার)
      None  -> চেক করা সম্ভব হয়নি (TG_CHECK কনফিগার করা নেই, cooldown চলছে, বা এরর) -> নিরপেক্ষ (নীল)

    সতর্কতা: Telegram-এর নিজস্ব প্রাইভেসি সেটিং ("Who can find me by phone number") অনেক ইউজারের
    জন্য নিষ্ক্রিয় থাকে বলে, যেই ব্যবহারকারী তার নাম্বার contact-import দিয়ে খুঁজে পাওয়া বন্ধ রেখেছেন,
    তার নাম্বারে আসলে Telegram একাউন্ট থাকলেও এই মেথড False (green) দেখাবে। এটা কোডের বাগ না,
    Telegram-এর নিজের সীমাবদ্ধতা -- তাই এই চেকার ১০০% নির্ভুল হবে না।
    """
    client = _get_tg_check_client()
    if client is None:
        return None
    try:
        with _tg_check_lock:
            found, user_info = run_on_telethon_loop(_check_number_has_telegram_async(client, phone_number))
        if found and user_info:
            clean_phone = "+" + str(phone_number).replace("+", "").strip()
            _tg_check_last_found[clean_phone] = user_info
        return found
    except Exception as e:
        global _tg_check_disabled_until
        err_name = type(e).__name__
        if "FloodWait" in err_name:
            wait_s = getattr(e, "seconds", _TG_CHECK_FLOOD_MIN_COOLDOWN)
            _tg_check_disabled_until = time.time() + max(wait_s, _TG_CHECK_FLOOD_MIN_COOLDOWN)
            print(f"TG Checker flood-limited, pausing {wait_s}s: {e}", flush=True)
        else:
            _tg_check_disabled_until = time.time() + _TG_CHECK_TRANSIENT_COOLDOWN
            print(f"TG Checker failed for {phone_number}: {e}", flush=True)
        return None

# ==========================================
# 🌟 REMOVE / ADD COUNTRY CODE সিস্টেম
# ==========================================
user_hide_cc = {}          # chat_id -> True হলে নাম্বার কান্ট্রি কোড ছাড়া দেখাবে
number_kb_cache = {}       # (chat_id, message_id) -> শেষ পাঠানো নাম্বার-কিবোর্ড (style/icon সহ)

def split_country_code(num):
    """(country_code, national_number) রিটার্ন করে। কোড চিনতে না পারলে ('', পুরো নাম্বার)"""
    digits = re.sub(r"\D", "", str(num))
    # 🌟 NANP (US/Canada/Caribbean): কোড শুধু "1", এরিয়া কোড নাম্বারের অংশ হিসেবে থাকবে
    if digits.startswith("1") and len(digits) == 11:
        return "1", digits[1:]
    codes = sorted(set(list(bot_settings.get("premium_flags", {}).keys()) + list(_SORTED_CALLING_CODES)), key=len, reverse=True)
    for code in codes:
        if digits.startswith(code) and len(digits) > len(code):
            return code, digits[len(code):]
    return "", digits

def format_num_for_user(num, chat_id):
    digits = re.sub(r"\D", "", str(num))
    if user_hide_cc.get(chat_id):
        return split_country_code(digits)[1]
    return "+" + digits

def cc_toggle_button(chat_id):
    if user_hide_cc.get(chat_id):
        return {"text": "Add CC", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "toggle_cc", "style": "success"}
    return {"text": "Remove CC", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "toggle_cc", "style": "danger"}

def _cache_number_kb(chat_id, message_id, reply_markup):
    try:
        if not reply_markup or not message_id: return
        for row in reply_markup.get("inline_keyboard", []):
            for b in row:
                if b.get("callback_data") == "toggle_cc":
                    number_kb_cache[(chat_id, message_id)] = reply_markup
                    if len(number_kb_cache) > 3000:
                        for k in list(number_kb_cache.keys())[:1000]:
                            number_kb_cache.pop(k, None)
                    return
    except Exception:
        pass

# 🌟 DXAZONE Checker API (Telegram): Railway Variables-এ CHECKER_API_KEY বসালে চালু হয়
CHECKER_API_KEY = os.environ.get("CHECKER_API_KEY", "").strip()
CHECKER_API_BASE = os.environ.get("CHECKER_API_BASE", "https://bot.orabitsms.site/api").rstrip("/")
_api_tg_cache = {}          # clean_number -> (exists_bool, timestamp)
_API_TG_TTL = 600

def _api_clean(n):
    return re.sub(r"\D", "", str(n))

def _api_headers():
    return {"Authorization": f"Bearer {CHECKER_API_KEY}", "Content-Type": "application/json"}

def prefetch_tg_check(nums):
    """একসাথে সব নাম্বার ব্যাচে চেক করে ক্যাশে রাখে (১টা রিকোয়েস্ট)"""
    if not CHECKER_API_KEY or not bot_settings.get("tg_check_enabled", True):
        return
    now = time.time()
    todo = [_api_clean(n) for n in nums if _api_clean(n) and (_api_clean(n) not in _api_tg_cache or now - _api_tg_cache[_api_clean(n)][1] > _API_TG_TTL)]
    if not todo:
        return
    try:
        r = requests.post(f"{CHECKER_API_BASE}/check-telegram-batch", json={"phones": todo[:500]}, headers=_api_headers(), timeout=8)
        data = r.json()
        if str(data.get("status", "")).lower() != "ok":
            print(f"checker api batch error: {str(data)[:150]}", flush=True)
            return
        for key, flag in (("active", True), ("notActive", False)):
            for item in data.get(key, []) or []:
                phones = item.get("phone")
                phones = [phones] if isinstance(phones, str) else (phones or [])
                for ph in phones:
                    _api_tg_cache[_api_clean(ph)] = (flag, now)
    except Exception as e:
        print(f"checker api batch exception: {e}", flush=True)

def api_tg_status(phone_number):
    """True = Telegram একাউন্ট আছে (খারাপ), False = নেই (ভালো), None = চেক করা যায়নি"""
    c = _api_clean(phone_number)
    hit = _api_tg_cache.get(c)
    if hit and time.time() - hit[1] <= _API_TG_TTL:
        return hit[0]
    try:
        r = requests.post(f"{CHECKER_API_BASE}/check-telegram", json={"phone": c}, headers=_api_headers(), timeout=6)
        data = r.json()
        if str(data.get("status", "")).lower() == "ok" and "exists" in data:
            _api_tg_cache[c] = (bool(data["exists"]), time.time())
            return bool(data["exists"])
    except Exception as e:
        print(f"checker api single exception: {e}", flush=True)
    return None

def tg_check_style_and_icon(phone_number, service=None):
    """নাম্বার বাটনের জন্য style + status icon রিটার্ন করে, TG Checker এর ফলাফল অনুযায়ী।"""
    if CHECKER_API_KEY:
        if not service or "TELEGRAM" not in str(service).upper() or not bot_settings.get("tg_check_enabled", True):
            return "primary", ""
        has_acc = api_tg_status(phone_number)
    else:
        has_acc = check_number_has_telegram(phone_number)
    if has_acc is True:
        return "danger", "🔴"
    elif has_acc is False:
        return "success", "✅"
    else:
        return "primary", ""

def _finish_tgchk_login(chat_id, client):
    """লগইন সফল হলে session সেভ করে, bot_settings এ বসিয়ে, temporary client বন্ধ করে দেয়।"""
    try:
        session_str = client.session.save()
        bot_settings["tg_check_api_id"] = temp_data.get(chat_id, {}).get("tgchk_api_id")
        bot_settings["tg_check_api_hash"] = temp_data.get(chat_id, {}).get("tgchk_api_hash")
        bot_settings["tg_check_session"] = session_str
        save_db()
        reset_tg_check_client()
        send_message(chat_id, render_body_text(
            "✅ <b>TG Checker সেটাপ সম্পন্ন!</b>\n\nএখন থেকে নাম্বার দেখানোর সময় স্বয়ংক্রিয়ভাবে 🔴/✅ কালার দেখাবে।"
        ), reply_markup=system_settings_keyboard())
    finally:
        try: run_on_telethon_loop(client.disconnect())
        except Exception: pass
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]

# 🌟 Local User List to completely remove Firebase Read Costs!
all_known_users = set()

def sync_users_list():
    global all_known_users
    try:
        if os.path.exists(USERS_LIST_FILE):
            with open(USERS_LIST_FILE, "r") as f:
                all_known_users = set(json.load(f))
        if not all_known_users:
            # Load user IDs from SQLite if local cache is empty
            conn = get_db_conn()
            cursor = conn.execute("SELECT user_id FROM users")
            for row in cursor.fetchall():
                all_known_users.add(row['user_id'])
            with open(USERS_LIST_FILE, "w") as f:
                json.dump(list(all_known_users), f)
    except: pass

threading.Thread(target=sync_users_list, daemon=True).start()

def _save_users_list():
    try:
        with open(USERS_LIST_FILE, "w") as f:
            json.dump(list(all_known_users), f)
    except: pass

def register_user_local(uid):
    uid_str = str(uid)
    if uid_str not in all_known_users:
        all_known_users.add(uid_str)
        # 🌟 Non-blocking background save (Prevents lag)
        threading.Thread(target=_save_users_list, daemon=True).start()

def broadcast_copymessage(from_chat_id, msg_id):
    success = 0
    failed = 0
    users = list(all_known_users)
    
    # 🌟 Dedicated Connection Pool for Broadcast (Fixes Port Exhaustion & Network Lag)
    b_session = requests.Session()
    url = f"{BASE_URL}/copyMessage"
    
    for user_id in users:
        payload = {"chat_id": user_id, "from_chat_id": from_chat_id, "message_id": msg_id}
        try:
            res = b_session.post(url, json=payload, timeout=5).json()
            if res.get("ok"): success += 1
            else: failed += 1
        except:
            failed += 1
        time.sleep(0.035) # Safe speed (28 msgs/sec) to prevent Telegram Ban
        
    send_message(from_chat_id, render_body_text(f"📢 <b>Broadcast Completed!</b>\n✅ Success: {success}\n❌ Failed: {failed}\n👥 Total Sent: {len(users)}"))

def render_body_text(text):
    if not text: return str(text)
    parts = re.split(r'(<tg-emoji.*?</tg-emoji>)', str(text))
    for i in range(len(parts)):
        if not parts[i].startswith('<tg-emoji'):
            for normal_emj, prem_id in GLOBAL_BODY_EMOJIS.items():
                if normal_emj in parts[i]:
                    parts[i] = parts[i].replace(normal_emj, f'<tg-emoji emoji-id="{prem_id}">{normal_emj}</tg-emoji>')
    return "".join(parts)

def extract_premium_html(msg):
    text = msg.get("text", msg.get("caption", ""))
    entities = msg.get("entities", msg.get("caption_entities", []))
    if not entities: return text
    try:
        b_text = text.encode('utf-16-le')
        c_entities = [e for e in entities if e.get("type") == "custom_emoji"]
        c_entities.sort(key=lambda x: x["offset"], reverse=True)
        for ent in c_entities:
            offset = ent["offset"] * 2
            length = ent["length"] * 2
            eid = ent["custom_emoji_id"]
            emoji_char = b_text[offset:offset+length].decode('utf-16-le')
            html_tag = f'<tg-emoji emoji-id="{eid}">{emoji_char}</tg-emoji>'
            replacement = html_tag.encode('utf-16-le')
            b_text = b_text[:offset] + replacement + b_text[offset+length:]
        return b_text.decode('utf-16-le')
    except Exception as e:
        return text 

def iso_to_unicode_flag(iso):
    if not iso or len(iso) != 2 or not iso.isalpha(): return "🌍"
    iso = iso.upper()
    return chr(0x1F1E6 + (ord(iso[0]) - ord('A'))) + chr(0x1F1E6 + (ord(iso[1]) - ord('A')))

# 🌍 সব দেশের calling code -> ISO2 ম্যাপ (premium_flags-এ কনফিগার না থাকলে এটা অটোমেটিক ফলব্যাক হিসেবে কাজ করবে)
LANG_NAME_MAP = {
    "#EN": "English", "#AR": "Arabic", "#BN": "Bengali", "#HI": "Hindi", "#PA": "Punjabi",
    "#GU": "Gujarati", "#OR": "Odia", "#TA": "Tamil", "#TE": "Telugu", "#KN": "Kannada",
    "#ML": "Malayalam", "#SI": "Sinhala", "#TH": "Thai", "#LO": "Lao", "#BO": "Tibetan",
    "#MY": "Burmese", "#AM": "Amharic", "#KM": "Khmer", "#KA": "Georgian", "#HY": "Armenian",
    "#HE": "Hebrew", "#EL": "Greek", "#RU": "Russian", "#FR": "French", "#ES": "Spanish",
    "#DE": "German", "#IT": "Italian", "#PT": "Portuguese", "#TR": "Turkish", "#ZH": "Chinese",
    "#JA": "Japanese", "#KO": "Korean", "#VI": "Vietnamese", "#ID": "Indonesian", "#NL": "Dutch",
    "#PL": "Polish", "#UK": "Ukrainian", "#FA": "Persian", "#UR": "Urdu", "#SW": "Swahili",
}
def lang_full_name(code):
    return LANG_NAME_MAP.get(code, str(code).replace("#", ""))

CALLING_CODE_ISO = {
    "1242":"BS","1246":"BB","1264":"AI","1268":"AG","1284":"VG","1340":"VI","1345":"KY","1441":"BM",
    "1473":"GD","1649":"TC","1664":"MS","1670":"MP","1671":"GU","1684":"AS","1721":"SX","1758":"LC",
    "1767":"DM","1784":"VC","1787":"PR","1809":"DO","1829":"DO","1849":"DO","1868":"TT","1869":"KN",
    "1876":"JM","1939":"PR","1":"US",
    "20":"EG","211":"SS","212":"MA","213":"DZ","216":"TN","218":"LY","220":"GM","221":"SN","222":"MR",
    "223":"ML","224":"GN","225":"CI","226":"BF","227":"NE","228":"TG","229":"BJ","230":"MU","231":"LR",
    "232":"SL","233":"GH","234":"NG","235":"TD","236":"CF","237":"CM","238":"CV","239":"ST","240":"GQ",
    "241":"GA","242":"CG","243":"CD","244":"AO","245":"GW","246":"IO","247":"AC","248":"SC","249":"SD",
    "250":"RW","251":"ET","252":"SO","253":"DJ","254":"KE","255":"TZ","256":"UG","257":"BI","258":"MZ",
    "260":"ZM","261":"MG","262":"RE","263":"ZW","264":"NA","265":"MW","266":"LS","267":"BW","268":"SZ",
    "269":"KM","27":"ZA","290":"SH","291":"ER","297":"AW","298":"FO","299":"GL",
    "30":"GR","31":"NL","32":"BE","33":"FR","34":"ES","350":"GI","351":"PT","352":"LU","353":"IE",
    "354":"IS","355":"AL","356":"MT","357":"CY","358":"FI","359":"BG","36":"HU","370":"LT","371":"LV",
    "372":"EE","373":"MD","374":"AM","375":"BY","376":"AD","377":"MC","378":"SM","379":"VA","380":"UA",
    "381":"RS","382":"ME","383":"XK","385":"HR","386":"SI","387":"BA","389":"MK","39":"IT",
    "40":"RO","41":"CH","420":"CZ","421":"SK","423":"LI","43":"AT","44":"GB","45":"DK","46":"SE",
    "47":"NO","48":"PL","49":"DE",
    "500":"FK","501":"BZ","502":"GT","503":"SV","504":"HN","505":"NI","506":"CR","507":"PA","508":"PM",
    "509":"HT","51":"PE","52":"MX","53":"CU","54":"AR","55":"BR","56":"CL","57":"CO","58":"VE",
    "590":"GP","591":"BO","592":"GY","593":"EC","594":"GF","595":"PY","596":"MQ","597":"SR","598":"UY",
    "599":"CW",
    "60":"MY","61":"AU","62":"ID","63":"PH","64":"NZ","65":"SG","66":"TH",
    "670":"TL","672":"NF","673":"BN","674":"NR","675":"PG","676":"TO","677":"SB","678":"VU","679":"FJ",
    "680":"PW","681":"WF","682":"CK","683":"NU","685":"WS","686":"KI","687":"NC","688":"TV","689":"PF",
    "690":"TK","691":"FM","692":"MH",
    "7":"RU",
    "81":"JP","82":"KR","84":"VN","86":"CN",
    "850":"KP","852":"HK","853":"MO","855":"KH","856":"LA","880":"BD","886":"TW",
    "90":"TR","91":"IN","92":"PK","93":"AF","94":"LK","95":"MM","98":"IR",
    "960":"MV","961":"LB","962":"JO","963":"SY","964":"IQ","965":"KW","966":"SA","967":"YE","968":"OM",
    "970":"PS","971":"AE","972":"IL","973":"BH","974":"QA","975":"BT","976":"MN","977":"NP",
    "992":"TJ","993":"TM","994":"AZ","995":"GE","996":"KG","998":"UZ",
}
_SORTED_CALLING_CODES = sorted(CALLING_CODE_ISO.keys(), key=len, reverse=True)

def get_flag_info_from_num(num):
    clean = num.replace("+", "").replace(" ", "")
    sorted_codes = sorted(bot_settings.get("premium_flags", {}).keys(), key=len, reverse=True)
    for code in sorted_codes:
        if clean.startswith(code):
            data = bot_settings["premium_flags"][code]
            return data["char"], data.get("iso", "XX"), data.get("id")
    # 🌟 শুধু প্রিমিয়াম ফ্ল্যাগ দেখানো হবে — কনফিগার না থাকলে কোনো ফ্ল্যাগ আইকন দেখানো হবে না
    for code in _SORTED_CALLING_CODES:
        if clean.startswith(code):
            iso = CALLING_CODE_ISO[code]
            return "", iso, None
    return "", "XX", None

def get_flag_and_code(num):
    char, iso, _ = get_flag_info_from_num(num)
    return char, iso

def get_flag_info_html(num_or_iso, return_full_name=False):
    # 🌟 FIX: শুধু প্রিমিয়াম কাস্টম ইমোজি (id সহ) থাকলেই ফ্ল্যাগ দেখানো হবে।
    # আগে id না থাকলে normal unicode flag emoji fallback হিসেবে দেখিয়ে দিত — সেটাই বাদ দেওয়া হলো।
    if len(num_or_iso) == 2:
        for code, data in bot_settings.get("premium_flags", {}).items():
            if data.get("iso") == num_or_iso:
                eid = data.get("id")
                char = data.get("char")
                name = data.get("name", num_or_iso)
                if return_full_name: return name
                if eid: return f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
                return ""
        if return_full_name: return num_or_iso
        return ""
        
    char, _, eid = get_flag_info_from_num(num_or_iso)
    if return_full_name:
        for code, data in bot_settings.get("premium_flags", {}).items():
            clean = num_or_iso.replace("+", "").replace(" ", "")
            if clean.startswith(code): return data.get("name", num_or_iso)
        return num_or_iso
        
    if eid:
        return f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
    return ""

def mask_number(num):
    clean = num.replace("+", "").replace(" ", "")
    if len(clean) >= 8: return f"<code>{clean[:4]}</code>❌<code>{clean[-4:]}</code>"
    elif len(clean) > 2: return f"<code>{clean[:1]}</code>❌<code>{clean[-1:]}</code>"
    return clean


LANG_MAP = {
    "#EN": "English", "#BN": "Bengali", "#AR": "Arabic", "#HI": "Hindi", 
    "#PA": "Punjabi", "#GU": "Gujarati", "#OR": "Odia", "#TA": "Tamil", 
    "#TE": "Telugu", "#KN": "Kannada", "#ML": "Malayalam", "#SI": "Sinhala", 
    "#TH": "Thai", "#LO": "Lao", "#BO": "Tibetan", "#MY": "Burmese", 
    "#AM": "Amharic", "#KM": "Khmer", "#KA": "Georgian", "#HY": "Armenian", 
    "#HE": "Hebrew", "#EL": "Greek", "#RU": "Russian", "#ZH": "Chinese", 
    "#JA": "Japanese", "#KO": "Korean", "#ID": "Indonesian", "#MS": "Malay", 
    "#VN": "Vietnamese", "#TL": "Filipino", "#ES": "Spanish", "#PT": "Portuguese", 
    "#FR": "French", "#DE": "German", "#IT": "Italian", "#PL": "Polish", 
    "#TR": "Turkish", "#NL": "Dutch", "#SV": "Swedish", "#DA": "Danish", 
    "#NO": "Norwegian", "#FI": "Finnish", "#CS": "Czech", "#SK": "Slovak", 
    "#HU": "Hungarian", "#RO": "Romanian", "#HR": "Croatian", "#BG": "Bulgarian", 
    "#UK": "Ukrainian", "#SW": "Swahili", "#AF": "Afrikaans"
}

# ==========================================
# 🌟 ADVANCED SERVICE & LANGUAGE DETECTION
# ==========================================

SERVICE_SMS_KEYWORDS = {
    # 🟢 Social Media & Chat (Added Arabic Keywords)
    "whatsapp": ["whatsapp", "whatsa", "whatsap", "whats", "whatsapp business", "whatsapp me", "whatsapp code", "whatsap", "واتساب", "واتساپ", "واٹس ایپ", "व्हाट्सएप", "वाट्सएप", "वॉट्सऐप", "व्हाट्सप्प", "হোয়াটসঅ্যাপ", "হোটসঅ্যাপ", "ватсап", "уотсап", "вотсап", "ватс апп", "వాట్సాప్", "വാട്‌സ്ആപ്പ്", "வாட்ஸ்அப்", "ವಾಟ್ಸಾಪ್", "વોટ્સએપ", "ਵਟਸਐਪ", "ହ୍ଵାଟସ୍ ଆପ୍", "වට්ස්ඇප්", "วอตส์แอปป์", "วอทส์แอพ", "ဝက်စ်အက်ပ်", "វ៉តសាប់", "ວອດແອັບ", "ワッツアップ", "왓츠앱", "whatsapp的", "whatsapp验证码", "וואטסאפ", "γουάτσαπ", "ዋትስአፕ", "ვოთსאფი", "վոթսափ"],
    "facebook": ["facebook", "fb", "meta", "fbook", "fb code", "facebook code", "فيسبوك", "فيس بوك"],
    "instagram": ["instagram", "insta", "ig", "ig code", "instagram code", "انستغرام", "انستقرام"],
    "telegram": ["telegram", "tg", "tele", "telegram code", "tg code", "t.me", "تيليجرام", "تليجرام"],
    "tiktok": ["tiktok", "tik tok", "tikvideo", "tiktok code", "tik code", "تيك توك"],
    "snapchat": ["snapchat", "snap", "snap code", "سناب شات"],
    "twitter": ["twitter", "x.com", "x code", "twitter code", "تويتر"],
    "discord": ["discord", "discord code", "ديسكورد"],
    "viber": ["viber", "viber code", "فايبر"],
    "line": ["line", "line code", "line verification", "لاين"],
    "wechat": ["wechat", "we chat", "wechat code", "وي تشات"],
    "signal": ["signal", "signal code", "سيجنال"],
    "linkedin": ["linkedin", "linked in", "لينكد إن"],
    "imo": ["imo", "imo code", "imo verification", "ايمو"],
    "kakaotalk": ["kakao", "kakaotalk", "كاكاو"],
    "qq": ["qq", "tencent qq"],
    "vk": ["vk", "vkontakte"],

    # 🔵 Tech & Mail
    "google": ["google", "gmail", "youtube", "g-", "google voice", "جوجل", "غوغل"],
    "microsoft": ["microsoft", "ms", "outlook", "live.com", "hotmail"],
    "apple": ["apple", "icloud", "itunes", "apple id"],
    "yahoo": ["yahoo", "yahoo code", "ymail"],
    "protonmail": ["proton", "protonmail"],
    
    # 💰 Crypto & Trading
    "binance": ["binance", "bnb", "binances"],
    "coinbase": ["coinbase"],
    "okx": ["okx", "okex"],
    "kucoin": ["kucoin"],
    "bybit": ["bybit"],
    "huobi": ["huobi", "htx"],
    "mexc": ["mexc"],
    "trustwallet": ["trust wallet", "trustwallet"],

    # 💳 Finance & Wallets
    "bkash": ["bkash", "b-kash", "bkash code"],
    "nagad": ["nagad", "nagad code"],
    "rocket": ["rocket", "dutch bangla"],
    "upay": ["upay", "upay code"],
    "paypal": ["paypal", "pay pal"],
    "paytm": ["paytm"],
    "cashapp": ["cash app", "cashapp"],
    "wise": ["wise", "transferwise"],

    # 🛒 E-commerce & Delivery
    "amazon": ["amazon", "amzn", "amazon code"],
    "ebay": ["ebay"],
    "aliexpress": ["aliexpress", "ali express"],
    "alibaba": ["alibaba"],
    "daraz": ["daraz", "daraz code"],
    "foodpanda": ["foodpanda", "food panda"],
    "uber": ["uber", "uber code", "uber verification", "uber eats"],
    "pathao": ["pathao", "pathao ride"],

    # 🎮 Gaming & Entertainment
    "netflix": ["netflix", "netflix code"],
    "spotify": ["spotify", "spotify code"],
    "steam": ["steam", "steam guard"],
    "epicgames": ["epic games", "epicgames"],
    "roblox": ["roblox", "roblox code"],
    "riotgames": ["riot", "riot games", "valorant", "league of legends"],
    "garena": ["garena", "free fire", "freefire"],
    "playstation": ["playstation", "psn"],

    # 🎲 Betting & Casino
    "1xbet": ["1xbet", "1x bet"],
    "melbet": ["melbet", "melbet code"],
    "linebet": ["linebet"],
    "bet365": ["bet365"],
    "megapari": ["megapari"],

    # ❤️ Dating
    "tinder": ["tinder", "tinder code"],
    "bumble": ["bumble"],
    "badoo": ["badoo"]
}

def detect_service(text):
    text_lower = str(text).lower()
    for service_key, keywords in SERVICE_SMS_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                return service_key.upper()
    return None

SERVICE_FALLBACK_EMOJI = {
    "FACEBOOK": "📘", "INSTAGRAM": "📸", "WHATSAPP": "💬", "TELEGRAM": "✈️",
    "DISCORD": "🎮", "IMO": "🟢", "TIKTOK": "🎵", "TWITTER": "🐦", "X": "🐦",
    "SNAPCHAT": "👻", "GOOGLE": "🔍", "GMAIL": "📧", "MICROSOFT": "🪟",
    "AMAZON": "🛒", "NETFLIX": "🎬", "LINE": "🟩", "VIBER": "💜", "SIGNAL": "🔵",
    "WECHAT": "🟢", "QQ": "🐧", "YAHOO": "💜", "LINKEDIN": "💼", "PAYPAL": "💳",
    "UBER": "🚗", "AIRBNB": "🏠", "SPOTIFY": "🎧", "BINANCE": "🟡", "TINDER": "🔥",
}

def _best_premium_app(detected, clean_s=None):
    """সবচেয়ে মানানসই প্রিমিয়াম অ্যাপ: ১) হুবহু মিল ২) লম্বা নামটা (WhatsApp Businesses > WhatsApp) ৩) বাকিগুলো।"""
    apps = bot_settings.get("premium_apps", {})
    if not detected: return None, None
    cs = clean_s if clean_s is not None else re.sub(r'[^\w\s]', '', detected).strip()
    best, best_rank = (None, None), None
    for app_name, data in apps.items():
        if app_name == detected or app_name == cs: rank = (0, 0)
        elif app_name in detected: rank = (1, -len(app_name))
        elif detected in app_name: rank = (2, len(app_name))
        else: continue
        if best_rank is None or rank < best_rank: best, best_rank = (app_name, data), rank
    return best

def get_service_info_html(service_text, msg_text="", hide_unknown=False, assigned=None):
    s = str(service_text).upper().strip()
    m = str(msg_text).lower().strip()
    apps = bot_settings.get("premium_apps", {})
    
    detected_service = s
    if m:
        for service_key, keywords in SERVICE_SMS_KEYWORDS.items():
            for kw in keywords:
                if kw in m:
                    detected_service = service_key.upper()
                    break
            if detected_service != s: break

    # 🌟 মেসেজ থেকে সার্ভিস না চিনলে, নাম্বারটা যে সার্ভিসের জন্য নেওয়া হয়েছিল সেটাই দেখাও
    if assigned and (not detected_service or detected_service == s):
        detected_service = str(assigned).upper().strip()

    clean_s = re.sub(r'[^\w\s]', '', detected_service).strip()
    
    _ba_name, data = _best_premium_app(detected_service, clean_s)
    if data:
        full_name = data.get("name", _ba_name.title())
        char = data.get("char", "📱")
        eid = data.get("id")
        if eid: return full_name, f'<tg-emoji emoji-id="{eid}">{char}</tg-emoji>'
        return full_name, char
    
    # 🌟 premium_apps-এ কনফিগার না থাকলে, পরিচিত সার্ভিসের জন্য reasonable fallback ইমোজি
    for name, emoji in (SERVICE_FALLBACK_EMOJI.items() if detected_service else []):
        if name == clean_s or name in detected_service or detected_service in name:
            return detected_service.title(), emoji
            
    # 🌟 হিডেন মোড (ইউজারের OTP মেসেজ): লোগো/নাম কনফিগার করা নেই এমন সার্ভিসে প্যানেলের নাম কখনোই দেখাবে না
    if hide_unknown:
        return "Unknown", "❓"

    if len(detected_service) > 20:
        return "Message", "💬"
        
    return detected_service.title(), "📱"

def detect_language(text):
    if not text: return "#EN"
    text_str = str(text)

    # ১. Unicode Block দিয়ে নিখুঁত বর্ণমালা শনাক্তকরণ (100% Accurate for scripts)
    if any('\u0600' <= c <= '\u06ff' for c in text_str): return "#AR" # Arabic / Persian / Urdu
    if any('\u0980' <= c <= '\u09ff' for c in text_str): return "#BN" # Bengali
    if any('\u0900' <= c <= '\u097f' for c in text_str): return "#HI" # Hindi / Marathi / Nepali
    if any('\u0a00' <= c <= '\u0a7f' for c in text_str): return "#PA" # Punjabi (Gurmukhi)
    if any('\u0a80' <= c <= '\u0aff' for c in text_str): return "#GU" # Gujarati
    if any('\u0b00' <= c <= '\u0b7f' for c in text_str): return "#OR" # Odia
    if any('\u0b80' <= c <= '\u0bff' for c in text_str): return "#TA" # Tamil
    if any('\u0c00' <= c <= '\u0c7f' for c in text_str): return "#TE" # Telugu
    if any('\u0c80' <= c <= '\u0cff' for c in text_str): return "#KN" # Kannada
    if any('\u0d00' <= c <= '\u0d7f' for c in text_str): return "#ML" # Malayalam
    if any('\u0d80' <= c <= '\u0dff' for c in text_str): return "#SI" # Sinhala
    if any('\u0e00' <= c <= '\u0e7f' for c in text_str): return "#TH" # Thai
    if any('\u0e80' <= c <= '\u0eff' for c in text_str): return "#LO" # Lao
    if any('\u0f00' <= c <= '\u0fff' for c in text_str): return "#BO" # Tibetan
    if any('\u1000' <= c <= '\u109f' for c in text_str): return "#MY" # Burmese (Myanmar)
    if any('\u1200' <= c <= '\u137f' for c in text_str): return "#AM" # Amharic (Ethiopic)
    if any('\u1780' <= c <= '\u17ff' for c in text_str): return "#KM" # Khmer
    if any('\u10a0' <= c <= '\u10ff' for c in text_str): return "#KA" # Georgian
    if any('\u0530' <= c <= '\u058f' for c in text_str): return "#HY" # Armenian
    if any('\u0590' <= c <= '\u05ff' for c in text_str): return "#HE" # Hebrew
    if any('\u0370' <= c <= '\u03ff' for c in text_str): return "#EL" # Greek
    if any('\u0400' <= c <= '\u04ff' for c in text_str): return "#RU" # Russian / Ukrainian (Cyrillic)
    if any('\u4e00' <= c <= '\u9fff' for c in text_str): return "#ZH" # Chinese
    if any('\u3040' <= c <= '\u309f' or '\u30a0' <= c <= '\u30ff' for c in text_str): return "#JA" # Japanese
    if any('\uac00' <= c <= '\ud7af' for c in text_str): return "#KO" # Korean

    # ২. OTP Keyword দিয়ে ভাষা শনাক্তকরণ (Latin script languages)
    text_lower = text_str.lower()
    
    # Asian / Pacific
    if any(w in text_lower for w in ["kode verifikasi", "jangan bagikan", "rahasia"]): return "#ID" # Indonesian
    if any(w in text_lower for w in ["kod pengesahan", "jangan kongsi"]): return "#MS" # Malay
    if any(w in text_lower for w in ["mã của bạn", "không chia sẻ", "mã xác minh"]): return "#VN" # Vietnamese
    if any(w in text_lower for w in ["ang iyong code", "huwag ibahagi"]): return "#TL" # Tagalog / Filipino
    
    # European / Americas
    if any(w in text_lower for w in ["código", "tu código", "verificación", "no compartas"]): return "#ES" # Spanish
    if any(w in text_lower for w in ["seu código", "código de verificação", "não compartilhe"]): return "#PT" # Portuguese
    if any(w in text_lower for w in ["code secret", "ne partagez pas", "votre code"]): return "#FR" # French
    if any(w in text_lower for w in ["dein code", "bestätigungscode", "nicht teilen"]): return "#DE" # German
    if any(w in text_lower for w in ["il tuo codice", "codice di verifica", "non condividere"]): return "#IT" # Italian
    if any(w in text_lower for w in ["twój kod", "nie udostępniaj", "kod weryfikacyjny"]): return "#PL" # Polish
    if any(w in text_lower for w in ["doğrulama kodu", "paylaşmayın", "onay kodu"]): return "#TR" # Turkish
    if any(w in text_lower for w in ["jouw code", "verificatiecode", "niet delen"]): return "#NL" # Dutch
    if any(w in text_lower for w in ["din kod", "verifieringskod", "dela inte"]): return "#SV" # Swedish
    if any(w in text_lower for w in ["bekræftelseskode", "del ikke"]): return "#DA" # Danish
    if any(w in text_lower for w in ["bekreftelseskode", "ikke del"]): return "#NO" # Norwegian
    if any(w in text_lower for w in ["vahvistuskoodi", "älä jaa"]): return "#FI" # Finnish
    if any(w in text_lower for w in ["váš kód", "ověřovací kód", "nesdílejte"]): return "#CS" # Czech
    if any(w in text_lower for w in ["overovací kód", "nezdieľajte"]): return "#SK" # Slovak
    if any(w in text_lower for w in ["ellenőrző kód", "ne oszd meg"]): return "#HU" # Hungarian
    if any(w in text_lower for w in ["codul tău", "codul de verificare", "nu partaja"]): return "#RO" # Romanian
    if any(w in text_lower for w in ["kontrolni kod", "kod za potvrdu", "ne delite"]): return "#HR" # Croatian/Serbian
    if any(w in text_lower for w in ["код за потвърждение", "не споделяйте"]): return "#BG" # Bulgarian
    if any(w in text_lower for w in ["ваш код", "код підтвердження"]): return "#UK" # Ukrainian
    
    # African
    if any(w in text_lower for w in ["msimbo wako", "usishiriki"]): return "#SW" # Swahili
    if any(w in text_lower for w in ["verifikasiekode", "moenie deel nie"]): return "#AF" # Afrikaans
    
    # 3. Default if no match found above
    return "#EN"

def parse_chat_id(text):
    text = text.strip()
    if text.startswith("-100") or (text.startswith("-") and text[1:].isdigit()):
        return text
    if "t.me/" in text:
        parts = text.split("/")
        username = parts[-1]
        if username: return "@" + username if not username.startswith("@") else username
    if text.startswith("@"):
        return text
    return "@" + text

def is_admin(user_id):
    return user_id in bot_settings["admins"] or user_id == OWNER_ID

# 🌟 নিরাপত্তা ফিক্স: এই সব callback শুধু Admin-দের জন্য — কেউ আগে admin ছিল কিন্তু এখন demote হয়ে গেলে
# তার পুরনো Admin Panel মেসেজের বাটনে ক্লিক করেও যাতে আর কাজ না করে, তাই প্রতিটা ক্লিকেই আবার চেক হয়
ADMIN_ONLY_EXACT = {
    "add_adm", "add_fj", "add_fw", "add_search_country", "add_single_emoji", "add_stex_key", "add_voltx_key",
    "add_voltx_search_country", "add_zenex_key", "add_zenex_search_country", "add_wm", "back_to_admin", "broadcast_msg", "ust_main", "ust_find", "otpd_menu", "toggle_prefix_feature", "toggle_ws_checker", "toggle_traffic_scope", "sve_menu", "toggle_group_design", "edit_group_title", "toggle_dev_btn", "toggle_numdesign", "toggle_maint", "tsend_me", "cancel_dxa_edit", "del_all_flags",
    "delete_files", "dl_apps_txt", "dl_flags_txt", "dl_unused", "dl_used", "dxa_control", "dxa_toggle_w", "dxa_toggle_refotp",
    "edit_otp_link", "manage_admins", "manage_emojis", "manage_fj", "manage_otp_groups", "manage_panels",
    "manage_stex_srv", "manage_voltx_srv", "manage_zenex_srv", "manage_w_methods", "md_reset_defaults", "menu_design_list",
    "nx_add_srv", "stex_control", "stex_search_country", "sub_addplan", "sub_admin_main", "sub_manage_payment",
    "sub_manage_plans", "sub_toggle", "system_settings", "test_message_flow", "toggle_fj", "toggle_zenex_auto", "um_ban_unban",
    "um_manage_balance", "um_user_profile", "up_apps_txt", "up_flags_txt", "upload_num", "up_cat_real", "up_cat_work", "user_management",
    "view_stex_keys", "view_voltx_keys", "view_zenex_keys", "voltx_control", "voltx_search_country", "vx_add_srv",
    "zenex_control", "zenex_search_country", "zx_add_srv",
}
ADMIN_ONLY_PREFIXES = (
    "sub_del_plan_", "sve_", "bon_", "dlu_", "dln_", "sub_setpay_", "dxa_", "um_", "ust_", "otpd_", "cdz_", "apv_", "del_adm_", "del_fj_", "del_fw_", "del_wm_",
    "del_stex_key_", "del_voltx_key_", "del_zenex_key_", "del_search_country_", "del_voltx_search_country_", "del_zenex_search_country_", "del_znx_", "del_zsc_", "amb_",
    "upb_", "upc_", "wam_", "edit_md_", "md_edit_", "exp_c_admin_", "panel_", "wapp_", "wrej_", "subapp_", "subrej_", "lb_", "zx_",
)

def is_admin_only_callback(data):
    if data in ADMIN_ONLY_EXACT: return True
    return any(data.startswith(p) for p in ADMIN_ONLY_PREFIXES)

def check_force_join(user_id):
    if not bot_settings["fj_on"] or not bot_settings["fj_channels"]: return True
    if is_admin(user_id): return True
    for ch in bot_settings["fj_channels"]:
        res = api_call("getChatMember", {"chat_id": ch, "user_id": user_id})
        if res.get("ok") and res["result"]["status"] not in ["left", "kicked"]: continue
        else: return False
    return True

def send_force_join_msg(chat_id):
    kb = []
    for ch in bot_settings["fj_channels"]:
        url = f"https://t.me/{ch.replace('@', '')}" if ch.startswith("@") else ch
        kb.append([{"text": f"Join Channel", "icon_custom_emoji_id": "5789428375261023681", "url": url, "style": "primary"}])
    kb.append([{"text": "Check Joined", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "check_fj", "style": "success"}])
    send_message(chat_id, render_body_text(f"{PEM['warn']} <b>Please join our channels to use the bot!</b>"), reply_markup={"inline_keyboard": kb})

def is_user_banned(user_id):
    if is_admin(user_id): return False
    if user_id in user_banned_cache and time.time() - user_banned_cache[user_id]['time'] < 60:
        return user_banned_cache[user_id]['banned']
    try:
        conn = get_db_conn()
        cursor = conn.execute("SELECT banned FROM users WHERE user_id = ?", (str(user_id),))
        row = cursor.fetchone()
        banned = bool(row['banned']) if row else False
    except:
        banned = False
    user_banned_cache[user_id] = {'banned': banned, 'time': time.time()}
    return banned

def is_temp_banned(user_id):
    """৫০+ নাম্বার নিয়ে ০ OTP পেলে অটো-ব্যানের মেয়াদ এখনো চলছে কিনা চেক করে"""
    if is_admin(user_id): return False, None
    u = get_user(user_id)
    until = u.get("temp_ban_until")
    if not until: return False, None
    try:
        until_dt = datetime.fromisoformat(until)
        if until_dt > datetime.utcnow():
            return True, until_dt
    except Exception:
        pass
    return False, None

def _reset_daily_stats_if_needed(user_id, u_data):
    today = datetime.utcnow().strftime("%Y-%m-%d")
    if u_data.get("daily_stats_date") != today:
        conn = get_db_conn()
        conn.execute("UPDATE users SET daily_stats_date=?, daily_numbers_taken=0, daily_otps_received=0 WHERE user_id=?", (today, str(user_id)))
        conn.commit()
        if str(user_id) in user_cache:
            user_cache[str(user_id)]["daily_stats_date"] = today
            user_cache[str(user_id)]["daily_numbers_taken"] = 0
            user_cache[str(user_id)]["daily_otps_received"] = 0
        return True
    return False

def record_number_taken(user_id, num=None):
    """একটা নাম্বার নেওয়া হলে কল হবে; দৈনিক নেওয়া নাম্বারের হিসাব রাখে (অটো-ব্যান সিস্টেম বন্ধ করে দেওয়া হয়েছে, অনুরোধ অনুযায়ী)"""
    user_id_s = str(user_id)
    u = get_user(user_id_s)
    _reset_daily_stats_if_needed(user_id_s, u)
    u = get_user(user_id_s)
    conn = get_db_conn()
    try:
        with _db_write_lock:
            conn.execute("INSERT INTO gen_log (user_id, ts, num) VALUES (?, ?, ?)", (user_id_s, time.time(), _clean_digits(num)))
            conn.commit()
    except Exception as _e:
        print(f"gen_log error: {_e}", flush=True)
    new_count = u.get("daily_numbers_taken", 0) + 1
    conn.execute("UPDATE users SET daily_numbers_taken=? WHERE user_id=?", (new_count, user_id_s))
    conn.commit()
    if user_id_s in user_cache:
        user_cache[user_id_s]["daily_numbers_taken"] = new_count

    # 🌟 AUTO-BAN SYSTEM DISABLED (user requested this be turned off) —
    # numbers taken / OTP-received counters above are still tracked for stats,
    # they just no longer trigger a temporary ban.

_bonus_table_ready = False
_bonus_lock = threading.Lock()

def _bonus_period(cfg):
    now = datetime.now()
    if cfg.get("period", "daily") == "daily":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        return start, now.strftime("%Y-%m-%d")
    return 0.0, "life"

def check_otp_bonus(user_id):
    """ইউজার অ্যাডমিনের সেট করা OTP লিমিটে পৌঁছালে বোনাস দেয় + মেসেজ পাঠায় (প্রতি পিরিয়ডে একবার)"""
    global _bonus_table_ready
    cfg = bot_settings.get("otp_bonus") or {}
    tiers = cfg.get("tiers") or []
    if not cfg.get("enabled", True) or not tiers:
        return
    uid = str(user_id)
    conn = get_db_conn()
    with _bonus_lock:
        if not _bonus_table_ready:
            with _db_write_lock:
                conn.execute("CREATE TABLE IF NOT EXISTS otp_bonus_claims (user_id TEXT, tier TEXT, period_key TEXT, PRIMARY KEY (user_id, tier, period_key))")
                conn.commit()
            _bonus_table_ready = True
        start, key = _bonus_period(cfg)
        cnt = conn.execute("SELECT COUNT(*) FROM otp_log WHERE user_id=? AND ts>=?", (uid, start)).fetchone()[0]
        paid = []
        for t in tiers:
            if cnt >= int(t.get("limit", 0)) > 0:
                with _db_write_lock:
                    cur = conn.execute("INSERT OR IGNORE INTO otp_bonus_claims (user_id, tier, period_key) VALUES (?, ?, ?)", (uid, str(t.get("id")), key))
                    conn.commit()
                if cur.rowcount == 1:
                    paid.append(t)
    for t in paid:
        rw = float(t.get("reward", 0))
        update_balance(uid, rw)
        msg = (f"🎉 <b>Bonus Unlocked!</b>\n-------------------\n"
               f"🎯 <b>{int(t['limit'])} OTP</b> complete করেছেন\n"
               f"💰 <b>+{rw:g} BDT</b> বোনাস যোগ হয়েছে!\n-------------------")
        try: send_message(uid, render_body_text(msg))
        except Exception: pass

def bonus_menu_view():
    cfg = bot_settings.setdefault("otp_bonus", {"enabled": True, "period": "daily", "tiers": []})
    tiers = cfg.get("tiers", [])
    lines = [f"🎁 <b>OTP Bonus System</b>", f"Status: <b>{'ON' if cfg.get('enabled', True) else 'OFF'}</b> | গণনা: <b>{'প্রতিদিন (daily)' if cfg.get('period') == 'daily' else 'সারা জীবন (lifetime)'}</b>", ""]
    if not tiers: lines.append("কোনো বোনাস সেট করা নেই। Add Bonus চাপুন।")
    for i, t in enumerate(tiers, 1):
        lines.append(f"{i}. {int(t['limit'])} OTP → {float(t['reward']):g} BDT")
    kb = []
    for i, t in enumerate(tiers):
        kb.append([{"text": f"Limit #{i+1}", "callback_data": f"bon_lim_{i}", "style": "primary"},
                   {"text": f"Reward #{i+1}", "callback_data": f"bon_rew_{i}", "style": "success"},
                   {"text": f"Delete #{i+1}", "callback_data": f"bon_del_{i}", "style": "danger"}])
    kb.append([{"text": "Add Bonus", "callback_data": "bon_add", "style": "success"}])
    kb.append([{"text": f"Bonus: {'ON' if cfg.get('enabled', True) else 'OFF'}", "callback_data": "bon_on", "style": "success" if cfg.get("enabled", True) else "danger"},
               {"text": f"Count: {'Daily' if cfg.get('period') == 'daily' else 'Lifetime'}", "callback_data": "bon_per", "style": "primary"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}])
    return "\n".join(lines), {"inline_keyboard": kb}

def record_otp_received(user_id, reward=0.0, num=None):
    """একটা OTP সফলভাবে পেলে কল হবে (daily otp counter বাড়ায়, ban ট্রিগার না হয় সেজন্য)"""
    user_id_s = str(user_id)
    if num: panel_stat_otp(num)
    u = get_user(user_id_s)
    _reset_daily_stats_if_needed(user_id_s, u)
    conn = get_db_conn()
    new_count = get_user(user_id_s).get("daily_otps_received", 0) + 1
    conn.execute("UPDATE users SET daily_otps_received=? WHERE user_id=?", (new_count, user_id_s))
    conn.commit()
    if user_id_s in user_cache:
        user_cache[user_id_s]["daily_otps_received"] = new_count
    # 🌟 Leaderboard লগ + Referral OTP bonus
    try: pay_join_referral(user_id_s)
    except Exception as e: print(f"join referral error: {e}", flush=True)
    try: log_otp_for_leaderboard(user_id_s, reward, num)
    except Exception as e: print(f"leaderboard log error: {e}", flush=True)
    try: pay_referral_bonus(user_id_s)
    except Exception as e: print(f"referral bonus error: {e}", flush=True)
    try: check_otp_bonus(user_id_s)
    except Exception as e: print(f"otp bonus error: {e}", flush=True)

# ==========================================
# Captcha Auto Login & Parsing Core
# ==========================================

_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?")
def _row_ts(cells):
    """প্যানেলের রো থেকে তারিখ-সময় (যেমন 2026-10-14 08:15:38) বের করে; একই মেসেজ বারবার এলেও আলাদা ধরা যাবে"""
    for c in cells:
        try:
            t = c.get_text(separator=" ", strip=True) if hasattr(c, "get_text") else str(c)
        except Exception:
            continue
        m = _TS_RE.search(t)
        if m: return m.group(0)
    return ""

def extract_otp_code(text):
    clean_text = re.sub(r'[\u200B-\u200D\uFEFF]', '', str(text))

    # 1. Multi-part OTPs (e.g. 123-456 or 809-761)
    multi_part = re.search(r'(\d{3}[-\s]+\d{3})|(\d{2}[-\s]+\d{2}[-\s]+\d{2})', clean_text)
    if multi_part:
        # Keep hyphens but remove spaces, joining the digits together
        return multi_part.group(0).replace(" ", "")

    # 2. Keyword-based extraction
    otp_keywords = ['code', 'is', 'otp', 'pin', 'verification', 'auth', 'কোড', 'رمز', 'your code']
    keywords_pattern = '|'.join(otp_keywords)
    keyword_match = re.search(rf'(?:{keywords_pattern})\s*(?:is|:|-|=)?\s*([a-z0-9]{{4,10}})', clean_text, re.I)
    if keyword_match and keyword_match.group(1).isdigit():
        return keyword_match.group(1)
        
    keyword_match_rev = re.search(rf'([a-z0-9]{{4,10}})\s*(?:is your|is the|কোড)', clean_text, re.I)
    if keyword_match_rev and keyword_match_rev.group(1).isdigit():
        return keyword_match_rev.group(1)

    # 3. Google OTP
    g_match = re.search(r'G-(\d{6})', clean_text, re.IGNORECASE)
    if g_match: return g_match.group(1)

    # 4. Digit sequences fallback
    digit_matches = re.findall(r'(?<!\d)\d{4,8}(?!\d)', clean_text)
    if digit_matches: return digit_matches[0]

    return None

# ==========================================================
# 📥 AUGESTEL WEBHOOK RECEIVER
# Augestel নিজেই নতুন SMS এই বটের পাবলিক ঠিকানায় পাঠিয়ে দেয় (বটকে ওদের সার্ভারে বারবার যেতে হয় না,
# তাই Cloudflare ব্লক / রেট-লিমিটের ঝামেলা নেই)। সিক্রেট সেট থাকলে এই মোড চালু, না থাকলে আগের পোলিং।
# URL: https://<আপনার-হোস্টিং-ডোমেইন>/webhook/augestel
# ==========================================================
_aw_queue = deque(maxlen=3000)          # (arrival_time, row)
_aw_stats = {"ok": 0, "ignored": 0, "bad_sig": 0, "last": 0.0, "port": None}
_AW_MAX_AGE = 900                       # ১৫ মিনিটের পুরনো ইভেন্ট ফেলে দেওয়া হয় (পুরনো OTP যেন ভুলে না যায়)

def _aw_enabled():
    return bool(bot_settings.get("augestel_webhook_secret"))

def _aw_drain():
    out, now = [], time.time()
    while True:
        try: t, r = _aw_queue.popleft()
        except IndexError: break
        if now - t <= _AW_MAX_AGE: out.append(r)
    return out

def _aw_sig_ok(secret, raw, sig):
    """Augestel: sha256=HMAC(raw body, signing secret)। সিক্রেট কপির সময় prefix/ফরম্যাটের ছোটখাটো তফাত থাকলেও ধরবে।"""
    got = (sig or "").strip()
    if got.lower().startswith("sha256="): got = got[7:]
    got = got.lower()
    keys = [secret.encode("utf-8")]
    for pre in ("whsec_", "wh_", "sec_", "secret_"):
        if secret.startswith(pre): keys.append(secret[len(pre):].encode("utf-8"))
    try:
        import base64
        b = base64.b64decode(secret, validate=True)
        if len(b) >= 16: keys.append(b)
    except Exception:
        pass
    for k in keys:
        if hmac.compare_digest(hmac.new(k, raw, hashlib.sha256).hexdigest(), got):
            return True
    return False

class _AugestelWebhookHandler(BaseHTTPRequestHandler):
    server_version = "ExpertX"
    def log_message(self, *a): pass
    def _reply(self, code, text="ok"):
        b = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):   # ব্রাউজারে খুলে দেখার জন্য — রিসিভার চালু আছে কিনা
        self._reply(200, "ExpertX webhook receiver is running")
    def do_POST(self):
        try:
            if self.path.split("?")[0].rstrip("/") != "/webhook/augestel":
                return self._reply(404, "not found")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 1_000_000:
                return self._reply(400, "bad length")
            raw = self.rfile.read(n)                       # সিগনেচার RAW bytes-এর উপর — পার্স করে আবার বানানো যাবে না
            secret = bot_settings.get("augestel_webhook_secret", "")
            if not secret:
                return self._reply(401, "secret not set")
            sig = self.headers.get("X-Augestel-Signature", "")
            if not _aw_sig_ok(secret, raw, sig):
                _aw_stats["bad_sig"] += 1
                _aw_stats["last_bad"] = {
                    "t": time.time(), "sig": sig[:24], "len": n,
                    "exp": "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()[:16],
                    "event": self.headers.get("X-Augestel-Event", ""),
                    "headers": ", ".join(list(self.headers.keys())[:14]),
                    "start": raw[:1].decode("utf-8", "ignore")}
                return self._reply(401, "bad signature")
            text = raw.decode("utf-8", "ignore")
            try: ev = json.loads(text).get("event", "")
            except Exception: ev = ""
            if ev and ev != "message.received":            # নাম্বার/আর্নিং ইভেন্ট দরকার নেই
                _aw_stats["ignored"] += 1
                return self._reply(200, "ignored")
            rows = parse_panel_response(text, {"type": "API Panel"})
            tag = "wh" + hashlib.md5(raw).hexdigest()[:12]  # একই ইভেন্টের রিট্রাই হলে একই ID → ডুপ্লিকেট ঠেকাবে
            now = time.time()
            for r in rows:
                if not r.get("ts"): r["ts"] = tag
                _aw_queue.append((now, r))
            _aw_stats["ok"] += 1
            _aw_stats["last"] = now
            self._reply(200, "ok")
        except Exception as e:
            print(f"augestel webhook error: {e}", flush=True)
            try: self._reply(500, "error")
            except Exception: pass

def start_webhook_server():
    try:
        port = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT") or 10079)
        srv = ThreadingHTTPServer(("0.0.0.0", port), _AugestelWebhookHandler)
        _aw_stats["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        print(f"🌐 Augestel webhook receiver listening on port {port}", flush=True)
    except Exception as e:
        print(f"⚠️ Webhook receiver not started: {e}", flush=True)

def aw_debug_text():
    sec = bot_settings.get("augestel_webhook_secret", "") or ""
    fp = "not set" if not sec else f"{len(sec)} chars, starts <code>{html.escape(sec[:4])}</code>, ends <code>{html.escape(sec[-2:])}</code>"
    lb = _aw_stats.get("last_bad")
    if not lb:
        bad = "No failed request recorded."
    else:
        bad = (f"Last failed request ({int(time.time() - lb['t'])}s ago):\n"
               f"• signature header: <code>{html.escape(lb['sig'] or 'MISSING')}</code>\n"
               f"• we computed:      <code>{html.escape(lb['exp'])}</code>\n"
               f"• body length: {lb['len']}, first char: <code>{html.escape(lb['start'])}</code>\n"
               f"• event header: <code>{html.escape(lb['event'] or '-')}</code>\n"
               f"• headers seen: <code>{html.escape(lb['headers'])}</code>")
    return f"🛠 <b>Webhook debug</b>\nSaved secret: {fp}\n\n{bad}"

def aw_status_text():
    now = time.time()
    last = "—" if not _aw_stats["last"] else f"{int(now - _aw_stats['last'])}s ago"
    return (
        "📡 <b>Augestel Webhook</b>\n━━━━━━━━━━━━━━━━━━\n"
        f"Mode: <b>{'Webhook ✅' if _aw_enabled() else 'Polling (secret not set)'}</b>\n"
        f"Receiver port: <code>{_aw_stats['port'] or 'not running'}</code>\n"
        f"Last event: <b>{last}</b>\n"
        f"Received: <b>{_aw_stats['ok']}</b>  ·  Ignored: <b>{_aw_stats['ignored']}</b>  ·  Bad signature: <b>{_aw_stats['bad_sig']}</b>\n"
        f"Waiting in queue: <b>{len(_aw_queue)}</b>\n\n"
        "Augestel URL path: <code>/webhook/augestel</code>")

# ==========================================================
# 🔐 Bearer-টোকেন API প্যানেল (যেমন Augestel IPRN): টোকেন URL-এ নয়, `Authorization: Bearer` হেডারে যায়
# + রেট-লিমিট (৫ রিকোয়েস্ট/মিনিট) মেনে প্রতি ১৫ সেকেন্ডে ১ বার চেক
# ==========================================================
_BEARER_HOSTS = ("augestel.com",)
_BEARER_MIN_INTERVAL = 15
_panel_next_poll = {}

def _panel_uses_bearer(p):
    u = (p.get("full_api_url") or p.get("api_url") or "").lower()
    return bool(p.get("bearer")) or any(h in u for h in _BEARER_HOSTS)

def _panel_bearer_url(p, for_test=False):
    """শুধু বেস URL (.../api/v1/iprn) দিলে নিজে থেকে /messages যোগ করে — SMS লিস্ট ওই এন্ডপয়েন্টে।
    Test Connection-এ গতকালের তারিখ থেকে চায় (আজ SMS না থাকলেও নমুনা দেখাতে); লাইভ পোলিং-এ শুধু আজকের।"""
    u = (p.get("api_url") or p.get("full_api_url") or "").strip()
    u = u.replace("{token}", "").replace("{key}", "")
    if re.search(r'/api/v1/iprn/?$', u):
        u = u.rstrip("/") + "/messages?per_page=100"
    if for_test and "/messages" in u and "start_date=" not in u:
        u += ("&" if "?" in u else "?") + "start_date=" + time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    return u

def parse_panel_response(response_text, p_config=None):
    results = []
    p_type = p_config.get("type", "API Panel") if p_config else "API Panel"
    
    n_col_name = p_config.get("num_col_name", "number").lower() if p_config else "number"
    m_col_name = p_config.get("msg_col_name", "message").lower() if p_config else "message"
    n_idx = int(p_config.get("num_col_idx", 1)) - 1 if p_config and p_config.get("num_col_idx") else 1
    m_idx = int(p_config.get("msg_col_idx", 2)) - 1 if p_config and p_config.get("msg_col_idx") else 2

    if p_type == "Auto Captcha Panel":
        try:
            soup = BeautifulSoup(response_text, 'html.parser')
            tables = soup.find_all('table')
            
            for table in tables:
                rows = table.find_all('tr')
                if not rows: continue
                
                # 🌟 Option 1 + Smart HTML Detection: কলামের নাম ও ব্যবহারকারীর দেওয়া সিরিয়াল দিয়ে সঠিক পজিশন বের করা
                final_n_idx = n_idx
                final_m_idx = m_idx
                
                # প্রথম রো (Header) চেক করে কলামের আসল সিরিয়াল মিলিয়ে নেওয়া
                header_cells = rows[0].find_all(['th', 'td'])
                for i, cell in enumerate(header_cells):
                    c_text = cell.get_text(strip=True).lower()
                    if n_col_name in c_text: final_n_idx = i
                    if m_col_name in c_text: final_m_idx = i

                for row in rows:
                    cols = row.find_all(['td', 'th'])
                    
                    # Skip header rows (rows that contain only <th> elements)
                    if all(c.name == 'th' for c in cols): continue
                    
                    if len(cols) > max(final_n_idx, final_m_idx):
                        # Extract text from HTML table cells
                        num_text = cols[final_n_idx].get_text(separator=" ", strip=True)
                        msg_text = cols[final_m_idx].get_text(separator=" ", strip=True)
                        
                        clean_num = re.sub(r'\D', '', num_text)
                        
                        # Verify the number is 5-18 digits (filter out garbage text)
                        if clean_num and 5 <= len(clean_num) <= 18:
                            otp = extract_otp_code(msg_text)
                            if otp and len(msg_text) > 4:
                                results.append({"number": clean_num, "message": msg_text, "otp": otp, "ts": _row_ts(cols)})
        except Exception as e:
            pass
    else:
        try:
            data = json.loads(response_text)
            temp_results = []
            
            def process_item(item):
                pot_nums_list = []
                pot_msg = None
                values = []
                
                if isinstance(item, dict):
                    # ১. প্রথমে পরিচিত JSON Key (যেমন: num, phone, sms) দিয়ে খোঁজার চেষ্টা
                    lower_keys = {str(k).lower(): v for k, v in item.items()}
                    for k in ["number", "num", "phone", "msisdn", "sender"]:
                        if k in lower_keys:
                            clean_val = re.sub(r'\D', '', str(lower_keys[k]))
                            if 5 <= len(clean_val) <= 18:
                                if clean_val not in pot_nums_list: pot_nums_list.append(clean_val)
                    for k in ["message", "msg", "sms", "content", "text"]:
                        if k in lower_keys:
                            val = str(lower_keys[k])
                            if len(val) > 4:
                                pot_msg = val
                                break
                    values = list(item.values())
                elif isinstance(item, list):
                    values = item

                # ২. যদি Key দিয়ে না পাওয়া যায়, তবে Smart Blind Scan (সব ভ্যালু চেক করবে)
                for v in values:
                    if isinstance(v, (dict, list)) or v is None: continue
                    v_str = str(v).strip()
                    
                    # Number Detection: 7 to 18 digits
                    clean_v = re.sub(r'\D', '', v_str)
                    if 7 <= len(clean_v) <= 18 and not re.search(r'[a-zA-Z]', v_str):
                        # Date/Time/IP এড়ানোর লজিক
                        if not re.search(r'\d{4}[-/]\d{2}[-/]\d{2}', v_str) and not re.search(r'\d{2}:\d{2}:\d{2}', v_str) and "." not in v_str:
                            if clean_v not in pot_nums_list:
                                pot_nums_list.append(clean_v)
                    
                    # Message Detection: 5 অক্ষরের বেশি এবং শুধু সংখ্যা নয়
                    if len(v_str) > 4 and not v_str.isdigit():
                        if extract_otp_code(v_str):
                            if pot_msg is None or len(v_str) > len(pot_msg):
                                pot_msg = v_str
                                
                # 3. Multiple Numbers Logic (User Priority > Second Number > First Number)
                pot_num = None
                if pot_nums_list:
                    matched_user_num = None
                    for n in pot_nums_list:
                        # চেক করবে ইউজারের অ্যাসাইন করা নাম্বারের তালিকায় এই নাম্বারটি আছে কি না
                        if n in stex_assigned_numbers or any(n in str(key) for key in stex_assigned_numbers.keys()):
                            matched_user_num = n
                            break
                    
                    if matched_user_num:
                        pot_num = matched_user_num
                    elif len(pot_nums_list) >= 2:
                        pot_num = pot_nums_list[1] # ইউজারের কাছে না থাকলে সরাসরি দ্বিতীয় নাম্বারটি নেবে
                    else:
                        pot_num = pot_nums_list[0]
                            
                if pot_num and pot_msg:
                    otp = extract_otp_code(pot_msg)
                    if otp:
                        _ts_found = ""
                        for _v in values:
                            _m = _TS_RE.search(str(_v))
                            if _m: _ts_found = _m.group(0); break
                        temp_results.append({"number": pot_num, "message": pot_msg, "otp": otp, "ts": _ts_found})
                        
            def traverse_json(node):
                if isinstance(node, list):
                    if len(node) > 0 and not isinstance(node[0], (dict, list)):
                        # It's a flat list representing one record
                        process_item(node)
                    for child in node:
                        if isinstance(child, (dict, list)):
                            traverse_json(child)
                elif isinstance(node, dict):
                    process_item(node)
                    for val in node.values():
                        if isinstance(val, (dict, list)):
                            traverse_json(val)

            traverse_json(data)
            
            # Remove duplicates
            seen = set()
            for r in temp_results:
                uid = f"{r['number']}_{r['otp']}_{r.get('ts', '')}"
                if uid not in seen:
                    seen.add(uid)
                    results.append(r)
        except: pass
        
    return results

# 🌟 Advanced Automated Background Captcha Solver 🌟
def attempt_auto_login(p, idx):
    login_url = p.get("login_url", "").strip()
    if not login_url.startswith("http"):
        login_url = "http://" + login_url
        
    if not login_url.lower().endswith('/login') and not login_url.lower().endswith('.php'):
        login_url = f"{login_url.rstrip('/')}/login"
        
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
    })
    
    try:
        res = session.get(login_url, timeout=15)
        soup = BeautifulSoup(res.text, 'html.parser')
        all_text = res.text
        
        # 1. SOLVE CAPTCHA (Exact bot 3.py logic)
        captcha_match = re.search(r'(\d+\s*[\+\-\*]\s*\d+)\s*[=\?:]', all_text)
        if not captcha_match:
            captcha_match = re.search(r'what is\s*(\d+\s*[\+\-\*]\s*\d+)', all_text, re.I)
        if not captcha_match:
            elements = soup.find_all(["label", "div", "span", "p", "strong"])
            for el in elements:
                txt = el.get_text(separator=" ", strip=True)
                if any(op in txt for op in ["+", "-", "*"]):
                    m = re.search(r'(\d+\s*[\+\-\*]\s*\d+)', txt)
                    if m:
                        captcha_match = m
                        break
                        
        captcha_text = captcha_match.group(1) if captcha_match else "0 + 0"
        answer = "0"
        m2 = re.search(r'(\d+)\s*([\+\-\*])\s*(\d+)', captcha_text)
        if m2:
            a, op, b = int(m2.group(1)), m2.group(2), int(m2.group(3))
            if op == '+': answer = str(a + b)
            elif op == '-': answer = str(a - b)
            elif op == '*': answer = str(a * b)

        # 2. FIND FORM
        form = soup.find("form")
        if not form:
            p["login_status"] = "❌ No login form found"
            return False
            
        action = form.get("action")
        from urllib.parse import urljoin
        post_url = urljoin(login_url, action) if action else login_url

        form_data = {}
        for hidden in form.find_all("input", type="hidden"):
            name = hidden.get("name")
            if name: form_data[name] = hidden.get("value") or ""
        
        user_input = form.find("input", {"name": re.compile(r"user|email|id", re.I)}) or \
                     form.find("input", {"type": "text", "placeholder": re.compile(r"user|email", re.I)}) or \
                     form.find("input", {"type": "text"})
                     
        pass_input = form.find("input", {"name": re.compile(r"pass", re.I)}) or \
                     form.find("input", {"type": "password"})
                     
        captcha_input = form.find("input", {"placeholder": re.compile(r"answer|ans|code|verification|value|captcha", re.I)}) or \
                        form.find("input", {"name": re.compile(r"ans|captcha|ver|code", re.I)})
        
        user_field = user_input.get("name") if user_input else "username"
        pass_field = pass_input.get("name") if pass_input else "password"
        captcha_field = captcha_input.get("name") if captcha_input else "answer"

        form_data[user_field] = p.get("username", "")
        form_data[pass_field] = p.get("password", "")
        if captcha_field:
            form_data[captcha_field] = answer

        # 3. SUBMIT
        login_req = session.post(post_url, data=form_data, allow_redirects=True, timeout=15)
        
        # 4. VERIFY (Exact bot 3.py check logic)
        msg_link = p.get("msg_link", "").strip()
        if not msg_link.startswith("http") and msg_link != "":
            msg_link = "http://" + msg_link
            
        check_url = msg_link if msg_link else f"{login_url.split('/login')[0]}/client/SMSCDRStats"
        
        check_res = session.get(check_url, timeout=10)
        
        if 'logout' in login_req.text.lower() or 'logout' in check_res.text.lower() or 'sms reports' in check_res.text.lower() or 'dashboard' in check_res.text.lower() or 'cdrs' in check_res.text.lower():
            panel_sessions[idx] = session
            p["login_status"] = "✅ Active & Fetching"
            return True
        else:
            # এখানে ফেইল হলে অংক কী পেয়েছিল তা দেখা যাবে
            p["login_status"] = f"❌ Login Failed (Math: {captcha_text} = {answer})"
            return False
            
    except Exception as e:
        p["login_status"] = f"❌ Error: {str(e)[:20]}"
        
    return False

def panel_monitor_thread():
    global processed_otps, recent_traffic, panel_sessions
    while True:
        try:
            for idx, p in enumerate(list(bot_settings.get("panels", []))):
                if p.get("status") == "ON":
                    
                    if p.get("type") == "Auto Captcha Panel":
                        sess = panel_sessions.get(idx)
                        
                        if not sess:
                            now = time.time()
                            if now - p.get("last_login_attempt", 0) < 30: 
                                continue 
                            p["last_login_attempt"] = now
                            
                            success = attempt_auto_login(p, idx)
                            save_db() # Save login status text to show in settings
                            if not success:
                                continue 
                            sess = panel_sessions.get(idx)
                            
                        try:
                            # 🌟 auto sessions with sAjaxSource and Fallback HTML Parser
                            parsed_data, res_text = fetch_cpt_panel_cdrs(p, sess, p["msg_link"])
                            p["login_status"] = "✅ Active & Fetching"
                        except Exception as e:
                            p["login_status"] = "❌ Session Expired (Retrying...)"
                            del panel_sessions[idx]
                            save_db()
                            continue

                    elif p.get("api_url") or p.get("full_api_url"): 
                        full_url = p.get("full_api_url", "").strip()
                        url = p.get("api_url", "").strip()
                        token = p.get("token", "").strip()
                        if not full_url and not url: continue
                        _bearer = _panel_uses_bearer(p)
                        if _bearer and not _aw_enabled():   # প্রোভাইডারের ৫/মিনিট লিমিট মানতে প্রতি {_BEARER_MIN_INTERVAL}s-এ একবার
                            _now_t = time.time()
                            if _now_t < _panel_next_poll.get(idx, 0): continue
                            _panel_next_poll[idx] = _now_t + _BEARER_MIN_INTERVAL
                        
                        urls_to_try = []
                        if full_url:
                            urls_to_try.append(full_url)
                        else:
                            if "{token}" in url or "{key}" in url:
                                urls_to_try.append(url.replace("{token}", token).replace("{key}", token))
                            elif "token=" in url or "key=" in url:
                                urls_to_try.append(url)
                            else:
                                sep = '&' if '?' in url else '?'
                                urls_to_try.append(f"{url}{sep}token={token}")
                                urls_to_try.append(f"{url}{sep}key={token}&start=0")
                                urls_to_try.append(f"{url}{sep}key={token}")
                            
                        parsed_data = []
                        # 🌟 Browser Bypass (403 Forbidden Fix)
                        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
                        if _bearer:
                            urls_to_try = [_panel_bearer_url(p)]
                            headers = dict(headers); headers.update({"Authorization": f"Bearer {token}", "Accept": "application/json"})
                        if _bearer and _aw_enabled(): urls_to_try = []   # Webhook মোড: Augestel-এ রিকোয়েস্ট পাঠানো হবে না
                        last_err = ""
                        got_http_ok = False
                        for try_url in urls_to_try:
                            try:
                                res = requests.get(try_url, headers=headers, timeout=10)
                                if _bearer and res.status_code == 429:
                                    try: _ra = int(res.headers.get("Retry-After") or 30)
                                    except Exception: _ra = 30
                                    _panel_next_poll[idx] = time.time() + _ra + 1
                                if res.status_code == 200:
                                    got_http_ok = True
                                else:
                                    last_err = f"HTTP {res.status_code}"
                                parsed_data = parse_panel_response(res.text, p)
                                if parsed_data:
                                    # 🌟 FIX: আগে token খালি/ছোট থাকলে replace() পুরো URL নষ্ট করে ফেলতো (প্যানেল "অফ" হওয়ার একটা কারণ)।
                                    if not full_url and try_url != url and token and len(token) >= 8 and "{token}" not in url:
                                        p["api_url"] = try_url.replace(token, "{token}")
                                        save_db()
                                    break
                                elif res.status_code == 200 and not last_err:
                                    low = res.text[:300].lower()
                                    if any(w in low for w in ("expired", "invalid", "unauthor", "forbidden", "denied", "not found")):
                                        last_err = "API key/token expired or invalid"
                            except Exception as _e:
                                last_err = str(_e)[:60]
                                continue
                        if _bearer and _aw_enabled():   # Webhook মোড: Augestel যা পাঠিয়েছে সেগুলো কিউ থেকে নেওয়া
                            parsed_data = _aw_drain(); got_http_ok = True; last_err = ""
                        # 🌟 Panel health tracking: কতবার ফেল হলো তা গোনা, ১০+ বার হলে অ্যাডমিনকে একবার জানানো
                        if parsed_data or (got_http_ok and not last_err):
                            p["fail_count"] = 0
                            p["alerted"] = False
                            p["login_status"] = "✅ Active & Fetching"
                        else:
                            p["fail_count"] = p.get("fail_count", 0) + 1
                            p["login_status"] = f"⚠️ {last_err or 'No response'} (x{p['fail_count']})"
                            if p["fail_count"] >= 10 and not p.get("alerted"):
                                p["alerted"] = True
                                try:
                                    send_message(OWNER_ID, render_body_text(
                                        f"⚠️ <b>Panel Problem</b>\n\n📡 Panel: <b>{html.escape(str(p.get('name','Panel')))}</b>\n"
                                        f"❗ Reason: <code>{html.escape(last_err or 'No response')}</code>\n"
                                        f"API key/token মেয়াদ শেষ হয়ে গেছে কিনা চেক করুন এবং নতুন API দিন।"))
                                except Exception: pass
                            save_db()
                        if not parsed_data: continue
                    else:
                        continue
                    
                    if p.get("type") != "Auto Captcha Panel":
                        limit = p.get("records", 0)
                        if limit > 0: parsed_data = parsed_data[:limit]
                        
                    # 🌟 যে প্যানেলে তারিখ/সময় কলাম নেই (Number | CLI | SMS) সেখানে একই নাম্বারে একই SMS বারবার এলে
                    # লিস্টে হুবহু একই রো একাধিকবার দেখায়। তাই প্রতিটা রো-এর "কত নম্বর কপি" গুনে নতুন কপি এলেই ডেলিভার করা হয়।
                    _base_cnt = {}
                    for _it in parsed_data:
                        if not _it.get("ts"):
                            _b = f"{_it['number']}_{_it['otp']}_{hashlib.md5(str(_it['message']).encode()).hexdigest()[:10]}"
                            _base_cnt[_b] = _base_cnt.get(_b, 0) + 1
                    for _b, _c in _base_cnt.items():
                        if f"{_b}#1" not in processed_otps:
                            # প্রথমবার দেখা: শুধু ১টা ডেলিভার হবে, বাকি পুরনো কপিগুলো আগেই "দেখা হয়েছে" ধরা হবে
                            for _k in range(2, _c + 1):
                                processed_otps.add(f"{_b}#{_k}")
                    _occ = {}
                    for item in parsed_data:
                        num = item["number"]
                        otp = item["otp"]
                        msg_text = item["message"]
                        # 🌟 FIX: শুধু num_otp দিয়ে ইউনিক আইডি বানালে একই নাম্বারে ২য় OTP কখনো কখনো
                        # ভুলভাবে "আগেই প্রসেস করা হয়েছে" ধরে স্কিপ হয়ে যেত। এখন পুরো মেসেজের hash যোগ
                        # করা হলো, যাতে একই নাম্বারে আসা প্রতিটা আলাদা OTP আলাদাভাবে ধরা পড়ে।
                        msg_hash = hashlib.md5(str(msg_text).encode()).hexdigest()[:10]
                        if item.get("ts"):
                            unique_id = f"{num}_{otp}_{msg_hash}_{item.get('ts', '')}"
                        else:
                            _bk = f"{num}_{otp}_{msg_hash}"
                            _occ[_bk] = _occ.get(_bk, 0) + 1
                            unique_id = f"{_bk}#{_occ[_bk]}"
                        
                        if unique_id not in processed_otps:
                            processed_otps.add(unique_id)
                            pass
                                 
                            char, iso = get_flag_and_code(num)
                            clean_api_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()
                            app_full_name, prem_app_html = get_service_info_html("", msg_text, hide_unknown=True, assigned=number_service_map.get(clean_api_num))
                            current_time = time.time()
                            
                            recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                            recent_traffic.append({
                                "service": app_full_name,
                                "iso": iso,
                                "flag": char,
                                "number": num,
                                "time": current_time,
                                "bot": bot_owns_number(num)
                            })
                            # Save to local file only; no unnecessary remote writes
                            save_local_db()
                                 
                            display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                            masked = mask_number(display_num)
                            lang = detect_language(msg_text)
                            
                            prefix = display_num.replace("+", "")[:7]
                            unified_message = (
                                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                                f"✨ <b>OTP Received!</b>\n"
                                f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
                                f"📩 Prefix: <code>{prefix}</code>\n"
                                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
                            )
                            display_msg = render_body_text(unified_message)

                            
                            for fw in bot_settings["fw_groups"]:
                                kb = []
                                temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
                                for btn in fw.get("buttons", []):
                                    b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                                    if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                                    temp_row.append(b_obj)
                                    if len(temp_row) == 2:
                                        kb.append(temp_row)
                                        temp_row = []
                                if temp_row: kb.append(temp_row)
                                kb.append([
                                    {"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                                    {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                                ])
                                send_group_post(fw, display_msg, kb, locals())

                            
                            owner_id = None
                            clean_api_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()

                            for uid, session_data in list(user_active_sessions.items()):
                                for act_num in session_data.get("nums", []):
                                    act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                    if act_clean == clean_api_num:
                                        owner_id = uid
                                        break
                                if owner_id: break

                            if not owner_id:
                                for uid, session_data in list(user_active_sessions.items()):
                                    for act_num in session_data.get("nums", []):
                                        act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if (len(act_clean) >= 8 and act_clean.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(act_clean[-8:])):
                                            owner_id = uid
                                            break
                                    if owner_id: break

                            if not owner_id:
                                for stex_n, n_owner in list(stex_assigned_numbers.items()):
                                    clean_stex = str(stex_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                    if clean_stex == clean_api_num:
                                        owner_id = n_owner
                                        break
                            if not owner_id:
                                for stex_n, n_owner in list(stex_assigned_numbers.items()):
                                    clean_stex = str(stex_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                    if (len(clean_stex) >= 8 and clean_stex.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(clean_stex[-8:])):
                                        owner_id = n_owner
                                        break

                            if not owner_id:
                                owner_id = find_recent_owner(clean_api_num)
                            if owner_id:
                                reward = get_service_reward("manual", num)
                                if reward > 0:
                                    update_balance(owner_id, reward)

                                inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
                                inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)

                                send_otp_inbox(owner_id, inbox_msg, inbox_kb)
                                send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, panel_username=(p.get("name") or p.get("username")), reward=reward)
                                increment_total_otps(owner_id)
                                record_otp_received(owner_id, reward, display_num)
        except Exception as e:
            import traceback
            print(f"panel_monitor_thread error: {e}\n{traceback.format_exc()}", flush=True)
        time.sleep(5) 

# ==========================================
# Firebase User Management
# ==========================================
# 🌟 Local User Cache: বারবার Firestore থেকে Read করা বন্ধ করবে!
user_cache = {}

def get_user(user_id):
    user_id = str(user_id)
    if user_id in user_cache: return user_cache[user_id]
    conn = get_db_conn()
    row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    if row:
        data = dict(row)
        data["banned"] = bool(data.get("banned", 0))
        data["verified"] = bool(data.get("verified", 0))
        data["ref_paid"] = bool(data.get("ref_paid", 0))
        user_cache[user_id] = data
        return data
    else:
        new_user = {"user_id": user_id, "balance": 0.0, "total_refers": 0, "total_otps": 0, "banned": False, "verified": False, "referred_by": None, "ref_paid": False, "subscription_expiry": None}
        with _db_write_lock:
            conn.execute("INSERT OR IGNORE INTO users (user_id, balance, total_refers, total_otps, banned, verified) VALUES (?, 0.0, 0, 0, 0, 0)", (user_id,))
            conn.commit()
        user_cache[user_id] = new_user
        return new_user

def update_balance(user_id, amount):
    user_id = str(user_id)
    if _sa_active():
        if not getattr(_sa_local, "blocked", None):
            _sa_local.blocked = f"Balance change: user {user_id} {float(amount):+g} BDT"
        raise ApprovalNeeded()
    if user_id in user_cache:
        user_cache[user_id]["balance"] = user_cache[user_id].get("balance", 0.0) + float(amount)
    try:
        conn = get_db_conn()
        get_user(user_id)
        conn.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (float(amount), user_id))
        conn.commit()
    except: pass

def increment_total_refers(user_id):
    user_id = str(user_id)
    if user_id in user_cache:
        user_cache[user_id]["total_refers"] = user_cache[user_id].get("total_refers", 0) + 1
    try:
        conn = get_db_conn()
        get_user(user_id)
        conn.execute("UPDATE users SET total_refers = total_refers + 1 WHERE user_id=?", (user_id,))
        conn.commit()
    except: pass

def increment_total_otps(user_id):
    user_id = str(user_id)
    if user_id in user_cache:
        user_cache[user_id]["total_otps"] = user_cache[user_id].get("total_otps", 0) + 1
    try:
        conn = get_db_conn()
        get_user(user_id)
        conn.execute("UPDATE users SET total_otps = total_otps + 1 WHERE user_id=?", (user_id,))
        conn.commit()
    except: pass

def sve_services():
    """সব সোর্স (Upload Number + Stex/Voltx/Zenex) থেকে সার্ভিসের নাম"""
    names = set()
    for b in number_batches.values():
        if b.get("service"): names.add(str(b["service"]))
    for tag in ("stex", "voltx", "zenex"):
        for k in bot_settings.get(f"{tag}_services", {}): names.add(str(k))
    return sorted(names, key=lambda x: x.upper())

def sve_info_text(name):
    up = name.upper()
    src = []
    prices = set()
    for b in number_batches.values():
        if str(b.get("service")) == name:
            if "manual" not in src: src.append("manual")
            if "otp_price" in b: prices.add(float(b["otp_price"]))
    for tag in ("stex", "voltx", "zenex"):
        if name in bot_settings.get(f"{tag}_services", {}): src.append(tag)
    ov = bot_settings.get("service_reward_override", {})
    if up in ov: rew = f"{float(ov[up]):.2f} (service override)"
    elif prices: rew = ", ".join(f"{x:.2f}" for x in sorted(prices)) + " (batch price)"
    else: rew = "global default"
    emo = bot_settings.get("premium_apps", {}).get(up, {}).get("id")
    return (f"🛠 <b>Service Editor</b>\n\n<b>Name:</b> {name}\n<b>Source:</b> {', '.join(src) or '-'}\n"
            f"<b>OTP Reward:</b> {rew}\n<b>Premium Emoji ID:</b> {emo or 'Not set'}")

def sve_page_kb(i):
    return {"inline_keyboard": [
        [{"text": "Rename", "callback_data": f"sve_n_{i}", "style": "primary"},
         {"text": "OTP Reward", "callback_data": f"sve_r_{i}", "style": "success"}],
        [{"text": "Premium Emoji ID", "callback_data": f"sve_e_{i}", "style": "primary"}],
        [{"text": "Numbers / User (per country)", "icon_custom_emoji_id": "5337132498965010628", "callback_data": f"sve_u_{i}", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sve_menu", "style": "danger"}]]}

def sve_rename(old, new):
    new = new.strip()
    if not new: return False, "নাম খালি!"
    if new != old and new.upper() in [x.upper() for x in sve_services() if x != old]:
        return False, "এই নামে আগে থেকেই সার্ভিস আছে!"
    for b in number_batches.values():
        if str(b.get("service")) == old: b["service"] = new
    for tag in ("stex", "voltx", "zenex"):
        d = bot_settings.get(f"{tag}_services", {})
        if old in d: d[new] = d.pop(old)
    apps = bot_settings.get("premium_apps", {})
    if old.upper() in apps:
        ent = apps.pop(old.upper()); ent["name"] = new; apps[new.upper()] = ent
    ov = bot_settings.get("service_reward_override", {})
    if old.upper() in ov: ov[new.upper()] = ov.pop(old.upper())
    for k, v in list(number_service_map.items()):
        if v == old: number_service_map[k] = new
    cnr = bot_settings.get("country_num_req", {})
    for k in [k for k in cnr if k.startswith(old.upper() + "|")]:
        cnr[new.upper() + "|" + k.split("|", 1)[1]] = cnr.pop(k)
    save_db()
    return True, new

def sve_set_reward(name, value):
    bot_settings.setdefault("service_reward_override", {})[name.upper()] = float(value)
    for b in number_batches.values():
        if str(b.get("service")) == name:
            b["otp_price"] = float(value)
            for n_obj in b.get("numbers", []):
                manual_number_prices[_clean_n(n_obj.get("num", ""))] = float(value)
    save_db()

def get_batch_otp_price(num):
    """যেই নাম্বার থেকে OTP এসেছে সেটা Upload Number-এ সেট করা price এর কিনা খুঁজে বের করে, না পেলে global default।"""
    clean_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()

    # 🌟 FIX: প্রথমে persistent manual_number_prices dict-এ চেক করা হয় — নাম্বারটা এখনো stock-এ
    # (number_batches) থাকুক বা না থাকুক, এখান থেকে ঠিক price পাওয়া যাবে।
    if clean_num in manual_number_prices:
        return float(manual_number_prices[clean_num])
    for stored_num, price in manual_number_prices.items():
        if (len(stored_num) >= 8 and stored_num.endswith(clean_num[-8:])) or (len(clean_num) >= 8 and clean_num.endswith(stored_num[-8:])):
            return float(price)

    for b_data in number_batches.values():
        if "otp_price" not in b_data: continue
        for n_obj in b_data.get("numbers", []):
            clean_batch_num = str(n_obj.get("num", "")).replace("+", "").replace(" ", "").replace("-", "").strip()
            if clean_batch_num == clean_num or (len(clean_batch_num) >= 8 and clean_batch_num.endswith(clean_num[-8:])) or (len(clean_num) >= 8 and clean_num.endswith(clean_batch_num[-8:])):
                return float(b_data["otp_price"])
    return float(bot_settings.get("otp_reward", 0.0))

number_service_map = {}   # clean_number -> service (নাম্বার স্ক্রিনে যে সার্ভিস দেখানো হয়েছে)

def _clean_n(n):
    return str(n).replace("+", "").replace(" ", "").replace("-", "").strip()

def remember_number_service(nums, service):
    if not service: return
    _used_set = None
    for n in nums or []:
        number_service_map[_clean_n(n)] = str(service)
        try:
            if _used_set is None: _used_set = set(_clean_n(x) for x in used_numbers_list[-5000:])
            if _clean_n(n) in _used_set: used_numbers_meta[_clean_n(n)] = str(service)
        except Exception: pass
    if len(number_service_map) > 30000:
        for k in list(number_service_map)[:10000]: number_service_map.pop(k, None)

def send_group_post(fw, display_msg, kb, loc):
    """OTP গ্রুপে পোস্ট: group_design=1 -> আগের ডিজাইন, 2 -> নতুন ডিজাইন (শিরোনাম + কপি-OTP বাটন + MAIN CHANNEL/BOT)"""
    _cdg = cd_active("group")
    if _cdg:
        try:
            _dn = loc.get("display_num") or ("+" + re.sub(r"\D", "", str(loc.get("num", ""))))
            _lg = loc.get("lang")
            _ln = lang_full_name(_lg) if _lg is not None else loc.get("lang_name", "English")
            _fl = get_flag_info_html(_dn)
            try: _cn = _otp_flag_country(loc.get("iso", ""), _dn)[1]
            except Exception: _cn = loc.get("iso", "")
            _cx = cd_ctx(loc.get("app_full_name", ""), loc.get("prem_app_html", ""), loc.get("iso", ""), _dn, otp=str(loc.get("otp", "")), lang=_ln, flag_html=_fl, cname=_cn)
            _kg = cd_buttons(_cdg, _cx, fw.get("buttons", []), extra=_cdg.get("extra_buttons", True))
            return send_message(fw["chat_id"], render_body_text(cd_fill(_cdg.get("text", ""), _cx)), reply_markup={"inline_keyboard": _kg})
        except Exception as _e:
            print(f"custom group design error: {_e}", flush=True)
    _gd = int(bot_settings.get("group_design", 1) or 1)
    if _gd not in (2, 3):
        return send_message(fw["chat_id"], display_msg, reply_markup={"inline_keyboard": kb})
    try:
        otp = str(loc.get("otp", ""))
        iso = loc.get("iso", "")
        masked = loc.get("masked", "")
        dnum = loc.get("display_num") or ("+" + re.sub(r"\D", "", str(loc.get("num", ""))))
        lang = loc.get("lang")
        lname = lang_full_name(lang) if lang is not None else loc.get("lang_name", "English")
        title = str(bot_settings.get("group_title", "BEST OTP EXPERT"))
        _d = re.sub(r"\D", "", str(dnum))
        if _gd == 3:
            svc_name = str(loc.get("app_full_name", "") or "")
            txt3 = (f"{get_flag_info_html(dnum)} <b>{iso}</b> • {loc.get('prem_app_html', '')} <b>{svc_name}</b>\n\n"
                    f"📞 <b>NUMBER</b>   <code>{_d[:4]}DVL{_d[-3:]}</code>\n"
                    f"🔑 <b>OTP</b>   <code>{otp}</code>\n"
                    f"➡️ <b>PREFIX</b>   <code>{_d[:7]}</code>")
            kb3 = [[{"text": "METHOD", "icon_custom_emoji_id": "6102775247713340088", "url": MAIN_CHANNEL_LINK, "style": "primary"},
                    {"text": "PANEL", "url": BOT_LINK, "icon_custom_emoji_id": "5190447043545438788"}]]
            row = []
            for btn in fw.get("buttons", []):
                b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                row.append(b_obj)
                if len(row) == 2: kb3.append(row); row = []
            if row: kb3.append(row)
            return send_message(fw["chat_id"], render_body_text(txt3), reply_markup={"inline_keyboard": kb3})
        masked_dvl = f"{_d[:3]}❖DVL❖{_d[-3:]}" if len(_d) >= 7 else masked
        _lang_ic = '<tg-emoji emoji-id="5040036030414062506">💬</tg-emoji>'
        txt = (f"{get_flag_info_html(dnum)} {iso} | {loc.get('prem_app_html', '')} {masked_dvl} | {_lang_ic} {lname}")
        kb2 = [[{"text": otp, "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}],
               [{"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "danger"},
                {"text": "BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "success"}]]
        row = []
        for btn in fw.get("buttons", []):
            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
            row.append(b_obj)
            if len(row) == 2: kb2.append(row); row = []
        if row: kb2.append(row)
        return send_message(fw["chat_id"], render_body_text(txt), reply_markup={"inline_keyboard": kb2})
    except Exception as e:
        print(f"group design 2 error: {e}", flush=True)
        return send_message(fw["chat_id"], display_msg, reply_markup={"inline_keyboard": kb})

def get_service_reward(service_tag, num, service=None):
    """🌟 প্রতিটা সোর্সের (manual/voltx/zenex/stex) জন্য সঠিক OTP reward রিটার্ন করে।
    manual -> Upload Number এ সেট করা price / batch price / global default (get_batch_otp_price দিয়ে)।
    voltx/zenex/stex -> Admin Panel-এ ওই নির্দিষ্ট সার্ভিসের জন্য যেটা সেট করা আছে, সেটাই সবসময় ব্যবহার হবে।"""
    if service_tag == "manual":
        return get_batch_otp_price(num)
    svc = service or number_service_map.get(_clean_n(num))
    if service_tag == "sf":
        return _sf_rate(svc, None, num)
    _pr = bot_settings.get("panel_rates", {}).get(service_tag, {})
    if svc and str(svc).upper() in _pr:
        return float(_pr[str(svc).upper()])
    ov = bot_settings.get("service_reward_override", {})
    if svc and str(svc).upper() in ov:
        return float(ov[str(svc).upper()])
    return float(bot_settings.get(f"{service_tag}_otp_reward", bot_settings.get("otp_reward", 0.1)))

def _service_icon_id(service):
    emoji_id = "5337302974806922068"
    if not service: return emoji_id
    _bn, _bd = _best_premium_app(str(service).upper().strip())
    if _bd and "id" in _bd:
        return _bd["id"]
    return emoji_id

def _flag_icon_id(iso):
    for _, fd in bot_settings.get("premium_flags", {}).items():
        if iso == fd.get("iso") and "id" in fd:
            return fd["id"]
    return None

def get_country_price(service, country):
    """🌟 কান্ট্রি লিস্টে দেখানোর জন্য ওই সার্ভিস+দেশের OTP প্রাইস"""
    for b in number_batches.values():
        if b["service"] == service and b["country"] == country and b["numbers"]:
            if "otp_price" in b: return float(b["otp_price"])
            return float(bot_settings.get("otp_reward", 0.0))
    for tag in ("zenex", "stex", "voltx"):
        if bot_settings.get(f"{tag}_services", {}).get(service, {}).get(country):
            _pr = bot_settings.get("panel_rates", {}).get(tag, {})
            if str(service).upper() in _pr: return float(_pr[str(service).upper()])
            _ov = bot_settings.get("service_reward_override", {})
            if str(service).upper() in _ov: return float(_ov[str(service).upper()])
            return float(bot_settings.get(f"{tag}_otp_reward", bot_settings.get("otp_reward", 0.1)))
    if sf_has(service, country):
        return _sf_rate(service, country)
    return float(bot_settings.get("otp_reward", 0.0))

def build_number_screen(chat_id, service, nums, tag, change_cb, custom_key, prefix_info=None):
    """🌟 নতুন নাম্বার স্ক্রিন: Service / Country / ISO, PRICE, Active Time, নাম্বার বাটন, Remove CC, Change Country/Number, View Otp"""
    first = nums[0]
    remember_number_service(nums, service)
    if service and "TELEGRAM" in str(service).upper():
        prefetch_tg_check(nums)
    _wsmap, _wsnote = ws_screen_status(chat_id, nums, service)   # 🌟 Ws Checker: ইউজারের নিজের WhatsApp দিয়ে অটো-চেক
    _, iso = get_flag_and_code(first)
    price_s = _fmt_bdt(get_service_reward(tag, first, service))
    try: cname = get_flag_info_html(iso, return_full_name=True) or iso
    except Exception: cname = iso
    cname = re.sub(r'[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF]+', '', str(cname)).strip() or iso
    if cname.isupper(): cname = cname.title()
    hdr_flag = get_flag_info_html(iso) or ""
    app_name, app_html = get_service_info_html(service) if service else ("Number", "")
    head = f"{app_html} <b>{app_name} / {cname} / {iso}</b> {hdr_flag}".strip()
    _pe_price = '<tg-emoji emoji-id="6190336264940559752">💰</tg-emoji>'
    _pe_timer = '<tg-emoji emoji-id="6116097686509723238">⏱</tg-emoji>'
    text = render_body_text(f"{head}\n\n{_pe_price} <b>PRICE - {price_s}৳</b> 💰\n\n{_pe_timer} <i>This Number Will Active For {NUMBER_ACTIVE_MIN} Min</i>{_wsnote}")

    icon_id = _service_icon_id(service) if service else None
    if int(bot_settings.get("number_screen_design", 2) or 2) == 2:
        text2 = render_body_text(f"{app_html} <b>{app_name}</b> | {hdr_flag} <b>{cname}</b>\n💰 <i>Price: {price_s} ৳ / OTP</i>{_wsnote}")
        kb2 = []
        for num in nums:
            shown_num = format_num_for_user(num, chat_id)
            _st2, _ic2 = tg_check_style_and_icon(num, service)
            _wst = ws_style_for(_wsmap, num)
            _wdot = ""
            if _wst: _st2, _wdot = _wst
            b2 = {"text": (f"{_wdot} {shown_num}" if _wdot else shown_num), "copy_text": {"text": shown_num}, "style": _st2}
            ic2 = icon_id or _flag_icon_id(get_flag_and_code(num)[1])
            if ic2: b2["icon_custom_emoji_id"] = ic2
            kb2.append([b2])
        row2 = []
        if service:
            row2.append({"text": "Country", "icon_custom_emoji_id": "5431786620321817005", "callback_data": f"g_s_{service}", "style": "primary"})
        row2.append({"text": "Refresh", "icon_custom_emoji_id": "5465368548702446780", "callback_data": change_cb, "style": "success"})
        kb2.append(row2)
        _cc_btn = dict(cc_toggle_button(chat_id))
        if not user_hide_cc.get(chat_id):
            _cc_btn["icon_custom_emoji_id"] = "5420130255174145507"
        kb2.append([_cc_btn])
        kb2.append([{"text": "OTP Group", "icon_custom_emoji_id": "5190447043545438788", "url": bot_settings["otp_link"], "style": "primary"}])
        if prefix_info and bot_settings.get("prefix_enabled", True):
            p_service, p_country = prefix_info
            active_prefix = user_prefix_filter.get(chat_id)
            kb2.append([{"text": f"Prefix ON ✅ | +{active_prefix}" if active_prefix else "Prefix OFF", "icon_custom_emoji_id": "5305316952981693497",
                         "callback_data": f"toggle_prefix_{p_service}_{p_country}", "style": "success" if active_prefix else "primary"}])
        for c_b in bot_settings["custom_messages"].get(custom_key, {}).get("buttons", []):
            b_copy = c_b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb2.append([b_copy])
        return text2, {"inline_keyboard": kb2}
    kb = []
    for num in nums:
        btn_style, status_icon = tg_check_style_and_icon(num, service)
        _wst = ws_style_for(_wsmap, num)
        if _wst: btn_style, status_icon = _wst
        shown_num = format_num_for_user(num, chat_id)
        label = f"{shown_num} {price_s}৳"
        if status_icon: label += f" {status_icon}"
        btn = {"text": label, "copy_text": {"text": shown_num}}
        if btn_style and btn_style != "primary": btn["style"] = btn_style
        ic = icon_id or _flag_icon_id(get_flag_and_code(num)[1])
        if ic: btn["icon_custom_emoji_id"] = ic
        kb.append([btn])
    kb.append([cc_toggle_button(chat_id)])
    row = []
    if service:
        row.append({"text": "Change Country", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"g_s_{service}", "style": "success"})
    row.append({"text": "Change Number", "icon_custom_emoji_id": "5465368548702446780", "callback_data": change_cb, "style": "primary"})
    kb.append(row)
    kb.append([{"text": "View Otp", "icon_custom_emoji_id": "5190447043545438788", "url": bot_settings["otp_link"], "style": "danger"}])
    last = []
    if prefix_info and bot_settings.get("prefix_enabled", True):
        p_service, p_country = prefix_info
        active_prefix = user_prefix_filter.get(chat_id)
        prefix_label = f"Prefix ON ✅ | +{active_prefix}" if active_prefix else "Prefix OFF"
        last.append({"text": prefix_label, "icon_custom_emoji_id": "5305316952981693497", "callback_data": f"toggle_prefix_{p_service}_{p_country}", "style": "success" if active_prefix else "primary"})
    last.append({"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_services", "style": "danger"})
    kb.append(last)
    for c_b in bot_settings["custom_messages"].get(custom_key, {}).get("buttons", []):
        b_copy = c_b.copy()
        if "style" not in b_copy: b_copy["style"] = "primary"
        kb.append([b_copy])
    return text, {"inline_keyboard": kb}

def _fmt_bdt(x):
    s = f"{float(x):.4f}"
    while s.endswith("0") and len(s.split(".")[1]) > 2:
        s = s[:-1]
    return s

def _otp_flag_country(iso, display_num):
    flag_html = get_flag_info_html(display_num)
    try: cname = get_flag_info_html(iso, return_full_name=True) if iso and len(iso) == 2 else iso
    except Exception: cname = iso
    return flag_html, (cname or iso or "")

OTP_EFFECT_FIRE = "5104841245755180586"      # 🔥
OTP_EFFECT_CONFETTI = "5046509860389126442"  # 🎉

def current_otp_effect():
    _cdz = cd_active("inbox")
    if _cdz: return cd_effect(_cdz)
    d = int(bot_settings.get("otp_design", 4) or 4)
    if d == 2: return OTP_EFFECT_FIRE
    if d == 6: return OTP_EFFECT_CONFETTI
    return None

def send_otp_inbox(owner_id, inbox_msg, inbox_kb):
    return send_message(owner_id, inbox_msg, reply_markup={"inline_keyboard": inbox_kb}, effect_id=current_otp_effect())

def build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=None):
    """🌟 Admin Panel থেকে সিলেক্ট করা OTP ডিজাইন (1/2/3/4) অনুযায়ী মেসেজ তৈরি করে"""
    _cdz = cd_active("inbox")
    if _cdz:
        try:
            _bal = float(get_user(owner_id).get("balance", 0.0))
            return render_body_text(cd_fill(_cdz.get("text", ""), cd_ctx(app_full_name, prem_app_html, iso, display_num, otp=otp, reward=reward, balance=_bal)))
        except Exception as _e:
            print(f"custom design error: {_e}", flush=True)
    design = int(bot_settings.get("otp_design", 4) or 4)
    flag_html, cname = _otp_flag_country(iso, display_num)
    svc = f"{prem_app_html}" if prem_app_html else ""
    new_balance = float(get_user(owner_id).get("balance", 0.0))
    rw = float(reward)

    if design == 1:
        txt = f"{flag_html} {iso} {svc} {display_num}"
    elif design == 2:
        money = f'<tg-emoji emoji-id="{OTP_D2_MONEY_EMOJI_ID}">🤲</tg-emoji>' if OTP_D2_MONEY_EMOJI_ID else "🤲"
        txt = f"{flag_html} {svc} {display_num} {money}৳{rw:.4f}"
    elif design == 3:
        txt = (f"{svc} <b>{app_full_name} Received.</b>\n"
               f"{flag_html} {cname}\n"
               f"📞 {display_num}\n"
               f"👥 Earned: +{rw:.4f} BDT\n"
               f"💰 Balance: {new_balance:.4f} BDT")
    elif design == 6:
        _num = re.sub(r"\D", "", str(display_num))
        txt = f"{flag_html} <b>NUMBER:</b> {_num}\n{svc} <b>OTP:</b> {otp or ''}"
    elif design == 5:
        pe2 = f'<tg-emoji emoji-id="6102878885274195238">💸</tg-emoji>'
        txt = f"{flag_html} <b>{app_full_name}</b> {display_num} {pe2}{pe2} {_fmt_bdt(rw)}৳"
    elif design == 7:
        # 🌟 DESIGN 7 — Logo Style: "🇲🇾 WhatsApp 231771114706" + নিচে [সার্ভিস-লোগো  ⧉ 284-277] কপি বাটন
        _plain = re.sub(r"\D", "", str(display_num))
        txt = f"{flag_html} <b>{app_full_name} {_plain}</b>"
    else:
        pad = "\u2800" * 7   # বাবল একটু চওড়া রাখে, যাতে নিচের বাটনের লেখা কেটে না যায়
        txt = "🔴 <b>New OTP Received</b>\n\n"
        txt += f"Service: {svc + ' ' if svc else ''}<b>{app_full_name}</b>{pad}\n"
        txt += f"Number: {display_num}{(' ' + flag_html) if flag_html else ''}\n"
        if otp:
            txt += f'OTP: {otp} <tg-emoji emoji-id="{OTP_SHIELD_EMOJI_ID}">✅</tg-emoji>\n'
        txt += f"Earn: <b>+{_fmt_bdt(rw)} BDT</b> 💰\n"
        txt += f"Balance: <b>{_fmt_bdt(new_balance)} BDT</b>"
    txt = re.sub(r"[ \t]{2,}", " ", txt).replace("\n ", "\n").strip(" ")
    return render_body_text(txt)

def build_otp_button_kb(otp, full_sms=None, reward=None, prem_app_html=None):
    """🌟 ডিজাইন অনুযায়ী কপি বাটন"""
    _cdz = cd_active("inbox")
    if _cdz and _cdz.get("buttons"):
        try:
            return cd_buttons(_cdz, cd_ctx(otp=otp, reward=reward, full_sms=full_sms, flag_html="", cname=""))
        except Exception as _e:
            print(f"custom design buttons error: {_e}", flush=True)
    design = int(bot_settings.get("otp_design", 4) or 4)
    logo_id = bot_settings.get("bot_logo_emoji_id")
    copy_otp = {"text": str(otp)}
    if design == 7:   # যে সার্ভিসের OTP এসেছে তার লোগো বাটনে OTP-র আগে বসে (লোগো সেট না থাকলে শুধু OTP)
        btn = {"text": str(otp), "copy_text": copy_otp}
        _m = re.search(r'emoji-id="(\d+)"', str(prem_app_html or ""))
        if _m: btn["icon_custom_emoji_id"] = _m.group(1)
        return [[btn]]
    if design == 1:
        btn = {"text": f"🔑 {otp}", "copy_text": copy_otp, "style": "success"}
        if OTP_D1_BTN_ICON_ID: btn["icon_custom_emoji_id"] = OTP_D1_BTN_ICON_ID
        else: btn["text"] = f"🛡 🔑 {otp}"
        return [[btn]]
    if design == 2:
        btn = {"text": f"{otp}", "copy_text": copy_otp}
        if OTP_D2_BTN_ICON_ID: btn["icon_custom_emoji_id"] = OTP_D2_BTN_ICON_ID
        else: btn["text"] = f"🔒 {otp}"
        return [[btn]]
    if design == 3:
        btn = {"text": f"{otp}", "copy_text": copy_otp, "style": "success"}
        if logo_id: btn["icon_custom_emoji_id"] = logo_id
        return [[btn]]
    if design == 6:
        rows6 = [[{"text": f"{otp}", "copy_text": copy_otp, "icon_custom_emoji_id": OTP_SHIELD_EMOJI_ID}]]
        if reward is not None:
            rows6.append([{"text": f"Added {_fmt_bdt(float(reward))} ৳", "callback_data": "ignore"}])
        return rows6
    if design == 5:
        b1 = {"text": f"{otp}", "copy_text": copy_otp, "style": "primary", "icon_custom_emoji_id": OTP_SHIELD_EMOJI_ID}
        row5 = [b1]
        if full_sms:
            row5.append({"text": "Full SMS", "copy_text": {"text": str(full_sms)[:256]}, "style": "primary"})
        return [row5]
    btn = {"text": f"{otp}", "copy_text": copy_otp, "style": "success"}
    if logo_id: btn["icon_custom_emoji_id"] = logo_id
    row = [btn]
    if full_sms:
        row.append({"text": "Full SMS", "copy_text": {"text": str(full_sms)[:256]}, "style": "primary"})
    return [row]

def otp_design_keyboard():
    cur = -1 if bot_settings.get("otp_custom_active") else int(bot_settings.get("otp_design", 4) or 4)
    rows = []
    for i in (1, 2, 3, 4, 5, 6, 7):
        mark = "✅ " if i == cur else ""
        rows.append([{"text": f"{mark}OTP DESIGN {i}", "callback_data": f"otpd_set_{i}", "style": "success" if i == cur else "primary"}])
    rows.append([{"text": "Custom Designs", "icon_custom_emoji_id": "5353032893096567467", "callback_data": "cdz_menu", "style": "success"}])
    rows.append([{"text": "Preview Current Design", "callback_data": "otpd_preview", "style": "primary"}])
    rows.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}])
    return {"inline_keyboard": rows}

def deliver_test_otp_card(admin_chat, target_id):
    """🧪 Test: সিলেক্ট করা OTP ডিজাইনে আসল ইউজার-কার্ড বানিয়ে target চ্যাটে পাঠায় (ব্যালেন্সে টাকা যোগ হয় না)"""
    td = temp_data.get(admin_chat, {})
    srv, num, otp = td.get("service", "Telegram"), td.get("number", ""), td.get("otp", "")
    if not (num and otp):
        return False, "test data missing"
    digits = re.sub(r"\D", "", num)
    display_num = "+" + digits
    char, iso = get_flag_and_code(digits)
    app_full_name, prem_app_html = get_service_info_html(srv)
    reward = float(bot_settings.get("otp_reward", 0.0) or 0.0)
    card = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, target_id, otp=otp)
    if target_id != admin_chat:
        card += "\n\n🧪 <i>Test message</i>"
    kb = {"inline_keyboard": build_otp_button_kb(otp, f"{srv} code {otp}", reward=reward, prem_app_html=prem_app_html)}
    res = send_message(target_id, card, reply_markup=kb, effect_id=current_otp_effect())
    if isinstance(res, dict) and not res.get("ok", True):
        return False, res.get("description", "send failed")
    return True, ""

# ==========================================
# Referral OTP Bonus
# ==========================================
_ref_lock = threading.Lock()

_ref_earn_ready = False

def add_ref_earning(uid, amount):
    global _ref_earn_ready
    conn = get_db_conn()
    with _db_write_lock:
        if not _ref_earn_ready:
            conn.execute("CREATE TABLE IF NOT EXISTS ref_earn (user_id TEXT PRIMARY KEY, total REAL DEFAULT 0)")
            _ref_earn_ready = True
        conn.execute("INSERT OR IGNORE INTO ref_earn (user_id, total) VALUES (?, 0)", (str(uid),))
        conn.execute("UPDATE ref_earn SET total = total + ? WHERE user_id=?", (float(amount), str(uid)))
        conn.commit()

def get_ref_earning(uid):
    global _ref_earn_ready
    conn = get_db_conn()
    try:
        with _db_write_lock:
            if not _ref_earn_ready:
                conn.execute("CREATE TABLE IF NOT EXISTS ref_earn (user_id TEXT PRIMARY KEY, total REAL DEFAULT 0)")
                conn.commit()
                _ref_earn_ready = True
        r = conn.execute("SELECT total FROM ref_earn WHERE user_id=?", (str(uid),)).fetchone()
        return float(r[0]) if r else 0.0
    except Exception:
        return 0.0

def pay_referral_bonus(user_id):
    """রেফার করা ইউজার একটা OTP পেলে রেফারার REF_OTP_BONUS পাবে (সর্বোচ্চ REF_OTP_BONUS_LIMIT টা OTP পর্যন্ত)"""
    uid = str(user_id)
    conn = get_db_conn()
    row = conn.execute("SELECT referred_by FROM users WHERE user_id=?", (uid,)).fetchone()
    if not row or not row["referred_by"]:
        return
    inviter = str(row["referred_by"])
    if inviter == uid:
        return
    limit = int(bot_settings.get("ref_otp_limit", REF_OTP_BONUS_LIMIT))
    bonus = float(bot_settings.get("ref_otp_bonus", REF_OTP_BONUS))
    with _ref_lock:
        r2 = conn.execute("SELECT COALESCE(ref_bonus_count,0) AS c FROM users WHERE user_id=?", (uid,)).fetchone()
        cnt = int(r2["c"]) if r2 else 0
        if cnt >= limit:
            return
        with _db_write_lock:
            conn.execute("UPDATE users SET ref_bonus_count = COALESCE(ref_bonus_count,0) + 1 WHERE user_id=?", (uid,))
            conn.commit()
        progress = cnt + 1
    get_user(inviter)
    update_balance(inviter, bonus)
    try: add_ref_earning(inviter, bonus)
    except Exception: pass
    msg = (f"🎁 <b>Referral Bonus!</b>\n"
           f"-------------------\n"
           f"💰 <b>+{bonus:g} BDT per OTP</b>\n"
           f"👑 Progress: <b>{progress}/{limit} OTPs</b>\n"
           f"-------------------\n"
           f"👤 From: <code>{uid}</code>")
    try:
        send_message(inviter, render_body_text(msg))
    except Exception:
        pass

# ==========================================
# 🌟 Admin: User Stats (balance / OTP / number generate / আজকের রিপোর্ট)
# ==========================================
def _day_start():
    n = datetime.now()
    return datetime(n.year, n.month, n.day).timestamp()

def _ust_name(name):
    name = (name or "").strip()
    return html.escape(name[:18]) if name else "-"

def ust_withdraw_view():
    conn = get_db_conn()
    rows = {r["status"]: r for r in conn.execute("SELECT status, COUNT(*) AS c, COALESCE(SUM(amount),0) AS s, COUNT(DISTINCT user_id) AS u FROM withdrawals GROUP BY status").fetchall()}
    def g(st):
        r = rows.get(st)
        return (int(r["c"]), float(r["s"]), int(r["u"])) if r else (0, 0.0, 0)
    p, a, rj = g("pending"), g("approved"), g("rejected")
    tot_users = conn.execute("SELECT COUNT(DISTINCT user_id) FROM withdrawals").fetchone()[0]
    tot_req = p[0] + a[0] + rj[0]
    day_iso = datetime.utcfromtimestamp(_day_start()).isoformat()
    t = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(CASE WHEN status='approved' THEN amount ELSE 0 END),0) AS paid FROM withdrawals WHERE timestamp>=?", (day_iso,)).fetchone()
    txt = ("💳 <b>WITHDRAW STATS</b>\n➖➖➖➖➖➖➖➖\n"
           f"👥 Users who requested: <b>{tot_users}</b>\n"
           f"📨 Total requests: <b>{tot_req}</b>\n"
           "➖➖➖➖➖➖➖➖\n"
           f"⏳ Pending: <b>{p[0]}</b> ({p[1]:.2f} ৳)\n"
           f"✅ Paid successfully: <b>{a[0]}</b> ({a[1]:.2f} ৳) — {a[2]} users\n"
           f"❌ Rejected: <b>{rj[0]}</b> ({rj[1]:.2f} ৳)\n"
           "➖➖➖➖➖➖➖➖\n"
           f"📅 Today: <b>{t['c']}</b> requests, <b>{float(t['paid']):.2f} ৳</b> paid")
    kb = {"inline_keyboard": [
        [{"text": "Refresh", "callback_data": "ust_wd", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "ust_main", "style": "danger"}]]}
    return render_body_text(txt), kb

def ust_main_view():
    conn = get_db_conn(); ds = _day_start()
    o = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(reward),0) AS s, COUNT(DISTINCT user_id) AS u FROM otp_log WHERE ts>=?", (ds,)).fetchone()
    g = conn.execute("SELECT COUNT(*) AS c, COUNT(DISTINCT user_id) AS u FROM gen_log WHERE ts>=?", (ds,)).fetchone()
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_bal = conn.execute("SELECT COALESCE(SUM(balance),0) FROM users").fetchone()[0]
    txt = ("📊 <b>USER STATS</b>\n➖➖➖➖➖➖➖➖\n"
           f"👥 Total Users: <b>{total_users}</b>\n"
           f"💰 Total Users Balance: <b>{float(total_bal):.2f} ৳</b>\n"
           "➖➖➖➖➖➖➖➖\n"
           f"📅 <b>TODAY ({datetime.now().strftime('%d %b')})</b>\n"
           f"🙋 Active users (OTP): <b>{o['u']}</b>\n"
           f"📨 OTPs received: <b>{o['c']}</b>\n"
           f"💵 Earned today: <b>{float(o['s']):.2f} ৳</b>\n"
           f"📱 Numbers generated: <b>{g['c']}</b> (by {g['u']} users)")
    kb = {"inline_keyboard": [
        [{"text": "Today Report", "callback_data": "ust_today_0", "style": "success"},
         {"text": "All Users", "callback_data": "ust_all_b_0", "style": "primary"}],
        [{"text": "Find User", "callback_data": "ust_find", "style": "primary"},
         {"text": "Withdraw Stats", "callback_data": "ust_wd", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]]}
    return render_body_text(txt), kb

def ust_today_view(page):
    conn = get_db_conn(); ds = _day_start(); per = 10
    base = ("SELECT * FROM (SELECT u.user_id AS uid, u.display_name AS name, u.balance AS bal, "
            "(SELECT COUNT(*) FROM otp_log o WHERE o.user_id=u.user_id AND o.ts>=?) AS otps, "
            "(SELECT COALESCE(SUM(o.reward),0) FROM otp_log o WHERE o.user_id=u.user_id AND o.ts>=?) AS earn, "
            "(SELECT COUNT(*) FROM gen_log g WHERE g.user_id=u.user_id AND g.ts>=?) AS nums FROM users u) WHERE otps>0 OR nums>0")
    total = conn.execute(f"SELECT COUNT(*) FROM ({base})", (ds, ds, ds)).fetchone()[0]
    pages = max(1, -(-total // per)); page = max(0, min(page, pages - 1))
    rows = conn.execute(base + " ORDER BY otps DESC, nums DESC LIMIT ? OFFSET ?", (ds, ds, ds, per, page * per)).fetchall()
    txt = f"📅 <b>TODAY REPORT</b> — {datetime.now().strftime('%d %b %Y')}\n➖➖➖➖➖➖➖➖\n"
    if not rows: txt += "No activity today yet.\n"
    for i, r in enumerate(rows):
        txt += (f"<b>{page * per + i + 1}.</b> <code>{r['uid']}</code> {_ust_name(r['name'])}\n"
                f"   📨 {r['otps']} OTP | 💵 {float(r['earn']):.2f} ৳ | 📱 {r['nums']} nums\n")
    txt += f"\n📄 Page {page + 1}/{pages}"
    nav = []
    if page > 0: nav.append({"text": "◀ Prev", "callback_data": f"ust_today_{page - 1}", "style": "primary"})
    if page < pages - 1: nav.append({"text": "Next ▶", "callback_data": f"ust_today_{page + 1}", "style": "primary"})
    kb = [nav] if nav else []
    kb.append([{"text": "Refresh", "callback_data": f"ust_today_{page}", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "ust_main", "style": "danger"}])
    return render_body_text(txt), {"inline_keyboard": kb}

def ust_all_view(sort, page):
    conn = get_db_conn(); per = 10
    order = "total_otps DESC, balance DESC" if sort == "o" else "balance DESC, total_otps DESC"
    total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    pages = max(1, -(-total // per)); page = max(0, min(page, pages - 1))
    rows = conn.execute(
        "SELECT user_id AS uid, display_name AS name, balance AS bal, total_otps AS otps, "
        "(SELECT COUNT(*) FROM gen_log g WHERE g.user_id=users.user_id) AS nums "
        f"FROM users ORDER BY {order} LIMIT ? OFFSET ?", (per, page * per)).fetchall()
    txt = f"👥 <b>ALL USERS</b> (sorted by {'OTPs' if sort == 'o' else 'balance'})\n➖➖➖➖➖➖➖➖\n"
    for i, r in enumerate(rows):
        txt += (f"<b>{page * per + i + 1}.</b> <code>{r['uid']}</code> {_ust_name(r['name'])}\n"
                f"   💰 {float(r['bal'] or 0):.2f} ৳ | 📨 {int(r['otps'] or 0)} OTP | 📱 {r['nums']} nums\n")
    txt += f"\n📄 Page {page + 1}/{pages} • {total} users"
    nav = []
    if page > 0: nav.append({"text": "◀ Prev", "callback_data": f"ust_all_{sort}_{page - 1}", "style": "primary"})
    if page < pages - 1: nav.append({"text": "Next ▶", "callback_data": f"ust_all_{sort}_{page + 1}", "style": "primary"})
    other = "o" if sort == "b" else "b"
    kb = [nav] if nav else []
    kb.append([{"text": "Sort: " + ("Balance" if sort == "o" else "OTPs"), "callback_data": f"ust_all_{other}_0", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "ust_main", "style": "danger"}])
    return render_body_text(txt), {"inline_keyboard": kb}

def ust_user_detail(uid):
    conn = get_db_conn(); ds = _day_start(); uid = str(uid)
    u = conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
    if not u: return None
    t_o = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(reward),0) AS s FROM otp_log WHERE user_id=? AND ts>=?", (uid, ds)).fetchone()
    t_g = conn.execute("SELECT COUNT(*) FROM gen_log WHERE user_id=? AND ts>=?", (uid, ds)).fetchone()[0]
    a_g = conn.execute("SELECT COUNT(*) FROM gen_log WHERE user_id=?", (uid,)).fetchone()[0]
    txt = (f"👤 <b>USER DETAILS</b>\n➖➖➖➖➖➖➖➖\n"
           f"🆔 <code>{uid}</code> {_ust_name(u['display_name'])}\n"
           f"💰 Balance: <b>{float(u['balance'] or 0):.2f} ৳</b>\n"
           f"👥 Referrals: <b>{int(u['total_refers'] or 0)}</b>\n"
           f"🚫 Banned: <b>{'Yes' if u['banned'] else 'No'}</b>\n"
           "➖➖➖➖➖➖➖➖\n"
           f"📨 Total OTPs: <b>{int(u['total_otps'] or 0)}</b>\n"
           f"📱 Numbers generated (total): <b>{a_g}</b>\n"
           f"🎯 Success rate: <b>{um_success_stats(uid)[2]:.1f}%</b>\n"
           "➖➖➖➖➖➖➖➖\n"
           f"📅 <b>Today</b>\n"
           f"📨 OTPs: <b>{t_o['c']}</b>  💵 Earned: <b>{float(t_o['s']):.2f} ৳</b>\n"
           f"📱 Numbers generated: <b>{t_g}</b>")
    return render_body_text(txt)

# ==========================================
# Leaderboard
# ==========================================
_name_cache = {}

def _remember_name(frm):
    """ইউজারের নাম + @username সেভ করে রাখে (leaderboard মাস্ক + User Control-এ username দিয়ে খোঁজার জন্য)"""
    if not frm: return
    if _sa_active(): return
    uid = str(frm.get("id", ""))
    if not uid: return
    uname = (frm.get("username") or "").strip()
    name = " ".join([x for x in [frm.get("first_name"), frm.get("last_name")] if x]).strip() or uname
    sig = f"{name}|{uname}"
    if not name or _name_cache.get(uid) == sig: return
    _name_cache[uid] = sig
    try:
        get_user(uid)
        conn = get_db_conn()
        with _db_write_lock:
            conn.execute("UPDATE users SET display_name=?, tg_username=? WHERE user_id=?", (name, uname or None, uid))
            conn.commit()
    except Exception:
        pass

def _mask_lb_name(name):
    name = (name or "").strip()
    if not name:
        return "User••••"
    first = html.escape(name[0])
    last = html.escape(name[-1]) if len(name) > 1 else ""
    return f"{first}••••{last}"

def _lb_period_start():
    conn = get_db_conn()
    now = time.time()
    span = LB_PERIOD_DAYS * 86400
    row = conn.execute("SELECT value FROM lb_meta WHERE key='period_start'").fetchone()
    start = float(row["value"]) if row else None
    if start is None or now - start >= span:
        start = now if start is None else start + ((now - start) // span) * span
        with _db_write_lock:
            conn.execute("INSERT OR REPLACE INTO lb_meta (key, value) VALUES ('period_start', ?)", (str(start),))
            conn.commit()
    return start

def log_otp_for_leaderboard(user_id, reward, num=None):
    _lb_period_start()
    conn = get_db_conn()
    with _db_write_lock:
        conn.execute("INSERT INTO otp_log (user_id, reward, ts, num) VALUES (?, ?, ?, ?)", (str(user_id), float(reward or 0), time.time(), _clean_digits(num)))
        conn.commit()

# 🌟 Leaderboard Premium Emoji IDs
LB_PE = {
    "trophy": "6194737030165959506", "tick": "6118197242617668101", "crown": "6118664474929929950",
    "gold": "6269400956387987689", "top": "6206090539989734881", "hand": "5253526785840146919",
    "money": "6190336264940559752", "silver": "5447203607294265305", "bronze": "5453902265922376865",
    "medal": "5332547853304734597", "arrow": "6267119710278522544", "flower": "6156923364997862692",
    "chart": "6068960978781869518",
}
LB_CHAR = {"trophy": "🏆", "tick": "✔️", "crown": "👑", "gold": "🥇", "top": "🔝", "hand": "🤜",
           "money": "💰", "silver": "🥈", "bronze": "🥉", "medal": "🎖", "arrow": "➡️",
           "flower": "🌸", "chart": "📈"}

def _lbe(key):
    return f'<tg-emoji emoji-id="{LB_PE[key]}">{LB_CHAR[key]}</tg-emoji>'

def _lb_plain(text):
    """Premium emoji reject হলে fallback: tg-emoji ট্যাগ সরিয়ে normal emoji রাখে"""
    return re.sub(r'<tg-emoji emoji-id="\d+">(.*?)</tg-emoji>', r'\1', text)

def lb_safe_edit(chat_id, msg_id, txt, kb):
    res = edit_message(chat_id, msg_id, txt, reply_markup=kb)
    if res.get("ok"): return
    desc = str(res.get("description", ""))
    if "not modified" in desc: return
    # Premium emoji/অন্য কারণে fail করলে normal emoji দিয়ে আবার চেষ্টা
    edit_message(chat_id, msg_id, _lb_plain(txt), reply_markup=kb)

LB_PERIODS = {"today": "TODAY", "weekly": "WEEKLY", "life": "LIFETIME"}

def _lb_range_start(period):
    if period == "today":
        return datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    if period == "weekly":
        return time.time() - 7 * 86400
    return 0.0

def _lb_buttons(period, rank_view=False):
    rows = [
        [{"text": "Today", "icon_custom_emoji_id": "6116416836939557001", "callback_data": "ulb_top_today", "style": "success"},
         {"text": "Weekly", "icon_custom_emoji_id": "6118150002272379751", "callback_data": "ulb_top_weekly", "style": "primary"}],
        [{"text": "Lifetime", "icon_custom_emoji_id": "5332547853304734597", "callback_data": "ulb_top_life", "style": "danger"},
         {"text": "Find My Rank", "icon_custom_emoji_id": "6118664474929929950", "callback_data": f"ulb_rank_{period}", "style": "primary"}],
    ]
    if rank_view:
        rows.append([{"text": "Back", "icon_custom_emoji_id": "6116044428915253331", "callback_data": f"ulb_top_{period}", "style": "danger"}])
    else:
        rows.append([{"text": "Back", "icon_custom_emoji_id": "6116044428915253331", "callback_data": "close_msg", "style": "danger"}])
    return {"inline_keyboard": rows}

def build_leaderboard_top(period="today"):
    if period not in LB_PERIODS: period = "today"
    _lb_period_start()
    start = _lb_range_start(period)
    conn = get_db_conn()
    rows = conn.execute(
        "SELECT o.user_id AS uid, COUNT(*) AS c, COALESCE(SUM(o.reward),0) AS s, u.display_name AS name "
        "FROM otp_log o LEFT JOIN users u ON u.user_id=o.user_id "
        "WHERE o.ts>=? GROUP BY o.user_id ORDER BY c DESC, s DESC LIMIT 10", (start,)).fetchall()
    medals = ["gold", "silver", "bronze"]
    _ok = '<tg-emoji emoji-id="5352694861990501856">✅</tg-emoji>'
    txt = (f"{_lbe('trophy')} {_ok} <b>TOP 10 USERS LEADERBOARD</b> {_ok}\n"
           f"{_lbe('crown')} ━━━━━━ <b>{LB_PERIODS[period]}</b> ━━━━━━ {_lbe('crown')}\n\n")
    if not rows:
        txt += "No OTPs received yet in this period.\nBe the first one! 🚀\n\n"
    for i, r in enumerate(rows):
        medal = _lbe(medals[i] if i < 3 else "medal")
        txt += (f"{medal} <b>{_mask_lb_name(r['name'])}</b> {_lbe('hand')}\n"
                f"{_lbe('arrow')} {r['c']} OTPs | {r['s']:.2f} TK {_lbe('money')}\n\n")
    return render_body_text(txt.rstrip()), _lb_buttons(period)

def build_leaderboard_me(user_id, period="today"):
    if period not in LB_PERIODS: period = "today"
    uid = str(user_id)
    _lb_period_start()
    start = _lb_range_start(period)
    conn = get_db_conn()
    r = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(reward),0) AS s FROM otp_log WHERE user_id=? AND ts>=?", (uid, start)).fetchone()
    c, s = int(r["c"]), float(r["s"])
    if c > 0:
        ahead = conn.execute(
            "SELECT COUNT(*) FROM (SELECT user_id, COUNT(*) AS c2, SUM(reward) AS s2 FROM otp_log WHERE ts>=? "
            "GROUP BY user_id HAVING c2>? OR (c2=? AND s2>?))", (start, c, c, s)).fetchone()[0]
        rank = ahead + 1
    else:
        rank = conn.execute("SELECT COUNT(DISTINCT user_id) FROM otp_log WHERE ts>=?", (start,)).fetchone()[0] + 1
    txt = (f"{_lbe('crown')} <b>Your Leaderboard Stats</b> ({LB_PERIODS[period]})\n\n"
           f"{_lbe('top')} <b>Rank</b> {_lbe('arrow')} <i>#{rank}</i>\n"
           f"{_lbe('chart')} <b>Total OTPs</b> {_lbe('arrow')} <i>{c}</i>\n"
           f"{_lbe('money')} <b>Earnings</b> {_lbe('arrow')} <i>{s:.2f} TK</i>")
    if c == 0:
        txt += f"\n\n{_lbe('flower')} <b>You haven't received any OTPs yet in this period</b>"
    return render_body_text(txt), _lb_buttons(period, rank_view=True)

def pay_join_referral(user_id):
    """🌟 Join রেফার রিওয়ার্ড দেয়। 'ref_need_otp' অন থাকলে যাকে রেফার করা হয়েছে সে অন্তত ১টা OTP না পাওয়া পর্যন্ত রেফারার রিওয়ার্ড পাবে না"""
    uid = str(user_id)
    conn = get_db_conn()
    row = conn.execute("SELECT referred_by, ref_paid, total_otps FROM users WHERE user_id=?", (uid,)).fetchone()
    if not row or not row["referred_by"] or row["ref_paid"]:
        return False
    if bot_settings.get("ref_need_otp", True) and int(row["total_otps"] or 0) < 1:
        return False
    inviter = str(row["referred_by"])
    with _db_write_lock:
        conn.execute("UPDATE users SET ref_paid=1 WHERE user_id=?", (uid,))
        conn.commit()
    if uid in user_cache: user_cache[uid]["ref_paid"] = True
    reward = bot_settings.get("refer_reward", 0.2)
    get_user(inviter)
    update_balance(inviter, reward)
    try: add_ref_earning(inviter, reward)
    except Exception: pass
    increment_total_refers(inviter)
    ref_msg = (
        f"{PEM['gift']} <b>New Referral !</b>\n"
        f"------------------\n"
        f"🔥 <b>You Received {reward} TK</b>\n"
        f"------------------\n"
        f"{PEM['user']} <b>From User ID:</b> <code>{uid}</code>"
    )
    send_message(inviter, render_body_text(ref_msg))
    return True

def add_referral(inviter_id, new_user_id):
    conn = get_db_conn()
    row = conn.execute("SELECT 1 FROM users WHERE user_id=?", (str(new_user_id),)).fetchone()
    if not row:
        get_user(new_user_id) 
        reward = bot_settings.get("refer_reward", 0.2)
        update_balance(inviter_id, reward)
        increment_total_refers(inviter_id)

        # আপনার দেওয়া নতুন ডিজাইন
        ref_msg = (
            f"{PEM['gift']} <b>New Referral !</b>\n"
            f"------------------\n"
            f"🔥 <b>You Received {reward} TK</b>\n"
            f"------------------\n"
            f"{PEM['user']} <b>From User ID:</b> <code>{new_user_id}</code>"
        )
        send_message(inviter_id, render_body_text(ref_msg))


# ==========================================
# Subscription System Helpers
# ==========================================
def get_subscription_expiry(user_id):
    u = get_user(user_id)
    exp = u.get("subscription_expiry")
    if not exp: return None
    try:
        return datetime.fromisoformat(exp)
    except Exception:
        return None

def is_subscribed(user_id):
    exp = get_subscription_expiry(user_id)
    if not exp: return False
    return datetime.utcnow() < exp

def is_sub_locked(user_id):
    # 🌟 সাবস্ক্রিপশন সিস্টেম অন থাকলে এবং ইউজার এডমিন/সাবস্ক্রাইবড না হলে ব্লক করবে
    if not bot_settings.get("sub_on"): return False
    if is_admin(user_id): return False
    if is_subscribed(user_id): return False
    return True

def set_subscription_expiry(user_id, days):
    user_id = str(user_id)
    current = get_subscription_expiry(user_id)
    now = datetime.utcnow()
    base = current if (current and current > now) else now
    new_expiry = base + timedelta(days=days)
    conn = get_db_conn()
    get_user(user_id)
    conn.execute("UPDATE users SET subscription_expiry=? WHERE user_id=?", (new_expiry.isoformat(), user_id))
    conn.commit()
    if user_id in user_cache:
        user_cache[user_id]["subscription_expiry"] = new_expiry.isoformat()
    return new_expiry

def build_sub_menu(user_id, locked=False):
    exp = get_subscription_expiry(user_id)
    now = datetime.utcnow()
    is_active = exp and exp > now
    if is_active:
        status_txt = f"{PEM['ok']} <b>Active</b>\n📅 <b>Expires:</b> {exp.strftime('%Y-%m-%d %H:%M')} UTC"
    else:
        status_txt = f"{PEM['no']} <b>Not Subscribed</b>"

    lock_txt = f"{PEM['lock']} <b>You need an active subscription to use this feature!</b>\n\n" if locked else ""
    plans = bot_settings.get("sub_plans", [])
    txt = f"{PEM['money']} <b>SUBSCRIPTION</b>\n━━━━━━━━━━━━━━━\n{lock_txt}{status_txt}\n━━━━━━━━━━━━━━━\n"

    kb = []
    if is_active:
        # 🌟 ইতিমধ্যে অ্যাক্টিভ সাবস্ক্রিপশন থাকলে, মেয়াদ শেষ না হওয়া পর্যন্ত নতুন করে কেনা যাবে না
        txt += "✅ You already have an active subscription. You can buy a new plan once it expires."
    else:
        txt += "📌 Select a plan below to activate:" if plans else "⚠️ No plans available right now. Please contact support."
        for idx, p in enumerate(plans):
            kb.append([{"text": f"{p['days']} Days — {p['price']} ৳", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"sub_buy_{idx}", "style": "success"}])
    kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
    return render_body_text(txt), {"inline_keyboard": kb}

# ==========================================
# UI Keyboards & Menu Builders
# ==========================================
def get_cancel_kb():
    return {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]}

ISO_COUNTRY_NAMES = {
 "AC":"Ascension Island","AD":"Andorra","AE":"United Arab Emirates","AF":"Afghanistan","AG":"Antigua and Barbuda","AI":"Anguilla","AL":"Albania","AM":"Armenia","AO":"Angola","AR":"Argentina","AS":"American Samoa","AT":"Austria","AU":"Australia","AW":"Aruba","AZ":"Azerbaijan",
 "BA":"Bosnia and Herzegovina","BB":"Barbados","BD":"Bangladesh","BE":"Belgium","BF":"Burkina Faso","BG":"Bulgaria","BH":"Bahrain","BI":"Burundi","BJ":"Benin","BM":"Bermuda","BN":"Brunei","BO":"Bolivia","BR":"Brazil","BS":"Bahamas","BT":"Bhutan","BW":"Botswana","BY":"Belarus","BZ":"Belize",
 "CD":"DR Congo","CF":"Central African Republic","CG":"Congo","CH":"Switzerland","CI":"Ivory Coast","CK":"Cook Islands","CL":"Chile","CM":"Cameroon","CN":"China","CO":"Colombia","CR":"Costa Rica","CU":"Cuba","CV":"Cape Verde","CW":"Curacao","CY":"Cyprus","CZ":"Czechia",
 "DE":"Germany","DJ":"Djibouti","DK":"Denmark","DM":"Dominica","DO":"Dominican Republic","DZ":"Algeria","EC":"Ecuador","EE":"Estonia","EG":"Egypt","ER":"Eritrea","ES":"Spain","ET":"Ethiopia",
 "FI":"Finland","FJ":"Fiji","FK":"Falkland Islands","FM":"Micronesia","FO":"Faroe Islands","FR":"France","GA":"Gabon","GB":"United Kingdom","GD":"Grenada","GE":"Georgia","GF":"French Guiana","GH":"Ghana","GI":"Gibraltar","GL":"Greenland","GM":"Gambia","GN":"Guinea","GP":"Guadeloupe","GQ":"Equatorial Guinea","GR":"Greece","GT":"Guatemala","GU":"Guam","GW":"Guinea-Bissau","GY":"Guyana",
 "HK":"Hong Kong","HN":"Honduras","HR":"Croatia","HT":"Haiti","HU":"Hungary","ID":"Indonesia","IE":"Ireland","IL":"Israel","IN":"India","IO":"British Indian Ocean Territory","IQ":"Iraq","IR":"Iran","IS":"Iceland","IT":"Italy",
 "JM":"Jamaica","JO":"Jordan","JP":"Japan","KE":"Kenya","KG":"Kyrgyzstan","KH":"Cambodia","KI":"Kiribati","KM":"Comoros","KN":"Saint Kitts and Nevis","KP":"North Korea","KR":"South Korea","KW":"Kuwait","KY":"Cayman Islands","KZ":"Kazakhstan",
 "LA":"Laos","LB":"Lebanon","LC":"Saint Lucia","LI":"Liechtenstein","LK":"Sri Lanka","LR":"Liberia","LS":"Lesotho","LT":"Lithuania","LU":"Luxembourg","LV":"Latvia","LY":"Libya",
 "MA":"Morocco","MC":"Monaco","MD":"Moldova","ME":"Montenegro","MG":"Madagascar","MH":"Marshall Islands","MK":"North Macedonia","ML":"Mali","MM":"Myanmar","MN":"Mongolia","MO":"Macau","MP":"Northern Mariana Islands","MQ":"Martinique","MR":"Mauritania","MS":"Montserrat","MT":"Malta","MU":"Mauritius","MV":"Maldives","MW":"Malawi","MX":"Mexico","MY":"Malaysia","MZ":"Mozambique",
 "NA":"Namibia","NC":"New Caledonia","NE":"Niger","NF":"Norfolk Island","NG":"Nigeria","NI":"Nicaragua","NL":"Netherlands","NO":"Norway","NP":"Nepal","NR":"Nauru","NU":"Niue","NZ":"New Zealand","OM":"Oman",
 "PA":"Panama","PE":"Peru","PF":"French Polynesia","PG":"Papua New Guinea","PH":"Philippines","PK":"Pakistan","PL":"Poland","PM":"Saint Pierre and Miquelon","PR":"Puerto Rico","PS":"Palestine","PT":"Portugal","PW":"Palau","PY":"Paraguay","QA":"Qatar",
 "RE":"Reunion","RO":"Romania","RS":"Serbia","RU":"Russia","RW":"Rwanda","SA":"Saudi Arabia","SB":"Solomon Islands","SC":"Seychelles","SD":"Sudan","SE":"Sweden","SG":"Singapore","SH":"Saint Helena","SI":"Slovenia","SK":"Slovakia","SL":"Sierra Leone","SM":"San Marino","SN":"Senegal","SO":"Somalia","SR":"Suriname","SS":"South Sudan","ST":"Sao Tome and Principe","SV":"El Salvador","SX":"Sint Maarten","SY":"Syria","SZ":"Eswatini",
 "TC":"Turks and Caicos","TD":"Chad","TG":"Togo","TH":"Thailand","TJ":"Tajikistan","TK":"Tokelau","TL":"Timor-Leste","TM":"Turkmenistan","TN":"Tunisia","TO":"Tonga","TR":"Turkey","TT":"Trinidad and Tobago","TV":"Tuvalu","TW":"Taiwan","TZ":"Tanzania",
 "UA":"Ukraine","UG":"Uganda","US":"United States","UY":"Uruguay","UZ":"Uzbekistan","VA":"Vatican City","VC":"Saint Vincent and the Grenadines","VE":"Venezuela","VG":"British Virgin Islands","VI":"US Virgin Islands","VN":"Vietnam","VU":"Vanuatu","WF":"Wallis and Futuna","WS":"Samoa","XK":"Kosovo","YE":"Yemen","ZA":"South Africa","ZM":"Zambia","ZW":"Zimbabwe",
}

def detect_batch_country(nums):
    """নাম্বারের কান্ট্রি কোড দেখে দেশের নাম বের করে (সবচেয়ে বেশি যে দেশের নাম্বার, সেটা)"""
    cnt = Counter()
    for n in nums:
        _, iso = get_flag_and_code(str(n).strip())
        if iso and iso != "XX": cnt[iso] += 1
    if not cnt: return None
    iso = cnt.most_common(1)[0][0]
    name = None
    for _c, fd in bot_settings.get("premium_flags", {}).items():
        if fd.get("iso") == iso and fd.get("name"):
            name = fd["name"]; break
    return str(name or ISO_COUNTRY_NAMES.get(iso, iso)).upper()

# ==========================================
# 🌟 Ws Checker (ফ্রি, লাইফটাইম) — প্রতিটা ইউজার নিজের WhatsApp লিংক করে নিজের সেশন দিয়ে নম্বর চেক করে
# কোনো পেইড API / বাইরের সার্ভিস লাগে না। ./ws_sidecar (Node.js + Baileys) লোকালহোস্টে চলে, main.py সেটাকে কল করে।
# Admin Panel > System > "Ws Checker: ON/OFF" দিয়ে বাটনটা পুরোপুরি লুকানো/দেখানো যায়।
# ==========================================
_WS_DATA = os.path.abspath(DATA_DIR)   # রিলেটিভ পাথে সাবপ্রসেস ফেল করত, তাই সব absolute
WS_SIDECAR_DIR = os.path.join(_WS_DATA, "ws_sidecar")   # server.js/package.json এখান থেকেই বট নিজে লিখে নেয়
WS_SIDECAR_PORT = int(os.environ.get("WS_SIDECAR_PORT") or 8765)
WS_SECRET = os.environ.get("WS_SIDECAR_SECRET") or uuid.uuid4().hex
WS_SIDECAR_URL = f"http://127.0.0.1:{WS_SIDECAR_PORT}"
WS_SERVER_JS = r''''use strict';
/*
 * WS Checker sidecar
 * - প্রতিটা Telegram ইউজারের জন্য আলাদা WhatsApp session (pairing code দিয়ে লিংক)
 * - নম্বর check = ইউজারের নিজের WhatsApp session দিয়ে onWhatsApp()
 * - কোনো পেইড API / তৃতীয় পক্ষের সার্ভিস লাগে না; শুধু 127.0.0.1 এ শোনে, main.py এখান থেকে কল করে
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const pino = require('pino');

// Baileys ভার্সন অনুযায়ী CommonJS বা ESM — দুটোই dynamic import() দিয়ে লোড হয়
let makeWASocket, useMultiFileAuthState, DisconnectReason, fetchLatestBaileysVersion, Browsers;
async function loadBaileys() {
  const mod = await import('@whiskeysockets/baileys');
  const root = typeof mod.default === 'function' ? mod : (mod.default && typeof mod.default === 'object' ? mod.default : mod);
  const pick = (k) => (mod[k] !== undefined ? mod[k] : root[k]);
  makeWASocket = typeof mod.default === 'function' ? mod.default : (root.default || root.makeWASocket || pick('makeWASocket'));
  useMultiFileAuthState = pick('useMultiFileAuthState');
  DisconnectReason = pick('DisconnectReason');
  fetchLatestBaileysVersion = pick('fetchLatestBaileysVersion');
  Browsers = pick('Browsers');
  if (typeof makeWASocket !== 'function' || !useMultiFileAuthState || !DisconnectReason) {
    throw new Error('Baileys load failed: exports missing');
  }
}

const PORT = parseInt(process.env.WS_SIDECAR_PORT || '8765', 10);
const SECRET = process.env.WS_SIDECAR_SECRET || '';
const SESS_DIR = process.env.WS_SESSIONS_DIR || path.join(__dirname, 'sessions');
const MAX_SESSIONS = parseInt(process.env.WS_MAX_SESSIONS || '100', 10);
const CHUNK = parseInt(process.env.WS_CHECK_CHUNK || '20', 10);
const PAIR_TIMEOUT_MS = 3 * 60 * 1000;

if (!SECRET) { console.error('[ws] WS_SIDECAR_SECRET missing, exiting'); process.exit(1); }
fs.mkdirSync(SESS_DIR, { recursive: true });

const logger = pino({ level: 'silent' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sessions = new Map(); // uid -> entry

const cleanUid = (u) => String(u || '').replace(/\D/g, '');
const dirOf = (uid) => path.join(SESS_DIR, uid);

function newEntry() {
  return { sock: null, status: 'connecting', phone: null, code: null, retries: 0, stopped: false, pairTimer: null, checking: false };
}

async function startSocket(uid) {
  let entry = sessions.get(uid);
  if (!entry) { entry = newEntry(); sessions.set(uid, entry); }
  entry.stopped = false;

  const { state, saveCreds } = await useMultiFileAuthState(dirOf(uid));
  let version;
  try { ({ version } = await fetchLatestBaileysVersion()); } catch (_) { /* default version */ }

  const sock = makeWASocket({
    version,
    auth: state,
    logger,
    printQRInTerminal: false,
    browser: Browsers.ubuntu('Chrome'),
    markOnlineOnConnect: false,
    syncFullHistory: false,
    generateHighQualityLinkPreview: false,
  });
  entry.sock = sock;
  sock.ev.on('creds.update', saveCreds);

  sock.ev.on('connection.update', async (u) => {
    if (entry.sock !== sock || entry.stopped) return;
    const { connection, lastDisconnect } = u;

    if (connection === 'open') {
      entry.status = 'connected';
      entry.retries = 0;
      entry.code = null;
      clearTimeout(entry.pairTimer);
      const me = (sock.user && sock.user.id) || '';
      entry.phone = me.split(':')[0].split('@')[0] || entry.phone;
      console.log(`[ws] ${uid} connected`);
    }

    if (connection === 'close') {
      const err = lastDisconnect && lastDisconnect.error;
      const code = err && err.output && err.output.statusCode;
      if (code === DisconnectReason.loggedOut) {
        console.log(`[ws] ${uid} logged out -> wipe`);
        await wipe(uid);
        return;
      }
      const linked = !!(state.creds && state.creds.me);
      if (!linked) {
        // pairing শেষ হয়নি -> আর রিকানেক্ট না, পরিষ্কার করে দিই
        console.log(`[ws] ${uid} closed before link (code ${code}) -> wipe`);
        await wipe(uid);
        return;
      }
      entry.status = 'connecting';
      const delay = code === DisconnectReason.restartRequired ? 0 : Math.min(30000, 2000 * 2 ** entry.retries++);
      setTimeout(() => {
        if (entry.stopped || sessions.get(uid) !== entry) return;
        startSocket(uid).catch((e) => console.error(`[ws] ${uid} restart failed`, e && e.message));
      }, delay);
    }
  });
  return entry;
}

async function wipe(uid, logout = false) {
  const entry = sessions.get(uid);
  if (entry) {
    entry.stopped = true;
    clearTimeout(entry.pairTimer);
    try { if (logout && entry.status === 'connected' && entry.sock) await entry.sock.logout(); } catch (_) {}
    try { if (entry.sock) entry.sock.end(undefined); } catch (_) {}
    try { if (entry.sock) entry.sock.ev.removeAllListeners(); } catch (_) {}
    sessions.delete(uid);
  }
  try { fs.rmSync(dirOf(uid), { recursive: true, force: true }); } catch (_) {}
}

async function createSession(uid, phone) {
  if (!sessions.has(uid) && sessions.size >= MAX_SESSIONS) {
    const e = new Error('server_full'); e.code = 'server_full'; throw e;
  }
  await wipe(uid, true);
  const entry = await startSocket(uid);
  entry.status = 'connecting';
  entry.phone = phone;

  let raw = null, lastErr = null;
  for (let i = 0; i < 4 && !raw; i++) {
    await sleep(i === 0 ? 2000 : 1500);
    try { raw = await entry.sock.requestPairingCode(phone); } catch (e) { lastErr = e; }
  }
  if (!raw) {
    await wipe(uid);
    const e = new Error((lastErr && lastErr.message) || 'pairing_failed'); e.code = 'pairing_failed'; throw e;
  }
  entry.code = String(raw).match(/.{1,4}/g).join('-');
  entry.status = 'pairing';
  entry.pairTimer = setTimeout(() => {
    if (entry.status === 'pairing') { console.log(`[ws] ${uid} pairing timeout`); wipe(uid); }
  }, PAIR_TIMEOUT_MS);
  return entry.code;
}

function statusOf(uid) {
  const e = sessions.get(uid);
  if (!e) return { status: 'disconnected', phone: null, code: null };
  return { status: e.status, phone: e.phone, code: e.status === 'pairing' ? e.code : null };
}

async function checkNumbers(uid, phones) {
  const e = sessions.get(uid);
  if (!e || e.status !== 'connected') { const x = new Error('not_connected'); x.code = 'not_connected'; throw x; }
  if (e.checking) { const x = new Error('busy'); x.code = 'busy'; throw x; }
  e.checking = true;
  try {
    const registered = new Set();
    const failed = new Set();
    for (let i = 0; i < phones.length; i += CHUNK) {
      const part = phones.slice(i, i + CHUNK);
      try {
        const res = await e.sock.onWhatsApp(...part.map((p) => `${p}@s.whatsapp.net`));
        (res || []).forEach((r) => {
          if (r && r.exists) registered.add(String(r.jid).split('@')[0].split(':')[0]);
        });
      } catch (err) {
        part.forEach((p) => failed.add(p));
      }
      if (i + CHUNK < phones.length) await sleep(1200 + Math.random() * 800);
    }
    if (failed.size === phones.length) { const x = new Error('check_failed'); x.code = 'check_failed'; throw x; }
    const active = [], notActive = [], failedL = [];
    for (const p of phones) {
      if (failed.has(p)) failedL.push(p);
      else if (registered.has(p)) active.push(p);
      else notActive.push(p);
    }
    return { active, notActive, failed: failedL };
  } finally {
    e.checking = false;
  }
}

async function restoreAll() {
  let dirs = [];
  try { dirs = fs.readdirSync(SESS_DIR).filter((d) => /^\d+$/.test(d)); } catch (_) {}
  for (const uid of dirs) {
    try {
      const credsFile = path.join(dirOf(uid), 'creds.json');
      if (!fs.existsSync(credsFile)) { fs.rmSync(dirOf(uid), { recursive: true, force: true }); continue; }
      const creds = JSON.parse(fs.readFileSync(credsFile, 'utf8'));
      if (!creds.me) { fs.rmSync(dirOf(uid), { recursive: true, force: true }); continue; }
      const entry = await startSocket(uid);
      entry.phone = String(creds.me.id || '').split(':')[0].split('@')[0] || null;
    } catch (e) {
      console.error(`[ws] restore ${uid} failed`, e && e.message);
    }
    await sleep(1500);
  }
  console.log(`[ws] restored ${sessions.size} session(s)`);
}

// ---------------- HTTP ----------------
function readBody(req) {
  return new Promise((resolve) => {
    let b = '';
    req.on('data', (c) => { b += c; if (b.length > 2e6) req.destroy(); });
    req.on('end', () => { try { resolve(b ? JSON.parse(b) : {}); } catch (_) { resolve({}); } });
  });
}
const send = (res, code, obj) => {
  const s = JSON.stringify(obj);
  res.writeHead(code, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(s) });
  res.end(s);
};

const server = http.createServer(async (req, res) => {
  try {
    if (req.headers['x-ws-secret'] !== SECRET) return send(res, 401, { ok: false, error: 'unauthorized' });
    const url = new URL(req.url, 'http://127.0.0.1');
    const p = url.pathname;

    if (req.method === 'GET' && p === '/health') return send(res, 200, { ok: true, sessions: sessions.size });

    if (req.method === 'GET' && p === '/session/status') {
      const uid = cleanUid(url.searchParams.get('uid'));
      if (!uid) return send(res, 400, { ok: false, error: 'bad_uid' });
      return send(res, 200, { ok: true, ...statusOf(uid) });
    }

    if (req.method === 'POST') {
      const body = await readBody(req);
      const uid = cleanUid(body.uid);
      if (!uid) return send(res, 400, { ok: false, error: 'bad_uid' });

      if (p === '/session/create') {
        const phone = cleanUid(body.phone);
        if (phone.length < 8 || phone.length > 15) return send(res, 400, { ok: false, error: 'bad_phone' });
        try {
          const code = await createSession(uid, phone);
          return send(res, 200, { ok: true, code, phone });
        } catch (e) {
          return send(res, 200, { ok: false, error: e.code || 'error', detail: e.message });
        }
      }
      if (p === '/session/delete') {
        await wipe(uid, true);
        return send(res, 200, { ok: true });
      }
      if (p === '/check') {
        const phones = (Array.isArray(body.phones) ? body.phones : []).map(cleanUid).filter(Boolean);
        if (!phones.length) return send(res, 400, { ok: false, error: 'no_numbers' });
        try {
          const r = await checkNumbers(uid, phones);
          return send(res, 200, { ok: true, ...r });
        } catch (e) {
          return send(res, 200, { ok: false, error: e.code || 'error', detail: e.message });
        }
      }
    }
    send(res, 404, { ok: false, error: 'not_found' });
  } catch (e) {
    send(res, 500, { ok: false, error: 'internal', detail: e && e.message });
  }
});

loadBaileys().then(() => {
  server.listen(PORT, '127.0.0.1', () => {
    console.log(`[ws] sidecar listening on 127.0.0.1:${PORT}`);
    restoreAll().catch((e) => console.error('[ws] restoreAll error', e && e.message));
  });
}).catch((e) => {
  console.error('[ws] Baileys লোড করা যায়নি:', e && e.stack || e);
  process.exit(1);
});

process.on('unhandledRejection', (e) => console.error('[ws] unhandledRejection', e && e.message));
process.on('uncaughtException', (e) => console.error('[ws] uncaughtException', e && e.message));
'''

WS_PACKAGE_JSON = r'''{
  "name": "ws-checker-sidecar",
  "version": "1.0.0",
  "private": true,
  "description": "Free per-user WhatsApp session + number checker used by the Telegram bot (no paid API)",
  "main": "server.js",
  "scripts": { "start": "node server.js" },
  "engines": { "node": ">=18" },
  "dependencies": {
    "@whiskeysockets/baileys": "^6.7.9",
    "pino": "^8.21.0"
  }
}
'''

# 🌟 Ws Checker বাটনের প্রিমিয়াম আইকন আইডি — অন্য আইকন চাইলে শুধু এখানকার সংখ্যা বদলান
WS_BTN = {"create": "5420323438508155202", "refresh": "5465368548702446780", "delete": "5422557736330106570",
          "check": "5352694861990501856", "back": "5267490665117275176"}
WS_MAX_PER_CHECK = 100        # এক রিকোয়েস্টে সর্বোচ্চ কয়টা নম্বর (ইউজারের WhatsApp ব্যান ঝুঁকি কমাতে)
WS_CHECK_COOLDOWN = 5         # দুইবার চেকের মাঝে সর্বনিম্ন সেকেন্ড
_ws_last_check = {}
_ws_http = requests.Session()
_ws_http.trust_env = False    # লোকালহোস্ট কলে প্রক্সি ব্যবহার হবে না

def ws_enabled():
    return bool(bot_settings.get("ws_checker_enabled", True))

def ws_api(method, path, payload=None, timeout=30):
    try:
        r = _ws_http.request(method, WS_SIDECAR_URL + path, json=payload,
                             headers={"x-ws-secret": WS_SECRET}, timeout=timeout)
        return r.json()
    except Exception as e:
        return {"ok": False, "error": "sidecar_down", "detail": str(e)}

_ws_proc = None

def ws_ensure_node():
    """Node.js না থাকলে (Linux) বট নিজেই ডাউনলোড করে নেয় — আলাদা কিছু ইনস্টল করা লাগবে না"""
    node, npm = shutil.which("node"), shutil.which("npm")
    if node and npm: return node, npm, None
    import platform, tarfile
    if not sys.platform.startswith("linux"): return None, None, None
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
    if not arch: return None, None, None
    ver = "v20.18.0"
    base = os.path.join(_WS_DATA, "node_runtime")
    bindir = os.path.join(base, f"node-{ver}-linux-{arch}", "bin")
    if not (os.path.isfile(os.path.join(bindir, "node")) and os.path.exists(os.path.join(bindir, "npm"))):
        shutil.rmtree(base, ignore_errors=True)   # আধা-এক্সট্রাক্ট থাকলে পরিষ্কার করে আবার নামাবে
        os.makedirs(base, exist_ok=True)
        url = f"https://nodejs.org/dist/{ver}/node-{ver}-linux-{arch}.tar.xz"
        print(f"📦 Node.js ডাউনলোড হচ্ছে ({url})...", flush=True)
        tx = os.path.join(base, "node.tar.xz")
        with requests.get(url, stream=True, timeout=180) as r:
            r.raise_for_status()
            with open(tx, "wb") as f:
                for ch in r.iter_content(1 << 20): f.write(ch)
        with tarfile.open(tx, "r:xz") as t: t.extractall(base)
        for _b in ("node", "npm", "npx"):
            try: os.chmod(os.path.join(bindir, _b), 0o755)
            except Exception: pass
        try: os.remove(tx)
        except Exception: pass
    return os.path.join(bindir, "node"), os.path.join(bindir, "npm"), bindir

def ws_write_sidecar_files():
    os.makedirs(WS_SIDECAR_DIR, exist_ok=True)
    for name, content in (("server.js", WS_SERVER_JS), ("package.json", WS_PACKAGE_JSON)):
        p = os.path.join(WS_SIDECAR_DIR, name)
        try:
            if os.path.isfile(p) and open(p, encoding="utf-8").read() == content: continue
        except Exception: pass
        with open(p, "w", encoding="utf-8") as f: f.write(content)

def ws_start_sidecar():
    """Sidecar ফাইল লেখে, Node (লাগলে) নামায়, npm install করে, চালু করে এবং বন্ধ হলে আবার চালু করে"""
    def _run():
        global _ws_proc
        while True:
            try:
                ws_write_sidecar_files()
                node, npm, bindir = ws_ensure_node()
                if not node:
                    print("⚠️ Node.js পাওয়া/নামানো যায়নি — Ws Checker কাজ করবে না", flush=True)
                    time.sleep(60); continue
                env = dict(os.environ, WS_SIDECAR_SECRET=WS_SECRET, WS_SIDECAR_PORT=str(WS_SIDECAR_PORT),
                           WS_SESSIONS_DIR=os.path.join(_WS_DATA, "ws_sessions"))
                if bindir: env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
                if not os.path.isdir(os.path.join(WS_SIDECAR_DIR, "node_modules", "@whiskeysockets")):
                    print("📦 Ws Checker dependencies ইনস্টল হচ্ছে (প্রথমবার কয়েক মিনিট লাগতে পারে)...", flush=True)
                    # 🌟 npm সরাসরি চালাতে Permission denied হলে node দিয়ে npm-cli.js চালানো হয়
                    npm_cmd = [npm]
                    if bindir:
                        try: os.chmod(os.path.join(bindir, "node"), 0o755)
                        except Exception: pass
                        cli = os.path.normpath(os.path.join(bindir, "..", "lib", "node_modules", "npm", "bin", "npm-cli.js"))
                        if os.path.isfile(cli): npm_cmd = [node, cli]
                    rc = subprocess.run(npm_cmd + ["install", "--omit=dev", "--no-audit", "--no-fund"],
                                        cwd=WS_SIDECAR_DIR, env=env, timeout=900).returncode
                    if rc != 0:
                        print(f"❌ npm install ফেল (exit {rc}) — ওপরের npm লগ দেখুন, ২ মিনিট পর আবার চেষ্টা হবে", flush=True)
                        time.sleep(120); continue
                _ws_proc = subprocess.Popen([node, "server.js"], cwd=WS_SIDECAR_DIR, env=env)
                print(f"🟢 Ws Checker sidecar started (pid {_ws_proc.pid})", flush=True)
                _ws_proc.wait()
                print("🔴 Ws Checker sidecar বন্ধ হয়েছে, ১০ সেকেন্ডে আবার চালু হবে", flush=True)
            except Exception as ex:
                print(f"❌ ws sidecar error: {ex}", flush=True)
                time.sleep(170)   # এরর হলে বারবার লগ স্প্যাম না করে ৩ মিনিট পর আবার চেষ্টা
            time.sleep(10)
    threading.Thread(target=_run, daemon=True).start()


# ==========================================
# 🌟 WhatsApp সার্ভিস থেকে নাম্বার নিলে ইউজারের নিজের Ws Checker সেশন দিয়ে অটো-চেক
#   🟢 সবুজ = WhatsApp নেই (Good)   🔴 লাল = WhatsApp আছে (Bad)   সেশন না থাকলে/চেক না হলে স্বাভাবিক নীল
# ==========================================
_ws_cache = {}      # clean_number -> (registered_bool, timestamp)
_WS_CACHE_TTL = 600

def ws_is_whatsapp_service(service):
    return bool(service) and "WHATSAPP" in str(service).upper()

def ws_screen_status(chat_id, nums, service):
    """(map, note) রিটার্ন করে। map = {clean_num: True(আছে)/False(নেই)/None(চেক হয়নি)}, ফিচার প্রযোজ্য না হলে None"""
    try:
        if not ws_enabled() or not ws_is_whatsapp_service(service):
            return None, ""
        st = ws_api("GET", f"/session/status?uid={chat_id}", timeout=4)
        if not st.get("ok"):
            return None, ""      # সার্ভিস বন্ধ থাকলে চুপচাপ স্বাভাবিক স্ক্রিন
        if st.get("status") != "connected":
            return None, "\n\n💡 <i>নাম্বার চেক করতে Ws Checker এ আপনার WhatsApp connect করুন।</i>"
        clean = [re.sub(r"\D", "", str(n)) for n in nums]
        now = time.time()
        res, todo = {}, []
        for c in clean:
            hit = _ws_cache.get(c)
            if hit and now - hit[1] <= _WS_CACHE_TTL: res[c] = hit[0]
            elif c: todo.append(c)
        if todo:
            r = {}
            for _ in range(2):
                r = ws_api("POST", "/check", {"uid": str(chat_id), "phones": todo}, timeout=15)
                if r.get("ok") or r.get("error") != "busy": break
                time.sleep(1.5)
            if r.get("ok"):
                if len(_ws_cache) > 5000: _ws_cache.clear()
                for c in r.get("active", []): _ws_cache[c] = (True, now); res[c] = True
                for c in r.get("notActive", []): _ws_cache[c] = (False, now); res[c] = False
        return {c: res.get(c) for c in clean}, ""
    except Exception as e:
        print(f"ws_screen_status error: {e}", flush=True)
        return None, ""

def ws_style_for(wsmap, num):
    """(button_style, dot) বা None"""
    if not wsmap: return None
    v = wsmap.get(re.sub(r"\D", "", str(num)))
    if v is True: return "danger", "🔴"
    if v is False: return "success", "🟢"
    return None

def ws_refresh_all_menus():
    """বাটন ON/OFF করার পর সবার কিবোর্ড সাথে সাথে আপডেট করে (Telegram কিবোর্ড শুধু নতুন মেসেজ দিয়েই বদলায়)"""
    for u in list(all_known_users):
        try:
            uid = int(u)
            api_call("sendMessage", {"chat_id": uid, "text": "🔄 Menu updated.", "reply_markup": main_menu(uid),
                                     "disable_notification": True})
        except Exception:
            pass
        time.sleep(0.06)

def ws_normalize_numbers(raw):
    out, seen = [], set()
    raw = re.sub(r"(?<=\d)\s*\+(?=\d)", "\n", raw or "")   # "+977..+977.." এক লাইনে জোড়া থাকলেও আলাদা হবে
    for line in re.split(r"[\n\r,;]+", raw or ""):
        d = re.sub(r"\D", "", line)
        cands = [d] if 0 < len(d) <= 15 else [re.sub(r"\D", "", t) for t in line.split()]
        for c in cands:
            if c.startswith("00"): c = c[2:]
            if re.fullmatch(r"01[3-9]\d{8}", c): c = "880" + c[1:]   # বাংলাদেশি লোকাল ফরম্যাট
            if 8 <= len(c) <= 15 and c not in seen:
                seen.add(c); out.append(c)
    return out

def _ws_mid(resp):
    try: return resp["result"]["message_id"]
    except Exception: return None

def _ws_cancel_kb():
    return {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wsck_cancel", "style": "danger"}]]}

def _ws_err_text(r):
    e = (r or {}).get("error", "")
    if e == "sidecar_down": return "⚠️ Checker সার্ভিস এই মুহূর্তে চালু নেই। কিছুক্ষণ পর আবার চেষ্টা করুন।"
    if e == "server_full": return "⚠️ এই মুহূর্তে সব সেশন স্লট ভর্তি। পরে আবার চেষ্টা করুন।"
    if e == "pairing_failed": return "❌ Pairing code তৈরি হয়নি। নম্বরটা country code সহ ঠিক আছে কিনা দেখে আবার চেষ্টা করুন।"
    if e == "not_connected": return "❌ আপনার WhatsApp session connected নেই। আগে Create Session করুন।"
    if e == "busy": return "⏳ আপনার আগের চেক এখনো চলছে, শেষ হলে আবার দিন।"
    if e == "check_failed": return "❌ চেক করা যায়নি। কিছুক্ষণ পর আবার চেষ্টা করুন।"
    return "❌ কিছু একটা সমস্যা হয়েছে। আবার চেষ্টা করুন।"

def ws_main_view(chat_id):
    """Checker Set স্ক্রিন (Disconnected / Pairing / Connected)"""
    st = ws_api("GET", f"/session/status?uid={chat_id}", timeout=10)
    back = [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wsck_back", "style": "danger"}]
    if not st.get("ok"):
        return render_body_text(f"🛡 <b>Checker Set</b>\n\n{_ws_err_text(st)}"), {"inline_keyboard": [[{"text": "Refresh", "icon_custom_emoji_id": WS_BTN["refresh"], "callback_data": "wsck_refresh", "style": "primary"}], back]}
    status = st.get("status", "disconnected")
    if status == "connected":
        ph = f"\n📱 <code>+{st['phone']}</code>" if st.get("phone") else ""
        txt = f"🛡 <b>Checker Set</b>\n\n🟢 <i>Session Status:</i> Connected{ph}\n<i>আপনার নিজের WhatsApp দিয়ে নম্বর check করা যাবে।</i>"
        kb = [[{"text": "Check Numbers", "icon_custom_emoji_id": WS_BTN["check"], "callback_data": "wsck_check", "style": "success"}],
              [{"text": "Refresh", "icon_custom_emoji_id": WS_BTN["refresh"], "callback_data": "wsck_refresh", "style": "primary"}],
              [{"text": "Delete Session", "icon_custom_emoji_id": WS_BTN["delete"], "callback_data": "wsck_delete", "style": "danger"}], back]
    elif status == "pairing":
        txt = (f"🛡 <b>Checker Set</b>\n\n🟡 <i>Session Status:</i> Pairing\n\n📞 <b>Pairing Code</b>\n<code>{st.get('code') or '-'}</code>\n\n"
               f"<i>WhatsApp → Linked Devices → Link with phone number</i> নির্বাচন করে এই code দিন। এরপর <i>Refresh</i> চাপুন।")
        kb = [[{"text": "Refresh", "icon_custom_emoji_id": WS_BTN["refresh"], "callback_data": "wsck_refresh", "style": "primary"}],
              [{"text": "Delete Session", "icon_custom_emoji_id": WS_BTN["delete"], "callback_data": "wsck_delete", "style": "danger"}], back]
    elif status == "connecting":
        txt = "🛡 <b>Checker Set</b>\n\n🟡 <i>Session Status:</i> Connecting...\n<i>কয়েক সেকেন্ড পর Refresh চাপুন।</i>"
        kb = [[{"text": "Refresh", "icon_custom_emoji_id": WS_BTN["refresh"], "callback_data": "wsck_refresh", "style": "primary"}],
              [{"text": "Delete Session", "icon_custom_emoji_id": WS_BTN["delete"], "callback_data": "wsck_delete", "style": "danger"}], back]
    else:
        txt = "🛡 <b>Checker Set</b>\n\n🔴 <i>Session Status:</i> Disconnected\n\nনম্বর <i>check</i> করতে আগে নিজের <i>WhatsApp</i> account connect করুন।"
        kb = [[{"text": "Create Session", "icon_custom_emoji_id": WS_BTN["create"], "callback_data": "wsck_create", "style": "success"}], back]
    return render_body_text(txt), {"inline_keyboard": kb}

def _ws_read_txt_document(doc):
    try:
        if int(doc.get("file_size", 0)) > 300000: return None
        r = api_call("getFile", {"file_id": doc["file_id"]})
        fp = (r.get("result") or {}).get("file_path")
        if not fp: return None
        return tg_session.get(FILE_URL + fp, timeout=20).content.decode("utf-8", "ignore")
    except Exception:
        return None

def ws_handle_state_message(chat_id, state, msg, text):
    # ---- ধাপ ১: ইউজারের WhatsApp নম্বর ----
    if state == "wait_ws_phone":
        d = re.sub(r"\D", "", text or "")
        if d.startswith("00"): d = d[2:]
        if re.fullmatch(r"01[3-9]\d{8}", d): d = "880" + d[1:]
        if not (8 <= len(d) <= 15):
            send_message(chat_id, render_body_text("❌ নম্বরটা ঠিক নেই। country code সহ পাঠান।\nউদাহরণ: <code>8801XXXXXXXXX</code>"), reply_markup=_ws_cancel_kb())
            return
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        w = send_message(chat_id, "⏳ Pairing code তৈরি হচ্ছে...")
        r = ws_api("POST", "/session/create", {"uid": str(chat_id), "phone": d}, timeout=60)
        if _ws_mid(w): delete_message(chat_id, _ws_mid(w))
        if not r.get("ok"):
            t, k = ws_main_view(chat_id)
            send_message(chat_id, render_body_text(_ws_err_text(r)))
            send_message(chat_id, t, reply_markup=k)
            return
        txt = (f"📞 <b>Pairing Code</b>\n\n<code>{r['code']}</code>\n\n"
               f"<i>WhatsApp → Linked Devices → Link with phone number</i> নির্বাচন করে এই code দিন। এরপর <i>Checker Set</i> থেকে <i>Refresh</i> চাপুন।")
        send_message(chat_id, render_body_text(txt), reply_markup={"inline_keyboard": [
            [{"text": "Refresh", "icon_custom_emoji_id": WS_BTN["refresh"], "callback_data": "wsck_refresh", "style": "primary"}],
            [{"text": "Delete Session", "icon_custom_emoji_id": WS_BTN["delete"], "callback_data": "wsck_delete", "style": "danger"}]]})
        return

    # ---- ধাপ ২: চেক করার নম্বর (টেক্সট বা .txt ফাইল) ----
    if state == "wait_ws_numbers":
        raw = text or ""
        if msg.get("document"):
            raw = _ws_read_txt_document(msg["document"]) or ""
        nums = ws_normalize_numbers(raw)
        if not nums:
            send_message(chat_id, render_body_text("❌ কোনো সঠিক নম্বর পাওয়া যায়নি। প্রতি লাইনে একটা করে নম্বর (country code সহ) পাঠান।"), reply_markup=_ws_cancel_kb())
            return
        wait = WS_CHECK_COOLDOWN - (time.time() - _ws_last_check.get(chat_id, 0))
        if wait > 0:
            send_message(chat_id, f"⏳ {int(wait) + 1} সেকেন্ড পর আবার পাঠান।", reply_markup=_ws_cancel_kb())
            return
        _ws_last_check[chat_id] = time.time()
        cut = len(nums) > WS_MAX_PER_CHECK
        nums = nums[:WS_MAX_PER_CHECK]
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        w = send_message(chat_id, f"⏳ {len(nums)} টা নম্বর check হচ্ছে...")
        r = ws_api("POST", "/check", {"uid": str(chat_id), "phones": nums}, timeout=60 + len(nums) * 2)
        if _ws_mid(w): delete_message(chat_id, _ws_mid(w))
        if not r.get("ok"):
            t, k = ws_main_view(chat_id)
            send_message(chat_id, render_body_text(_ws_err_text(r)))
            send_message(chat_id, t, reply_markup=k)
            return
        fresh, reg, fail = r.get("notActive", []), r.get("active", []), r.get("failed", [])
        good_set = {re.sub(r"\D", "", str(x)) for x in fresh}
        bad_set = {re.sub(r"\D", "", str(x)) for x in reg}
        wa_id = _pm_icon("WHATSAPP")

        def _ws_row(n):
            c = re.sub(r"\D", "", str(n)); disp = f"+{c}"
            if c in bad_set:
                dot, style = "🚫", "danger"      # WhatsApp আছে (Bad) -> লাল
            elif c in good_set:
                dot, style = "🟢", "primary"     # WhatsApp নেই (Good) -> নীল
            else:
                dot, style = "⚠️", "primary"     # চেক হয়নি (Failed)
            return [{"text": f"{disp} {dot}", "copy_text": {"text": disp}, "icon_custom_emoji_id": wa_id, "style": style}]

        rows_all = [_ws_row(n) for n in nums]
        PER_MSG = 50                              # টেলিগ্রামে এক মেসেজে বাটন লিমিট ১০০, তাই ৫০টা করে ভাগ
        parts = [rows_all[i:i + PER_MSG] for i in range(0, len(rows_all), PER_MSG)] or [[]]
        head = (f'<tg-emoji emoji-id="{wa_id}">📱</tg-emoji> <b>LIVE WS NUMBER CHECKER</b>\n'
                f"----------------------------------\n🟢 GOOD – 🚫 BAD\n"
                f"📊 Total: <b>{len(nums)}</b> · 🟢 <b>{len(fresh)}</b> · 🚫 <b>{len(reg)}</b>")
        if fail: head += f" · ⚠️ <b>{len(fail)}</b>"
        if cut: head += f"\n<i>(সর্বোচ্চ {WS_MAX_PER_CHECK}টা নেওয়া হয়েছে)</i>"
        ctrl = [[{"text": "Check Again", "icon_custom_emoji_id": WS_BTN["check"], "callback_data": "wsck_check", "style": "success"}],
                [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "wsck_back", "style": "danger"}]]
        for i, part in enumerate(parts):
            kb_rows = list(part) + (ctrl if i == len(parts) - 1 else [])
            if i == 0:
                txt_i = head + (f"\n<i>Part 1/{len(parts)}</i>" if len(parts) > 1 else "")
            else:
                txt_i = f"📋 <i>Part {i + 1}/{len(parts)}</i>"
            send_message(chat_id, render_body_text(txt_i), reply_markup={"inline_keyboard": kb_rows})
            if i < len(parts) - 1: time.sleep(0.3)

def ws_handle_callback(call, chat_id, msg_id, data):
    if not ws_enabled():
        answer_callback(call["id"], "❌ Ws Checker এখন বন্ধ আছে।", show_alert=True)
        delete_message(chat_id, msg_id)
        return
    if data == "wsck_back":
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        delete_message(chat_id, msg_id)
    elif data in ("wsck_refresh", "wsck_cancel"):
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        t, k = ws_main_view(chat_id)
        edit_message(chat_id, msg_id, t, reply_markup=k)
    elif data == "wsck_create":
        user_states[chat_id] = "wait_ws_phone"
        edit_message(chat_id, msg_id, render_body_text(
            "📱 <b>Enter Your WhatsApp Number</b>\n\nনিজের <i>WhatsApp</i> নম্বর <i>country code</i> সহ পাঠান।\nউদাহরণ: <code>8801XXXXXXXXX</code>\n\nনম্বর পাঠানোর পর একটি <i>pairing code</i> পাবেন।"),
            reply_markup=_ws_cancel_kb())
    elif data == "wsck_delete":
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        ws_api("POST", "/session/delete", {"uid": str(chat_id)}, timeout=30)
        t, k = ws_main_view(chat_id)
        edit_message(chat_id, msg_id, t, reply_markup=k)
    elif data == "wsck_check":
        st = ws_api("GET", f"/session/status?uid={chat_id}", timeout=10)
        if st.get("status") != "connected":
            t, k = ws_main_view(chat_id)
            edit_message(chat_id, msg_id, t, reply_markup=k)
            return
        user_states[chat_id] = "wait_ws_numbers"
        send_message(chat_id, render_body_text(
            f"📋 <b>Check Numbers</b>\n\nনম্বরগুলো পাঠান — প্রতি লাইনে একটা করে (country code সহ), অথবা একটা <b>.txt</b> ফাইল দিন।\nএকবারে সর্বোচ্চ <b>{WS_MAX_PER_CHECK}</b>টা।"),
            reply_markup=_ws_cancel_kb())


def main_menu(user_id):
    kb = [
        [{"text": "GET NUMBER", "icon_custom_emoji_id": "6204108584381322968", "style": "primary"}],
        [
            {"text": "LIVE TRAFFIC", "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
            {"text": "MY ACCOUNT", "icon_custom_emoji_id": "5420145051336485498", "style": "success"}
        ],
        [
            {"text": "LEADERBOARD", "icon_custom_emoji_id": "5188344996356448758", "style": "success"},
            {"text": "SUPPORT", "icon_custom_emoji_id": "6116044428915253331", "style": "danger"}
        ]
    ]
    if bulk_enabled():
        kb.append([{"text": "BULK NUMBER", "icon_custom_emoji_id": "6204108584381322968", "style": "success"}])
    if ws_enabled():
        kb.append([{"text": "Ws Checker", "icon_custom_emoji_id": _pm_icon("WHATSAPP"), "style": "primary"}])
    if bot_settings.get("developer_btn_enabled", True):
        kb.append([{"text": "BOT DEVELOPER", "icon_custom_emoji_id": "4981428809363358485", "style": "primary"}])
    if is_admin(user_id): 
        kb.append([{"text": "Admin Panel", "icon_custom_emoji_id": "5420155432272438703", "style": "danger"}])
    return {"keyboard": kb, "resize_keyboard": True}

def _pm_icon(method_name):
    ent = bot_settings.get("premium_apps", {}).get(str(method_name).strip().upper())
    return ent["id"] if ent and ent.get("id") else "5190899075968441286"

def build_account_view(chat_id):
    u = get_user(chat_id)
    _reset_daily_stats_if_needed(chat_id, u)
    u = get_user(chat_id)
    txt = (f"{PEM['user']} <b>MY ACCOUNT</b>\n\n"
           f"🆔 <i>UID: {chat_id}</i>\n"
           f"📅 <i>Today's OTPs: {u.get('daily_otps_received', 0)}</i>\n"
           f"💸 <i>Earn Per OTP : {float(bot_settings.get('otp_reward', 0)):g}৳</i>\n"
           f"👛 <b>Balance: {float(u.get('balance', 0)):.2f} ৳</b>")
    kb = [[{"text": "History", "icon_custom_emoji_id": "5352877703043258544", "callback_data": "acc_history", "style": "primary"}],
          [{"text": "Withdraw", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "pf_withdraw", "style": "success"}],
          [{"text": "Refer & Earn", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "acc_refer", "style": "primary"}]]
    return render_body_text(txt), {"inline_keyboard": kb}

def build_history_view(chat_id):
    u = get_user(chat_id)
    conn = get_db_conn()
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    t = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(reward),0) AS s FROM otp_log WHERE user_id=? AND ts>=?", (str(chat_id), start)).fetchone()
    rows = conn.execute("SELECT reward, ts FROM otp_log WHERE user_id=? ORDER BY id DESC LIMIT 10", (str(chat_id),)).fetchall()
    txt = (f"📊 <b>History</b>\n\n"
           f"📩 Total OTPs: <b>{u.get('total_otps', 0)}</b>\n"
           f"📅 Today: <b>{int(t['c'])} OTPs</b> | <b>{float(t['s']):.2f} ৳</b>\n\n")
    if rows:
        txt += "<b>Last OTPs:</b>\n"
        for i, r in enumerate(rows, 1):
            when = datetime.fromtimestamp(r["ts"]).strftime("%d %b, %I:%M %p")
            txt += f"{i}. {when} — <b>+{float(r['reward']):.2f} ৳</b>\n"
    else:
        txt += "<i>এখনো কোনো OTP পাননি।</i>"
    kb = [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "acc_home", "style": "danger"}]]
    return render_body_text(txt), {"inline_keyboard": kb}

def build_referral_view(chat_id):
    u = get_user(chat_id)
    ref_link = f"https://t.me/{BOT_USERNAME}?start={chat_id}"
    earned = get_ref_earning(chat_id)
    txt = (f"📊 <b>Referral Overview</b>\n\n"
           f"👥 <b>Total Referrals</b> ➜ {u.get('total_refers', 0)}\n\n"
           f"👛 <b>Total Earnings</b> ➜ {earned:.2f} ৳\n\n"
           f"🎁 <b>Reward per Referral</b> ➜ {float(bot_settings.get('refer_reward', 0)):g} ৳\n\n"
           f"💸 <b>OTP Bonus</b> ➜ {float(bot_settings.get('ref_otp_bonus', REF_OTP_BONUS)):g} ৳ per OTP (first {int(bot_settings.get('ref_otp_limit', REF_OTP_BONUS_LIMIT))} OTPs of each friend)\n\n"
           f"📌 <b>Invite Link</b> ➜ <code>{ref_link}</code>")
    if bot_settings.get("ref_need_otp", True):
        txt += "\n\n⚠️ <i>Referral reward is added after your friend receives their first OTP.</i>"
    kb = [[{"text": "COPY LINK", "icon_custom_emoji_id": "5192739271886282680", "copy_text": {"text": ref_link}, "style": "success"}]]
    for b in bot_settings["custom_messages"].get("refer", {}).get("buttons", []):
        b_copy = b.copy()
        if "style" not in b_copy: b_copy["style"] = "primary"
        kb.append([b_copy])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "acc_home", "style": "danger"}])
    return render_body_text(txt), {"inline_keyboard": kb}

def get_admin_text():
    users_count = len(all_known_users) # 🌟 Zero Cost User Count!
    total_files = len(number_batches)
    available_nums = sum(len(b["numbers"]) for b in number_batches.values())

    txt = f"""
{PEM['admin']} <b>ADMIN CONTROL PANEL</b> {PEM['admin']}
━━━━━━━━━━━━━━━━━━

{PEM['graph']} <b>DATABASE OVERVIEW</b>
— — — — — — — — — —
{PEM['user']} Users      » {users_count}
{PEM['file']} Files      » {total_files}
{PEM['num']} Numbers    » {total_uploaded_stats}
{PEM['ok']} Assigned   » {total_assigned_stats}
{PEM['rocket']} Available  » {available_nums}

{PEM['graph']} <b>STOCK LEVEL</b>
— — — — — — — — — —
[██████░░░░░░░░░] {available_nums} free
"""
    return render_body_text(txt)

def admin_panel_keyboard():
    return {"inline_keyboard": [
        [{"text": "LEADER BOARD SYSTEM", "icon_custom_emoji_id": "5353032893096567467", "callback_data": "lb_main", "style": "success"}],
        [{"text": "USER STATS", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "ust_main", "style": "primary"}],
        [{"text": "Upload Number", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "upload_num", "style": "primary"},
         {"text": "Delete files", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "delete_files", "style": "danger"}],
        [{"text": "Broadcast", "icon_custom_emoji_id": "5789428375261023681", "callback_data": "broadcast_msg", "style": "success"},
         {"text": "System", "icon_custom_emoji_id": "5420155432272438703", "callback_data": "system_settings", "style": "primary"}],
        [{"text": "Used number", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "show_used", "style": "success"},
         {"text": "Unused number", "icon_custom_emoji_id": "5352597830089347330", "callback_data": "show_unused", "style": "success"}],
        [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]
    ]}

def system_settings_keyboard():
    return {"inline_keyboard": [
        [{"text": "StexSMS Control", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "stex_control", "style": "success"},
         {"text": "Voltx Control", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "voltx_control", "style": "primary"}],
        [{"text": "Zenex Control", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "zenex_control", "style": "success"},
         {"text": "ScarFace Panel", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "sfp_menu", "style": "danger"}],
        [{"text": "Force Join System", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "manage_fj", "style": "primary"},
         {"text": "Admin Management", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "manage_admins", "style": "danger"}],
        [{"text": "OTP Group", "icon_custom_emoji_id": "5190447043545438788", "callback_data": "manage_otp_groups", "style": "danger"},
         {"text": "User Management", "icon_custom_emoji_id": "5193063022226086560", "callback_data": "user_management", "style": "primary"}], 
        [{"text": "Panel MANAGEMENT", "icon_custom_emoji_id": "5336879280578138635", "callback_data": "manage_panels", "style": "danger"},
         {"text": "Subscription", "icon_custom_emoji_id": "5190899075968441286", "callback_data": "sub_admin_main", "style": "success"}],
        [{"text": "DXA Control", "icon_custom_emoji_id": "5193100774988617665", "callback_data": "dxa_control", "style": "primary"},
         {"text": "Premium Emoji", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "manage_emojis", "style": "success"}],
        [{"text": "IPRN Control", "callback_data": "sfp_ip", "style": "success"},
         {"text": "Lock Manager", "callback_data": "lkm_menu", "style": "danger"}],
        [{"text": "Panel Stats", "callback_data": "pst_menu", "style": "primary"}],
        [{"text": "OTP Log Group", "callback_data": "sfp_olg", "style": "primary"},
         {"text": f"Bulk Number: {'ON' if bulk_enabled() else 'OFF'}", "callback_data": "blk_tg", "style": "success" if bulk_enabled() else "danger"}],
        [{"text": "TG Checker Setup", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "tgchk_setup", "style": "success"}],
        [{"text": "Menu Design", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "menu_design_list", "style": "primary"},
         {"text": "Test", "icon_custom_emoji_id": "5190781475468915802", "callback_data": "test_message_flow", "style": "primary"}], 
        [{"text": "OTP Design", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "otpd_menu", "style": "success"},
         {"text": f"Prefix Option: {'ON' if bot_settings.get('prefix_enabled', True) else 'OFF'}", "icon_custom_emoji_id": "5305316952981693497", "callback_data": "toggle_prefix_feature", "style": "success" if bot_settings.get("prefix_enabled", True) else "danger"}],
        [{"text": "Service Editor", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "sve_menu", "style": "primary"},
         {"text": "OTP Bonus", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "bon_menu", "style": "success"}],
        [{"text": f"Number Screen: {int(bot_settings.get('number_screen_design', 2) or 2)}", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "toggle_numdesign", "style": "primary"},
         {"text": f"Maintenance: {'ON' if bot_settings.get('maintenance') else 'OFF'}", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "toggle_maint", "style": "danger" if bot_settings.get("maintenance") else "success"}],
        [{"text": f"Group Design: {int(bot_settings.get('group_design', 1) or 1)}", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "toggle_group_design", "style": "success"}],
        [{"text": f"Developer Button: {'ON' if bot_settings.get('developer_btn_enabled', True) else 'OFF'}", "icon_custom_emoji_id": "4981428809363358485", "callback_data": "toggle_dev_btn", "style": "success" if bot_settings.get("developer_btn_enabled", True) else "danger"}],
        [{"text": f"Ws Checker: {'ON' if ws_enabled() else 'OFF'}", "icon_custom_emoji_id": _pm_icon("WHATSAPP"), "callback_data": "toggle_ws_checker", "style": "success" if ws_enabled() else "danger"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]
    ]}

def get_user_management_text():
    # 🌟 Fast & Free User Management Stats!
    total = len(all_known_users)
    
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    txt = f"""➖➖➖➖➖➖➖➖
《 👋 USER VIEW 》
➖➖➖➖➖➖➖➖
📊 LIVE STATISTICS:
➖➖➖➖➖➖➖➖
🫂 TOTAL USERS: {total}
✅ VERIFIED USERS: (Hidden to save DB Cost)
🚫 BANNED USERS: (Hidden to save DB Cost)
➖➖➖➖➖➖➖➖
⌛ UPDATED: {now_str}"""
    return render_body_text(txt)

def user_management_keyboard():
    return {"inline_keyboard": [
        [{"text": "User Control (Balance / Ban / Stats)", "icon_custom_emoji_id": "5352861489541714456", "callback_data": "um_ctl", "style": "primary"}],
        [{"text": "Users Stats", "icon_custom_emoji_id": "5353032893096567467", "callback_data": "ust_main", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def menu_design_list_keyboard():
    return {"inline_keyboard": [
        [{"text": "Edit /start Menu", "icon_custom_emoji_id": "5395444784611480792", "callback_data": "md_edit_start", "style": "primary"}],
        [{"text": "Edit GET NUMBER", "icon_custom_emoji_id": "5337132498965010628", "callback_data": "md_edit_get_number", "style": "success"},
         {"text": "Edit Search Number", "icon_custom_emoji_id": "5190645917711114179", "callback_data": "md_edit_search_number", "style": "success"}],
        [{"text": "Edit Select Country", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "md_edit_select_country", "style": "primary"}],
        [{"text": "Edit TRAFFIC", "icon_custom_emoji_id": "5353032893096567467", "callback_data": "md_edit_traffic", "style": "primary"},
         {"text": "Edit Refer", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "md_edit_refer", "style": "primary"}],
        [{"text": "Edit WITHDRAWAL", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "md_edit_withdrawal", "style": "danger"},
         {"text": "Edit SUPPORT", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "md_edit_support", "style": "danger"}],
        [{"text": "Reset Defaults", "icon_custom_emoji_id": "5192812028632274956", "callback_data": "md_reset_defaults", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def menu_edit_options_keyboard(menu_key):
    return {"inline_keyboard": [
        [{"text": "Edit Body (Text)", "icon_custom_emoji_id": "5395444784611480792", "callback_data": f"md_text_{menu_key}", "style": "primary"}],
        [{"text": "Edit Inline Buttons", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"md_btns_{menu_key}", "style": "success"}],
        [{"text": "Back to Menus", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "menu_design_list", "style": "danger"}]
    ]}

def menu_buttons_list_keyboard(menu_key):
    kb = []
    btns = bot_settings["custom_messages"].get(menu_key, {}).get("buttons", [])
    for idx, btn in enumerate(btns):
        kb.append([{"text": f"Del: {btn['text']}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"md_delbtn_{menu_key}_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Inline Button", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"md_addbtn_{menu_key}", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"md_edit_{menu_key}", "style": "primary"}])
    return {"inline_keyboard": kb}

def emoji_settings_keyboard():
    return {"inline_keyboard": [
        [{"text": "Upload Flags (TXT)", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "up_flags_txt", "style": "primary"},
         {"text": "Download Flags", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_flags_txt", "style": "success"}],
        [{"text": "Upload Services (TXT)", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "up_apps_txt", "style": "primary"},
         {"text": "Download Services", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_apps_txt", "style": "success"}],
        [{"text": "Delete All Flags", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "del_all_flags", "style": "danger"},
         {"text": "Add Single Emoji", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_single_emoji", "style": "success"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
    ]}

def fj_settings_keyboard():
    status_text = 'ON' if bot_settings['fj_on'] else 'OFF'
    status_icon = "5352694861990501856" if bot_settings['fj_on'] else "5318840353510408444"
    kb = [[{"text": f"STATUS: {status_text}", "icon_custom_emoji_id": status_icon, "callback_data": "toggle_fj", "style": "primary"}]]
    for idx, ch in enumerate(bot_settings["fj_channels"]):
        kb.append([{"text": f"Delete: {ch}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_fj_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Channel", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_fj", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}])
    return {"inline_keyboard": kb}

def admin_settings_keyboard():
    kb = []
    for idx, adm in enumerate(bot_settings["admins"]):
        text_btn = f"Owner: {adm}" if adm == OWNER_ID else f"Delete: {adm}"
        icon_id = "5353032893096567467" if adm == OWNER_ID else "5420130255174145507"
        cb_data = "ignore" if adm == OWNER_ID else f"del_adm_{idx}"
        kb.append([{"text": text_btn, "icon_custom_emoji_id": icon_id, "callback_data": cb_data, "style": "danger" if adm != OWNER_ID else "primary"}])
    kb.append([{"text": "Add Admin", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_adm", "style": "success"}])
    kb.append([{"text": "ScarFace Permissions", "callback_data": "sfp_perm", "style": "primary"},
               {"text": "ScarFace Activity Log", "callback_data": "sfp_log", "style": "primary"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}])
    return {"inline_keyboard": kb}

def otp_groups_list_keyboard():
    kb = [[{"text": "Edit OTP Button Link", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "edit_otp_link", "style": "primary"}]]
    for idx, fg in enumerate(bot_settings["fw_groups"]):
        kb.append([{"text": f"Group: {fg['chat_id']}", "icon_custom_emoji_id": "5193063022226086560", "callback_data": f"manage_fw_{idx}", "style": "primary"}])
    kb.append([{"text": "Add Forward Group", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_fw", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}])
    return {"inline_keyboard": kb}

def stex_control_keyboard():
    return {"inline_keyboard": [
        [{"text": "Add StexSMS Key", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_stex_key", "style": "success"},
         {"text": "View/Del Keys", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "view_stex_keys", "style": "danger"}],
        [{"text": "Manage StexSMS Services", "icon_custom_emoji_id": "5192739271886282680", "callback_data": "manage_stex_srv", "style": "success"}],
        [{"text": "Search Country", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "stex_search_country", "style": "primary"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def voltx_control_keyboard():
    return {"inline_keyboard": [
        [{"text": "Add Voltx Key", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_voltx_key", "style": "success"},
         {"text": "View/Del Keys", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "view_voltx_keys", "style": "danger"}],
        [{"text": "Manage Voltx Services", "icon_custom_emoji_id": "5192739271886282680", "callback_data": "manage_voltx_srv", "style": "success"}],
        [{"text": "Search Country", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "voltx_search_country", "style": "primary"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def zenex_control_keyboard():
    return {"inline_keyboard": [
        [{"text": "Add Zenex Key", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_zenex_key", "style": "success"},
         {"text": "View/Del Keys", "icon_custom_emoji_id": "5422557736330106570", "callback_data": "view_zenex_keys", "style": "danger"}],
        [{"text": "Manage Zenex Services", "icon_custom_emoji_id": "5192739271886282680", "callback_data": "manage_zenex_srv", "style": "success"}],
        [{"text": "Search Country", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "zenex_search_country", "style": "primary"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "primary"}]
    ]}

def specific_fw_group_keyboard(idx):
    group = bot_settings["fw_groups"][idx]
    kb = []
    for b_idx, btn in enumerate(group.get("buttons", [])):
        kb.append([{"text": f"Del: {btn['text']}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_fwbtn_{idx}_{b_idx}", "style": "danger"}])
    
    kb.append([{"text": "Add Inline Button", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"add_fwbtn_{idx}", "style": "success"}])
    kb.append([{"text": "Delete Entire Group", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"del_fw_{idx}", "style": "danger"}])
    kb.append([{"text": "Back to Groups", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "primary"}])
    return {"inline_keyboard": kb}

def dxa_control_keyboard():
    w_status = "ON" if bot_settings["withdraw_on"] else "OFF"
    sup_status = "ON" if bot_settings.get("support_link") else "OFF"
    grp_status = "ON" if bot_settings.get("w_group") else "OFF"
    proof_status = "ON" if bot_settings.get("proof_group") else "OFF"
    return {"inline_keyboard": [
        [{"text": f"WITHDRAW: {w_status}", "icon_custom_emoji_id": "5348469219761626211", "callback_data": "dxa_toggle_w", "style": "primary"}],
        [{"text": f"MIN WITHDRAW: {bot_settings['min_withdraw']}", "icon_custom_emoji_id": "5352877703043258544", "callback_data": "dxa_min_w", "style": "success"},
         {"text": f"OTP REWARD: {bot_settings['otp_reward']}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "dxa_otp_r", "style": "primary"}],
        [{"text": f"REFER REWARD: {bot_settings['refer_reward']}", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "dxa_ref_r", "style": "success"},
         {"text": f"COOLDOWN: {bot_settings['cooldown']}s", "icon_custom_emoji_id": "5337172996211648018", "callback_data": "dxa_cool", "style": "primary"}],
        [{"text": f"REF OTP BONUS: {bot_settings.get('ref_otp_bonus', REF_OTP_BONUS)}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "dxa_ref_otp_b", "style": "success"},
         {"text": f"REF OTP LIMIT: {bot_settings.get('ref_otp_limit', REF_OTP_BONUS_LIMIT)}", "icon_custom_emoji_id": "5352862640592949843", "callback_data": "dxa_ref_otp_l", "style": "primary"}],
        [{"text": f"REFER NEEDS OTP: {'ON' if bot_settings.get('ref_need_otp', True) else 'OFF'}", "icon_custom_emoji_id": "5420396762189831222", "callback_data": "dxa_toggle_refotp", "style": "success" if bot_settings.get('ref_need_otp', True) else "danger"}],
        [{"text": f"NUM/REQ: {bot_settings['num_req']}", "icon_custom_emoji_id": "5337132498965010628", "callback_data": "dxa_num_req", "style": "success"},
         {"text": f"NUM/SHARE: {bot_settings['num_share']}", "icon_custom_emoji_id": "5352862640592949843", "callback_data": "dxa_num_share", "style": "primary"}],
        [{"text": f"SUPPORT LINK: {sup_status}", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "dxa_sup_link", "style": "success"},
         {"text": "W. METHODS", "icon_custom_emoji_id": "5190899075968441286", "callback_data": "manage_w_methods", "style": "primary"}],
        [{"text": f"W. GROUP: {grp_status}", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "dxa_w_group", "style": "success"},
         {"text": f"PROOF GROUP: {proof_status}", "icon_custom_emoji_id": "5420517437885943844", "callback_data": "dxa_proof_group", "style": "success"}],
        [{"text": f"VOLTX REWARD: {bot_settings.get('voltx_otp_reward', 0.1)}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "dxa_voltx_r", "style": "primary"},
         {"text": f"ZENEX REWARD: {bot_settings.get('zenex_otp_reward', 0.1)}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "dxa_zenex_r", "style": "success"}],
        [{"text": f"STEX REWARD: {bot_settings.get('stex_otp_reward', 0.1)}", "icon_custom_emoji_id": "5190576863226933563", "callback_data": "dxa_stex_r", "style": "primary"},
         {"text": "BOT LOGO ID", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "dxa_bot_logo", "style": "success"}],
        [{"text": "VOLTX LOGO ID", "callback_data": "dxa_logo_voltx", "style": "primary"},
         {"text": "ZENEX LOGO ID", "callback_data": "dxa_logo_zenex", "style": "success"}],
        [{"text": "STEX LOGO ID", "callback_data": "dxa_logo_stex", "style": "primary"},
         {"text": "MANUAL LOGO ID", "callback_data": "dxa_logo_manual", "style": "success"}],
        [{"text": "W. AMOUNTS", "icon_custom_emoji_id": W_MONEY_ICON, "callback_data": "wam_menu", "style": "success"}],
        [{"text": "BACK", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
    ]}

def upload_edit_kb():
    return {"inline_keyboard": [
        [{"text": "Change Country", "icon_custom_emoji_id": "5431786620321817005", "callback_data": "upc_country", "style": "primary"},
         {"text": "Change Service", "icon_custom_emoji_id": "5190751148704833975", "callback_data": "upc_service", "style": "primary"}],
        [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]}

def w_amounts_view():
    am = bot_settings.get("w_amounts") or []
    cur = ", ".join(f"{float(a):g}" for a in am) if am else "— (not set: users can type any amount)"
    txt = (f'<tg-emoji emoji-id="{W_MONEY_ICON}">💰</tg-emoji> <b>WITHDRAW AMOUNTS</b>\n━━━━━━━━━━━━━━━━\n'
           f"Allowed amounts: <b>{cur}</b>\n\n"
           "ইউজাররা শুধু এই অ্যামাউন্টগুলো থেকেই উইথড্র দিতে পারবে (বাটন আকারে)।")
    kb = {"inline_keyboard": [
        [{"text": "Set Amounts", "icon_custom_emoji_id": "5352585194295564660", "callback_data": "wam_set", "style": "success"},
         {"text": "Reset (typed amount)", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "wam_clear", "style": "danger"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "dxa_control", "style": "danger"}]]}
    return render_body_text(txt), kb

def w_methods_keyboard():
    kb = []
    for idx, m in enumerate(bot_settings["w_methods"]):
        kb.append([{"text": f"Delete: {m}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_wm_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Method", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_wm", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "dxa_control", "style": "primary"}])
    return {"inline_keyboard": kb}

def sub_admin_keyboard():
    status_text = "ON" if bot_settings.get("sub_on") else "OFF"
    status_icon = "5352694861990501856" if bot_settings.get("sub_on") else "5318840353510408444"
    return {"inline_keyboard": [
        [{"text": f"STATUS: {status_text}", "icon_custom_emoji_id": status_icon, "callback_data": "sub_toggle", "style": "success" if bot_settings.get("sub_on") else "danger"}],
        [{"text": "Manage Plans", "icon_custom_emoji_id": "5352862640592949843", "callback_data": "sub_manage_plans", "style": "primary"}],
        [{"text": "Payment Methods", "icon_custom_emoji_id": "5190899075968441286", "callback_data": "sub_manage_payment", "style": "primary"}],
        [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
    ]}

def sub_plans_keyboard():
    kb = []
    for idx, p in enumerate(bot_settings.get("sub_plans", [])):
        kb.append([{"text": f"Delete: {p['days']} Days — {p['price']} ৳", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"sub_delplan_{idx}", "style": "danger"}])
    kb.append([{"text": "Add Plan", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "sub_addplan", "style": "success"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sub_admin_main", "style": "primary"}])
    return {"inline_keyboard": kb}

def sub_payment_keyboard():
    pay = bot_settings.get("sub_payment", {})
    kb = []
    for m in ["bKash", "Nagad", "Binance"]:
        val = pay.get(m) or "Not Set"
        kb.append([{"text": f"{m}: {val}", "icon_custom_emoji_id": "5190899075968441286", "callback_data": f"sub_setpay_{m}", "style": "primary"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sub_admin_main", "style": "danger"}])
    return {"inline_keyboard": kb}

def typed_panels_list_keyboard(p_type):
    kb = []
    for idx, p in enumerate(bot_settings["panels"]):
        if p.get("type", "API Panel") != p_type: continue
        action_text = f"Turn OFF {p['name']}" if p['status'] == 'ON' else f"Turn ON {p['name']}"
        action_icon = "5318840353510408444" if p['status'] == 'ON' else "5192812028632274956"
        icon_id = "5420155432272438703" 
        kb.append([
            {"text": action_text, "icon_custom_emoji_id": action_icon, "callback_data": f"tog_pnl_{idx}", "style": "danger" if p['status'] == 'ON' else "success"},
            {"text": f"{p['name']}", "icon_custom_emoji_id": icon_id, "callback_data": f"conf_pnl_{idx}", "style": "primary"}
        ])
    add_cb = "add_api_panel" if p_type == "API Panel" else "add_cpt_panel"
    kb.append([{"text": "Add New Provider", "icon_custom_emoji_id": "5420323438508155202", "callback_data": add_cb, "style": "success"}])
    kb.append([{"text": "Delete Provider", "icon_custom_emoji_id": "5336944168944047463", "callback_data": f"list_del_{'api' if p_type=='API Panel' else 'cpt'}", "style": "danger"}])
    kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_panels", "style": "primary"}])
    return {"inline_keyboard": kb}

def panel_config_keyboard(idx):
    p = bot_settings["panels"][idx]
    
    kb = []
    action_text = "Turn OFF" if p['status'] == 'ON' else "Turn ON"
    action_icon = "5318840353510408444" if p['status'] == 'ON' else "5192812028632274956"
    kb.append([{"text": action_text, "icon_custom_emoji_id": action_icon, "callback_data": f"tog_pnl_{idx}", "style": "danger" if p['status'] == 'ON' else "success"}])
    
    if p["type"] != "Auto Captcha Panel":
        rec_count_text = "All (Unlimited)" if p.get('records', 0) == 0 else str(p.get('records'))
        kb.append([{"text": "Set API URL", "icon_custom_emoji_id": "5420517437885943844", "callback_data": f"set_p_api_{idx}", "style": "primary"}])
        kb.append([{"text": "Set Token", "icon_custom_emoji_id": "5353022963132174959", "callback_data": f"set_p_tok_{idx}", "style": "primary"}])
        kb.append([{"text": "🌐 Full API (URL+Token)", "icon_custom_emoji_id": "5420517437885943844", "callback_data": f"set_p_fapi_{idx}", "style": "primary"}])
        kb.append([{"text": f"Set Records Count: {rec_count_text}", "icon_custom_emoji_id": "5192739271886282680", "callback_data": f"set_p_rec_{idx}", "style": "primary"}])
        
    kb.append([{"text": "Test Connection", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"test_p_conn_{idx}", "style": "success"}])
        
    back_data = "manage_api_panels" if p.get("type", "API Panel") == "API Panel" else "manage_cpt_panels"
    kb.append([{"text": "Back to Providers", "icon_custom_emoji_id": "5267490665117275176", "callback_data": back_data, "style": "danger"}])
    return {"inline_keyboard": kb}

def bot_owns_number(num):
    """নাম্বারটা আমাদের বট থেকে কোনো ইউজারকে দেওয়া হয়েছে কিনা (Live Traffic এ শুধু এগুলোই গোনা হয়)"""
    try:
        c = re.sub(r"\D", "", str(num))
        if len(c) < 6: return False
        if find_recent_owner(c): return True
        def _same(a):
            k = re.sub(r"\D", "", str(a))
            return bool(k) and (k == c or (len(k) >= 8 and len(c) >= 8 and (k.endswith(c[-8:]) or c.endswith(k[-8:]))))
        for sess in list(user_active_sessions.values()):
            for n in ((sess or {}).get("nums") or []):
                if _same(n): return True
        for d in (stex_assigned_numbers, voltx_assigned_numbers, zenex_assigned_numbers, bot_settings.get("sf_assigned", {})):
            for k0 in list(d.keys()):
                if _same(k0): return True
    except Exception:
        pass
    return False

def _build_traffic_ui_old():
    global recent_traffic
    current_time = time.time()
    recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]

    combos = {}
    for t in recent_traffic:
        if not t.get("bot"): continue      # শুধু আমাদের বটের ইউজারদের নাম্বারের OTP
        key = (t.get("service", "Unknown"), t.get("iso", "XX"))
        combos[key] = combos.get(key, 0) + 1

    rows = sorted(combos.items(), key=lambda kv: kv[1], reverse=True)[:10]
    txt = "📶 <b>Live Traffic</b>\n\n"
    if not rows:
        txt += "<i>No recent traffic found in the last hour...</i>"
    else:
        top = rows[0][1]
        medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        for i, ((srv, iso), cnt) in enumerate(rows):
            app_full_name, prem_app_html = get_service_info_html(srv)
            c_name = get_flag_info_html(iso, return_full_name=True) if iso and iso != "XX" else "Unknown"
            if c_name == iso: c_name = ISO_COUNTRY_NAMES.get(iso, iso)
            pct = max(1, round(cnt * 100 / top))
            txt += f"<blockquote>{medals[i]} → {prem_app_html} {app_full_name} | {c_name} {get_flag_info_html(iso)} | {pct}%</blockquote>\n"
    txt = render_body_text(txt)
    kb = [[{"text": "Refresh", "icon_custom_emoji_id": "5465368548702446780", "callback_data": "refresh_traffic", "style": "primary"}],
          [{"text": "Close", "callback_data": "close_msg", "style": "danger"}]]
    return txt, {"inline_keyboard": kb}

# ==========================================
# 🌟 LIVE TRAFFIC (১৫ মিনিট): সার্ভিস -> কান্ট্রি -> রেঞ্জ
# Admin Panel > System > "Traffic: Bot Only / All Panel" দিয়ে সোর্স বদলানো যায়
# ==========================================
TRF_WINDOW = 15 * 60

def _trf_entries():
    """শুধু সেই OTP গুলো যেগুলো আমাদের বট ডেলিভার করেছে (ইউজারের ইনবক্সে / OTP গ্রুপে পোস্ট হয়েছে)।
    ডেলিভারি পাইপলাইনে তৈরি এন্ট্রিতে \"bot\" কী থাকে; প্যানেলের কনসোল থেকে আসা কাঁচা হিট-এ থাকে না — সেগুলো বাদ।"""
    now = time.time()
    out = []
    for t in list(recent_traffic):
        if now - t.get("time", 0) > TRF_WINDOW: continue
        if "bot" not in t: continue
        out.append(t)
    return out

def _trf_key(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())[:16] or "other"

def _trf_range(t):
    return re.sub(r"\D", "", str(t.get("real_range") or t.get("number") or ""))[:6]

def _trf_assign(entries):
    """-> (groups [{key,label,count}], assigned [(entry, group_key)])  সবচেয়ে বেশি ৪টা সার্ভিস + বাকিগুলো OTHER"""
    names, cnt = {}, Counter()
    for t in entries:
        raw = str(t.get("service") or "")
        if raw not in names:
            try: nm = get_service_info_html(raw)[0]
            except Exception: nm = raw
            nm = (nm or "").strip()
            names[raw] = "" if nm.lower() in ("", "unknown") else nm
        cnt[names[raw]] += 1
    top = [l for l, _ in cnt.most_common() if l][:4]
    topkeys = {l: _trf_key(l) for l in top}
    assigned, gcount = [], Counter()
    for t in entries:
        k = topkeys.get(names[str(t.get("service") or "")], "other")
        assigned.append((t, k)); gcount[k] += 1
    label_by_key = {topkeys[l]: l for l in top}
    groups = [{"key": k, "label": label_by_key.get(k, "Other"), "count": c} for k, c in gcount.most_common()]
    return groups, assigned

def _trf_prem(g_label, key):
    if key == "other": return "🌐"
    try: return get_service_info_html(g_label)[1]
    except Exception: return ""

def build_traffic_ui():
    global recent_traffic
    now = time.time()
    recent_traffic = [t for t in recent_traffic if now - t.get("time", 0) <= 3600]
    groups, _ = _trf_assign(_trf_entries())
    sep = "━━━━━━━━━━━━"
    txt = f'<tg-emoji emoji-id="5987610583048919551">📶</tg-emoji> <b>15 MINUTE LIVE TRAFFIC</b>\n{sep}\n'
    kb, total = [], 0
    if not groups:
        txt += "\n<i>No OTP traffic in the last 15 minutes...</i>"
    for i, g in enumerate(groups):
        total += g["count"]
        txt += f"<blockquote>{_trf_prem(g['label'], g['key'])} <b>{g['label'].upper()}</b> ➜ 🔥 <b>{g['count']} OTP</b></blockquote>\n"
        txt += ("─ ─ ─ ─ ─ ─ ─ ─\n" if i < len(groups) - 1 else f"{sep}\n")
        kb.append([{"text": f"GET {g['label'].upper()} NUMBER", "icon_custom_emoji_id": _service_icon_id(g["label"]),
                    "callback_data": f"trf_s_{g['key']}", "style": "success"}])
    if groups:
        txt += f"<blockquote>📶 <b>TOTAL</b> ➜ 🔥 <b>{total} OTP</b></blockquote>\n{sep}"
    kb.append([{"text": "Refresh", "icon_custom_emoji_id": "5465368548702446780", "callback_data": "refresh_traffic", "style": "primary"}])
    return render_body_text(txt), {"inline_keyboard": kb}

def traffic_handle_callback(call, chat_id, msg_id, data):
    groups, assigned = _trf_assign(_trf_entries())
    glabel = {g["key"]: g["label"] for g in groups}
    back_icon = "5267490665117275176"
    try:
        if data.startswith("trf_s_"):
            key = data[6:]
            if key not in glabel:
                answer_callback(call["id"], "❌ এই সার্ভিসের নতুন ট্রাফিক নেই।", show_alert=True); return
            cc = Counter(t.get("iso", "XX") for t, k in assigned if k == key)
            btns = []
            for iso, n in cc.most_common(30):
                b = {"text": f"{iso} ➜ {n} OTP", "callback_data": f"trf_c_{key}_{iso}", "style": "primary"}
                fid = _flag_icon_id(iso)
                if fid: b["icon_custom_emoji_id"] = fid
                btns.append(b)
            rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
            rows.append([{"text": "Back", "icon_custom_emoji_id": back_icon, "callback_data": "refresh_traffic", "style": "danger"}])
            label = glabel[key]
            edit_message(chat_id, msg_id, render_body_text(
                f"📶 <b>Explore Service:</b> {_trf_prem(label, key)} <b>{label}</b>\n\n<i>Select a country to view available ranges:</i>"),
                reply_markup={"inline_keyboard": rows})
        elif data.startswith("trf_c_"):
            _, _, key, iso = data.split("_", 3)
            if key not in glabel:
                answer_callback(call["id"], "❌ এই সার্ভিসের নতুন ট্রাফিক নেই।", show_alert=True); return
            rc = Counter(_trf_range(t) for t, k in assigned if k == key and t.get("iso", "XX") == iso)
            rc.pop("", None)
            btns = [{"text": f"{r} ({n})", "copy_text": {"text": r}, "style": "primary"} for r, n in rc.most_common(20)]
            rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
            rows.append([{"text": "Back", "icon_custom_emoji_id": back_icon, "callback_data": f"trf_s_{key}", "style": "danger"}])
            label = glabel[key]
            edit_message(chat_id, msg_id, render_body_text(
                f"📶 <b>Ranges for</b> {_trf_prem(label, key)} <b>{label}</b> - {get_flag_info_html(iso)} <b>{iso}</b>\n\n<i>Click on any range to copy it.</i>"),
                reply_markup={"inline_keyboard": rows})
    except Exception as e:
        print(f"traffic callback error: {e}", flush=True)


# ==========================================
# 🌟 CUSTOM OTP DESIGNS — Admin Panel > OTP DESIGN > Custom Designs
# স্ক্রিনশট দেখে Claude যে JSON কোড দেয়, সেটা পেস্ট করলেই নতুন ডিজাইন তৈরি হয়। আগের ১-৬ ডিজাইন যেমন ছিল তেমনই থাকে।
# ==========================================
CD_HTML_KEYS = {"flag", "service_icon"}

def _cd_esc(v):
    return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def cd_fill(tpl, ctx, html_mode=True):
    def rep(m):
        k = m.group(1)
        if k not in ctx: return ""
        if k in CD_HTML_KEYS: return str(ctx[k]) if html_mode else ""
        return _cd_esc(ctx[k]) if html_mode else str(ctx[k])
    return re.sub(r"\{(\w+)\}", rep, str(tpl or ""))

def cd_icon(v, ctx=None):
    v = str(v or "").strip()
    if not v: return None
    if v == "service":   # যে সার্ভিসের OTP এসেছে, তার প্রিমিয়াম আইকন (WhatsApp হলে WhatsApp লোগো) অটো বসবে
        m = re.search(r'emoji-id="(\d+)"', str((ctx or {}).get("service_icon", "")))
        return m.group(1) if m else None
    al = {"shield": OTP_SHIELD_EMOJI_ID, "key": "5353022963132174959", "bot": "5789428375261023681",
          "channel": "5352877703043258544", "logo": bot_settings.get("bot_logo_emoji_id")}
    if v in al: return al[v]
    return v if v.isdigit() else None

def cd_active(target):
    cid = bot_settings.get("otp_custom_active" if target == "inbox" else "group_custom_active", "")
    d = (bot_settings.get("custom_otp_designs") or {}).get(cid) if cid else None
    return d if d and d.get("target") == target else None

def cd_ctx(app_full_name="", prem_app_html="", iso="", display_num="", otp=None, reward=None, balance=None, full_sms=None, lang=None, flag_html=None, cname=None):
    d = re.sub(r"\D", "", str(display_num))
    if flag_html is None:
        try: flag_html, cname = _otp_flag_country(iso, display_num)
        except Exception: flag_html, cname = "", iso
    def _m(x):
        try: return _fmt_bdt(float(x))
        except Exception: return ""
    return {"flag": flag_html or "", "service_icon": prem_app_html or "", "service": app_full_name or "", "iso": iso or "",
            "country": cname or "", "number": display_num or "", "number_plain": d,
            "number_masked": (f"{d[:4]}DVL{d[-3:]}" if len(d) >= 7 else d),
            "number_dvl": (f"{d[:3]}❖DVL❖{d[-3:]}" if len(d) >= 7 else d), "prefix": d[:7],
            "otp": otp or "", "reward": _m(reward) if reward is not None else "", "balance": _m(balance) if balance is not None else "",
            "full_sms": full_sms or "", "lang": lang or "", "time": time.strftime("%H:%M:%S"),
            "bot_link": BOT_LINK, "channel_link": MAIN_CHANNEL_LINK, "bot_username": BOT_USERNAME}

def cd_buttons(d, ctx, fw_buttons=None, extra=False):
    rows = []
    for row in (d.get("buttons") or []):
        r = []
        for b in row:
            txt = cd_fill(b.get("text", ""), ctx, html_mode=False).strip()
            if not txt: continue
            o = {"text": txt[:64]}
            if b.get("copy"): o["copy_text"] = {"text": cd_fill(b["copy"], ctx, html_mode=False)[:256]}
            elif b.get("url"): o["url"] = cd_fill(b["url"], ctx, html_mode=False)
            else: o["callback_data"] = "ignore"
            ic = cd_icon(b.get("icon"), ctx)
            if ic: o["icon_custom_emoji_id"] = ic
            if b.get("style") in ("primary", "success", "danger"): o["style"] = b["style"]
            r.append(o)
        if r: rows.append(r)
    if extra and fw_buttons:
        row = []
        for btn in fw_buttons:
            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
            row.append(b_obj)
            if len(row) == 2: rows.append(row); row = []
        if row: rows.append(row)
    return rows

def cd_effect(d):
    return {"fire": OTP_EFFECT_FIRE, "confetti": OTP_EFFECT_CONFETTI}.get(str((d or {}).get("effect", "")).lower())

CD_HELP = (
    "📖 <b>Placeholders</b>\n\n"
    "<code>{flag}</code> প্রিমিয়াম ফ্ল্যাগ • <code>{service_icon}</code> সার্ভিস আইকন\n"
    "<code>{service}</code> সার্ভিসের নাম • <code>{iso}</code> • <code>{country}</code>\n"
    "<code>{number}</code> (+8801..) • <code>{number_plain}</code> • <code>{number_masked}</code> • <code>{number_dvl}</code> • <code>{prefix}</code>\n"
    "<code>{otp}</code> • <code>{reward}</code> • <code>{balance}</code> • <code>{full_sms}</code> • <code>{lang}</code> • <code>{time}</code>\n"
    "<code>{bot_link}</code> • <code>{channel_link}</code> • <code>{bot_username}</code>\n\n"
    "প্রিমিয়াম ইমোজি: <code>&lt;tg-emoji emoji-id=\"ID\"&gt;🔥&lt;/tg-emoji&gt;</code>\n\n"
    "<b>Format:</b>\n<code>{\"name\":\"My Design\",\"target\":\"inbox\",\"text\":\"{flag} {service_icon} {number}\\nOTP: {otp}\","
    "\"buttons\":[[{\"text\":\"{otp}\",\"copy\":\"{otp}\",\"style\":\"success\",\"icon\":\"shield\"}]],\"effect\":\"fire\"}</code>\n\n"
    "target = inbox (ইউজারের OTP) অথবা group (OTP গ্রুপ) • আইকন = shield/key/bot/channel/logo/service বা প্রিমিয়াম ইমোজি আইডি"
)

def cd_menu_view():
    ds = bot_settings.get("custom_otp_designs") or {}
    act_i, act_g = bot_settings.get("otp_custom_active", ""), bot_settings.get("group_custom_active", "")
    txt = ("🎨 <b>CUSTOM OTP DESIGNS</b>\n\nনতুন ডিজাইন যোগ করতে <b>Add</b> চাপুন, তারপর Claude-এর দেওয়া কোড পেস্ট করুন।\n"
           "ডিজাইনে ট্যাপ করলে চালু/বন্ধ হবে। বন্ধ থাকলে আগের ডিফল্ট ডিজাইন চলবে।\n")
    if not ds: txt += "\n<i>এখনো কোনো কাস্টম ডিজাইন নেই।</i>"
    rows = []
    for cid, d in ds.items():
        on = cid in (act_i, act_g)
        rows.append([{"text": f"{'✅' if on else '⚪'} {d.get('name', cid)} • {str(d.get('target','')).upper()}", "callback_data": f"cdz_use_{cid}", "style": "success" if on else "primary"},
                     {"text": "🗑", "callback_data": f"cdz_del_{cid}", "style": "danger"}])
    rows.append([{"text": "Add Custom Design", "callback_data": "cdz_add", "style": "success"}, {"text": "Placeholders", "callback_data": "cdz_help", "style": "primary"}])
    rows.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "otpd_menu", "style": "danger"}])
    return render_body_text(txt), {"inline_keyboard": rows}

def cd_validate(spec):
    if not isinstance(spec, dict): return "JSON এর ভেতরে { ... } অবজেক্ট থাকতে হবে।"
    if not str(spec.get("text", "")).strip(): return "\"text\" খালি।"
    if len(str(spec["text"])) > 3500: return "\"text\" অনেক বড়।"
    if spec.get("target") not in ("inbox", "group"): return "\"target\" হবে inbox অথবা group।"
    bt = spec.get("buttons")
    if bt is not None:
        if not isinstance(bt, list) or len(bt) > 6: return "\"buttons\" হবে সর্বোচ্চ ৬ সারির লিস্ট।"
        for row in bt:
            if not isinstance(row, list) or not row or len(row) > 4 or not all(isinstance(b, dict) for b in row):
                return "প্রতিটা বাটন সারি হবে অবজেক্টের লিস্ট (সর্বোচ্চ ৪টা)।"
    return None

def cd_sample_ctx():
    name, prem = get_service_info_html("Facebook")
    return cd_ctx(name, prem, "BD", "+8801712345678", otp="123456", reward=0.5, balance=12.34, full_sms="Facebook code 123456", lang="Bangla")

def cd_send_preview(chat_id, d):
    ctx = cd_sample_ctx()
    return send_message(chat_id, render_body_text(cd_fill(d.get("text", ""), ctx)),
                        reply_markup={"inline_keyboard": cd_buttons(d, ctx, extra=False)}, effect_id=cd_effect(d) if d.get("target") == "inbox" else None)

def cdz_handle_message(chat_id, msg, text):
    raw = (text or "").strip()
    raw = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", raw).strip()
    cancel = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cdz_menu", "style": "danger"}]]}
    try: spec = json.loads(raw)
    except Exception as e:
        send_message(chat_id, render_body_text(f"❌ JSON ঠিক নেই: <code>{_cd_esc(str(e))[:150]}</code>\nকোডটা পুরো কপি করে আবার পাঠান।"), reply_markup=cancel); return
    err = cd_validate(spec)
    if err:
        send_message(chat_id, render_body_text(f"❌ {_cd_esc(err)}"), reply_markup=cancel); return
    d = {"name": str(spec.get("name") or "Custom")[:24], "target": spec["target"], "text": str(spec["text"]),
         "buttons": spec.get("buttons"), "effect": spec.get("effect", ""), "extra_buttons": bool(spec.get("extra_buttons", True))}
    res = cd_send_preview(chat_id, d)
    if isinstance(res, dict) and not res.get("ok", True):
        send_message(chat_id, render_body_text(f"❌ টেলিগ্রাম এই ডিজাইন নেয়নি: <code>{_cd_esc(res.get('description', ''))[:200]}</code>\n(HTML ট্যাগ বা আইকন আইডি চেক করুন)"), reply_markup=cancel); return
    ds = bot_settings.setdefault("custom_otp_designs", {})
    n = 1
    while f"c{n}" in ds: n += 1
    ds[f"c{n}"] = d
    save_db()
    user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
    t, k = cd_menu_view()
    send_message(chat_id, render_body_text("✅ <b>ডিজাইন সেভ হয়েছে।</b> ওপরের মেসেজটা প্রিভিউ। চালু করতে নিচে ডিজাইনে ট্যাপ করুন।"))
    send_message(chat_id, t, reply_markup=k)

def cdz_handle_callback(call, chat_id, msg_id, data):
    ds = bot_settings.setdefault("custom_otp_designs", {})
    if data == "cdz_menu":
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
    elif data == "cdz_add":
        user_states[chat_id] = "wait_custom_design"
        edit_message(chat_id, msg_id, render_body_text("🎨 <b>Add Custom Design</b>\n\nClaude-এর দেওয়া JSON কোড এখানে পেস্ট করে পাঠান।"),
                     reply_markup={"inline_keyboard": [[{"text": "Placeholders", "callback_data": "cdz_help", "style": "primary"}],
                                                      [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cdz_menu", "style": "danger"}]]})
        return
    elif data == "cdz_help":
        send_message(chat_id, render_body_text(CD_HELP)); return
    elif data.startswith("cdz_use_"):
        cid = data[8:]
        d = ds.get(cid)
        if d:
            key = "otp_custom_active" if d["target"] == "inbox" else "group_custom_active"
            bot_settings[key] = "" if bot_settings.get(key) == cid else cid
            save_db()
            if bot_settings.get(key) == cid:
                cd_send_preview(chat_id, d)
    elif data.startswith("cdz_del_"):
        cid = data[8:]
        ds.pop(cid, None)
        for key in ("otp_custom_active", "group_custom_active"):
            if bot_settings.get(key) == cid: bot_settings[key] = ""
        save_db()
    t, k = cd_menu_view()
    edit_message(chat_id, msg_id, t, reply_markup=k)


# ==========================================
# Message Handler
# ==========================================
def handle_message(msg):
    try:
        try:
            if msg.get("text"): msg["text"] = tr_reverse_menu(msg["text"])
        except Exception: pass
        try: _remember_name(msg.get("from"))
        except Exception: pass
        if sf_handle_message(msg): return
        if bulk_handle_message(msg): return
        if _sa_guard_message(msg): _sa_run("msg", msg)
        else: _handle_message_inner(msg)
    except Exception as e:
        import traceback
        print(f"💥 handle_message CRASH: {e}\n{traceback.format_exc()}")

def _handle_message_inner(msg):
    global total_uploaded_stats
    chat_id = msg["chat"]["id"]
    chat_type = msg["chat"].get("type", "private")
    
    if chat_type != "private":
        return

    # 🌐 অনুবাদ কনটেক্সট (অ্যাডমিন-প্যানেলের মেসেজ অনুবাদ হবে না)
    _tl_ctx.cid = chat_id
    _tl_ctx.skip = False
    try:
        _t0 = msg.get("text") or ""
        _st0 = user_states.get(chat_id)
        if is_admin(chat_id) and (_t0 == "Admin Panel" or (_st0 and _st0 not in _SA_USER_STATES and not str(_st0).startswith("wait_sub_"))):
            _tl_ctx.skip = True
    except Exception:
        pass

    # 🌟 Maintenance mode: অ্যাডমিন ছাড়া সবাইকে মেইনটেন্যান্স মেসেজ
    if bot_settings.get("maintenance") and not is_admin(chat_id):
        send_message(chat_id, "🛠 <b>The bot is currently under maintenance.</b>\nPlease try again after some time.")
        return

    # 🌟 Owner: /backup আর /restore
    if chat_id == OWNER_ID:
        _t = (msg.get("text") or "").strip().lower()
        if _t == "/backup":
            threading.Thread(target=send_backup, args=(chat_id,), daemon=True).start()
            return
        if msg.get("document") and (msg.get("caption") or "").strip().lower().startswith("/restore"):
            restore_from_document(chat_id, msg["document"])
            return

    # 🌟 Augestel Webhook: /awsecret <signing-secret>  |  /awsecret off  |  /awstatus   (শুধু OWNER)
    if chat_id == OWNER_ID:
        _awt = (msg.get("text") or "").strip()
        _awl = _awt.lower()
        if _awl.startswith("/awsecret"):
            _parts = _awt.split(maxsplit=1)
            try: delete_message(chat_id, msg["message_id"])   # সিক্রেট যেন চ্যাটে পড়ে না থাকে
            except Exception: pass
            if len(_parts) < 2:
                send_message(chat_id, render_body_text("ব্যবহার: <code>/awsecret আপনার_signing_secret</code>\nবন্ধ করতে: <code>/awsecret off</code>"))
            elif _parts[1].strip().lower() == "off":
                bot_settings["augestel_webhook_secret"] = ""; save_db()
                send_message(chat_id, render_body_text("🔕 Webhook মোড বন্ধ। আগের পোলিং-এ ফিরে গেছে।"))
            else:
                bot_settings["augestel_webhook_secret"] = _parts[1].strip(); save_db()
                send_message(chat_id, render_body_text("✅ Webhook secret সেভ হয়েছে (আপনার মেসেজটা চ্যাট থেকে মুছে দিয়েছি)।\n\n" + aw_status_text()))
            return
        if _awl == "/awstatus":
            send_message(chat_id, render_body_text(aw_status_text()))
            return
        if _awl == "/awdebug":
            send_message(chat_id, render_body_text(aw_debug_text()))
            return

    # 🌟 Live Support: অ্যাডমিন যদি রিলে করা মেসেজে Reply করেন, সেটা সরাসরি ইউজারের কাছে পাঠিয়ে দাও —
    # বাকি সব নরমাল প্রসেসিং শুরুর আগেই এটা চেক হচ্ছে
    reply_to = msg.get("reply_to_message")
    if reply_to and is_admin(chat_id) and reply_to.get("message_id") in support_relay_map:
        target_user = support_relay_map[reply_to["message_id"]]
        if "text" in msg:
            sent = send_message(target_user, render_body_text(f"{PEM['msg']} <b>Support Reply:</b>\n{msg['text']}"))
        elif "photo" in msg:
            sent = send_photo(target_user, msg["photo"][-1]["file_id"], caption=render_body_text(f"{PEM['msg']} <b>Support Reply</b>\n{msg.get('caption', '')}"))
        else:
            sent = None
        if sent and sent.get("ok"):
            send_message(chat_id, render_body_text("✅ Reply sent to user."))
        else:
            send_message(chat_id, render_body_text("❌ Failed to send reply (user may have blocked the bot)."))
        return
        
    text = msg.get("text", "")
    print(f"🔍 Processing: chat_id={chat_id}, text={text[:30]!r}")
    register_user_local(chat_id) # 🌟 Save User locally for Free Broadcasts!

    if is_user_banned(chat_id):
        send_message(chat_id, render_body_text("🚫 <b>You are banned from using this bot!</b>\nIf you think this is a mistake, please contact support."))
        return

    t_banned, t_until = is_temp_banned(chat_id)
    if t_banned:
        mins_left = max(1, int((t_until - datetime.utcnow()).total_seconds() // 60) + 1)
        send_message(chat_id, render_body_text(f"⏳ <b>You are temporarily banned!</b>\nTaking too many numbers without receiving OTPs triggers a cooldown ban.\n\n🕐 Try again in ~{mins_left} minute(s)."))
        return
    
    # --- REFERRAL FIX: Save inviter BEFORE Force Join ---
    if text.startswith("/start"):
        parts = text.split()
        if len(parts) > 1 and parts[1].isdigit():
            inviter = int(parts[1])
            if inviter != chat_id:
                # 🌟 আগে "row exists?" চেক করা হতো, কিন্তু is_user_banned/is_temp_banned এর ভেতরের
                # get_user() কলই নতুন ইউজারের জন্য আগেভাগে DB row বানিয়ে ফেলে (উপরে লাইন 2048/2052-এ),
                # ফলে "row" সবসময় পাওয়া যেত আর referred_by কখনোই সেট হতো না — এটাই রেফার কাউন্ট না বাড়ার আসল কারণ।
                # তাই এখন referred_by ফিল্ড আগে থেকে সেট আছে কিনা সেটাই আসল চেক হিসেবে ব্যবহার করা হচ্ছে।
                conn = get_db_conn()
                u_check = get_user(chat_id)
                if not u_check.get("referred_by"):
                    conn.execute("UPDATE users SET referred_by=?, ref_paid=0 WHERE user_id=?", (str(inviter), str(chat_id)))
                    conn.commit()
                    if str(chat_id) in user_cache:
                        user_cache[str(chat_id)]["referred_by"] = str(inviter)
                        user_cache[str(chat_id)]["ref_paid"] = False
                        
    # 🌐 Language gate: /lang সবসময়; নতুন ইউজার বা অনেকদিন পর ফেরা ইউজার /start দিলে ভাষা জিজ্ঞেস করবে
    if text.strip().lower().startswith("/lang"):
        lang_send_picker(chat_id, pending_start=False)
        return
    if lang_needs_prompt(chat_id, text):
        lang_send_picker(chat_id, pending_start=True)
        return
    touch_activity(chat_id)

    if not check_force_join(chat_id):
        send_force_join_msg(chat_id)
        return

    # 🔒 সাবস্ক্রিপশন গ্লোবাল গেট: সিস্টেম অন থাকলে, সাবস্ক্রাইব না করা পর্যন্ত যা-ই লিখুক না কেন সরাসরি সাবস্ক্রিপশন পেজে যাবে
    current_state = user_states.get(chat_id, "")
    if bot_settings.get("sub_on") and not is_admin(chat_id) and not is_subscribed(chat_id) and not current_state.startswith("wait_sub_") and current_state != "wait_for_sub_screenshot":
        txt, kb = build_sub_menu(chat_id, locked=True)
        send_message(chat_id, txt, reply_markup=kb)
        return

    MAIN_MENU_CMDS = ["GET NUMBER", "Search Number", "TRAFFIC", "Refer", "WITHDRAWAL", "SUPPORT", "Admin Panel", "2FA ONLINE", "Profile", "LIVE TRAFFIC", "MY PROFILE", "MY ACCOUNT", "LEADERBOARD", "BOT DEVELOPER", "Ws Checker"]
    
    is_main_cmd = False
    if text in MAIN_MENU_CMDS or text.startswith("/start"):
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        is_main_cmd = True
    
    if chat_id in user_states and not is_main_cmd:
        state = user_states[chat_id]

        # 🌟 Ws Checker: নম্বর/ফাইল ইনপুট স্টেট
        if state in ("wait_ws_phone", "wait_ws_numbers"):
            ws_handle_state_message(chat_id, state, msg, text)
            return
        if state == "wait_custom_design":
            cdz_handle_message(chat_id, msg, text)
            return

        # 🌟 Live Support: ইউজার live chat মোডে থাকলে, তার যেকোনো মেসেজ (টেক্সট/ছবি) সব অ্যাডমিনের কাছে রিলে হবে
        if state == "in_live_support":
            full_name = msg.get("from", {}).get("first_name", "User")
            username = msg.get("from", {}).get("username", "")
            uname_txt = f"@{username}" if username else "N/A"
            header = (f"{PEM['msg']} <b>Live Support Message</b>\n"
                      f"👤 <a href='tg://user?id={chat_id}'>{full_name}</a> | {uname_txt} | ID: <code>{chat_id}</code>\n"
                      f"↩️ এই মেসেজে Reply করে উত্তর দিন\n➖➖➖➖➖➖➖➖")
            for adm in bot_settings.get("admins", []) + ([OWNER_ID] if OWNER_ID not in bot_settings.get("admins", []) else []):
                if "photo" in msg:
                    r = send_photo(adm, msg["photo"][-1]["file_id"], caption=render_body_text(f"{header}\n{msg.get('caption', '')}"))
                elif text:
                    r = send_message(adm, render_body_text(f"{header}\n{text}"))
                else:
                    r = None
                if r and r.get("ok"):
                    support_relay_map[r["result"]["message_id"]] = chat_id
            send_message(chat_id, render_body_text(f"{PEM['ok']} Message sent to support. Please wait for a reply."))
            return

        # 🌟 Auto Captcha Panel Setup Flow 
        if state == "wait_for_cpanel_url" and text:
            temp_data[chat_id]["p_data"]["login_url"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_user"
            send_message(chat_id, render_body_text("2️⃣ <b>Username</b>\n➡️ Panel এর Username দিন:"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_user" and text:
            temp_data[chat_id]["p_data"]["username"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_pass"
            send_message(chat_id, render_body_text("3️⃣ <b>Password</b>\n➡️ Panel এর Password দিন:"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_pass" and text:
            temp_data[chat_id]["p_data"]["password"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_msg_link"
            send_message(chat_id, render_body_text("4️⃣ <b>Message Link</b>\n➡️ যেখান থেকে SMS/OTP ডাটা (JSON) আসবে সেই Link দিন:"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_msg_link" and text:
            temp_data[chat_id]["p_data"]["msg_link"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_num_col_name"
            send_message(chat_id, render_body_text("5️⃣ <b>Number Column Name</b>\n➡️ Data তে Number column এর নাম কী? (যেমন: number, phone):"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_num_col_name" and text:
            temp_data[chat_id]["p_data"]["num_col_name"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_num_col_idx"
            send_message(chat_id, render_body_text("6️⃣ <b>Number Column Serial</b>\n➡️ Number Column এর Serial Number কত? (যেমন: 3, 5):"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_num_col_idx" and text:
            if text.isdigit():
                temp_data[chat_id]["p_data"]["num_col_idx"] = int(text)
                user_states[chat_id] = "wait_for_cpanel_msg_col_name"
                send_message(chat_id, render_body_text("7️⃣ <b>Message Column Name</b>\n➡️ Message/OTP column এর নাম কী? (যেমন: message, sms):"), reply_markup=get_cancel_kb())
            else:
                 send_message(chat_id, render_body_text("❌ Please enter a valid number serial!"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_msg_col_name" and text:
            temp_data[chat_id]["p_data"]["msg_col_name"] = text.strip()
            user_states[chat_id] = "wait_for_cpanel_msg_col_idx"
            send_message(chat_id, render_body_text("8️⃣ <b>Message Column Serial</b>\n➡️ Message Column এর Serial Number কত? (যেমন: 5, 7):"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_cpanel_msg_col_idx" and text:
            if text.isdigit():
                temp_data[chat_id]["p_data"]["msg_col_idx"] = int(text)
                temp_data[chat_id]["p_data"]["login_status"] = "⏳ Pending Auto-Login..."
                
                # Save the panel configuration
                bot_settings["panels"].append(temp_data[chat_id]["p_data"])
                save_db()
                
                send_message(chat_id, render_body_text(f"{PEM['ok']} <b>Auto Captcha Panel Added Successfully!</b>\nবট এখন থেকে নিজেই ব্যাকগ্রাউন্ডে ক্যাপচা সলভ করে লগিন করে নিবে।"), reply_markup=main_menu(chat_id))
                
                msg_id = temp_data[chat_id]["msg_id"]
                handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_cpt_panels", "id": "internal"})
                
                del user_states[chat_id]
                del temp_data[chat_id]
            else:
                 send_message(chat_id, render_body_text("❌ Please enter a valid number serial!"), reply_markup=get_cancel_kb())
            return

        # --- User Control Center (unique ban / balance / stats system) ---
        elif state == "wait_for_um_ctl_find" and text:
            uid_found = um_find_user(text)
            if not uid_found:
                send_message(chat_id, render_body_text("❌ User not found! Send a valid <b>Chat ID</b> or <b>@username</b> (the user must have started the bot):"), reply_markup=get_cancel_kb())
                return
            txt_, kb_ = um_profile_view(uid_found)
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            send_message(chat_id, txt_, reply_markup=kb_)
            return

        elif state == "wait_for_um_ctl_amt" and text:
            td_ = temp_data.get(chat_id) or {}
            target = td_.get("target"); sign = td_.get("sign", 1)
            if not target:
                user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
                return
            try:
                amt = abs(float(text.strip()))
                if amt <= 0: raise ValueError
            except Exception:
                send_message(chat_id, render_body_text("❌ Invalid amount! Send a number, e.g. 50"), reply_markup=get_cancel_kb())
                return
            if sign < 0 and amt > float(get_user(target).get("balance", 0.0)) + 1e-9:
                send_message(chat_id, render_body_text(f"❌ Cannot remove {amt:g} ৳ — user only has {float(get_user(target).get('balance', 0.0)):.2f} ৳. Send a smaller amount:"), reply_markup=get_cancel_kb())
                return
            update_balance(target, sign * amt)
            try: send_message(int(target), render_body_text(f"🔔 Your balance has been adjusted by <b>{sign * amt:+g} ৳</b> by an Admin."))
            except Exception: pass
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            txt_, kb_ = um_profile_view(target)
            send_message(chat_id, render_body_text(f"{PEM['ok']} {sign * amt:+g} ৳ applied to <code>{target}</code>."))
            send_message(chat_id, txt_, reply_markup=kb_)
            return

        # --- User Management Flows ---
        elif state == "wait_for_um_bal_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID! Please send a numeric User ID."), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            u_data = get_user(target_uid)
            current_bal = u_data.get('balance', 0.0)
            temp_data[chat_id]["target_uid"] = target_uid
            user_states[chat_id] = "wait_for_um_bal_amt"
            temp_data[chat_id].pop("sign", None)
            user_states[chat_id] = "wait_for_um_bal_choice"
            send_message(chat_id, render_body_text(f"✅ User found!\n🆔 ID: <code>{target_uid}</code>\n💰 Current Balance: {current_bal:.2f} ৳\n\nWhat do you want to do?"), reply_markup={"inline_keyboard": [
                [{"text": "➕ PLUS (Add Balance)", "callback_data": "um_bal_add", "style": "success"},
                 {"text": "➖ MINUS (Remove Balance)", "callback_data": "um_bal_sub", "style": "danger"}],
                [{"text": "Cancel", "callback_data": "cancel_state", "style": "danger"}]]})
            return

        elif state == "wait_for_um_bal_amt" and text:
            try:
                amt = float(text.strip())
                sign = temp_data[chat_id].get("sign")
                if sign:
                    amt = abs(amt) * sign
                target_uid = temp_data[chat_id]["target_uid"]
                if amt < 0 and abs(amt) > float(get_user(target_uid).get("balance", 0.0)) + 1e-9:
                    send_message(chat_id, render_body_text(f"❌ Cannot remove {abs(amt):g} ৳ — user only has {float(get_user(target_uid).get('balance', 0.0)):.2f} ৳. Send a smaller amount:"), reply_markup=get_cancel_kb())
                    return
                update_balance(target_uid, amt)
                _verb = "added to" if amt >= 0 else "removed from"
                send_message(chat_id, render_body_text(f"{PEM['ok']} {abs(amt):g} ৳ {_verb} {target_uid}! New balance: {float(get_user(target_uid).get('balance', 0.0)):.2f} ৳"), reply_markup=main_menu(chat_id))
                send_message(target_uid, render_body_text(f"🔔 Your balance has been adjusted by <b>{amt:+g} ৳</b> by an Admin."))
                del user_states[chat_id]
                del temp_data[chat_id]
            except ValueError:
                send_message(chat_id, render_body_text("❌ Invalid amount! Please send a number."), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_ust_uid" and text:
            uid_s = text.strip()
            det = ust_user_detail(uid_s) if uid_s.isdigit() else None
            if not det:
                send_message(chat_id, render_body_text("❌ User not found! Send a valid User ID:"), reply_markup=get_cancel_kb())
                return
            send_message(chat_id, det, reply_markup={"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "ust_main", "style": "danger"}]]})
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            return

        elif state == "wait_for_um_ban_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID!"), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            u_data = get_user(target_uid)
            current_status = u_data.get("banned", False)
            new_status = not current_status
            conn = get_db_conn()
            conn.execute("UPDATE users SET banned=? WHERE user_id=?", (1 if new_status else 0, str(target_uid)))
            # 🌟 আনব্যান করলে অটো-ব্যান (temp ban) আর escalation লেভেলও রিসেট হয়ে যাবে
            if not new_status:
                conn.execute("UPDATE users SET temp_ban_until=NULL, ban_escalation_level=0 WHERE user_id=?", (str(target_uid),))
            conn.commit()
            if str(target_uid) in user_cache:
                user_cache[str(target_uid)]["banned"] = new_status
                if not new_status:
                    user_cache[str(target_uid)]["temp_ban_until"] = None
                    user_cache[str(target_uid)]["ban_escalation_level"] = 0

            user_banned_cache[target_uid] = {'banned': new_status, 'time': time.time()}

            status_text = "BANNED 🚫" if new_status else "UNBANNED ✅ (auto-ban cleared too)"
            send_message(chat_id, render_body_text(f"✅ User {target_uid} has been {status_text}!"), reply_markup=main_menu(chat_id))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_um_prof_uid" and text:
            target_uid_str = text.strip()
            if not target_uid_str.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid ID!"), reply_markup=get_cancel_kb())
                return
            target_uid = int(target_uid_str)
            data = get_user(target_uid)
            is_verified = True if data.get('total_otps', 0) > 0 else data.get('verified', False)
            prof_text = f"""➖➖➖➖➖➖➖➖
👤 <b>USER PROFILE</b>
➖➖➖➖➖➖➖➖
🆔 ID: <code>{target_uid}</code>
💰 Balance: {data.get('balance', 0.0)} ৳
🤝 Total Refers: {data.get('total_refers', 0)}
🔐 Total OTPs: {data.get('total_otps', 0)}
✅ Verified: {is_verified}
🚫 Banned: {data.get('banned', False)}
➖➖➖➖➖➖➖➖"""
            kb = {"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "user_management", "style": "primary"}]]}
            send_message(chat_id, render_body_text(prof_text), reply_markup=kb)
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        # --- Menu Design Flow ---
        elif state == "wait_for_menu_text" and text:
            try:
                menu_key = temp_data[chat_id]["menu_key"]
                formatted_html_text = extract_premium_html(msg)
                
                bot_settings["custom_messages"][menu_key]["text"] = formatted_html_text
                save_db()
                
                delete_message(chat_id, msg["message_id"])
                
                preview_text = render_body_text(formatted_html_text)
                success_text = f"{PEM['ok']} <b>Message Body Updated successfully!</b>\n\n🎨 <b>Editing: {menu_key.upper()}</b>\n\nPreview of current Text:\n{preview_text}"
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(success_text), reply_markup=menu_edit_options_keyboard(menu_key))
            except Exception as e:
                send_message(chat_id, f"❌ Error saving text: {e}")
            finally:
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            return
            
        elif state == "wait_for_menu_btn" and text:
            try:
                menu_key = temp_data[chat_id]["menu_key"]
                if "-" in text:
                    parts = text.split("-", 1)
                    btn_text = parts[0].strip()
                    btn_url = parts[1].strip()
                    
                    emoji_id = None
                    emoji_char = ""
                    for ent in msg.get("entities", []):
                        if ent.get("type") == "custom_emoji":
                            emoji_id = ent.get("custom_emoji_id")
                            offset = ent.get("offset", 0)
                            length = ent.get("length", 0)
                            b_text = text.encode('utf-16-le')
                            emoji_char = b_text[offset*2:(offset+length)*2].decode('utf-16-le')
                            break
                            
                    if emoji_char:
                        btn_text = btn_text.replace(emoji_char, "").strip()
                        
                    btn_data = {"text": btn_text, "url": btn_url, "style": "primary"}
                    if emoji_id:
                        btn_data["icon_custom_emoji_id"] = emoji_id
                        
                    bot_settings["custom_messages"][menu_key]["buttons"].append(btn_data)
                    save_db()
                    delete_message(chat_id, msg["message_id"])
                    edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"{PEM['gear']} <b>Edit Inline Buttons: {menu_key.upper()}</b>"), reply_markup=menu_buttons_list_keyboard(menu_key))
                else:
                    send_message(chat_id, render_body_text(f"{PEM['no']} Invalid format. Use <code>Button Text - https://link.com</code>"))
            except Exception as e:
                 pass
            finally:
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            return

        elif state == "wait_for_test_number" and text:
            temp_data[chat_id]["number"] = text.strip()
            user_states[chat_id] = "wait_for_test_service"
            send_message(chat_id, render_body_text("📝 Send the Service Name (e.g. WhatsApp):"), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_test_service" and text:
            temp_data[chat_id]["service"] = text.strip()
            user_states[chat_id] = "wait_for_test_otp"
            send_message(chat_id, render_body_text("📝 Send the OTP (e.g. 556677):"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_test_otp" and text:
            otp = text.strip()

            srv = temp_data[chat_id]["service"]
            num = temp_data[chat_id]["number"]
            
            masked = mask_number(num)
            prem_flag_html = get_flag_info_html(num)
            char, iso = get_flag_and_code(num)
            app_full_name, prem_app_html = get_service_info_html(srv)
            
            lang_name = "English"
            prefix = num.replace("+", "")[:7]
            # 🌟 FIX: আগে এখানে ভুল ভ্যারিয়েবল (display_msg, যেটা এই ফাংশনে কখনো সেট হতোই না)
            # ব্যবহার হতো, তাই Test Message ফিচারটা আসল OTP গ্রুপ ডিজাইনের সাথে মিলতো না।
            # এখন আসল OTP মেসেজের মতোই একই ডিজাইনে টেস্ট মেসেজ তৈরি হয়।
            unified_message = (
                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                f"✨ <b>OTP Received!</b>\n"
                f"{prem_flag_html} {iso} | {prem_app_html} {masked} {lang_name}\n"
                f"📩 Prefix: <code>{prefix}</code>\n"
                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
            )
            display_msg = render_body_text(unified_message)
            
            for fw in bot_settings["fw_groups"]:
                kb = []
                temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
                for btn in fw.get("buttons", []):
                    b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                    if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                    temp_row.append(b_obj)
                    if len(temp_row) == 2:
                        kb.append(temp_row)
                        temp_row = []
                if temp_row: kb.append(temp_row)
                kb.append([
                                    {"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                                    {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                ])
                send_group_post(fw, display_msg, kb, locals())

                
            temp_data[chat_id]["otp"] = otp
            user_states[chat_id] = "wait_for_test_target"
            send_message(chat_id, render_body_text(
                f"{PEM['ok']} Test message sent to all Forward Groups!\n\n"
                f"📩 Now send the <b>User Chat ID</b> to deliver this OTP card to that user,\n"
                f"or tap <b>Send to Me</b> to get it in your own chat."),
                reply_markup={"inline_keyboard": [
                    [{"text": "Send to Me", "callback_data": "tsend_me", "style": "success"}],
                    [{"text": "Skip / Finish", "callback_data": "cancel_state", "style": "danger"}]]})
            return

        elif state == "wait_for_test_target" and text:
            tid = text.strip()
            if not tid.isdigit():
                send_message(chat_id, render_body_text("❌ Invalid Chat ID! Send a numeric User ID or tap Send to Me."), reply_markup=get_cancel_kb())
                return
            if not get_db_conn().execute("SELECT 1 FROM users WHERE user_id=?", (tid,)).fetchone():
                send_message(chat_id, render_body_text("❌ This user is not in the bot database (they must have started the bot). Send another ID:"), reply_markup=get_cancel_kb())
                return
            ok_, err_ = deliver_test_otp_card(chat_id, int(tid))
            if ok_:
                send_message(chat_id, render_body_text(f"{PEM['ok']} OTP card delivered to <code>{tid}</code>!"), reply_markup=main_menu(chat_id))
                user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            else:
                send_message(chat_id, render_body_text(f"❌ Could not deliver to <code>{tid}</code> ({html.escape(str(err_))}). Send another ID or Cancel:"), reply_markup=get_cancel_kb())
            return

        elif state in ("wait_bon_add", "wait_bon_lim", "wait_bon_rew") and text:
            cfg = bot_settings.setdefault("otp_bonus", {"enabled": True, "period": "daily", "tiers": []})
            tiers = cfg.setdefault("tiers", [])
            td = temp_data.get(chat_id, {})
            nums_in = re.findall(r"\d+(?:\.\d+)?", text)
            err = None
            try:
                if state == "wait_bon_add":
                    if len(nums_in) < 2: raise ValueError
                    lim, rw = int(float(nums_in[0])), float(nums_in[1])
                    if lim <= 0 or rw <= 0: raise ValueError
                    tiers.append({"id": uuid.uuid4().hex[:8], "limit": lim, "reward": rw})
                else:
                    if not nums_in: raise ValueError
                    i = td.get("idx")
                    if i is None or i >= len(tiers): raise ValueError
                    if state == "wait_bon_lim":
                        v = int(float(nums_in[0]))
                        if v <= 0: raise ValueError
                        tiers[i]["limit"] = v
                    else:
                        v = float(nums_in[0])
                        if v <= 0: raise ValueError
                        tiers[i]["reward"] = v
                save_db()
            except ValueError:
                err = "সঠিক সংখ্যা দিন।"
            delete_message(chat_id, msg["message_id"])
            if err:
                send_message(chat_id, render_body_text(f"❌ {err}"), reply_markup=get_cancel_kb())
                return
            user_states.pop(chat_id, None)
            b_txt, b_kb = bonus_menu_view()
            edit_message(chat_id, td.get("msg_id"), render_body_text(b_txt + "\n\n✅ সেভ হয়েছে!"), reply_markup=b_kb)
            return

        elif state == "wait_for_emoji_extract":
            entities = msg.get("entities", [])
            custom_emoji_id = None
            emoji_text = ""
            for ent in entities:
                if ent.get("type") == "custom_emoji":
                    custom_emoji_id = ent.get("custom_emoji_id")
                    offset = ent.get("offset", 0)
                    length = ent.get("length", 0)
                    b_text = msg.get("text", "").encode('utf-16-le')
                    emoji_text = b_text[offset*2:(offset+length)*2].decode('utf-16-le')
                    break
            
            if custom_emoji_id:
                temp_data[chat_id] = {"id": custom_emoji_id, "char": emoji_text}
                user_states[chat_id] = "wait_for_emoji_details"
                send_message(chat_id, render_body_text(f"{PEM['ok']} Emoji ID পাওয়া গেছে: <code>{custom_emoji_id}</code>\n\n📌 এখন এটি সেভ করার জন্য টাইপ এবং নাম লিখুন।\n\n<b>ফরমেট:</b>\n`FLAG | 880 | BD | Bangladesh`\nঅথবা\n`APP | WhatsApp`"), reply_markup=get_cancel_kb())
            else:
                send_message(chat_id, render_body_text(f"{PEM['no']} কোনো Premium Emoji পাওয়া যায়নি! দয়া করে Custom Emoji সেন্ড করুন।"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_emoji_details" and text:
            parts = [p.strip() for p in text.split("|")]
            mode = parts[0].upper()
            eid = temp_data[chat_id]["id"]
            char = temp_data[chat_id]["char"]
            
            if mode == "FLAG" and len(parts) == 4:
                code, iso, name = parts[1], parts[2], parts[3]
                bot_settings["premium_flags"][code] = {"char": char, "iso": iso.upper(), "name": name, "id": eid}
                save_db()
                send_message(chat_id, render_body_text(f"{PEM['ok']} Flag Emoji সেভ হয়েছে!\nCode: {code} | Name: {name}"), reply_markup=emoji_settings_keyboard())
            elif mode == "APP" and len(parts) == 2:
                name = parts[1]
                bot_settings["premium_apps"][name.upper()] = {"char": char, "id": eid, "name": name.title()}
                save_db()
                send_message(chat_id, render_body_text(f"{PEM['ok']} App Emoji সেভ হয়েছে!\nName: {name}"), reply_markup=emoji_settings_keyboard())
            else:
                send_message(chat_id, render_body_text(f"{PEM['no']} ফরম্যাট ভুল!\n\nসঠিক ফরম্যাট:\n`FLAG | 880 | BD | Bangladesh`\n`APP | WhatsApp`"))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state in ["wait_for_flag_txt", "wait_for_app_txt"] and "document" in msg:
            doc = msg["document"]
            if not doc["file_name"].endswith(".txt"):
                send_message(chat_id, render_body_text(f"{PEM['no']} Please upload a .txt file only."))
                return
            file_id = doc["file_id"]
            file_info = requests.get(f"{BASE_URL}/getFile?file_id={file_id}").json()
            file_path = file_info["result"]["file_path"]
            content = requests.get(f"{FILE_URL}{file_path}").text
            
            mode = "flags" if state == "wait_for_flag_txt" else "apps"
            count = 0
            
            if mode == "flags":
                for line in content.splitlines():
                    json_match = re.search(r'(\{.*\})', line)
                    if json_match:
                        try:
                            data = json.loads(json_match.group(1))
                            char = data.get("emoji")
                            eid = data.get("id")
                            
                            prefix_str = line[:json_match.start()].strip()
                            code_match = re.search(r'\((\d+)\)', prefix_str)
                            iso_match = re.search(r'\(([A-Za-z]+)\)', prefix_str)
                            
                            if code_match and iso_match and char and eid:
                                code = code_match.group(1)
                                iso = iso_match.group(1).upper()
                                name = prefix_str.replace(f"({code})", "").replace(f"({iso_match.group(1)})", "").replace(char, "").strip()
                                # 🌟 একই কান্ট্রি কোডে একাধিক দেশ থাকলে (যেমন +47 = Norway / Svalbard) মূল দেশটাই থাকবে, পরের লাইন ওভাররাইট করবে না
                                _old_f = bot_settings["premium_flags"].get(code)
                                _main_iso = CALLING_CODE_ISO.get(code)
                                if _old_f and _main_iso and _old_f.get("iso") == _main_iso and iso != _main_iso:
                                    continue
                                bot_settings["premium_flags"][code] = {"char": char, "iso": iso, "name": name, "id": eid}
                                count += 1
                        except: pass
            else:
                for line in content.splitlines():
                    json_match = re.search(r'(\{.*\})', line)
                    if json_match:
                        try:
                            data = json.loads(json_match.group(1))
                            char = data.get("emoji")
                            eid = data.get("id")
                            
                            name_part = line[:json_match.start()].strip()
                            name = name_part.replace(char, '').strip() if char else name_part
                            
                            if char and eid and name:
                                bot_settings["premium_apps"][name.upper()] = {"char": char, "id": eid, "name": name}
                                count += 1
                        except: pass
            
            save_db()
            send_message(chat_id, render_body_text(f"{PEM['ok']} Successfully loaded {count} Emojis!"), reply_markup=emoji_settings_keyboard())
            del user_states[chat_id]
            return

        elif state == "wait_for_broadcast":
            msg_id = msg["message_id"]
            send_message(chat_id, render_body_text(f"{PEM['ok']} Broadcast started..."))
            threading.Thread(target=broadcast_copymessage, args=(chat_id, msg_id)).start()
            del user_states[chat_id]
            return

        elif state == "wait_for_txt" and ("document" in msg or (text and not text.startswith("/"))):
            if "document" in msg:
                doc = msg["document"]
                file_info = requests.get(f"{BASE_URL}/getFile?file_id={doc['file_id']}").json()
                if not file_info.get("ok"):
                    send_message(chat_id, render_body_text(f"{PEM['no']} File download failed (too big?). Try pasting the numbers as text."))
                    return
                raw = requests.get(f"{FILE_URL}{file_info['result']['file_path']}").content
                nums_found = extract_numbers_from_bytes(raw, doc.get("file_name", ""))
                src_name = (doc.get("file_name") or "file").rsplit(".", 1)[0] + ".txt"
            else:
                nums_found = extract_numbers_from_text(text)
                src_name = f"pasted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            if not nums_found:
                send_message(chat_id, render_body_text(f"{PEM['no']} কোনো নাম্বার পাওয়া যায়নি। আবার পেস্ট/ফাইল দিন।"), reply_markup=get_cancel_kb())
                return
            temp_data[chat_id] = {"numbers": nums_found, "filename": src_name}
            del user_states[chat_id]
            # 🌟 নতুন সিস্টেম: নাম্বার এড করার সময় এখন দুইটা ক্যাটাগরি থেকে একটা বেছে নিতে হবে —
            # আসল সার্ভিস (Facebook/Instagram/Telegram/WhatsApp ইত্যাদি) নাকি আলাদা "OTP WORK" ক্যাটাগরি
            kb = [[
                {"text": "🔵 Real Service", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "up_cat_real", "style": "primary"},
                {"text": "🛠 OTP Work", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "up_cat_work", "style": "success"}
            ]]
            send_message(chat_id, render_body_text(f"{PEM['ok']} <b>{len(nums_found)}</b> নাম্বার পাওয়া গেছে।\n\n📌 এই নাম্বারগুলো কোন ক্যাটাগরির? বেছে নিন:"), reply_markup={"inline_keyboard": kb})
            return

        elif state == "wait_for_service" and text:
            service_name = text.upper().strip()
            # 🌟 "OTP Work" ক্যাটাগরি বেছে নেওয়া হলে সার্ভিসের নামের সাথে " WORK" যোগ করে দেওয়া হয় (যদি আগে থেকে না থাকে),
            # যাতে এটা GET NUMBER মেনুতে অটোমেটিক আলাদা "OTP WORK" সেকশনে দেখায়
            if temp_data[chat_id].get("category") == "work" and "WORK" not in service_name:
                service_name = f"{service_name} WORK"
            temp_data[chat_id]["service"] = service_name
            auto_country = detect_batch_country(temp_data[chat_id].get("numbers", []))
            if auto_country:
                temp_data[chat_id]["country"] = auto_country
                user_states[chat_id] = "wait_for_batch_price"
                default_price = bot_settings.get("otp_reward", 0.0)
                send_message(chat_id, render_body_text(f"{PEM['ok']} Service set.\n🌍 Country (auto): <b>{auto_country}</b>\n\n💰 Enter the OTP reward for this batch (৳ per OTP, e.g. 0.5):\n\n<i>Default was {default_price} ৳</i>\n<i>নাম ভুল হলে নিচের Change বাটন চাপুন।</i>"), reply_markup=upload_edit_kb())
                return
            user_states[chat_id] = "wait_for_country"
            send_message(chat_id, render_body_text(f"{PEM['ok']} Service set.\n\n🌍 দেশ চেনা যায়নি, country name লিখুন (e.g., YEMEN):"), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_country" and text:
            temp_data[chat_id]["country"] = text.upper()
            user_states[chat_id] = "wait_for_batch_price"
            default_price = bot_settings.get("otp_reward", 0.0)
            send_message(chat_id, render_body_text(f"{PEM['ok']} Country set: <b>{html.escape(temp_data[chat_id]['country'])}</b>\n\n💰 Enter the OTP price for this batch (৳ per OTP, e.g. 0.5):\n\n<i>Default was {default_price} ৳</i>"), reply_markup=upload_edit_kb())
            return

        elif state == "wait_for_batch_price" and text:
            try:
                batch_price = float(text.strip())
            except Exception:
                send_message(chat_id, render_body_text("❌ Invalid amount! Send a number, e.g. 0.5"), reply_markup=get_cancel_kb())
                return
            temp_data[chat_id]["batch_price"] = batch_price
            user_states[chat_id] = "wait_for_batch_perm"
            cur_pu = get_per_user_count(temp_data[chat_id].get("service"), temp_data[chat_id].get("country"))
            send_message(chat_id, render_body_text(
                f"{PEM['ok']} Price set: <b>{batch_price} ৳</b>\n\n"
                f"👥 প্রতি ইউজার এই দেশের <b>কয়টা নাম্বার</b> পাবে? (সংখ্যা লিখুন, যেমন 3)\n\n"
                f"<i>বর্তমান: {cur_pu} টা — 0 লিখলে এটাই থাকবে। পরে Service Editor → Numbers / User থেকে বদলাতে পারবেন।</i>"),
                reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_batch_perm" and text:
            t_pu = text.strip()
            if not t_pu.isdigit() or int(t_pu) > 100:
                send_message(chat_id, render_body_text("❌ 0 থেকে 100 এর মধ্যে একটা সংখ্যা দিন।"), reply_markup=get_cancel_kb())
                return
            temp_data[chat_id]["per_user"] = int(t_pu)
            user_states[chat_id] = "wait_for_upload_panel"
            _known = list(bot_settings.get("panel_stats", {}).keys())[:12]
            _kb = [[{"text": n, "callback_data": f"upn_{i}", "style": "primary"}] for i, n in enumerate(_known)]
            _kb.append([{"text": "Cancel", "callback_data": "cancel_state", "style": "danger"}])
            send_message(chat_id, render_body_text("🏷 <b>Panel name</b> লিখুন (এই নাম্বারগুলো কোন প্যানেল থেকে নেওয়া)।" + (" অথবা নিচ থেকে বেছে নিন:" if _known else "")), reply_markup={"inline_keyboard": _kb})
            return

        elif state == "wait_for_upload_panel" and text:
            temp_data[chat_id]["panel"] = text.strip()[:40]
            user_states[chat_id] = "wait_for_upload_bc"
            send_message(chat_id, render_body_text("📢 <b>Broadcast</b>\n\nনাম্বার এড হওয়ার পর সব ইউজারের কাছে ব্রডকাস্ট যাবে কি?"), reply_markup={"inline_keyboard": [
                [{"text": "Add + Broadcast", "icon_custom_emoji_id": "5789428375261023681", "callback_data": "upb_yes", "style": "success"},
                 {"text": "Add Silently", "icon_custom_emoji_id": "5352694861990501856", "callback_data": "upb_no", "style": "primary"}],
                [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]})
            return

        elif state == "wait_for_add_stex_key" and text:
            bot_settings["stex_keys"].append(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"✅ StexSMS API Key Added! Total Keys: {len(bot_settings.get('stex_keys', []))}"), reply_markup=stex_control_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_voltx_key" and text:
            bot_settings["voltx_keys"].append(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"✅ Voltx API Key Added! Total Keys: {len(bot_settings.get('voltx_keys', []))}"), reply_markup=voltx_control_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_sc" and text:
            code = text.strip().replace("+", "")
            if "search_countries" not in bot_settings: bot_settings["search_countries"] = []
            bot_settings["search_countries"].append(code)
            save_db()
            delete_message(chat_id, msg["message_id"])
            kb = []
            for idx, c in enumerate(bot_settings.get("search_countries", [])):
                kb.append([{"text": f"❌ Delete {c}", "callback_data": f"del_sc_{idx}", "style": "danger"}])
            kb.append([{"text": "➕ Add Country Code", "callback_data": "add_search_country", "style": "success"}])
            kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_control", "style": "primary"}])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🌍 <b>Allowed Search Countries:</b>\nOnly these country codes will be allowed in Search Number."), reply_markup={"inline_keyboard": kb})
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_vsc" and text:
            code = text.strip().replace("+", "")
            if "voltx_search_countries" not in bot_settings: bot_settings["voltx_search_countries"] = []
            bot_settings["voltx_search_countries"].append(code)
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": "voltx_search_country", "id": "internal"})
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_group_title" and text:
            bot_settings["group_title"] = text.strip()[:40]
            save_db()
            mid = temp_data.get(chat_id, {}).get("msg_id")
            user_states.pop(chat_id, None)
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, mid, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
            return

        elif state == "wait_sve_cname" and text:
            td_ = temp_data.get(chat_id) or {}
            name = td_.get("svc"); old_c = td_.get("country"); mid = td_.get("msg_id"); idx = td_.get("idx", 0)
            new_c = text.upper().strip()
            delete_message(chat_id, msg["message_id"])
            if not name or not old_c or not new_c or len(new_c) > 40:
                user_states.pop(chat_id, None); return
            for b in number_batches.values():
                if str(b.get("service")) == name and str(b.get("country", "")).upper() == old_c:
                    b["country"] = new_c
            cnr = bot_settings.setdefault("country_num_req", {})
            ok_ = f"{name.upper()}|{old_c.upper()}"
            if ok_ in cnr: cnr.setdefault(f"{name.upper()}|{new_c}", cnr.pop(ok_))
            save_db()
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            names_ = sve_services()
            idx = names_.index(name) if name in names_ else idx
            _t, _k = sve_perm_view(idx, name)
            edit_message(chat_id, mid, _t + render_body_text(f"\n\n✅ {old_c} → {new_c}"), reply_markup=_k)
            return

        elif state == "wait_sve_perm" and text:
            td_ = temp_data.get(chat_id) or {}
            name = td_.get("svc"); country = td_.get("country"); mid = td_.get("msg_id"); idx = td_.get("idx", 0)
            val = text.strip()
            delete_message(chat_id, msg["message_id"])
            if not name or not country:
                user_states.pop(chat_id, None); return
            if not val.isdigit() or not (1 <= int(val) <= 100):
                send_message(chat_id, render_body_text("❌ 1 থেকে 100 এর মধ্যে সংখ্যা দিন।\nআবার পাঠান বা Cancel দিন।"), reply_markup=get_cancel_kb())
                return
            bot_settings.setdefault("country_num_req", {})[f"{name.upper()}|{country.upper()}"] = int(val)
            save_db()
            user_states.pop(chat_id, None)
            names_ = sve_services()
            idx = names_.index(name) if name in names_ else idx
            _t, _k = sve_perm_view(idx, name)
            edit_message(chat_id, mid, _t + render_body_text(f"\n\n✅ {country}: {val} / user সেভ হয়েছে!"), reply_markup=_k)
            return

        elif state in ("wait_sve_rename", "wait_sve_reward", "wait_sve_emoji") and text:
            name = temp_data.get(chat_id, {}).get("svc")
            mid = temp_data.get(chat_id, {}).get("msg_id")
            if not name:
                user_states.pop(chat_id, None); return
            val = text.strip()
            err = None
            if state == "wait_sve_rename":
                ok, res = sve_rename(name, val)
                if ok: name = res
                else: err = res
            elif state == "wait_sve_reward":
                try:
                    v = float(val)
                    if v < 0: raise ValueError
                    sve_set_reward(name, v)
                except ValueError:
                    err = "সঠিক সংখ্যা দিন (যেমন 0.50)"
            else:
                if not val.isdigit() or len(val) < 10:
                    err = "Emoji ID শুধু সংখ্যা হবে (১০+ ডিজিট)"
                else:
                    bot_settings.setdefault("premium_apps", {})[name.upper()] = {"char": "🔹", "id": val, "name": name}
                    save_db()
            delete_message(chat_id, msg["message_id"])
            if err:
                send_message(chat_id, render_body_text(f"❌ {err}\nআবার পাঠান বা Cancel দিন।"), reply_markup=get_cancel_kb())
                return
            user_states.pop(chat_id, None)
            names = sve_services()
            idx = names.index(name) if name in names else 0
            edit_message(chat_id, mid, render_body_text(sve_info_text(name) + "\n\n✅ সেভ হয়েছে!"), reply_markup=sve_page_kb(idx))
            return

        elif state == "wait_nx_srv_name" and text:
            srv = text.strip().upper()
            if "stex_services" not in bot_settings: bot_settings["stex_services"] = {}
            if srv not in bot_settings["stex_services"]: bot_settings["stex_services"][srv] = {}
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": "manage_stex_srv", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_nx_cnt_name" and text:
            cnt = text.strip()
            srv = temp_data[chat_id]["srv"]
            if cnt not in bot_settings["stex_services"][srv]: bot_settings["stex_services"][srv][cnt] = []
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"nx_srv_{srv}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_nx_addr" and text:
            srv, cnt = temp_data[chat_id]["srv"], temp_data[chat_id]["cnt"]
            new_range = text.strip().replace("+", "")
            
            if new_range not in bot_settings["stex_services"][srv][cnt]:
                bot_settings["stex_services"][srv][cnt].append(new_range)
                
                if "search_countries" not in bot_settings:
                    bot_settings["search_countries"] = []
                if new_range not in bot_settings["search_countries"]:
                    bot_settings["search_countries"].append(new_range)
                    
                save_db()
                
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"nx_cnt_{srv}_{cnt}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_vx_srv_name" and text:
            srv = text.strip().upper()
            if "voltx_services" not in bot_settings: bot_settings["voltx_services"] = {}
            if srv not in bot_settings["voltx_services"]: bot_settings["voltx_services"][srv] = {}
            bot_settings["voltx_deleted_srv"] = [x for x in bot_settings.get("voltx_deleted_srv", []) if x.upper() != srv.upper()]
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": "manage_voltx_srv", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_vx_cnt_name" and text:
            cnt = text.strip()
            srv = temp_data[chat_id]["srv"]
            if cnt not in bot_settings["voltx_services"][srv]: bot_settings["voltx_services"][srv][cnt] = []
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"vx_srv_{srv}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_vx_addr" and text:
            srv, cnt = temp_data[chat_id]["srv"], temp_data[chat_id]["cnt"]
            new_range = text.strip().replace("+", "")
            
            if new_range not in bot_settings["voltx_services"][srv][cnt]:
                bot_settings["voltx_services"][srv][cnt].append(new_range)
                
                if "voltx_search_countries" not in bot_settings:
                    bot_settings["voltx_search_countries"] = []
                if new_range not in bot_settings["voltx_search_countries"]:
                    bot_settings["voltx_search_countries"].append(new_range)
                    
                save_db()
                
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"vx_cnt_{srv}_{cnt}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_for_add_zenex_key" and text:
            bot_settings["zenex_keys"].append(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"✅ Zenex API Key Added! Total Keys: {len(bot_settings.get('zenex_keys', []))}"), reply_markup=zenex_control_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_zsc" and text:
            code = text.strip().replace("+", "")
            if "zenex_search_countries" not in bot_settings: bot_settings["zenex_search_countries"] = []
            bot_settings["zenex_search_countries"].append(code)
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": "zenex_search_country", "id": "internal"})
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_zx_srv_name" and text:
            srv = text.strip().upper()
            if "zenex_services" not in bot_settings: bot_settings["zenex_services"] = {}
            if srv not in bot_settings["zenex_services"]: bot_settings["zenex_services"][srv] = {}
            bot_settings["zenex_deleted_srv"] = [x for x in bot_settings.get("zenex_deleted_srv", []) if x.upper() != srv.upper()]
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": "manage_zenex_srv", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_zx_cnt_name" and text:
            cnt = text.strip()
            srv = temp_data[chat_id]["srv"]
            if cnt not in bot_settings["zenex_services"][srv]: bot_settings["zenex_services"][srv][cnt] = []
            save_db()
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"zx_srv_{srv}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_zx_addr" and text:
            srv, cnt = temp_data[chat_id]["srv"], temp_data[chat_id]["cnt"]
            new_range = text.strip().replace("+", "")
            
            if new_range not in bot_settings["zenex_services"][srv][cnt]:
                bot_settings["zenex_services"][srv][cnt].append(new_range)
                
                if "zenex_search_countries" not in bot_settings:
                    bot_settings["zenex_search_countries"] = []
                if new_range not in bot_settings["zenex_search_countries"]:
                    bot_settings["zenex_search_countries"].append(new_range)
                    
                save_db()
                
            delete_message(chat_id, msg["message_id"])
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": temp_data[chat_id]["msg_id"]}, "data": f"zx_cnt_{srv}_{cnt}", "id": "internal"})
            del user_states[chat_id]
            return

        elif state == "wait_for_add_wm" and text:
            bot_settings["w_methods"].append(text.strip())
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_fj" and text:
            bot_settings["fj_channels"].append(parse_chat_id(text))
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🔗 <b>FORCE JOIN SYSTEM</b>\nManage channels below:\n<i>(Note: For private links, use numeric IDs like -100...)</i>"), reply_markup=fj_settings_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_add_adm" and text:
            delete_message(chat_id, msg["message_id"])
            if text.isdigit():
                target_id = int(text)
                if target_id in bot_settings["admins"]:
                    edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"{PEM['no']} এই ইউজার ইতিমধ্যে Admin।"), reply_markup=admin_settings_keyboard())
                else:
                    req_id = str(uuid.uuid4())[:8]
                    requester_uname = msg.get("from", {}).get("username")
                    requester_txt = f"@{requester_uname}" if requester_uname else f"<a href='tg://user?id={chat_id}'>{msg.get('from', {}).get('first_name', chat_id)}</a>"
                    try:
                        t_info = api_call("getChat", {"chat_id": target_id}).get("result", {})
                        t_uname = t_info.get("username")
                        target_txt = f"@{t_uname}" if t_uname else f"<a href='tg://user?id={target_id}'>{t_info.get('first_name', target_id)}</a>"
                    except Exception:
                        target_txt = f"<code>{target_id}</code>"
                    pending_admin_requests[req_id] = {"by": chat_id, "target": target_id}
                    kb = {"inline_keyboard": [[{"text": "✅ APPROVE", "callback_data": f"appr_adm_{req_id}", "style": "success"}, {"text": "❌ REJECT", "callback_data": f"rej_adm_{req_id}", "style": "danger"}]]}
                    owner_txt = f"🛡 <b>NEW ADMIN REQUEST</b>\n\n👤 <b>Requested By:</b> {requester_txt}\n🎯 <b>New Admin:</b> {target_txt} (<code>{target_id}</code>)\n\nআপনি Approve করলে সে Admin হয়ে যাবে, Reject করলে হবে না।"
                    if OWNER_ID != chat_id:
                        send_message(OWNER_ID, render_body_text(owner_txt), reply_markup=kb)
                        edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"{PEM['ok']} অনুরোধটি Owner-এর কাছে পাঠানো হয়েছে, অনুমোদনের অপেক্ষায় আছে।"), reply_markup=admin_settings_keyboard())
                    else:
                        # Owner নিজেই অ্যাড করলে সরাসরি নিজের কাছেই Approve/Reject দেখাবে
                        edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(owner_txt), reply_markup=kb)
            else:
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("👥 <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_add_fw_id" and text:
            bot_settings["fw_groups"].append({"chat_id": text.strip(), "buttons": []})
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_add_fw_btn" and text:
            fw_idx = temp_data[chat_id]["fw_idx"]
            if "-" in text:
                parts = text.split("-", 1)
                btn_text = parts[0].strip()
                btn_url = parts[1].strip()
                
                emoji_id = None
                emoji_char = ""
                for ent in msg.get("entities", []):
                    if ent.get("type") == "custom_emoji":
                        emoji_id = ent.get("custom_emoji_id")
                        offset = ent.get("offset", 0)
                        length = ent.get("length", 0)
                        b_text = text.encode('utf-16-le')
                        emoji_char = b_text[offset*2:(offset+length)*2].decode('utf-16-le')
                        break
                
                if emoji_char:
                    btn_text = btn_text.replace(emoji_char, "").strip()
                    
                btn_data = {"text": btn_text, "url": btn_url}
                if emoji_id:
                    btn_data["icon_custom_emoji_id"] = emoji_id
                    
                bot_settings["fw_groups"][fw_idx]["buttons"].append(btn_data)
                save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(f"🛡 <b>Manage Group:</b> {bot_settings['fw_groups'][fw_idx]['chat_id']}"), reply_markup=specific_fw_group_keyboard(fw_idx))
            del user_states[chat_id]
            del temp_data[chat_id]
            return
            
        elif state == "wait_for_otp_link" and text:
            bot_settings["otp_link"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_tgchk_api_id" and text:
            if not text.strip().isdigit():
                send_message(chat_id, render_body_text("❌ শুধু সংখ্যা পাঠান (API_ID)। আবার পাঠান:"))
                return
            temp_data.setdefault(chat_id, {})["tgchk_api_id"] = int(text.strip())
            user_states[chat_id] = "wait_tgchk_api_hash"
            send_message(chat_id, render_body_text("📝 Step 2/4 — এখন আপনার <b>API_HASH</b> পাঠান:"))
            return

        elif state == "wait_tgchk_api_hash" and text:
            temp_data.setdefault(chat_id, {})["tgchk_api_hash"] = text.strip()
            user_states[chat_id] = "wait_tgchk_phone"
            send_message(chat_id, render_body_text("📝 Step 3/4 — যেই Telegram নাম্বার দিয়ে চেক করাতে চান, সেটা + সহ পাঠান (e.g. +8801xxxxxxxxx):"))
            return

        elif state == "wait_tgchk_phone" and text:
            phone = text.strip()
            api_id = temp_data.get(chat_id, {}).get("tgchk_api_id")
            api_hash = temp_data.get(chat_id, {}).get("tgchk_api_hash")
            try:
                from telethon import TelegramClient
                from telethon.sessions import StringSession

                async def _start_login():
                    client = TelegramClient(StringSession(), api_id, api_hash, loop=_telethon_loop)
                    await client.connect()
                    sent = await client.send_code_request(phone)
                    return client, sent.phone_code_hash

                # 🌟 client তৈরি ও connect — সবসময় ডেডিকেটেড telethon loop-এ হচ্ছে,
                # তাই পরের ধাপে (code/password) অন্য থ্রেড থেকে কল করলেও লুপ মিসম্যাচ হবে না।
                client, phone_code_hash = run_on_telethon_loop(_start_login())
                temp_data[chat_id]["tgchk_client"] = client
                temp_data[chat_id]["tgchk_phone"] = phone
                temp_data[chat_id]["tgchk_phone_code_hash"] = phone_code_hash
                user_states[chat_id] = "wait_tgchk_code"
                send_message(chat_id, render_body_text(f"📝 Step 4/4 — <b>{phone}</b> নাম্বারে Telegram থেকে একটা কোড পাঠানো হয়েছে। সেই কোডটা পাঠান:"))
            except Exception as e:
                send_message(chat_id, render_body_text(f"❌ কোড পাঠাতে ব্যর্থ হয়েছে: {e}\n\nApi_ID/Api_HASH ঠিক আছে কিনা চেক করে আবার Setup শুরু করুন।"))
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            return

        elif state == "wait_tgchk_code" and text:
            client = temp_data.get(chat_id, {}).get("tgchk_client")
            phone = temp_data.get(chat_id, {}).get("tgchk_phone")
            phone_code_hash = temp_data.get(chat_id, {}).get("tgchk_phone_code_hash")
            code = text.strip()
            try:
                from telethon.errors import SessionPasswordNeededError
                run_on_telethon_loop(client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash))
                _finish_tgchk_login(chat_id, client)
            except SessionPasswordNeededError:
                user_states[chat_id] = "wait_tgchk_password"
                send_message(chat_id, render_body_text("🔐 এই একাউন্টে 2FA (Cloud Password) চালু আছে। পাসওয়ার্ডটা পাঠান:"))
            except Exception as e:
                send_message(chat_id, render_body_text(f"❌ কোড ভুল বা মেয়াদোত্তীর্ণ: {e}\n\nআবার Setup শুরু করুন।"))
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            return

        elif state == "wait_tgchk_password" and text:
            client = temp_data.get(chat_id, {}).get("tgchk_client")
            try:
                run_on_telethon_loop(client.sign_in(password=text.strip()))
                _finish_tgchk_login(chat_id, client)
            except Exception as e:
                send_message(chat_id, render_body_text(f"❌ পাসওয়ার্ড ভুল বা ব্যর্থ হয়েছে: {e}\n\nআবার Setup শুরু করুন।"))
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            return

        elif state == "wait_for_panel_name" and text:
            p_name = text.strip()
            t_key = temp_data[chat_id].get("add_type", "api")
            msg_id = temp_data[chat_id]["msg_id"]
            delete_message(chat_id, msg["message_id"])
            
            if t_key == "logc":
                user_states[chat_id] = "wait_for_cpanel_url"
                temp_data[chat_id] = {"msg_id": msg_id, "p_data": {
                    "name": p_name, "type": "Auto Captcha Panel", "status": "ON", "records": 0, "login_status": "⏳ Pending First Login"
                }}
                edit_message(chat_id, msg_id, render_body_text("1️⃣ <b>Login URL</b>\n➡️ Panel এর Login Link দিন:"), reply_markup=get_cancel_kb())
                return
            else:
                bot_settings["panels"].append({
                    "name": p_name, "type": "API Panel", "status": "OFF", "api_url": "", "token": "", "records": 0
                })
                save_db()
                handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_api_panels", "id": "internal"})
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
                return

        elif state == "wait_for_p_api" and text:
            idx = temp_data[chat_id]["p_idx"]
            bot_settings["panels"][idx]["api_url"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            p = bot_settings["panels"][idx]
            ui_text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Token:</b> <code>{p.get('token', 'None')}</code>"
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_p_tok" and text:
            idx = temp_data[chat_id]["p_idx"]
            bot_settings["panels"][idx]["token"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            p = bot_settings["panels"][idx]
            ui_text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Token:</b> <code>{p.get('token', 'None')}</code>"
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_p_fapi" and text:
            idx = temp_data[chat_id]["p_idx"]
            bot_settings["panels"][idx]["full_api_url"] = text.strip()
            save_db()
            delete_message(chat_id, msg["message_id"])
            p = bot_settings["panels"][idx]
            ui_text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Full API URL:</b> <code>{p.get('full_api_url', 'None')}</code>"
            edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "wait_for_p_rec" and text:
            if text.isdigit():
                idx = temp_data[chat_id]["p_idx"]
                bot_settings["panels"][idx]["records"] = int(text)
                save_db()
                delete_message(chat_id, msg["message_id"])
                p = bot_settings["panels"][idx]
                
                ui_text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Token:</b> <code>{p.get('token', 'None')}</code>"
                edit_message(chat_id, temp_data[chat_id]["msg_id"], render_body_text(ui_text), reply_markup=panel_config_keyboard(idx))
            else:
                send_message(chat_id, render_body_text("❌ Please enter a valid number! Try again."), reply_markup=get_cancel_kb())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        elif state == "set_dxa":
            msg_id = temp_data[chat_id]["msg_id"]
            key = temp_data[chat_id]["key"]
            try:
                if key in ["min_withdraw", "otp_reward", "refer_reward", "ref_otp_bonus", "voltx_otp_reward", "zenex_otp_reward", "stex_otp_reward"]: bot_settings[key] = float(text)
                elif key in ["cooldown", "num_req", "num_share", "ref_otp_limit"]: bot_settings[key] = int(text)
                elif key.startswith("service_logo_emojis."):
                    svc = key.split(".", 1)[1]
                    bot_settings.setdefault("service_logo_emojis", {})[svc] = text.strip()
                elif key == "support_link":
                    _t = text.strip()
                    if _t.startswith("@"): _t = "https://t.me/" + _t[1:]
                    elif not _t.lower().startswith(("http://", "https://", "tg://")) and _t: _t = "https://t.me/" + _t.lstrip("/")
                    bot_settings[key] = _t
                else: bot_settings[key] = text
                save_db()
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>"), reply_markup=dxa_control_keyboard())
            except:
                delete_message(chat_id, msg["message_id"])
                edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>\n\n❌ Invalid value!"), reply_markup=dxa_control_keyboard())
            del user_states[chat_id]
            del temp_data[chat_id]
            return

        # 🌟 সাবস্ক্রিপশন প্লান তৈরি (Admin)
        elif state == "wait_for_sub_plan_days" and text:
            try:
                days = int(text.strip())
                if days <= 0: raise ValueError
            except:
                send_message(chat_id, render_body_text("❌ Please send a valid whole number of days!"), reply_markup=get_cancel_kb())
                return
            temp_data[chat_id]["days"] = days
            user_states[chat_id] = "wait_for_sub_plan_price"
            send_message(chat_id, render_body_text(f"✅ Days: {days}\n\n📝 Now send the Price (৳) for {days} days:"), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_sub_plan_price" and text:
            try:
                price = float(text.strip())
                if price < 0: raise ValueError
            except:
                send_message(chat_id, render_body_text("❌ Please send a valid price!"), reply_markup=get_cancel_kb())
                return
            days = temp_data[chat_id]["days"]
            msg_id_e = temp_data[chat_id]["msg_id"]
            bot_settings.setdefault("sub_plans", []).append({"days": days, "price": price})
            save_db()
            del user_states[chat_id]
            del temp_data[chat_id]
            edit_message(chat_id, msg_id_e, render_body_text(f"✅ Plan added: {days} Days — {price} ৳"), reply_markup=sub_plans_keyboard())
            return

        # 🌟 সাবস্ক্রিপশন পেমেন্ট মেথড সেট করা (Admin)
        elif state == "wait_for_sub_pay_value" and text:
            method = temp_data[chat_id]["method"]
            msg_id_e = temp_data[chat_id]["msg_id"]
            bot_settings.setdefault("sub_payment", {})[method] = text.strip()
            save_db()
            del user_states[chat_id]
            del temp_data[chat_id]
            edit_message(chat_id, msg_id_e, render_body_text(f"{PEM['money']} <b>PAYMENT METHODS</b>\n\nSet your bKash/Nagad number & Binance UID so users can pay you."), reply_markup=sub_payment_keyboard())
            return

        # 🌟 ইউজার পেমেন্ট স্ক্রিনশট পাঠাচ্ছে
        elif state == "wait_for_prefix_value" and text:
            clean_prefix = re.sub(r'[^0-9]', '', text.strip())
            if not clean_prefix:
                send_message(chat_id, render_body_text("❌ Invalid prefix! Send digits only, e.g. 2135654"), reply_markup=get_cancel_kb())
                return
            user_prefix_filter[chat_id] = clean_prefix
            service_p = temp_data[chat_id]["service"]
            country_p = temp_data[chat_id]["country"]
            del user_states[chat_id]
            del temp_data[chat_id]
            placeholder = send_message(chat_id, render_body_text(f"✅ Prefix filter ON: +{clean_prefix}\n\nFetching numbers..."))
            placeholder_msg_id = placeholder.get("result", {}).get("message_id") if isinstance(placeholder, dict) else None
            if placeholder_msg_id:
                fake_call = {"message": {"chat": {"id": chat_id, "type": "private"}, "message_id": placeholder_msg_id}, "data": f"g_c_{service_p}_{country_p}", "id": "0", "from": {"id": chat_id}}
                handle_callback(fake_call)
            return

        elif state == "wait_sub_sender_info" and text:
            temp_data[chat_id]["sender"] = text.strip()
            method = temp_data[chat_id]["method"]
            user_states[chat_id] = "wait_sub_txn_id"
            label = "Binance UID" if method == "Binance" else f"{method} Number"
            send_message(chat_id, render_body_text(f"✅ {label} saved.\n\n3️⃣ Now send the <b>Transaction ID</b> of your payment:"), reply_markup=get_cancel_kb())
            return

        elif state == "wait_sub_txn_id" and text:
            temp_data[chat_id]["txn_id"] = text.strip()
            user_states[chat_id] = "wait_for_sub_screenshot"
            send_message(chat_id, render_body_text("✅ Transaction ID saved.\n\n4️⃣ Finally, send a <b>Screenshot</b> of the payment here as proof."), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_sub_screenshot" and "photo" in msg:
            plan = temp_data[chat_id]
            photo_file_id = msg["photo"][-1]["file_id"]
            req_id = f"S_{str(uuid.uuid4())[:6].upper()}"

            first_name = msg.get("from", {}).get("first_name", "User")
            last_name = msg.get("from", {}).get("last_name", "")
            full_name = f"{first_name} {last_name}".strip()
            username = msg.get("from", {}).get("username", "")
            uname_txt = f"@{username}" if username else "N/A"
            sender_label = "Binance UID" if plan["method"] == "Binance" else "Sender Number"

            pending_subscriptions[req_id] = {
                "user_id": chat_id, "days": plan["days"], "price": plan["price"],
                "method": plan["method"], "full_name": full_name,
                "sender": plan.get("sender", "N/A"), "txn_id": plan.get("txn_id", "N/A")
            }
            try:
                conn = get_db_conn()
                conn.execute(
                    "INSERT OR REPLACE INTO subscriptions (req_id, user_id, days, price, method, status, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (req_id, str(chat_id), plan["days"], plan["price"], plan["method"], "pending", datetime.utcnow().isoformat())
                )
                conn.commit()
            except Exception as e:
                print(f"⚠️ Failed to save subscription request to SQLite: {e}")

            admin_caption = (f"{PEM['money']} <b>NEW SUBSCRIPTION REQUEST</b>\n\n"
                              f"👤 <b>USER:</b> <a href='tg://user?id={chat_id}'>{full_name}</a>\n"
                              f"🆔 <b>USER ID:</b> <code>{chat_id}</code>\n"
                              f"🔤 <b>USERNAME:</b> {uname_txt}\n"
                              f"🔢 <b>PLAN:</b> {plan['days']} Days\n"
                              f"💸 <b>AMOUNT:</b> {plan['price']} ৳\n"
                              f"🏦 <b>METHOD:</b> {plan['method']}\n"
                              f"📌 <b>{sender_label}:</b> <code>{plan.get('sender', 'N/A')}</code>\n"
                              f"🧾 <b>TRANSACTION ID:</b> <code>{plan.get('txn_id', 'N/A')}</code>\n\n"
                              f"🆔 <b>REQ ID:</b> {req_id}")
            kb = {"inline_keyboard": [[{"text": "APPROVE", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"subapp_{req_id}", "style": "success"},
                                        {"text": "REJECT", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"subrej_{req_id}", "style": "danger"}]]}
            for adm in bot_settings.get("admins", []):
                send_photo(adm, photo_file_id, caption=render_body_text(admin_caption), reply_markup=kb)

            del user_states[chat_id]
            del temp_data[chat_id]
            send_message(chat_id, render_body_text(f"{PEM['ok']} Your subscription request has been sent for review!\n\n🧾 <b>Req ID:</b> {req_id}\n⏳ Please wait for admin approval."))
            return

        elif state == "wait_for_sub_screenshot" and text:
            send_message(chat_id, render_body_text("📸 Please send a <b>Screenshot</b> (photo) of your payment, not text."), reply_markup=get_cancel_kb())
            return

        elif state == "wait_for_search" and text:
            query = text.strip().replace("+", "")
            if not query.isdigit() or len(query) < 3 or len(query) > 9:
                send_message(chat_id, render_body_text("❌ Please enter a valid 3 to 9 digit number!"))
                return
                
            wait_msg = send_message(chat_id, render_body_text("⌛ <i>Processing... Finding Number...</i>"))
            wait_msg_id = wait_msg.get("result", {}).get("message_id")
            
            # 🌟 ১. প্রথমে Local থেকে নাম্বার খুঁজবে (যে কোনো দেশের জন্য)
            found_indices = []
            for b_id, b_data in number_batches.items():
                for idx, n_obj in enumerate(b_data["numbers"]):
                    if n_obj["num"].replace("+", "").startswith(query) and chat_id not in n_obj.get("used_by", []):
                        found_indices.append((b_id, idx))
            
            fetched_nums = []
            if not found_indices:
                # 🌟 ২. যদি Local এ না পায়, তখন চেক করবে Voltx বা StexSMS বা Zenex থেকে আনা যাবে কি না
                stex_allowed = bot_settings.get("search_countries", [])
                voltx_allowed = bot_settings.get("voltx_search_countries", [])
                zenex_allowed = bot_settings.get("zenex_search_countries", [])
                
                # ফিক্স: অ্যাডমিন প্যানেলে দেশ এড না থাকলে অটোমেটিক Block করে দেবে
                is_stex_allowed = any(query.startswith(c) for c in stex_allowed) if stex_allowed else False
                is_voltx_allowed = any(query.startswith(c) for c in voltx_allowed) if voltx_allowed else False
                is_zenex_allowed = any(query.startswith(c) for c in zenex_allowed) if zenex_allowed else False
                
                if not is_stex_allowed and not is_voltx_allowed and not is_zenex_allowed:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    send_message(chat_id, render_body_text("❌ This country code is not allowed!"), reply_markup=main_menu(chat_id))
                    del user_states[chat_id]
                    return
                    
                if wait_msg_id: edit_message(chat_id, wait_msg_id, render_body_text("⌛ <i>Processing... Finding Number via API...</i>"))
                
                is_voltx_used = False
                is_zenex_used = False
                req_count = bot_settings.get("num_req", 1)
                
                # 🌟 প্রথমে Zenex চেক করবে
                if is_zenex_allowed:
                    zenex_keys = bot_settings.get("zenex_keys", [])
                    for _ in range(req_count):
                        if len(fetched_nums) >= req_count: break
                        for api_key in zenex_keys:
                            try:
                                headers = {"mapikey": api_key}
                                payload = {"range": query, "is_national": False, "remove_plus": False}
                                res = requests.post(f"{ZENEX_BASE_URL}/v1/getnum", json=payload, headers=headers, timeout=5)
                                resp_data = res.json()
                                if resp_data.get("meta", {}).get("code") == 200 and resp_data.get("data"):
                                    num_str = str(resp_data["data"].get("full_number", "")).replace("+", "")
                                    if not num_str: num_str = str(resp_data["data"].get("number", "")).replace("+", "")
                                    fetched_nums.append(num_str)
                                    zenex_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    is_zenex_used = True
                                    global total_assigned_stats
                                    total_assigned_stats += 1
                                    break
                            except: continue

                # 🌟 তারপর Voltx চেক করবে
                if len(fetched_nums) < req_count and is_voltx_allowed:
                    voltx_keys = bot_settings.get("voltx_keys", [])
                    for _ in range(req_count - len(fetched_nums)):
                        if len(fetched_nums) >= req_count: break
                        for api_key in voltx_keys:
                            try:
                                headers = {"mauthapi": api_key}
                                res = requests.post(f"{VOLTX_BASE_URL}/getnum", json={"rid": query}, headers=headers, timeout=5)
                                resp_data = res.json()
                                if resp_data.get("meta", {}).get("code") == 200 and resp_data.get("data"):
                                    num_str = str(resp_data["data"].get("no_plus_number", "")).replace("+", "")
                                    if not num_str: num_str = str(resp_data["data"].get("national_number", ""))
                                    fetched_nums.append(num_str)
                                    voltx_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    is_voltx_used = True
                                    total_assigned_stats += 1
                                    break # শুধু api_key লুপ ব্রেক করবে, যাতে পরের নাম্বার আনতে পারে
                            except: continue

                # 🌟 Voltx/Zenex এ না পেলে বা আরও নাম্বার লাগলে StexSMS তে চেক করবে
                if len(fetched_nums) < req_count and is_stex_allowed:
                    stex_keys = bot_settings.get("stex_keys", [])
                    
                    for _ in range(req_count - len(fetched_nums)): 
                        for api_key in stex_keys:
                            try:
                                headers = {"mauthapi": api_key}
                                res = requests.post(f"{STEX_BASE_URL}/getnum", json={"rid": query}, headers=headers, timeout=5)
                                data = res.json()
                                if data.get("meta", {}).get("code") == 200 and data.get("data"):
                                    num_str = str(data["data"].get("no_plus_number", "")).replace("+", "")
                                    if not num_str: num_str = str(data["data"].get("national_number", ""))
                                    fetched_nums.append(num_str)
                                    stex_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    total_assigned_stats += 1
                                    break 
                            except: continue
                        
                if not fetched_nums:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    send_message(chat_id, render_body_text("❌ Number out of stock!"), reply_markup=main_menu(chat_id))
                    del user_states[chat_id]
                    return
                save_db()
            else:
                with _number_claim_lock:
                    random.shuffle(found_indices)
                    for b_id, idx in found_indices:
                        if len(fetched_nums) >= _pu_count(number_batches.get(b_id)): break
                        if b_id not in number_batches or idx >= len(number_batches[b_id]["numbers"]): continue  # অন্য থ্রেড ইতিমধ্যে লিস্ট বদলে ফেলেছে
                        n_obj = number_batches[b_id]["numbers"][idx]
                        # 🌟 লকের ভেতরে আবার চেক — অন্য থ্রেড ইতিমধ্যে এই নাম্বার claim করে ফেলেছে কিনা
                        if chat_id in n_obj.get("used_by", []) or n_obj.get("shares", 0) >= bot_settings.get("num_share", 1):
                            continue
                        num_str = n_obj["num"]
                        
                        fetched_nums.append(num_str)
                        
                        n_obj["shares"] += 1
                        n_obj["used_by"].append(chat_id)
                        record_number_taken(chat_id, n_obj.get("num"))
                        total_assigned_stats += 1
                        
                        if n_obj["shares"] >= bot_settings.get("num_share", 1):
                            n_obj["to_remove"] = True
                            used_numbers_list.append(num_str)
                    
                    for b_id in number_batches:
                        number_batches[b_id]["numbers"] = [n for n in number_batches[b_id]["numbers"] if not n.get("to_remove")]
                    save_db()
                if not fetched_nums:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    send_message(chat_id, render_body_text("❌ Number out of stock! (Someone else just took it, please try again)"), reply_markup=main_menu(chat_id))
                    del user_states[chat_id]
                    return
                
            if wait_msg_id: edit_message(chat_id, wait_msg_id, render_body_text("✅ Number Found!"))
            kb = []
            flags_db = bot_settings.get("premium_flags", {})
            for num in fetched_nums:
                flag_char, iso = get_flag_and_code(num)
                display_num = f"+{num}" if not num.startswith("+") else num
                
                emoji_id = None
                for flag_code, flag_data in flags_db.items():
                    if iso == flag_data.get("iso") and "id" in flag_data:
                        emoji_id = flag_data["id"]
                        break
                # 🌟 TG Checker: একাউন্ট থাকলে লাল, না থাকলে সবুজ, চেক না হলে নীল
                btn_style, status_icon = tg_check_style_and_icon(num)
                shown_num = format_num_for_user(num, chat_id)
                btn_text = f"{shown_num} {status_icon}".strip()
                btn = {"text": btn_text, "copy_text": {"text": shown_num}, "style": btn_style}
                if emoji_id: btn["icon_custom_emoji_id"] = emoji_id
                kb.append([btn])
                
            vtx_ext = "_vtx" if 'is_voltx_used' in locals() and is_voltx_used else "_znx" if 'is_zenex_used' in locals() and is_zenex_used else ""
            kb.append([cc_toggle_button(chat_id)])
            kb.append([{"text": "Change Number", "icon_custom_emoji_id": "5465368548702446780", "callback_data": f"c_n_s_{query}{vtx_ext}", "style": "danger"},
                       {"text": "OTP Group", "icon_custom_emoji_id": "5190447043545438788", "url": bot_settings["otp_link"], "style": "primary"}])
            
            c_btns = bot_settings["custom_messages"].get("search_number", {}).get("buttons", [])
            for c_b in c_btns: 
                b_copy = c_b.copy()
                if "style" not in b_copy: b_copy["style"] = "primary"
                kb.append([b_copy])
            
            kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
            
            hdr_country_name = get_flag_info_html(query, return_full_name=True).upper() if query else "YOUR"
            hdr_flag_html = get_flag_info_html(query) if query else ""
            text_numbers = render_body_text(f"<b>YOUR {hdr_country_name} {hdr_flag_html} NUMBER</b>\n")

            if wait_msg_id:
                edit_message(chat_id, wait_msg_id, text_numbers, reply_markup={"inline_keyboard": kb})
                user_active_sessions[chat_id] = {"msg_id": wait_msg_id, "nums": fetched_nums}
            else:
                msg_res = send_message(chat_id, text_numbers, reply_markup={"inline_keyboard": kb})
                if msg_res and "result" in msg_res:
                    user_active_sessions[chat_id] = {"msg_id": msg_res["result"]["message_id"], "nums": fetched_nums}
            return
            
        elif state == "wait_for_wam_set" and text:
            vals = []
            for x in re.findall(r"\d+(?:\.\d+)?", text):
                f_ = float(x)
                if f_ > 0 and f_ not in vals: vals.append(f_)
            mid_ = (temp_data.get(chat_id) or {}).get("msg_id")
            if not vals or len(vals) > 20:
                send_message(chat_id, render_body_text("❌ 1–20টা সঠিক সংখ্যা দিন, যেমন: 50 100 200"), reply_markup=get_cancel_kb())
                return
            bot_settings["w_amounts"] = [int(v) if v == int(v) else v for v in sorted(vals)]
            save_db()
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            delete_message(chat_id, msg["message_id"])
            _t, _k = w_amounts_view()
            if mid_: edit_message(chat_id, mid_, _t, reply_markup=_k)
            else: send_message(chat_id, _t, reply_markup=_k)
            return

        elif state == "wait_for_withdraw_amount" and text:
            msg_id_to_edit = temp_data[chat_id].get("msg_id")
            try:
                amount = float(text.strip())
                bal = temp_data[chat_id]["balance"]
                min_w = bot_settings['min_withdraw']
                
                if amount < min_w:
                    if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text(f"❌ Minimum withdrawal is {min_w} ৳!\n💰 Balance: {bal} ৳\n\n📝 Enter again:"), reply_markup=get_cancel_kb())
                    return
                if amount > bal:
                    if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text(f"❌ You don't have enough balance!\n💰 Balance: {bal} ৳\n\n📝 Enter again:"), reply_markup=get_cancel_kb())
                    return
                    
                temp_data[chat_id]["amount"] = amount
                user_states[chat_id] = "wait_for_withdraw_number"
                if msg_id_to_edit:
                    edit_message(chat_id, msg_id_to_edit, render_body_text(f"✅ Amount: {amount} ৳\n\n📱 Now send your <b>{temp_data[chat_id]['method']}</b> account number:"), reply_markup=get_cancel_kb())
            except ValueError:
                if msg_id_to_edit: edit_message(chat_id, msg_id_to_edit, render_body_text("❌ Invalid amount!\n\n📝 Please send a valid number:"), reply_markup=get_cancel_kb())
            return
            
        elif state == "wait_for_2fa_key" and text:
            msg_id_to_edit = temp_data.get(chat_id, {}).get("msg_id")
            delete_message(chat_id, msg.get("message_id")) # ইউজারের মেসেজ ডিলিট

            if not msg_id_to_edit:
                send_message(chat_id, render_body_text("❌ Error: Message not found. Try again."))
                del user_states[chat_id]
                return

            try:
                secret = text.strip().replace(" ", "")
                totp = pyotp.TOTP(secret)
                code = totp.now()
                remaining_time = 30 - (int(time.time()) % 30)
                
                success_txt = (
                    f"━━━━━━━━━━━━━━━\n"
                    f"《 🔐 <b>2FA CODE</b> 》\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"🔐 <b>CODE:</b> <code>{code}</code>\n"
                    f"━━━━━━━━━━━━━━━\n"
                    f"🕓 <b>EXPIRES IN:</b> {remaining_time}s\n"
                    f"━━━━━━━━━━━━━━━"
                )
                kb = [[{"text": f"Click to copy {code}", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": code}, "style": "success"}],
                      [{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"ref_2fa_{secret}", "style": "primary"},
                       {"text": "New Code", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "gen_2fa", "style": "danger"}],
                      [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
                
                edit_message(chat_id, msg_id_to_edit, render_body_text(success_txt), reply_markup={"inline_keyboard": kb})
                del user_states[chat_id]
                if chat_id in temp_data: del temp_data[chat_id]
            except Exception:
                error_txt = "━━━━━━━━━━━━━━━\n《 🔑 <b>ENTER 2FA KEY</b> 》\n━━━━━━━━━━━━━━━\n📝 <b>SEND YOUR 2FA SECRET KEY</b>\n━━━━━━━━━━━━━━━\n❌ <b>Invalid Secret Key! Try again.</b>\n━━━━━━━━━━━━━━━"
                cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_2fa", "style": "danger"}]]}
                edit_message(chat_id, msg_id_to_edit, render_body_text(error_txt), reply_markup=cancel_kb)
            return

        elif state == "wait_for_withdraw_number":
            msg_id_to_edit = temp_data[chat_id].get("msg_id")
            
            method = temp_data[chat_id]["method"]
            amount = temp_data[chat_id]["amount"]
            number = (text or "").strip()
            if len(re.sub(r"\D", "", number)) < 6:
                send_message(chat_id, render_body_text("❌ Invalid number! Send a valid account number:"), reply_markup=get_cancel_kb())
                return
            if amount > float(get_user(chat_id).get("balance", 0.0)) + 1e-9:
                send_message(chat_id, render_body_text("❌ You don't have enough balance!"))
                user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
                return
            req_id = f"W_{str(uuid.uuid4())[:6].upper()}"
            
            first_name = msg.get("from", {}).get("first_name", "User")
            last_name = msg.get("from", {}).get("last_name", "")
            full_name = f"{first_name} {last_name}".strip()
            
            update_balance(chat_id, -amount)
            pending_withdrawals[req_id] = {"user_id": chat_id, "amount": amount, "method": method, "number": number, "full_name": full_name}
            
            # Save to SQLite for History
            try:
                conn = get_db_conn()
                conn.execute(
                    "INSERT OR REPLACE INTO withdrawals (req_id, user_id, amount, method, status, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                    (req_id, str(chat_id), amount, method, "pending", datetime.utcnow().isoformat())
                )
                conn.commit()
            except Exception as e:
                print(f"⚠️ Failed to save withdrawal to SQLite: {e}")
                
            admin_msg = f"🎙 <b>NEW WITHDRAWAL REQUEST</b>\n\n👤 <b>USER:</b> <a href='tg://user?id={chat_id}'>{full_name}</a>\n💳 <b>WITHDRAWAL:</b> {amount} TK\n🍏 <b>NUMBER:</b> <code>{number}</code>\n🏦 <b>METHOD:</b> {method}\n\n🧾 <b>REQ ID:</b> {req_id}\n👨‍⚖️ <b>PROCESSED BY ADMIN</b>"
            kb = {"inline_keyboard": [[{"text": "APPROVE", "icon_custom_emoji_id": "5352694861990501856", "callback_data": f"wapp_{req_id}", "style": "success"}, {"text": "REJECT", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"wrej_{req_id}", "style": "danger"}]]}
            if bot_settings.get("w_group"):
                send_message(bot_settings["w_group"], render_body_text(admin_msg), reply_markup=kb)
            for adm in bot_settings.get("admins", []):
                send_message(adm, render_body_text(admin_msg), reply_markup=kb)
            if OWNER_ID not in bot_settings.get("admins", []):
                send_message(OWNER_ID, render_body_text(admin_msg), reply_markup=kb)
            
            kb = {"inline_keyboard": [[{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]}
            _after = float(get_user(chat_id).get("balance", 0.0))
            success_text = (f"{PEM['ok']} <b>WITHDRAWAL REQUEST SUBMITTED</b>\n"
                            f"━━━━━━━━━━━━━━━━\n"
                            f"🧾 Req ID: <code>{req_id}</code>\n"
                            f'<tg-emoji emoji-id="{W_MONEY_ICON}">💰</tg-emoji> Amount: <b>{amount:g} ৳</b>\n'
                            f"🏦 Method: <b>{html.escape(str(method))}</b>\n"
                            f"📱 Number: <code>{html.escape(number)}</code>\n"
                            f"💳 Balance: <code>[{_bal_fmt(_after + amount)} → {_bal_fmt(_after)}]</code>\n"
                            f"━━━━━━━━━━━━━━━━\n"
                            f"⏳ Status: <b>Pending review</b>\n"
                            f"<i>You will be notified once it is approved or rejected.</i>")
            
            if msg_id_to_edit:
                edit_message(chat_id, msg_id_to_edit, render_body_text(success_text), reply_markup=kb)
            else:
                send_message(chat_id, render_body_text(success_text), reply_markup=kb)
                
            del user_states[chat_id]
            del temp_data[chat_id]
            return

    # --- Regular Commands ---
    if text.startswith("/start"):
        get_user(chat_id)
        
        # --- PROCESS PENDING REFERRAL (OTP শর্ত সহ) ---
        
        pay_join_referral(chat_id)
                    
        c_msg = bot_settings["custom_messages"].get("start", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['hi']} Welcome!"))
        kb = []
        for b in c_msg.get("buttons", []):
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        
        if kb:
            send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})
            send_message(chat_id, render_body_text(f"{PEM['gear']} Navigation Menu:"), reply_markup=main_menu(chat_id))
        else:
            send_message(chat_id, txt, reply_markup=main_menu(chat_id))
            
    elif text in ("TRAFFIC", "LIVE TRAFFIC"):
        if not bot_settings.get("live_traffic_on", True) and not is_admin(chat_id):
            send_message(chat_id, render_body_text("📴 <b>Live Traffic is currently OFF.</b>")); return
        txt, markup = build_traffic_ui()
        send_message(chat_id, txt, reply_markup=markup)
        
    elif text == "Refer":
        u_data = get_user(chat_id)
        ref_link = f"https://t.me/{BOT_USERNAME}?start={chat_id}"
        c_msg = bot_settings["custom_messages"].get("refer", {})
        
        raw_txt = c_msg.get("text", f"{PEM['gift']} Refer").replace("{ref_link}", ref_link).replace("{total_ref}", str(u_data.get('total_refers', 0))).replace("{ref_reward}", str(bot_settings['refer_reward']))
        if bot_settings.get("ref_need_otp", True):
            raw_txt += "\n⚠️ Referral reward is added after your friend receives their first OTP."
        raw_txt += f"\n💸 OTP BONUS: <b>{float(bot_settings.get('ref_otp_bonus', REF_OTP_BONUS)):g} BDT</b> per OTP (first {int(bot_settings.get('ref_otp_limit', REF_OTP_BONUS_LIMIT))} OTPs of each friend)\n➖➖➖➖➖➖➖"
        txt = render_body_text(raw_txt)
        
        kb = [[{"text": "COPY LINK", "icon_custom_emoji_id": "5192739271886282680", "copy_text": {"text": ref_link}, "style": "success"}]]
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        kb.append([{"text": "CLOSE", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
        
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif text == "WITHDRAWAL":
        if not bot_settings["withdraw_on"]:
            send_message(chat_id, render_body_text(f"{PEM['no']} Withdrawals are currently disabled."),
                         reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]})
        else:
            c_msg = bot_settings["custom_messages"].get("withdrawal", {})
            kb = []
            for m in bot_settings["w_methods"]:
                kb.append([{"text": m.strip(), "icon_custom_emoji_id": _pm_icon(m), "callback_data": f"sel_wm_{m.strip()}", "style": "primary"}])
            for b in c_msg.get("buttons", []):
                b_copy = b.copy()
                if "style" not in b_copy: b_copy["style"] = "primary"
                kb.append([b_copy])
            kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "close_msg", "style": "primary"}])
            send_message(chat_id, "Select withdrawal method:", reply_markup={"inline_keyboard": kb})

    elif text == "Admin Panel" and is_admin(chat_id):
        send_message(chat_id, get_admin_text(), reply_markup=admin_panel_keyboard())

    elif text == "GET NUMBER" and is_sub_locked(chat_id):
        txt, kb = build_sub_menu(chat_id, locked=True)
        send_message(chat_id, txt, reply_markup=kb)

    elif text == "GET NUMBER":
        local_srvs = set([b["service"] for b in number_batches.values() if b["numbers"]])
        stex_srvs = set(bot_settings.get("stex_services", {}).keys())
        voltx_srvs = set(bot_settings.get("voltx_services", {}).keys())
        zenex_srvs = set(bot_settings.get("zenex_services", {}).keys())
        all_services = local_srvs.union(stex_srvs).union(voltx_srvs).union(zenex_srvs).union(set(sf_services_map().keys()))
        
        if not all_services:
            send_message(chat_id, render_body_text(f"{PEM['no']} No numbers or services available!"))
        else:
            c_msg = bot_settings["custom_messages"].get("get_number", {})
            txt = render_body_text(c_msg.get("text", f"{PEM['pin']} Select Service"))
            
            apps_db = bot_settings.get("premium_apps", {})
            kb = []
            # 🌟 সার্ভিসকে দুই ভাগে ভাগ করা হলো: নাম্বারে "WORK" শব্দ থাকলে সেটা OTP WORK ক্যাটাগরিতে,
            # বাকিগুলো (Facebook, Instagram, Telegram, WhatsApp ইত্যাদি) সাধারণ সার্ভিস হিসেবে দেখাবে
            regular_services = sorted([s for s in all_services if "WORK" not in s.upper()])
            work_services = sorted([s for s in all_services if "WORK" in s.upper()])

            def _srv_button(s):
                emoji_id = "5352694861990501856" # Default icon
                for app_key, app_data in apps_db.items():
                    if s.upper() == app_key or s.upper() in app_key or app_key in s.upper():
                        if "id" in app_data:
                            emoji_id = app_data["id"]
                            break
                return {"text": ("🔒 " if lock_service_locked(s) else "") + f"{s}", "icon_custom_emoji_id": emoji_id, "callback_data": f"g_s_{s}", "style": "primary"}

            for s in regular_services:
                kb.append([_srv_button(s)])

            if work_services:
                kb.append([{"text": "── 🛠 OTP WORK ──", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "ignore", "style": "primary"}])
                for s in work_services:
                    kb.append([_srv_button(s)])
            
            for b in c_msg.get("buttons", []): 
                b_copy = b.copy()
                if "style" not in b_copy: b_copy["style"] = "primary"
                kb.append([b_copy])
            kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
            
            send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif text == "Search Number" and is_sub_locked(chat_id):
        txt, kb = build_sub_menu(chat_id, locked=True)
        send_message(chat_id, txt, reply_markup=kb)

    elif text == "Search Number":
        user_states[chat_id] = "wait_for_search"
        c_msg = bot_settings["custom_messages"].get("search_number", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['num']} Search Number"))
        kb = [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb})

    elif text == "2FA ONLINE" or text == "🔐 2FA ONLINE":
        txt = "━━━━━━━━━━━━━━━\n《 🔐 <b>2FA ONLINE</b> 》\n━━━━━━━━━━━━━━━\n<i>Generate your 2FA security code instantly using your secret key.</i>\n━━━━━━━━━━━━━━━"
        kb = [[{"text": "Generate 2fa code", "icon_custom_emoji_id": "5353022963132174959", "callback_data": "gen_2fa", "style": "success"}],
              [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
        send_message(chat_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif text in ("Profile", "MY PROFILE", "MY ACCOUNT"):
        acc_txt, acc_kb = build_account_view(chat_id)
        send_message(chat_id, acc_txt, reply_markup=acc_kb)

    elif text == "LEADERBOARD":
        lb_txt, lb_kb = build_leaderboard_top()
        send_message(chat_id, lb_txt, reply_markup=lb_kb)

    elif text == "Ws Checker":
        if ws_enabled():
            _t, _k = ws_main_view(chat_id)
            send_message(chat_id, _t, reply_markup=_k)
        else:
            send_message(chat_id, render_body_text("❌ <b>Ws Checker</b> এখন বন্ধ আছে।"), reply_markup=main_menu(chat_id))

    elif text == "BOT DEVELOPER" and bot_settings.get("developer_btn_enabled", True):
        send_message(chat_id, f"👨‍💻 <b>BOT DEVELOPER</b>\n\n@{BOT_DEVELOPER_USERNAME}",
                     reply_markup={"inline_keyboard": [[{"text": "Contact Developer", "url": BOT_DEVELOPER_URL, "style": "primary"}],
                                                       [{"text": "Close", "callback_data": "close_msg", "style": "danger"}]]})

    elif text == "SUPPORT":
        c_msg = bot_settings["custom_messages"].get("support", {})
        txt = render_body_text(c_msg.get("text", f"{PEM['msg']} Support"))
        if not txt.strip(): txt = render_body_text(f"{PEM['msg']} Support")
        kb = []
        for b in c_msg.get("buttons", []):
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
            
        sup_link = bot_settings.get("support_link", "")
        if sup_link:
            kb.insert(0, [{"text": "Contact Support", "icon_custom_emoji_id": "5337302974806922068", "url": sup_link, "style": "success"}])
        kb.insert(0, [{"text": "💬 Live Chat with Admin", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "start_live_support", "style": "primary"}])
            
        kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
        send_message(chat_id, txt, reply_markup={"inline_keyboard": kb} if kb else None)

    elif text == "Subscription":
        txt, kb = build_sub_menu(chat_id, locked=False)
        send_message(chat_id, txt, reply_markup=kb)

def expire_previous_number(chat_id):
    if chat_id in user_active_sessions:
        prev_data = user_active_sessions[chat_id]
        prev_msg_id = prev_data["msg_id"]
        nums = prev_data["nums"]
        
        # StexSMS সিস্টেম থেকে রিমুভ করা যাতে ইনবক্সে আর মেসেজ না যায়
        for num in nums:
            if num in stex_assigned_numbers:
                del stex_assigned_numbers[num]
        save_db()
        
        # আগের মেসেজ ইডিট করে Expired বাটন বসানো
        kb = [[{"text": "Number Expired", "icon_custom_emoji_id": "5336997731481193790", "callback_data": "ignore", "style": "danger"}]]
        try:
            edit_message(chat_id, prev_msg_id, "📱\n", reply_markup={"inline_keyboard": kb})
        except:
            pass
        del user_active_sessions[chat_id]

# ==========================================
# Callback Query Handler
# ==========================================
# ==========================================
# 🌟 Sub-Admin Approval System
# ==========================================
pending_approvals = {}
_apv_seq = [0]
_SA_USER_STATES = {"in_live_support", "wait_for_2fa_key", "wait_for_search", "wait_for_prefix_value",
                   "wait_for_withdraw_amount", "wait_for_withdraw_number", "wait_for_sub_screenshot"}
_SA_ALWAYS_STATES = {"wait_for_broadcast": "Broadcast message to all users", "wait_for_txt": "Upload numbers file",
                     "wait_for_test_otp": "Send test OTP to Forward Groups", "wait_for_test_target": "Send test OTP card to a user"}
_SA_ALWAYS_CALLBACKS = {"delete_files": "Delete number files", "del_all_flags": "Delete all flags"}

def _sa_is_subadmin(uid):
    return uid != OWNER_ID and uid in bot_settings["admins"] and not getattr(_sa_local, "replay", False)

def _sa_guard_callback(call):
    uid = call.get("from", {}).get("id")
    if not uid or not _sa_is_subadmin(uid): return False
    d = call.get("data", "")
    return is_admin_only_callback(d) or d.startswith("um_bal_")

def _sa_guard_message(msg):
    uid = msg.get("from", {}).get("id")
    if not uid or not _sa_is_subadmin(uid): return False
    st = user_states.get(msg["chat"]["id"])
    if not st: return False
    return not (st in _SA_USER_STATES or st.startswith("wait_sub_"))

def _sa_create_request(kind, obj, admin_id, chat_id, state0, temp0, desc):
    _apv_seq[0] += 1
    rid = _apv_seq[0]
    pending_approvals[rid] = {"kind": kind, "obj": obj, "admin": admin_id, "chat": chat_id,
                              "state": state0, "temp": temp0, "desc": desc, "time": time.time()}
    user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
    frm = (obj.get("from") or {}) if isinstance(obj, dict) else {}
    name = " ".join([x for x in [frm.get("first_name"), frm.get("last_name")] if x]) or frm.get("username") or ""
    extra = ""
    if kind == "msg":
        t_ = obj.get("text") or obj.get("caption") or ("[file]" if obj.get("document") else "")
        if t_: extra = f"\n⌨️ Input: <code>{html.escape(str(t_)[:80])}</code>"
    elif kind == "cb":
        extra = f"\n🔘 Button: <code>{html.escape(str(obj.get('data', ''))[:60])}</code>"
    send_message(OWNER_ID, render_body_text(
        f"🔔 <b>APPROVAL REQUEST #{rid}</b>\n➖➖➖➖➖➖➖➖\n"
        f"👤 Admin: <code>{admin_id}</code> {html.escape(name)}\n"
        f"📝 {html.escape(desc)}{extra}"),
        reply_markup={"inline_keyboard": [[
            {"text": "Approve", "callback_data": f"apv_ok_{rid}", "style": "success"},
            {"text": "Reject", "callback_data": f"apv_no_{rid}", "style": "danger"}]]})
    send_message(chat_id, render_body_text(f"⏳ <b>Sent to Owner for approval</b> (#{rid})\nYour change will apply only after the Owner approves it."), reply_markup=main_menu(chat_id))

def _sa_run(kind, obj):
    chat_id = obj["chat"]["id"] if kind == "msg" else obj["message"]["chat"]["id"]
    admin_id = obj["from"]["id"]
    state0 = user_states.get(chat_id)
    temp0 = _copy.deepcopy(temp_data.get(chat_id))
    # সবসময় অনুমতি লাগে এমন অ্যাকশন (থ্রেডে চলে বা ফাইলে লেখে, তাই ডিটেক্ট করা যায় না)
    always = None
    if kind == "msg" and state0 in _SA_ALWAYS_STATES: always = _SA_ALWAYS_STATES[state0]
    if kind == "cb" and obj.get("data") in _SA_ALWAYS_CALLBACKS: always = _SA_ALWAYS_CALLBACKS[obj.get("data")]
    if always:
        _sa_create_request(kind, obj, admin_id, chat_id, state0, temp0, always)
        return
    _sa_local.snap = _sa_snapshot(); _sa_local.blocked = None; _sa_local.active = True
    try:
        if kind == "msg": _handle_message_inner(obj)
        else: _handle_callback_impl(obj)
    except ApprovalNeeded:
        pass
    except Exception as e:
        import traceback
        print(f"sub-admin handler error: {e}\n{traceback.format_exc()}", flush=True)
    finally:
        if not getattr(_sa_local, "blocked", None):
            ch = _sa_detect_and_revert()
            if ch: _sa_local.blocked = "Settings change: " + _sa_describe(ch)
        _sa_local.active = False
        blocked = getattr(_sa_local, "blocked", None)
        _sa_local.blocked = None; _sa_local.snap = None
    if blocked:
        _sa_create_request(kind, obj, admin_id, chat_id, state0, temp0, blocked)

def _sa_handle_owner_decision(call):
    chat_id = call["message"]["chat"]["id"]; msg_id = call["message"]["message_id"]
    data = call.get("data", "")
    if chat_id != OWNER_ID or call.get("from", {}).get("id") != OWNER_ID:
        answer_callback(call["id"], "🚫 Only the Owner can do this!", show_alert=True); return
    try: _, act, rid_s = data.split("_"); rid = int(rid_s)
    except Exception: return
    req = pending_approvals.pop(rid, None)
    if not req:
        edit_message(chat_id, msg_id, render_body_text(f"ℹ️ Request #{rid} was already handled (or the bot restarted)."))
        return
    if act == "no":
        edit_message(chat_id, msg_id, render_body_text(f"❌ <b>Rejected</b> request #{rid}\n📝 {html.escape(req['desc'])}"))
        try: send_message(req["admin"], render_body_text(f"❌ <b>Your request #{rid} was rejected by the Owner.</b>\n📝 {html.escape(req['desc'])}"))
        except Exception: pass
        return
    edit_message(chat_id, msg_id, render_body_text(f"✅ <b>Approved</b> request #{rid}\n📝 {html.escape(req['desc'])}"))
    ach = req["chat"]
    if req["state"] is None: user_states.pop(ach, None)
    else: user_states[ach] = req["state"]
    if req["temp"] is None: temp_data.pop(ach, None)
    else: temp_data[ach] = req["temp"]
    _sa_local.replay = True
    try:
        if req["kind"] == "msg": handle_message(req["obj"])
        else: _handle_callback_impl(req["obj"])
    except Exception as e:
        print(f"approval replay error: {e}", flush=True)
    finally:
        _sa_local.replay = False
    try: send_message(req["admin"], render_body_text(f"✅ <b>Your request #{rid} was approved by the Owner and applied.</b>"))
    except Exception: pass

def handle_callback(call):
    try:
        if call.get("data", "") == "pst_menu":
            if not is_admin(call.get("from", {}).get("id")):
                answer_callback(call["id"], "🚫 Admin only", show_alert=True); return
            answer_callback(call["id"])
            edit_message(call["message"]["chat"]["id"], call["message"]["message_id"], render_body_text(panel_stats_text()),
                         reply_markup={"inline_keyboard": [[{"text": "Refresh", "callback_data": "pst_menu", "style": "success"}, {"text": "Back", "callback_data": "system_settings", "style": "danger"}]]})
            return
        if call.get("data", "").startswith("lkm_"):
            lock_handle_callback(call); return
        if call.get("data", "").startswith("blk_"):
            bulk_handle_callback(call); return
        if call.get("data", "").startswith(("sfp_", "sfa_", "ipx_")):
            sf_handle_callback(call); return
        if call.get("data", "").startswith("apv_"):
            _sa_handle_owner_decision(call); return
        if _sa_guard_callback(call):
            _sa_run("cb", call); return
    except Exception as e:
        print(f"handle_callback guard error: {e}", flush=True)
    _handle_callback_impl(call)

def _handle_callback_impl(call):
    global total_assigned_stats
    chat_id = call["message"]["chat"]["id"]
    chat_type = call["message"]["chat"].get("type", "private")
    data = call.get("data", "")

    # 🌐 অনুবাদ কনটেক্সট + ভাষা বাছাই + অ্যাক্টিভিটি
    _tl_ctx.cid = chat_id
    try: _tl_ctx.skip = bool(is_admin(chat_id) and is_admin_only_callback(data))
    except Exception: _tl_ctx.skip = False
    if chat_type == "private" and data.startswith("lang_set_"):
        lang_handle_choice(call, chat_id, call["message"]["message_id"], data)
        return
    if chat_type == "private":
        touch_activity(chat_id)

    # 🌟 Button Loading Fix: বাটন চাপার সাথে সাথেই টেলিগ্রামকে Response দিয়ে দেওয়া, যাতে বাটন আটকে না থাকে!
    if not data.startswith("test_p_conn_") and not data.startswith("c_n_") and not data.startswith("g_c_"):
        try: threading.Thread(target=answer_callback, args=(call["id"],)).start()
        except: pass

    if chat_type != "private" and not (data.startswith("wapp_") or data.startswith("wrej_")):
        return

    msg_id = call["message"]["message_id"]

    if chat_type == "private":
        if is_user_banned(chat_id):
            answer_callback(call["id"], "🚫 You are banned from using this bot!", show_alert=True)
            return

        t_banned, t_until = is_temp_banned(chat_id)
        if t_banned:
            mins_left = max(1, int((t_until - datetime.utcnow()).total_seconds() // 60) + 1)
            answer_callback(call["id"], f"⏳ Temporarily banned! Try again in ~{mins_left} minute(s).", show_alert=True)
            return

        if not check_force_join(chat_id) and data != "check_fj":
            send_force_join_msg(chat_id)
            return

        # 🛠 Maintenance mode (ইনলাইন বাটন)
        if bot_settings.get("maintenance") and not is_admin(chat_id):
            answer_callback(call["id"], "🛠 The bot is under maintenance. Please try again after some time.", show_alert=True)
            return

        # 🔒 সাবস্ক্রিপশন গ্লোবাল গেট (ইনলাইন বাটনের জন্যও)
        if bot_settings.get("sub_on") and not is_admin(chat_id) and not is_subscribed(chat_id) and not data.startswith("sub_") and data not in ["close_msg", "cancel_state"]:
            answer_callback(call["id"], "🔒 You need an active subscription to use this bot!", show_alert=True)
            txt, kb = build_sub_menu(chat_id, locked=True)
            send_message(chat_id, txt, reply_markup=kb)
            return

        # 🔒 নিরাপত্তা: প্রতিটা admin-only callback-এ ফ্রেশ admin চেক (শুধু প্রথমবার Admin Panel খোলার সময় না)
        if is_admin_only_callback(data) and not is_admin(chat_id):
            answer_callback(call["id"], "🚫 You are no longer an admin. Access denied!", show_alert=True)
            return

    if data == "check_fj":
        if check_force_join(chat_id):
            delete_message(chat_id, msg_id)
            send_message(chat_id, render_body_text(f"{PEM['ok']} Thanks for joining! You can now use the bot."), reply_markup=main_menu(chat_id))
            
            # --- PROCESS PENDING REFERRAL (OTP শর্ত সহ) ---
            
            pay_join_referral(chat_id)
        else:
            answer_callback(call["id"], "❌ You haven't joined all channels yet!", show_alert=True)
        return

    try: _remember_name(call.get("from"))
    except Exception: pass

    if data == "ust_main":
        t_, k_ = ust_main_view()
        edit_message(chat_id, msg_id, t_, reply_markup=k_); return
    if data == "ust_wd":
        t_, k_ = ust_withdraw_view()
        edit_message(chat_id, msg_id, t_, reply_markup=k_); return
    if data.startswith("ust_today_"):
        try: p_ = int(data.split("_")[-1])
        except Exception: p_ = 0
        t_, k_ = ust_today_view(p_)
        edit_message(chat_id, msg_id, t_, reply_markup=k_); return
    if data.startswith("ust_all_"):
        parts_ = data.split("_")
        try: sort_, p_ = parts_[2], int(parts_[3])
        except Exception: sort_, p_ = "b", 0
        t_, k_ = ust_all_view(sort_, p_)
        edit_message(chat_id, msg_id, t_, reply_markup=k_); return
    if data == "ust_find":
        user_states[chat_id] = "wait_for_ust_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("🔍 Send the User ID to see balance, OTPs and generated numbers:"), reply_markup=get_cancel_kb()); return

    if data == "tsend_me":
        if user_states.get(chat_id) != "wait_for_test_target":
            answer_callback(call["id"], "Session expired. Open Test again.", show_alert=True); return
        ok_, err_ = deliver_test_otp_card(chat_id, chat_id)
        if ok_:
            send_message(chat_id, render_body_text(f"{PEM['ok']} OTP card sent to your chat!"), reply_markup=main_menu(chat_id))
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        else:
            send_message(chat_id, render_body_text(f"❌ Failed: {html.escape(str(err_))}"), reply_markup=main_menu(chat_id))
        return

    if data.startswith("wsck_"):
        ws_handle_callback(call, chat_id, msg_id, data)
        return

    if data == "toggle_ws_checker":
        on = not ws_enabled()
        bot_settings["ws_checker_enabled"] = on
        save_db()
        answer_callback(call["id"], f"Ws Checker {'ON' if on else 'OFF'}! ইউজাররা পরের বার মেনু খুললে পরিবর্তন দেখবে।", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        try: api_call("sendMessage", {"chat_id": chat_id, "text": "🔄 Menu updated.", "reply_markup": main_menu(chat_id), "disable_notification": True})
        except Exception: pass
        return

    if data == "toggle_dev_btn":
        if str(chat_id) != str(OWNER_ID):
            answer_callback(call["id"], "শুধু Owner এটা বদলাতে পারবে!", show_alert=True)
            return
        bot_settings["developer_btn_enabled"] = not bot_settings.get("developer_btn_enabled", True)
        save_db()
        st = "ON" if bot_settings["developer_btn_enabled"] else "OFF"
        answer_callback(call["id"], f"Developer button {st}! ইউজাররা পরের বার মেনু খুললে পরিবর্তন দেখবে।", show_alert=True)
        try: api_call("sendMessage", {"chat_id": chat_id, "text": "🔄 Menu updated.", "reply_markup": main_menu(chat_id), "disable_notification": True})
        except Exception: pass
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data == "toggle_maint":
        bot_settings["maintenance"] = not bot_settings.get("maintenance", False)
        save_db()
        answer_callback(call["id"], f"Maintenance {'ON — ইউজাররা বট ব্যবহার করতে পারবে না' if bot_settings['maintenance'] else 'OFF — বট চালু'}", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data == "toggle_numdesign":
        bot_settings["number_screen_design"] = 1 if int(bot_settings.get("number_screen_design", 2) or 2) == 2 else 2
        save_db()
        answer_callback(call["id"], f"Number Screen Design {bot_settings['number_screen_design']} সেট হলো!")
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data == "bon_menu" or data.startswith("bon_"):
        user_states.pop(chat_id, None)
        cfg = bot_settings.setdefault("otp_bonus", {"enabled": True, "period": "daily", "tiers": []})
        tiers = cfg.setdefault("tiers", [])
        parts = data.split("_")
        act = parts[1] if len(parts) > 1 else "menu"
        idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
        if act == "on":
            cfg["enabled"] = not cfg.get("enabled", True); save_db()
        elif act == "per":
            cfg["period"] = "lifetime" if cfg.get("period", "daily") == "daily" else "daily"; save_db()
        elif act == "del" and idx is not None and idx < len(tiers):
            tiers.pop(idx); save_db()
        elif act in ("add", "lim", "rew"):
            if act != "add" and (idx is None or idx >= len(tiers)):
                answer_callback(call["id"], "বোনাস পাওয়া যায়নি", show_alert=True); return
            user_states[chat_id] = {"add": "wait_bon_add", "lim": "wait_bon_lim", "rew": "wait_bon_rew"}[act]
            temp_data[chat_id] = {"idx": idx, "msg_id": msg_id}
            prompt = {"add": "➕ <b>নতুন বোনাস</b>\nফরম্যাট: <code>লিমিট | রিওয়ার্ড</code>\nউদাহরণ: <code>50 | 5</code> (৫০টা OTP পেলে ৫ BDT)",
                      "lim": "✏️ <b>নতুন OTP লিমিট লিখুন</b> (যেমন: 100)",
                      "rew": "💰 <b>নতুন রিওয়ার্ড লিখুন</b> (যেমন: 5)"}[act]
            edit_message(chat_id, msg_id, render_body_text(prompt), reply_markup=get_cancel_kb())
            return
        b_txt, b_kb = bonus_menu_view()
        edit_message(chat_id, msg_id, render_body_text(b_txt), reply_markup=b_kb)
        return

    if data == "toggle_group_design":
        bot_settings["group_design"] = (int(bot_settings.get("group_design", 1) or 1) % 3) + 1
        bot_settings["group_custom_active"] = ""
        save_db()
        answer_callback(call["id"], f"OTP Group Design {bot_settings['group_design']} সেট হলো!")
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data == "edit_group_title":
        user_states[chat_id] = "wait_group_title"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text(f"✏️ <b>Group Design 2-এর শিরোনাম লিখুন</b>\nবর্তমান: {bot_settings.get('group_title', 'BEST OTP EXPERT')}"), reply_markup=get_cancel_kb())
        return

    if data == "sve_menu" or data.startswith("sve_"):
        user_states.pop(chat_id, None)
        names = sve_services()
        if data == "sve_menu":
            kb = [[{"text": n, "callback_data": f"sve_p_{i}", "style": "primary"}] for i, n in enumerate(names)]
            kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}])
            edit_message(chat_id, msg_id, render_body_text("🛠 <b>Service Editor</b>\n\nযে সার্ভিস এডিট করবেন সেটা সিলেক্ট করুন:" if names else "🛠 <b>Service Editor</b>\n\nএখনো কোনো সার্ভিস নেই।"), reply_markup={"inline_keyboard": kb})
            return
        try:
            kind, idx = data.split("_")[1], int(data.split("_")[2])
            name = names[idx]
        except Exception:
            answer_callback(call["id"], "সার্ভিস পাওয়া যায়নি, আবার মেনু খুলুন।", show_alert=True)
            return
        if kind == "p":
            edit_message(chat_id, msg_id, render_body_text(sve_info_text(name)), reply_markup=sve_page_kb(idx))
            return
        if kind == "u":
            _t, _k = sve_perm_view(idx, name)
            edit_message(chat_id, msg_id, _t, reply_markup=_k)
            return
        if kind == "c":
            try:
                _country = sve_countries(name)[int(data.split("_")[3])]
            except Exception:
                answer_callback(call["id"], "দেশ পাওয়া যায়নি, আবার খুলুন।", show_alert=True)
                return
            user_states[chat_id] = "wait_sve_perm"
            temp_data[chat_id] = {"svc": name, "country": _country, "idx": idx, "msg_id": msg_id}
            edit_message(chat_id, msg_id, render_body_text(f"👥 <b>{html.escape(name)} / {html.escape(_country)}</b>\n\nপ্রতি ইউজার কয়টা নাম্বার পাবে? (1–100) — বর্তমান: <b>{get_per_user_count(name, _country)}</b>\n\nদেশের নাম বদলাতে নিচের বাটন চাপুন।"),
                         reply_markup={"inline_keyboard": [[{"text": "Rename Country", "icon_custom_emoji_id": "5190751148704833975", "callback_data": f"sve_n_{idx}_{data.split('_')[3]}", "style": "primary"}],
                                                          [{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]})
            return
        if kind == "n":
            try:
                _country = sve_countries(name)[int(data.split("_")[3])]
            except Exception:
                answer_callback(call["id"], "দেশ পাওয়া যায়নি, আবার খুলুন।", show_alert=True)
                return
            user_states[chat_id] = "wait_sve_cname"
            temp_data[chat_id] = {"svc": name, "country": _country, "idx": idx, "msg_id": msg_id}
            edit_message(chat_id, msg_id, render_body_text(f"✏️ <b>{html.escape(name)} / {html.escape(_country)}</b>\n\nনতুন country name লিখুন:"), reply_markup=get_cancel_kb())
            return
        prompts = {"n": ("wait_sve_rename", "✏️ <b>নতুন নাম লিখুন</b> (বর্তমান: {n})"),
                   "r": ("wait_sve_reward", "💰 <b>নতুন OTP Reward লিখুন</b> (যেমন: 0.50) — {n}"),
                   "e": ("wait_sve_emoji", "✨ <b>Premium Emoji ID</b> পাঠান (শুধু সংখ্যা) — {n}")}
        if kind in prompts:
            st, tx = prompts[kind]
            user_states[chat_id] = st
            temp_data[chat_id] = {"svc": name, "idx": idx, "msg_id": msg_id}
            edit_message(chat_id, msg_id, render_body_text(tx.format(n=name)), reply_markup=get_cancel_kb())
        return

    if data == "toggle_prefix_feature":
        new_state = not bot_settings.get("prefix_enabled", True)
        bot_settings["prefix_enabled"] = new_state
        if not new_state:
            user_prefix_filter.clear()
        save_db()
        answer_callback(call["id"], f"Prefix option {'ON' if new_state else 'OFF'} করা হলো!")
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data.startswith("cdz_"):
        cdz_handle_callback(call, chat_id, msg_id, data)
        return

    if data == "toggle_traffic_scope":
        bot_settings["traffic_scope"] = "all" if bot_settings.get("traffic_scope", "bot") == "bot" else "bot"
        save_db()
        answer_callback(call["id"], "Live Traffic: " + ("Bot Only" if bot_settings["traffic_scope"] == "bot" else "All Panel Traffic"))
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())
        return

    if data == "otpd_menu":
        edit_message(chat_id, msg_id, render_body_text(f"🎨 <b>OTP DESIGN SETTINGS</b>\n\nCurrent: <b>OTP DESIGN {int(bot_settings.get('otp_design', 4) or 4)}</b>\nChoose how users see their OTP message (OTP Group design does not change):"), reply_markup=otp_design_keyboard())
        return

    if data.startswith("otpd_set_"):
        try: n_ = int(data.split("_")[-1])
        except Exception: return
        if n_ not in (1, 2, 3, 4, 5, 6, 7): return
        bot_settings["otp_design"] = n_
        bot_settings["otp_custom_active"] = ""
        save_db()
        edit_message(chat_id, msg_id, render_body_text(f"🎨 <b>OTP DESIGN SETTINGS</b>\n\n✅ Now using: <b>OTP DESIGN {n_}</b>"), reply_markup=otp_design_keyboard())
        return

    if data == "otpd_preview":
        app_full_name, prem_app_html = get_service_info_html("Telegram")
        card = build_otp_card(app_full_name, prem_app_html, "AO", "+244912345678", 1.1, chat_id, otp="12345")
        send_message(chat_id, card, reply_markup={"inline_keyboard": build_otp_button_kb("12345", "Telegram code 12345", reward=1.1, prem_app_html=prem_app_html)}, effect_id=current_otp_effect())
        return

    if data == "toggle_cc":
        user_hide_cc[chat_id] = not user_hide_cc.get(chat_id, False)
        kb_src = number_kb_cache.get((chat_id, msg_id)) or call["message"].get("reply_markup") or {}
        active = user_active_sessions.get(chat_id, {}).get("nums", [])
        by_digits = {}
        for n_ in active:
            d_ = re.sub(r"\D", "", str(n_))
            by_digits[d_] = d_
            by_digits[split_country_code(d_)[1]] = d_
        new_rows = []
        for row in kb_src.get("inline_keyboard", []):
            new_row = []
            for b in row:
                b = dict(b)
                if b.get("callback_data") == "toggle_cc":
                    b = cc_toggle_button(chat_id)
                elif "copy_text" in b:
                    old_copy = b["copy_text"].get("text", "")
                    full = by_digits.get(re.sub(r"\D", "", old_copy))
                    if full:
                        _t0 = b.get("text", "")
                        _ix = _t0.find(old_copy)
                        if _ix < 0: _ix = 0
                        _pre = _t0[:_ix]
                        suffix = _t0[_ix + len(old_copy):]
                        shown = format_num_for_user(full, chat_id)
                        b["text"] = f"{_pre}{shown}{suffix}"
                        b["copy_text"] = {"text": shown}
                new_row.append(b)
            new_rows.append(new_row)
        new_markup = {"inline_keyboard": new_rows}
        api_call("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": msg_id, "reply_markup": new_markup})
        number_kb_cache[(chat_id, msg_id)] = new_markup
        return

    if data in ("acc_home", "acc_history", "acc_refer"):
        if data == "acc_home": v_txt, v_kb = build_account_view(chat_id)
        elif data == "acc_history": v_txt, v_kb = build_history_view(chat_id)
        else: v_txt, v_kb = build_referral_view(chat_id)
        edit_message(chat_id, msg_id, v_txt, reply_markup=v_kb)
        answer_callback(call["id"])
        return

    if data in ("pf_refer", "pf_withdraw"):
        fake = {"chat": {"id": chat_id, "type": "private"}, "from": call.get("from", {}),
                "text": "Refer" if data == "pf_refer" else "WITHDRAWAL"}
        handle_message(fake)
        return

    if data.startswith("ulb_"):
        try:
            if data in ("ulb_refresh", "ulb_top"): kind, per = "top", "today"
            elif data == "ulb_myrank": kind, per = "rank", "today"
            else:
                _p = data.split("_")
                kind, per = _p[1], "_".join(_p[2:]) or "today"
            if kind == "rank":
                lb_txt, lb_kb = build_leaderboard_me(call.get("from", {}).get("id", chat_id), per)
            else:
                lb_txt, lb_kb = build_leaderboard_top(per)
            lb_safe_edit(chat_id, msg_id, lb_txt, lb_kb)
        except Exception as e:
            print(f"leaderboard error: {e}", flush=True)
        return

    if data == "close_msg":
        delete_message(chat_id, msg_id)

    elif data == "start_live_support":
        user_states[chat_id] = "in_live_support"
        edit_message(chat_id, msg_id, render_body_text(
            f"{PEM['msg']} <b>Live Chat শুরু হয়েছে</b>\n\nএখন থেকে আপনি যা লিখবেন, সেটা সরাসরি অ্যাডমিনের কাছে যাবে — অ্যাডমিন এখান থেকেই রিপ্লাই দিবেন।"
        ), reply_markup={"inline_keyboard": [[{"text": "❌ End Chat", "callback_data": "end_live_support", "style": "danger"}]]})

    elif data == "end_live_support":
        if user_states.get(chat_id) == "in_live_support":
            del user_states[chat_id]
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['ok']} Live chat বন্ধ করা হলো। ধন্যবাদ!"))

    elif data == "cancel_state":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        delete_message(chat_id, msg_id)

    elif data == "cancel_2fa":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        txt = "━━━━━━━━━━━━━━━\n《 🔐 <b>2FA ONLINE</b> 》\n━━━━━━━━━━━━━━━\n<i>Generate your 2FA security code instantly using your secret key.</i>\n━━━━━━━━━━━━━━━"
        kb = [[{"text": "Generate 2fa code", "icon_custom_emoji_id": "5353022963132174959", "callback_data": "gen_2fa", "style": "success"}],
              [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    elif data == "gen_2fa":
        user_states[chat_id] = "wait_for_2fa_key"
        temp_data[chat_id] = {"msg_id": msg_id}
        txt = "━━━━━━━━━━━━━━━\n《 🔑 <b>ENTER 2FA KEY</b> 》\n━━━━━━━━━━━━━━━\n📝 <b>SEND YOUR 2FA SECRET KEY</b>\n━━━━━━━━━━━━━━━"
        kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_2fa", "style": "danger"}]]}
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup=kb)
        answer_callback(call["id"])

    elif data.startswith("ref_2fa_"):
        secret = data.replace("ref_2fa_", "")
        try:
            totp = pyotp.TOTP(secret)
            code = totp.now()
            remaining_time = 30 - (int(time.time()) % 30)
            
            success_txt = (
                f"━━━━━━━━━━━━━━━\n"
                f"《 🔐 <b>2FA CODE</b> 》\n"
                f"━━━━━━━━━━━━━━━\n"
                f"🔐 <b>CODE:</b> <code>{code}</code>\n"
                f"━━━━━━━━━━━━━━━\n"
                f"🕓 <b>EXPIRES IN:</b> {remaining_time}s\n"
                f"━━━━━━━━━━━━━━━"
            )
            kb = [[{"text": f"Click to copy {code}", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": code}, "style": "success"}],
                  [{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": f"ref_2fa_{secret}", "style": "primary"},
                   {"text": "New Code", "icon_custom_emoji_id": "5352552689983067014", "callback_data": "gen_2fa", "style": "danger"}],
                  [{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}]]
            
            edit_message(chat_id, msg_id, render_body_text(success_txt), reply_markup={"inline_keyboard": kb})
        except:
            answer_callback(call["id"], "❌ Error refreshing code!", show_alert=True)

    elif data == "cancel_dxa_edit":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>"), reply_markup=dxa_control_keyboard())
        
    elif data == "dummy_alert":
        answer_callback(call["id"], "This feature will be added later!", show_alert=True)
        
    elif data.startswith("trf_"):
        traffic_handle_callback(call, chat_id, msg_id, data)

    elif data == "refresh_traffic":
        txt, markup = build_traffic_ui()
        edit_message(chat_id, msg_id, txt, reply_markup=markup)
        answer_callback(call["id"], "✅ Traffic Refreshed!", show_alert=False)

    elif data.startswith("exp_rng_"):
        srv_query = data.replace("exp_rng_", "")
        
        country_stats = {}
        current_time = time.time()
        for t in recent_traffic:
            if current_time - t.get("time", 0) <= 3600:
                if t.get("service", "").startswith(srv_query):
                    iso = t.get("iso", "XX")
                    flag = t.get("flag", "🌍")
                    if iso not in country_stats:
                        country_stats[iso] = {"count": 0, "flag": flag}
                    country_stats[iso]["count"] += 1
        
        if not country_stats:
            answer_callback(call["id"], "❌ No recent traffic found for this service!", show_alert=True)
            return
            
        kb = []
        for iso, c_data in sorted(country_stats.items(), key=lambda x: x[1]["count"], reverse=True):
            count = c_data["count"]
            c_name = iso
            flag_char = ""
            emoji_id = None
            for code, fdata in bot_settings.get("premium_flags", {}).items():
                if fdata.get("iso") == iso:
                    c_name = fdata.get("name", iso)
                    if "id" in fdata: emoji_id = fdata["id"]
                    if "char" in fdata: flag_char = fdata["char"]
                    break
            
            btn_text = f"{c_name} ({iso}) - {count} OTP".strip()
            btn = {"text": btn_text, "callback_data": f"exp_c_{srv_query}_{iso}", "style": "primary"}
            if emoji_id: btn["icon_custom_emoji_id"] = emoji_id
            kb.append([btn])
            
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "refresh_traffic", "style": "danger"}])
        
        app_full_name, prem_app_html = get_service_info_html(srv_query)
        edit_message(chat_id, msg_id, render_body_text(f"📊 <b>Explore Service: {prem_app_html} {app_full_name}</b>\n\nSelect a country to view available ranges:"), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    elif data.startswith("exp_c_"):
        parts = data.split("_")
        srv_query = parts[2]
        iso_query = parts[3]
        
        nums = []
        current_time = time.time()
        for t in recent_traffic:
            if current_time - t.get("time", 0) <= 3600:
                if t.get("service", "").startswith(srv_query) and t.get("iso") == iso_query:
                    # 🌟 X রিমুভ করে ক্লিন রেঞ্জ নেওয়া হলো
                    num = t.get("real_range", t.get("number", "").replace("X", "").replace("x", "")).replace("+", "").strip()
                    if num: nums.append(num)
        
        if not nums:
            answer_callback(call["id"], "❌ No recent numbers found for this country!", show_alert=True)
            return
            
        # শুধুমাত্র StexSMS Services থেকে রেঞ্জ নিবো (Search Countries নিবো না, কারণ ওগুলোতে শুধু দেশের কোড থাকে)
        known_ranges = set()
        for s_name, c_dict in bot_settings.get("stex_services", {}).items():
            for c_name, r_list in c_dict.items():
                for r in r_list:
                    # 🌟 এখানেও সেভ করা রেঞ্জ থেকে X সরিয়ে নিচ্ছি
                    known_ranges.add(r.replace("X", "").replace("x", ""))
                    
        sorted_known = sorted(list(known_ranges), key=len, reverse=True)
        
        r_counts = Counter()
        for num in nums:
            matched = False
            for r in sorted_known:
                if num.startswith(r):
                    r_counts[r] += 1
                    matched = True
                    break
            if not matched:
                if len(num) >= 7:
                    r_counts[num[:7]] += 1
                else:
                    r_counts[num] += 1
                    
        r_list = r_counts.most_common(12)
        
        kb = []
        temp_row = []
        for r, count in r_list:
            # 🌟 বাটনে এবং কলব্যাকে যাতে কোনো X না থাকে তা নিশ্চিত করা হলো
            clean_r = str(r).replace("X", "").replace("x", "")
            temp_row.append({"text": f"{clean_r} ({count})", "icon_custom_emoji_id": "5352862640592949843", "callback_data": f"c_n_s_{clean_r}_{srv_query}", "style": "primary"})
            if len(temp_row) == 2:
                kb.append(temp_row)
                temp_row = []
        if temp_row:
            kb.append(temp_row)
            
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"exp_rng_{srv_query}", "style": "danger"}])
        
        app_full_name, prem_app_html = get_service_info_html(srv_query)
        prem_flag_html = get_flag_info_html(iso_query)
        
        edit_message(chat_id, msg_id, render_body_text(f"📊 <b>Ranges for {prem_app_html} {app_full_name} - {prem_flag_html} {iso_query}</b>\n\nClick on any range to copy it."), reply_markup={"inline_keyboard": kb})
        answer_callback(call["id"])

    # --- User Management Flows Integration ---
    elif data == "user_management":
        edit_message(chat_id, msg_id, get_user_management_text(), reply_markup=user_management_keyboard())

    elif data == "um_manage_balance":
        user_states[chat_id] = "wait_for_um_bal_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to Manage Balance:"), reply_markup=get_cancel_kb())
        
    elif data in ("um_bal_add", "um_bal_sub"):
        if user_states.get(chat_id) != "wait_for_um_bal_choice" or chat_id not in temp_data:
            answer_callback(call["id"], "Session expired. Open Manage Balance again.", show_alert=True)
            return
        temp_data[chat_id]["sign"] = 1 if data == "um_bal_add" else -1
        user_states[chat_id] = "wait_for_um_bal_amt"
        _w = "ADD" if data == "um_bal_add" else "REMOVE"
        edit_message(chat_id, msg_id, render_body_text(f"{'➕' if data == 'um_bal_add' else '➖'} Send the amount to <b>{_w}</b> (e.g. 50):"), reply_markup=get_cancel_kb())

    elif data == "um_ctl":
        user_states[chat_id] = "wait_for_um_ctl_find"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("🎛 <b>User Control</b>\n\nSend the user's <b>Chat ID</b> or <b>@username</b>:"), reply_markup=get_cancel_kb())

    elif data.startswith("um_c_"):
        try: _, _, act, uid_s = data.split("_", 3)
        except Exception: return
        if act in ("ref", "ban", "unb"):
            if act in ("ban", "unb"):
                um_set_ban(uid_s, act == "ban")
                try:
                    send_message(int(uid_s), render_body_text(
                        "🚫 <b>You are banned from using this bot!</b>\nIf you think this is a mistake, please contact support." if act == "ban"
                        else "✅ <b>Your account has been unbanned.</b> You can use the bot again."))
                except Exception: pass
            txt_, kb_ = um_profile_view(uid_s)
            if not txt_:
                answer_callback(call["id"], "User not found!", show_alert=True)
                return
            edit_message(chat_id, msg_id, txt_, reply_markup=kb_)
        elif act in ("add", "sub"):
            user_states[chat_id] = "wait_for_um_ctl_amt"
            temp_data[chat_id] = {"target": uid_s, "sign": 1 if act == "add" else -1, "msg_id": msg_id}
            edit_message(chat_id, msg_id, render_body_text(f"{'➕' if act == 'add' else '➖'} Send the amount (৳) to <b>{'ADD to' if act == 'add' else 'REMOVE from'}</b> <code>{uid_s}</code>:"), reply_markup=get_cancel_kb())

    elif data in ("upc_country", "upc_service"):
        if chat_id not in temp_data or user_states.get(chat_id) not in ("wait_for_batch_price", "wait_for_batch_perm"):
            answer_callback(call["id"], "Session expired. Upload the file again.", show_alert=True)
            return
        if data == "upc_country":
            user_states[chat_id] = "wait_for_country"
            edit_message(chat_id, msg_id, render_body_text("🌍 নতুন <b>country name</b> লিখুন (e.g., NORWAY):"), reply_markup=get_cancel_kb())
        else:
            user_states[chat_id] = "wait_for_service"
            edit_message(chat_id, msg_id, render_body_text("🛠 নতুন <b>service name</b> লিখুন (e.g., WHATSAPP):"), reply_markup=get_cancel_kb())

    elif data.startswith("upn_") and user_states.get(chat_id) == "wait_for_upload_panel" and chat_id in temp_data:
        try: temp_data[chat_id]["panel"] = list(bot_settings.get("panel_stats", {}).keys())[int(data[4:])]
        except Exception: temp_data[chat_id]["panel"] = "Unknown"
        user_states[chat_id] = "wait_for_upload_bc"
        answer_callback(call["id"])
        send_message(chat_id, render_body_text("📢 <b>Broadcast</b>\n\nনাম্বার এড হওয়ার পর সব ইউজারের কাছে ব্রডকাস্ট যাবে কি?"), reply_markup={"inline_keyboard": [
            [{"text": "Add + Broadcast", "callback_data": "upb_yes", "style": "success"}, {"text": "Add Silently", "callback_data": "upb_no", "style": "primary"}],
            [{"text": "Cancel", "callback_data": "cancel_state", "style": "danger"}]]})

    elif data in ("upb_yes", "upb_no"):
        if user_states.get(chat_id) != "wait_for_upload_bc" or chat_id not in temp_data:
            answer_callback(call["id"], "Session expired. Upload the file again.", show_alert=True)
            return
        try: delete_message(chat_id, msg_id)
        except Exception: pass
        upload_finalize(chat_id, data == "upb_yes")

    elif data == "um_ban_unban":
        user_states[chat_id] = "wait_for_um_ban_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to Ban or Unban:"), reply_markup=get_cancel_kb())

    elif data == "um_user_profile":
        user_states[chat_id] = "wait_for_um_prof_uid"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID to View Profile:"), reply_markup=get_cancel_kb())

    # --- Menu Design Integration ---
    elif data == "menu_design_list":
        edit_message(chat_id, msg_id, render_body_text(f"🎨 <b>Menu Design Editor</b>\n\nSelect a menu block to edit its Body Text and Inline Buttons. You can use Premium Emojis too!"), reply_markup=menu_design_list_keyboard())

    elif data == "md_reset_defaults":
        bot_settings["custom_messages"] = DEFAULT_CUSTOM_MESSAGES.copy()
        save_db()
        answer_callback(call["id"], "✅ Resetted to Premium Defaults!", show_alert=True)

    elif data.startswith("md_edit_"):
        answer_callback(call["id"])
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        key = data.replace("md_edit_", "")
        cm_text = render_body_text(bot_settings["custom_messages"].get(key, {}).get("text", "..."))
        try:
            edit_message(chat_id, msg_id, render_body_text(f"🎨 <b>Editing: {key.upper()}</b>\n\nPreview of current Text:\n{cm_text}"), reply_markup=menu_edit_options_keyboard(key))
        except: pass

    elif data.startswith("md_text_"):
        key = data.replace("md_text_", "")
        user_states[chat_id] = "wait_for_menu_text"
        temp_data[chat_id] = {"msg_id": msg_id, "menu_key": key}
        edit_message(chat_id, msg_id, render_body_text(f"📝 <b>Edit Body: {key.upper()}</b>\n\nSend the new text. You can use Premium Emojis directly here.\n(Use standard HTML like <b>bold</b>, <i>italic</i> for formatting)"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"md_edit_{key}", "style": "danger"}]]})

    elif data.startswith("md_btns_"):
        answer_callback(call["id"]) 
        if chat_id in user_states: del user_states[chat_id] 
        if chat_id in temp_data: del temp_data[chat_id]
        key = data.replace("md_btns_", "")
        try:
            edit_message(chat_id, msg_id, render_body_text(f"⚙️ <b>Edit Inline Buttons: {key.upper()}</b>"), reply_markup=menu_buttons_list_keyboard(key))
        except: pass

    elif data.startswith("md_addbtn_"):
        key = data.replace("md_addbtn_", "")
        user_states[chat_id] = "wait_for_menu_btn"
        temp_data[chat_id] = {"msg_id": msg_id, "menu_key": key}
        edit_message(chat_id, msg_id, render_body_text(f"➕ <b>Add Button: {key.upper()}</b>\n\nSend custom button in this format:\n<code>Button Text - https://link.com</code>\n\n<i>(Only normal Emojis supported here!)</i>"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"md_btns_{key}", "style": "danger"}]]})

    elif data.startswith("md_delbtn_"):
        parts = data.split("_")
        key = parts[2]
        b_idx = int(parts[3])
        if b_idx < len(bot_settings["custom_messages"][key]["buttons"]):
            del bot_settings["custom_messages"][key]["buttons"][b_idx]
            save_db()
            answer_callback(call["id"], "✅ Button Deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"⚙️ <b>Edit Inline Buttons: {key.upper()}</b>"), reply_markup=menu_buttons_list_keyboard(key))

    elif data.startswith("wdamt_"):
        try: amt_ = float(data.split("_", 1)[1])
        except Exception: return
        td_ = temp_data.get(chat_id)
        allowed_ = [float(x) for x in (bot_settings.get("w_amounts") or []) if float(x) >= float(bot_settings.get("min_withdraw", 0) or 0)]
        if not td_ or user_states.get(chat_id) != "wait_for_withdraw_pick" or amt_ not in allowed_:
            answer_callback(call["id"], "Session expired. Open WITHDRAWAL again.", show_alert=True)
            return
        bal_ = float(get_user(chat_id).get("balance", 0.0))
        if amt_ > bal_ + 1e-9:
            answer_callback(call["id"], f"❌ Not enough balance! You have {bal_:.2f} ৳", show_alert=True)
            return
        td_["amount"] = amt_; td_["balance"] = bal_
        user_states[chat_id] = "wait_for_withdraw_number"
        edit_message(chat_id, msg_id, render_body_text(
            f'<tg-emoji emoji-id="{W_MONEY_ICON}">💰</tg-emoji> Amount: <b>{amt_:g} ৳</b>\n🏦 Method: <b>{html.escape(str(td_["method"]))}</b>\n\n📱 Send your account number below:'),
            reply_markup=get_cancel_kb())
        answer_callback(call["id"])

    elif data == "wam_menu":
        _t, _k = w_amounts_view()
        edit_message(chat_id, msg_id, _t, reply_markup=_k)

    elif data == "wam_set":
        user_states[chat_id] = "wait_for_wam_set"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("💰 <b>Set Withdraw Amounts</b>\n\nঅ্যামাউন্টগুলো স্পেস/কমা দিয়ে লিখুন (সর্বোচ্চ ২০টা), যেমন:\n<code>50 100 200 500</code>"), reply_markup=get_cancel_kb())

    elif data == "wam_clear":
        bot_settings["w_amounts"] = []
        save_db()
        _t, _k = w_amounts_view()
        edit_message(chat_id, msg_id, _t, reply_markup=_k)

    elif data.startswith("sel_wm_"):
        method = data.replace("sel_wm_", "")
        bal = get_user(chat_id).get('balance', 0.0)
        min_w = bot_settings['min_withdraw']
        amts = sorted({float(x) for x in (bot_settings.get("w_amounts") or []) if float(x) > 0 and float(x) >= float(min_w)})
        if amts:
            if not amts or bal < amts[0]:
                answer_callback(call["id"], f"Minimum withdrawal amount is {(amts[0] if amts else float(min_w)):g} ৳ (Balance: {float(bal):.2f} ৳)", show_alert=True)
                return
            temp_data[chat_id] = {"method": method, "balance": bal, "msg_id": msg_id}
            user_states[chat_id] = "wait_for_withdraw_pick"
            rows_, row_ = [], []
            for a in amts:
                row_.append({"text": f"{a:g} ৳", "icon_custom_emoji_id": W_MONEY_ICON, "callback_data": f"wdamt_{a:g}", "style": "primary"})
                if len(row_) == 3: rows_.append(row_); row_ = []
            if row_: rows_.append(row_)
            rows_.append([{"text": "Cancel", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "cancel_state", "style": "danger"}])
            edit_message(chat_id, msg_id, render_body_text(
                f'<tg-emoji emoji-id="{W_MONEY_ICON}">💰</tg-emoji> <b>Select the withdraw amount:</b>\n\n'
                f"🏦 Method: <b>{html.escape(method)}</b>\n💳 Balance: <b>{float(bal):.2f} ৳</b>"), reply_markup={"inline_keyboard": rows_})
            answer_callback(call["id"])
            return

        if bal < min_w:
            answer_callback(call["id"], f"Minimum withdrawal amount is {min_w} ৳", show_alert=True)
            return
            
        temp_data[chat_id] = {"method": method, "balance": bal, "msg_id": msg_id}
        user_states[chat_id] = "wait_for_withdraw_amount"
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['ok']} Method: {method}\n💰 Available Balance: {bal} ৳\n\n📝 Enter the amount you want to withdraw (Min: {min_w} ৳):"), reply_markup=get_cancel_kb())
        answer_callback(call["id"])

    elif data == "test_message_flow":
        user_states[chat_id] = "wait_for_test_number"
        temp_data[chat_id] = {}
        edit_message(chat_id, msg_id, render_body_text("🧪 <b>Test Mode</b>\n\n📝 Send the Number (e.g. +8801712345678):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]]})

    elif data == "manage_emojis":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['star']} <b>Premium Emoji Management</b>\n\nUpload your TXT files or manually add them below:"), reply_markup=emoji_settings_keyboard())

    elif data == "tgchk_setup":
        has_session = bool(bot_settings.get("tg_check_session"))
        is_on = bot_settings.get("tg_check_enabled", True)
        if has_session:
            status_txt = "🟢 চালু (ON)" if is_on else "🔴 বন্ধ (OFF)"
            toggle_txt = "🔴 Turn OFF" if is_on else "🟢 Turn ON"
            toggle_style = "danger" if is_on else "success"
            edit_message(chat_id, msg_id, render_body_text(
                f"🟢 <b>TG Checker</b>\n\nStatus: {status_txt}\n"
                f"(session আগে থেকেই সেটাপ করা আছে -- বন্ধ করলে login মুছবে না, শুধু চেক করা থামবে)"
            ), reply_markup={"inline_keyboard": [
                [{"text": toggle_txt, "callback_data": "tgchk_toggle", "style": toggle_style}],
                [{"text": "🔁 নতুন করে Setup করুন", "callback_data": "tgchk_new_setup", "style": "primary"}],
                [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
            ]})
        else:
            temp_data[chat_id] = {}
            user_states[chat_id] = "wait_tgchk_api_id"
            edit_message(chat_id, msg_id, render_body_text(
                f"🟢 <b>TG Checker Setup</b>\n\nStatus: ❌ Not configured yet\n\n"
                f"📝 Step 1/4 — my.telegram.org থেকে পাওয়া <b>API_ID</b> পাঠান (শুধু সংখ্যা):"
            ), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]]})

    elif data == "tgchk_toggle":
        bot_settings["tg_check_enabled"] = not bot_settings.get("tg_check_enabled", True)
        save_db()
        # ON/OFF করার পর পুরনো connected client (থাকলে) সাথে সাথেই ফেলে দেওয়া হচ্ছে,
        # যাতে পরের বার আবার ON করলে/session বদলালে ঠিকভাবে রিকানেক্ট করে
        reset_tg_check_client()
        is_on = bot_settings["tg_check_enabled"]
        status_txt = "🟢 চালু (ON)" if is_on else "🔴 বন্ধ (OFF)"
        toggle_txt = "🔴 Turn OFF" if is_on else "🟢 Turn ON"
        toggle_style = "danger" if is_on else "success"
        edit_message(chat_id, msg_id, render_body_text(
            f"🟢 <b>TG Checker</b>\n\nStatus: {status_txt}\n"
            f"(session আগে থেকেই সেটাপ করা আছে -- বন্ধ করলে login মুছবে না, শুধু চেক করা থামবে)"
        ), reply_markup={"inline_keyboard": [
            [{"text": toggle_txt, "callback_data": "tgchk_toggle", "style": toggle_style}],
            [{"text": "🔁 নতুন করে Setup করুন", "callback_data": "tgchk_new_setup", "style": "primary"}],
            [{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
        ]})
        answer_callback(call["id"], f"TG Checker {'ON' if is_on else 'OFF'} করা হলো!")

    elif data == "tgchk_new_setup":
        temp_data[chat_id] = {}
        user_states[chat_id] = "wait_tgchk_api_id"
        edit_message(chat_id, msg_id, render_body_text(
            f"🟢 <b>TG Checker Setup</b>\n\nএখন নতুন করে সেটাপ শুরু করলে পুরনোটা বদলে যাবে।\n\n"
            f"📝 Step 1/4 — my.telegram.org থেকে পাওয়া <b>API_ID</b> পাঠান (শুধু সংখ্যা):"
        ), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]]})

    elif data == "tgchk_cancel_login":
        for k in ("wait_tgchk_api_id", "wait_tgchk_api_hash", "wait_tgchk_phone", "wait_tgchk_code", "wait_tgchk_password"):
            pass
        if chat_id in user_states: del user_states[chat_id]
        tg_client = temp_data.get(chat_id, {}).get("tgchk_client")
        if tg_client:
            try: run_on_telethon_loop(tg_client.disconnect())
            except Exception: pass
        if chat_id in temp_data: del temp_data[chat_id]
        edit_message(chat_id, msg_id, render_body_text("❌ TG Checker সেটাপ বাতিল করা হলো।"), reply_markup=system_settings_keyboard())

    elif data == "up_flags_txt":
        user_states[chat_id] = "wait_for_flag_txt"
        edit_message(chat_id, msg_id, render_body_text("📂 Please upload the <b>Flag Emojis</b> <code>.txt</code> file."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "up_apps_txt":
        user_states[chat_id] = "wait_for_app_txt"
        edit_message(chat_id, msg_id, render_body_text("📂 Please upload the <b>Service Apps</b> <code>.txt</code> file."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "add_single_emoji":
        user_states[chat_id] = "wait_for_emoji_extract"
        edit_message(chat_id, msg_id, render_body_text("📝 যেকোনো একটি Premium Emoji সেন্ড করুন (যেমন: 🇧🇩 বা 🚫):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_emojis", "style": "danger"}]]})

    elif data == "dl_flags_txt":
        content = generate_emoji_txt("flags")
        if content:
            send_document(chat_id, "Flag_Emojis.txt", content)
            answer_callback(call["id"], "✅ Downloaded!")
        else:
            answer_callback(call["id"], "❌ No Flag Emojis found!", show_alert=True)

    elif data == "dl_apps_txt":
        content = generate_emoji_txt("apps")
        if content:
            send_document(chat_id, "Service_Apps.txt", content)
            answer_callback(call["id"], "✅ Downloaded!")
        else:
            answer_callback(call["id"], "❌ No App Emojis found!", show_alert=True)

    elif data == "del_all_flags":
        bot_settings["premium_flags"] = {}
        save_db()
        answer_callback(call["id"], "✅ All Premium Flags Deleted Successfully!", show_alert=True)

    elif data == "broadcast_msg":
        user_states[chat_id] = "wait_for_broadcast"
        edit_message(chat_id, msg_id, render_body_text("📢 <b>Broadcast Mode</b>\n\nSend the message you want to broadcast (Text, Photo, Video, File etc)."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]]})

    elif data == "upload_num":
        user_states[chat_id] = "wait_for_txt"
        edit_message(chat_id, msg_id, render_body_text("📂 নাম্বারগুলো <b>পেস্ট করুন</b> (যেকোনো ফরম্যাট) অথবা <b>যেকোনো ফাইল</b> পাঠান।"), reply_markup={"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]]})

    elif data == "up_cat_real" or data == "up_cat_work":
        if chat_id not in temp_data or "numbers" not in temp_data[chat_id]:
            answer_callback(call["id"], "❌ Session expired, please upload the file again.", show_alert=True)
            return
        temp_data[chat_id]["category"] = "work" if data == "up_cat_work" else "real"
        user_states[chat_id] = "wait_for_service"
        label = "🛠 OTP Work" if data == "up_cat_work" else "🔵 Real Service"
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['ok']} Category: <b>{label}</b>\n\n📌 Enter the service name (e.g., WHATSAPP):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]})

    elif data == "delete_files":
        kb = []
        for b_id, b_data in sorted(number_batches.items(), key=lambda kv: str(kv[1].get("service", "")).upper()):
            _svc = str(b_data.get("service") or "Unknown")
            kb.append([{"text": f"{_svc} | {b_data['filename']} ({len(b_data['numbers'])})", "icon_custom_emoji_id": _service_icon_id(_svc), "callback_data": f"del_b_{b_id}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "primary"}])
        txt = "🗑 Select a file to delete:" if len(kb) > 1 else f"{PEM['no']} No files found."
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("del_b_"):
        b_id = data.split("del_b_")[1]
        if b_id in number_batches:
            del number_batches[b_id]
            save_db()
            answer_callback(call["id"], "✅ File deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "delete_files", "id": call["id"]})

    elif data in ("show_used", "show_unused") or data.startswith("dlu_") or data.startswith("dln_"):
        svc_used, svc_unused = {}, {}
        for n_clean, sv in used_numbers_meta.items():
            svc_used.setdefault(sv, []).append("+" + n_clean)
        known_used = set(used_numbers_meta)
        legacy = [n for n in used_numbers_list if _clean_n(n) not in known_used]
        if legacy: svc_used.setdefault("Unknown", []).extend(legacy)
        for b_ in number_batches.values():
            svc_unused.setdefault(str(b_.get("service") or "Unknown"), []).extend(n_["num"] for n_ in b_["numbers"])
        names_ = sorted(set(svc_used) | set(svc_unused), key=lambda x: x.upper())
        if data.startswith("dlu_") or data.startswith("dln_"):
            try: sv = names_[int(data.split("_")[1])]
            except Exception:
                answer_callback(call["id"], "সার্ভিস পাওয়া যায়নি, মেনু আবার খুলুন।", show_alert=True); return
            lst = svc_used.get(sv, []) if data.startswith("dlu_") else svc_unused.get(sv, [])
            if not lst:
                answer_callback(call["id"], "❌ এই সার্ভিসে কোনো নাম্বার নেই!", show_alert=True); return
            kind_ = "used" if data.startswith("dlu_") else "unused"
            fname = re.sub(r"[^A-Za-z0-9_-]", "_", sv) + f"_{kind_}.txt"
            send_document(chat_id, fname, "\n".join(lst).encode("utf-8"))
            answer_callback(call["id"])
            return
        tot_u = sum(len(v) for v in svc_used.values()); tot_n = sum(len(v) for v in svc_unused.values())
        lines = [f"📊 <b>Numbers by Service</b>", f"Total Used: <b>{tot_u}</b> | Total Unused: <b>{tot_n}</b>", ""]
        kb = []
        for i_, sv in enumerate(names_):
            u_, n_ = len(svc_used.get(sv, [])), len(svc_unused.get(sv, []))
            lines.append(f"• <b>{sv}</b> — Used: {u_} | Unused: {n_}")
            ic = _service_icon_id(sv)
            kb.append([{"text": f"{sv} Used ({u_})", "icon_custom_emoji_id": ic, "callback_data": f"dlu_{i_}", "style": "danger"},
                       {"text": f"Unused ({n_})", "icon_custom_emoji_id": ic, "callback_data": f"dln_{i_}", "style": "success"}])
        kb.append([{"text": "All Used", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_used", "style": "primary"},
                   {"text": "All Unused", "icon_custom_emoji_id": "5257969839313526622", "callback_data": "dl_unused", "style": "primary"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "primary"}])
        if not names_: lines.append("কোনো নাম্বার নেই।")
        edit_message(chat_id, msg_id, render_body_text("\n".join(lines)), reply_markup={"inline_keyboard": kb})

    elif data == "dl_used":
        if not used_numbers_list:
            answer_callback(call["id"], "❌ No used numbers found!", show_alert=True)
            return
        content = "\n".join(used_numbers_list).encode('utf-8')
        send_document(chat_id, "used_numbers.txt", content)
        answer_callback(call["id"])

    elif data == "dl_unused":
        unused_list = [n["num"] for b in number_batches.values() for n in b["numbers"]]
        if not unused_list:
            answer_callback(call["id"], "❌ No unused numbers found!", show_alert=True)
            return
        content = "\n".join(unused_list).encode('utf-8')
        send_document(chat_id, "unused_numbers.txt", content)
        answer_callback(call["id"])

    elif data == "lb_main":
        txt = f"━━━━━━━━━━━━━━━\n《 {PEM['admin']} <b>LEADER BOARD MENU</b> 》\n━━━━━━━━━━━━━━━\n<i>Select a category to view the top performers or history.</i>\n━━━━━━━━━━━━━━━"
        kb = [
            [{"text": "Top Referrers", "icon_custom_emoji_id": "5420145051336485498", "callback_data": "lb_top_refs", "style": "primary"}],
            [{"text": "Top OTP Receivers", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "lb_top_otps", "style": "primary"}],
            [{"text": "Today's Top OTP", "icon_custom_emoji_id": "5353001161878182134", "callback_data": "lb_today_otps", "style": "success"}],
            [{"text": "Withdrawal History", "icon_custom_emoji_id": "5348469219761626211", "callback_data": "lb_w_history", "style": "success"}],
            [{"text": "Back to Admin", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_admin", "style": "danger"}]
        ]
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("lb_"):
        sub = data.replace("lb_", "")
        edit_message(chat_id, msg_id, render_body_text("⌛ <i>Fetching Data...</i>"))

        num_map = {"1": "1️⃣", "2": "2️⃣", "3": "3️⃣", "4": "4️⃣", "5": "5️⃣", "6": "6️⃣", "7": "7️⃣", "8": "8️⃣", "9": "9️⃣", "0": "0️⃣"}
        def get_p_num(n): return "".join([num_map.get(c, c) for c in str(n)])

        try:
            conn = get_db_conn()
            cur = conn.cursor()

            if sub == "top_refs":
                title, field, limit, icon = "TOP 5 REFERRERS", "total_refers", 5, PEM.get('user', '👥')
                rows = cur.execute(
                    f"SELECT user_id, {field} as val FROM users WHERE {field} > 0 ORDER BY {field} DESC LIMIT ?",
                    (limit,)
                ).fetchall()
                res_txt = ""
                count = 1
                for r in rows:
                    p = "└" if count == limit else "├"
                    res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={r['user_id']}'>{r['user_id']}</a> ➔ <b>{r['val']}</b>\n"
                    count += 1
                if not res_txt: res_txt = "└ <i>No data found.</i>\n"

            elif sub == "top_otps":
                title, field, limit, icon = "TOP 5 OTP RECEIVERS", "total_otps", 5, PEM.get('msg', '📩')
                rows = cur.execute(
                    f"SELECT user_id, {field} as val FROM users WHERE {field} > 0 ORDER BY {field} DESC LIMIT ?",
                    (limit,)
                ).fetchall()
                res_txt = ""
                count = 1
                for r in rows:
                    p = "└" if count == limit else "├"
                    res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={r['user_id']}'>{r['user_id']}</a> ➔ <b>{r['val']}</b>\n"
                    count += 1
                if not res_txt: res_txt = "└ <i>No data found.</i>\n"

            elif sub == "today_otps":
                title, limit, icon = "TODAY'S TOP OTP RECEIVERS", 10, PEM.get('msg', '📩')
                today = datetime.utcnow().strftime("%Y-%m-%d")
                rows = cur.execute(
                    "SELECT user_id, daily_otps_received as val FROM users WHERE daily_stats_date = ? AND daily_otps_received > 0 ORDER BY daily_otps_received DESC LIMIT ?",
                    (today, limit)
                ).fetchall()
                res_txt = ""
                count = 1
                for r in rows:
                    p = "└" if count == limit else "├"
                    res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={r['user_id']}'>{r['user_id']}</a> ➔ <b>{r['val']}</b>\n"
                    count += 1
                if not res_txt: res_txt = "└ <i>আজকে এখনো কেউ OTP নেয়নি।</i>\n"

            elif sub == "w_history":
                title, limit, icon = "LAST 10 WITHDRAWALS", 10, PEM.get('money', '💸')
                rows = cur.execute(
                    "SELECT user_id, amount, status FROM withdrawals ORDER BY timestamp DESC LIMIT ?",
                    (limit,)
                ).fetchall()
                res_txt = ""
                count = 1
                for r in rows:
                    s = str(r['status'] or 'pending').lower()
                    stat_icon = PEM.get('ok','✅') if s in ["approved","success"] else PEM.get('no','❌') if s=="rejected" else "⏳"
                    uid = r['user_id'] or 'User'
                    p = "└" if count == limit else "├"
                    res_txt += f"{p} {get_p_num(count)} <a href='tg://user?id={uid}'>{uid}</a> ➔ <b>{r['amount'] or 0}৳</b> {stat_icon}\n"
                    count += 1
                if not res_txt: res_txt = "└ <i>No history found.</i>\n"

            final_msg = f"━━━━━━━━━━━━━━━\n{icon} <b>{title}</b>\n━━━━━━━━━━━━━━━\n{res_txt}━━━━━━━━━━━━━━━"
            kb = [[{"text": "Refresh", "icon_custom_emoji_id": "5420155432272438703", "callback_data": data, "style": "success"}, {"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "lb_main", "style": "danger"}]]
            edit_message(chat_id, msg_id, render_body_text(final_msg), reply_markup={"inline_keyboard": kb})

        except Exception as e:
            edit_message(chat_id, msg_id, render_body_text(f"❌ Error: {e}"), reply_markup={"inline_keyboard": [[{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "lb_main", "style": "danger"}]]})

    elif data == "back_to_admin":
        if chat_id in user_states: del user_states[chat_id]
        edit_message(chat_id, msg_id, get_admin_text(), reply_markup=admin_panel_keyboard())
        
    elif data == "system_settings":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['gear']} <b>System Settings</b>\nManage advanced bot configurations below:"), reply_markup=system_settings_keyboard())

    elif data == "stex_control":
        edit_message(chat_id, msg_id, render_body_text(f"🌐 <b>StexSMS Control Panel</b>\n\nTotal API Keys: {len(bot_settings.get('stex_keys', []))}\nManage your StexSMS API Keys below:"), reply_markup=stex_control_keyboard())

    elif data == "add_stex_key":
        user_states[chat_id] = "wait_for_add_stex_key"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the new StexSMS API Key (e.g. nxa_...):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_control", "style": "danger"}]]})

    elif data == "view_stex_keys":
        kb = []
        for idx, key in enumerate(bot_settings.get("stex_keys", [])):
            safe_name = key[:10] + "..." if len(key)>10 else key
            kb.append([{"text": f"Delete {safe_name}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_nxa_{idx}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🗑 <b>Select StexSMS Key to Delete:</b>"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("del_nxa_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("stex_keys", [])):
            del bot_settings["stex_keys"][idx]
            save_db()
            answer_callback(call["id"], "✅ StexSMS Key Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "view_stex_keys", "id": call["id"]})

    elif data == "stex_search_country":
        kb = []
        for idx, c in enumerate(bot_settings.get("search_countries", [])):
            kb.append([{"text": f"Delete {c}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_sc_{idx}", "style": "danger"}])
        kb.append([{"text": "Add Country Code", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_search_country", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🌍 <b>Allowed Search Countries:</b>\nOnly these country codes will be allowed in Search Number."), reply_markup={"inline_keyboard": kb})

    elif data == "add_search_country":
        user_states[chat_id] = "wait_for_add_sc"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Country Code (e.g. 880 or 92):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_search_country", "style": "danger"}]]})

    elif data.startswith("del_sc_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("search_countries", [])):
            del bot_settings["search_countries"][idx]
            save_db()
            answer_callback(call["id"], "✅ Country Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "stex_search_country", "id": call["id"]})

    elif data == "manage_stex_srv":
        kb = []
        srvs = bot_settings.get("stex_services", {})
        apps_db = bot_settings.get("premium_apps", {})
        for srv in srvs:
            emoji_id = "5257969839313526622"
            for app_key, app_data in apps_db.items():
                if srv.upper() == app_key or srv.upper() in app_key or app_key in srv.upper():
                    if "id" in app_data:
                        emoji_id = app_data["id"]
                        break
            kb.append([{"text": f"{srv}", "icon_custom_emoji_id": emoji_id, "callback_data": f"nx_srv_{srv}", "style": "primary"}])
        kb.append([{"text": "Add New Service", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "nx_add_srv", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "stex_control", "style": "danger"}])
        edit_message(chat_id, msg_id, render_body_text("📦 <b>StexSMS Services Manager</b>\nManage your API-based dynamic services below:"), reply_markup={"inline_keyboard": kb})

    elif data == "nx_add_srv":
        user_states[chat_id] = "wait_nx_srv_name"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Enter Service Name (e.g. TELEGRAM):"), reply_markup=get_cancel_kb())

    elif data.startswith("nx_srv_"):
        srv = data.replace("nx_srv_", "")
        kb = []
        countries = bot_settings["stex_services"].get(srv, {})
        flags_db = bot_settings.get("premium_flags", {})
        for c in countries:
            emoji_id = "5780471598922337683"
            for flag_code, flag_data in flags_db.items():
                iso = flag_data.get("iso", "").upper()
                name = flag_data.get("name", "").upper()
                if c.upper() == iso or c.upper() == name or c.upper() in name or name in c.upper():
                    if "id" in flag_data:
                        emoji_id = flag_data["id"]
                        break
            kb.append([{"text": f"{c} ({len(countries[c])} Ranges)", "icon_custom_emoji_id": emoji_id, "callback_data": f"nx_cnt_{srv}_{c}", "style": "primary"}])
        kb.append([{"text": "Add Country", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"nx_add_cnt_{srv}", "style": "success"}])
        kb.append([{"text": "Delete Service", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"nx_del_srv_{srv}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_stex_srv", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text(f"📂 <b>Service: {srv}</b>\nManage countries for this service:"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("nx_add_cnt_"):
        srv = data.replace("nx_add_cnt_", "")
        user_states[chat_id] = "wait_nx_cnt_name"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv}
        edit_message(chat_id, msg_id, render_body_text(f"🌍 Enter Country Name for <b>{srv}</b> (e.g. BD, INDIA):"), reply_markup=get_cancel_kb())

    elif data.startswith("nx_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        ranges = bot_settings["stex_services"][srv].get(cnt, [])
        
        kb = []
        row = []
        for r in ranges:
            row.append({"text": f"Delete {r}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"nx_dr_{srv}_{cnt}_{r}", "style": "danger"})
            if len(row) == 2:
                kb.append(row)
                row = []
        if row: kb.append(row)
        
        kb.append([{"text": "Add Range", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"nx_addr_{srv}_{cnt}", "style": "success"}])
        kb.append([{"text": "Delete Entire Country", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"nx_del_cnt_{srv}_{cnt}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"nx_srv_{srv}", "style": "primary"}])
        
        txt = f"📍 <b>Service: {srv} | Country: {cnt}</b>\n\n<b>Total Ranges:</b> {len(ranges)}\n<i>Click on a range below to delete it, or add a new one.</i>"
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("nx_addr_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        user_states[chat_id] = "wait_nx_addr"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv, "cnt": cnt}
        edit_message(chat_id, msg_id, render_body_text(f"📝 Send the new Range for <b>{cnt}</b> (e.g. 88017):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"nx_cnt_{srv}_{cnt}", "style": "danger"}]]})

    elif data.startswith("nx_dr_"):
        parts = data.split("_")
        srv, cnt, rng = parts[2], parts[3], parts[4]
        if rng in bot_settings["stex_services"].get(srv, {}).get(cnt, []):
            bot_settings["stex_services"][srv][cnt].remove(rng)
            save_db()
            answer_callback(call["id"], f"✅ Range {rng} deleted!", show_alert=True)
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"nx_cnt_{srv}_{cnt}", "id": call["id"]})

    elif data.startswith("nx_del_srv_"):
        srv = data.replace("nx_del_srv_", "")
        if srv in bot_settings["stex_services"]: del bot_settings["stex_services"][srv]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_stex_srv", "id": call["id"]})

    elif data.startswith("nx_del_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[3], parts[4]
        if cnt in bot_settings["stex_services"].get(srv, {}): del bot_settings["stex_services"][srv][cnt]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"nx_srv_{srv}", "id": call["id"]})

    elif data == "voltx_control":
        edit_message(chat_id, msg_id, render_body_text(f"⚡ <b>Voltx Control Panel</b>\n\nTotal API Keys: {len(bot_settings.get('voltx_keys', []))}\nManage your Voltx API Keys below:"), reply_markup=voltx_control_keyboard())

    elif data == "add_voltx_key":
        user_states[chat_id] = "wait_for_add_voltx_key"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the new Voltx API Key:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "voltx_control", "style": "danger"}]]})

    elif data == "view_voltx_keys":
        kb = []
        for idx, key in enumerate(bot_settings.get("voltx_keys", [])):
            safe_name = key[:10] + "..." if len(key)>10 else key
            kb.append([{"text": f"Delete {safe_name}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_vtx_{idx}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "voltx_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🗑 <b>Select Voltx Key to Delete:</b>"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("del_vtx_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("voltx_keys", [])):
            del bot_settings["voltx_keys"][idx]
            save_db()
            answer_callback(call["id"], "✅ Voltx Key Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "view_voltx_keys", "id": call["id"]})

    elif data == "voltx_search_country":
        kb = []
        for idx, c in enumerate(bot_settings.get("voltx_search_countries", [])):
            kb.append([{"text": f"Delete {c}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_vsc_{idx}", "style": "danger"}])
        kb.append([{"text": "Add Country Code", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_voltx_search_country", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "voltx_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🌍 <b>Voltx Allowed Ranges:</b>\nOnly these ranges/codes will be allowed in Voltx Search Number."), reply_markup={"inline_keyboard": kb})

    elif data == "add_voltx_search_country":
        user_states[chat_id] = "wait_for_add_vsc"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Voltx Range Code (e.g. 26134):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "voltx_search_country", "style": "danger"}]]})

    elif data.startswith("del_vsc_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("voltx_search_countries", [])):
            del bot_settings["voltx_search_countries"][idx]
            save_db()
            answer_callback(call["id"], "✅ Voltx Range Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "voltx_search_country", "id": call["id"]})

    elif data == "manage_voltx_srv":
        kb = []
        srvs = bot_settings.get("voltx_services", {})
        apps_db = bot_settings.get("premium_apps", {})
        for srv in srvs:
            emoji_id = "5257969839313526622"
            for app_key, app_data in apps_db.items():
                if srv.upper() == app_key or srv.upper() in app_key or app_key in srv.upper():
                    if "id" in app_data: emoji_id = app_data["id"]; break
            kb.append([{"text": f"{srv}", "icon_custom_emoji_id": emoji_id, "callback_data": f"vx_srv_{srv}", "style": "primary"}])
        kb.append([{"text": "Add New Service", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "vx_add_srv", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "voltx_control", "style": "danger"}])
        edit_message(chat_id, msg_id, render_body_text("⚡ <b>Voltx Services Manager</b>\nManage your API-based dynamic services below:"), reply_markup={"inline_keyboard": kb})

    elif data == "vx_add_srv":
        user_states[chat_id] = "wait_vx_srv_name"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Enter Service Name (e.g. TELEGRAM):"), reply_markup=get_cancel_kb())

    elif data.startswith("vx_srv_"):
        srv = data.replace("vx_srv_", "")
        kb = []
        countries = bot_settings["voltx_services"].get(srv, {})
        flags_db = bot_settings.get("premium_flags", {})
        for c in countries:
            emoji_id = "5780471598922337683"
            for flag_code, flag_data in flags_db.items():
                iso = flag_data.get("iso", "").upper()
                name = flag_data.get("name", "").upper()
                if c.upper() == iso or c.upper() == name or c.upper() in name or name in c.upper():
                    if "id" in flag_data: emoji_id = flag_data["id"]; break
            kb.append([{"text": f"{c} ({len(countries[c])} Ranges)", "icon_custom_emoji_id": emoji_id, "callback_data": f"vx_cnt_{srv}_{c}", "style": "primary"}])
        kb.append([{"text": "Add Country", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"vx_add_cnt_{srv}", "style": "success"}])
        _cr = bot_settings.get("panel_rates", {}).get("voltx", {}).get(srv.upper())
        kb.append([{"text": f"OTP Rate: {_cr if _cr is not None else 'default'} (tap to set)", "callback_data": f"vx_rate_{srv}", "style": "success"}])
        kb.append([{"text": "Delete Service", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"vx_del_srv_{srv}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_voltx_srv", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text(f"📂 <b>Service: {srv}</b>\nManage countries for this service:"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("vx_add_cnt_"):
        srv = data.replace("vx_add_cnt_", "")
        user_states[chat_id] = "wait_vx_cnt_name"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv}
        edit_message(chat_id, msg_id, render_body_text(f"🌍 Enter Country Name for <b>{srv}</b> (e.g. BD, INDIA):"), reply_markup=get_cancel_kb())

    elif data.startswith("vx_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        ranges = bot_settings["voltx_services"][srv].get(cnt, [])
        kb = []
        row = []
        for r in ranges:
            row.append({"text": f"Delete {r}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"vx_dr_{srv}_{cnt}_{r}", "style": "danger"})
            if len(row) == 2:
                kb.append(row)
                row = []
        if row: kb.append(row)
        kb.append([{"text": "Add Range", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"vx_addr_{srv}_{cnt}", "style": "success"}])
        kb.append([{"text": "Delete Entire Country", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"vx_del_cnt_{srv}_{cnt}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"vx_srv_{srv}", "style": "primary"}])
        txt = f"📍 <b>Service: {srv} | Country: {cnt}</b>\n\n<b>Total Ranges:</b> {len(ranges)}\n<i>Click on a range below to delete it, or add a new one.</i>"
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("vx_addr_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        user_states[chat_id] = "wait_vx_addr"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv, "cnt": cnt}
        edit_message(chat_id, msg_id, render_body_text(f"📝 Send the new Range for <b>{cnt}</b> (e.g. 26134):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"vx_cnt_{srv}_{cnt}", "style": "danger"}]]})

    elif data.startswith("vx_dr_"):
        parts = data.split("_")
        srv, cnt, rng = parts[2], parts[3], parts[4]
        if rng in bot_settings["voltx_services"].get(srv, {}).get(cnt, []):
            bot_settings["voltx_services"][srv][cnt].remove(rng)
            save_db()
            answer_callback(call["id"], f"✅ Range {rng} deleted!", show_alert=True)
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"vx_cnt_{srv}_{cnt}", "id": call["id"]})

    elif data.startswith("vx_rate_"):
        srv = data.replace("vx_rate_", "")
        user_states[chat_id] = "sf_wait_pr"; temp_data[chat_id] = {"sf": {"tag": "voltx", "srv": srv, "back": f"vx_srv_{srv}"}}
        send_message(chat_id, render_body_text(f"✏️ Send the OTP rate for <b>{html.escape(srv)}</b> (voltx). /cancel to stop."))
    elif data.startswith("vx_del_srv_"):
        srv = data.replace("vx_del_srv_", "")
        _old = bot_settings["voltx_services"].pop(srv, {})
        _dl = bot_settings.setdefault("voltx_deleted_srv", [])
        if srv.upper() not in [x.upper() for x in _dl]: _dl.append(srv.upper())
        bot_settings.get("panel_rates", {}).get("voltx", {}).pop(srv.upper(), None)
        _used = {r for cs in bot_settings["voltx_services"].values() for rs in cs.values() for r in rs}
        _sc = bot_settings.get("voltx_search_countries", [])
        bot_settings["voltx_search_countries"] = [r for r in _sc if r in _used or not any(r in rs for rs in _old.values())]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_voltx_srv", "id": call["id"]})

    elif data.startswith("vx_del_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[3], parts[4]
        if cnt in bot_settings["voltx_services"].get(srv, {}): del bot_settings["voltx_services"][srv][cnt]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"vx_srv_{srv}", "id": call["id"]})

    # --- ZENEX CONTROL CALLBACKS ---
    elif data == "zenex_control":
        edit_message(chat_id, msg_id, render_body_text(f"💠 <b>Zenex Control Panel</b>\n\nTotal API Keys: {len(bot_settings.get('zenex_keys', []))}\nManage your Zenex API Keys below:"), reply_markup=zenex_control_keyboard())

    elif data == "add_zenex_key":
        user_states[chat_id] = "wait_for_add_zenex_key"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the new Zenex API Key:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "zenex_control", "style": "danger"}]]})

    elif data == "view_zenex_keys":
        kb = []
        for idx, key in enumerate(bot_settings.get("zenex_keys", [])):
            safe_name = key[:10] + "..." if len(key)>10 else key
            kb.append([{"text": f"Delete {safe_name}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_znx_{idx}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "zenex_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🗑 <b>Select Zenex Key to Delete:</b>"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("del_znx_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("zenex_keys", [])):
            del bot_settings["zenex_keys"][idx]
            save_db()
            answer_callback(call["id"], "✅ Zenex Key Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "view_zenex_keys", "id": call["id"]})

    elif data == "zenex_search_country":
        kb = []
        for idx, c in enumerate(bot_settings.get("zenex_search_countries", [])):
            kb.append([{"text": f"Delete {c}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"del_zsc_{idx}", "style": "danger"}])
        kb.append([{"text": "Add Country Code", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "add_zenex_search_country", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "zenex_control", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text("🌍 <b>Zenex Allowed Ranges:</b>\nOnly these ranges/codes will be allowed in Zenex Search Number."), reply_markup={"inline_keyboard": kb})

    elif data == "add_zenex_search_country":
        user_states[chat_id] = "wait_for_add_zsc"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Zenex Range Code (e.g. 224):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "zenex_search_country", "style": "danger"}]]})

    elif data.startswith("del_zsc_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings.get("zenex_search_countries", [])):
            del bot_settings["zenex_search_countries"][idx]
            save_db()
            answer_callback(call["id"], "✅ Zenex Range Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "zenex_search_country", "id": call["id"]})

    elif data == "manage_zenex_srv":
        kb = []
        srvs = bot_settings.get("zenex_services", {})
        apps_db = bot_settings.get("premium_apps", {})
        for srv in srvs:
            emoji_id = "5257969839313526622"
            for app_key, app_data in apps_db.items():
                if srv.upper() == app_key or srv.upper() in app_key or app_key in srv.upper():
                    if "id" in app_data: emoji_id = app_data["id"]; break
            kb.append([{"text": f"{srv}", "icon_custom_emoji_id": emoji_id, "callback_data": f"zx_srv_{srv}", "style": "primary"}])
        kb.append([{"text": "Add New Service", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "zx_add_srv", "style": "success"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "zenex_control", "style": "danger"}])
        edit_message(chat_id, msg_id, render_body_text("💠 <b>Zenex Services Manager</b>\nManage your API-based dynamic services below:"), reply_markup={"inline_keyboard": kb})

    elif data == "zx_add_srv":
        user_states[chat_id] = "wait_zx_srv_name"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Enter Service Name (e.g. TELEGRAM):"), reply_markup=get_cancel_kb())

    elif data.startswith("zx_srv_"):
        srv = data.replace("zx_srv_", "")
        kb = []
        countries = bot_settings["zenex_services"].get(srv, {})
        flags_db = bot_settings.get("premium_flags", {})
        for c in countries:
            emoji_id = "5780471598922337683"
            for flag_code, flag_data in flags_db.items():
                iso = flag_data.get("iso", "").upper()
                name = flag_data.get("name", "").upper()
                if c.upper() == iso or c.upper() == name or c.upper() in name or name in c.upper():
                    if "id" in flag_data: emoji_id = flag_data["id"]; break
            kb.append([{"text": f"{c} ({len(countries[c])} Ranges)", "icon_custom_emoji_id": emoji_id, "callback_data": f"zx_cnt_{srv}_{c}", "style": "primary"}])
        kb.append([{"text": "Add Country", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"zx_add_cnt_{srv}", "style": "success"}])
        _cr = bot_settings.get("panel_rates", {}).get("zenex", {}).get(srv.upper())
        kb.append([{"text": f"OTP Rate: {_cr if _cr is not None else 'default'} (tap to set)", "callback_data": f"zx_rate_{srv}", "style": "success"}])
        kb.append([{"text": "Delete Service", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"zx_del_srv_{srv}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_zenex_srv", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text(f"📂 <b>Service: {srv}</b>\nManage countries for this service:"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("zx_add_cnt_"):
        srv = data.replace("zx_add_cnt_", "")
        user_states[chat_id] = "wait_zx_cnt_name"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv}
        edit_message(chat_id, msg_id, render_body_text(f"🌍 Enter Country Name for <b>{srv}</b> (e.g. BD, INDIA):"), reply_markup=get_cancel_kb())

    elif data.startswith("zx_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        ranges = bot_settings["zenex_services"][srv].get(cnt, [])
        kb = []
        row = []
        for r in ranges:
            row.append({"text": f"Delete {r}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"zx_dr_{srv}_{cnt}_{r}", "style": "danger"})
            if len(row) == 2:
                kb.append(row)
                row = []
        if row: kb.append(row)
        kb.append([{"text": "Add Range", "icon_custom_emoji_id": "5420323438508155202", "callback_data": f"zx_addr_{srv}_{cnt}", "style": "success"}])
        kb.append([{"text": "Delete Entire Country", "icon_custom_emoji_id": "5422557736330106570", "callback_data": f"zx_del_cnt_{srv}_{cnt}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"zx_srv_{srv}", "style": "primary"}])
        txt = f"📍 <b>Service: {srv} | Country: {cnt}</b>\n\n<b>Total Ranges:</b> {len(ranges)}\n<i>Click on a range below to delete it, or add a new one.</i>"
        edit_message(chat_id, msg_id, render_body_text(txt), reply_markup={"inline_keyboard": kb})

    elif data.startswith("zx_addr_"):
        parts = data.split("_")
        srv, cnt = parts[2], parts[3]
        user_states[chat_id] = "wait_zx_addr"
        temp_data[chat_id] = {"msg_id": msg_id, "srv": srv, "cnt": cnt}
        edit_message(chat_id, msg_id, render_body_text(f"📝 Send the new Range for <b>{cnt}</b> (e.g. 224):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"zx_cnt_{srv}_{cnt}", "style": "danger"}]]})

    elif data.startswith("zx_dr_"):
        parts = data.split("_")
        srv, cnt, rng = parts[2], parts[3], parts[4]
        if rng in bot_settings["zenex_services"].get(srv, {}).get(cnt, []):
            bot_settings["zenex_services"][srv][cnt].remove(rng)
            save_db()
            answer_callback(call["id"], f"✅ Range {rng} deleted!", show_alert=True)
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"zx_cnt_{srv}_{cnt}", "id": call["id"]})

    elif data.startswith("zx_rate_"):
        srv = data.replace("zx_rate_", "")
        user_states[chat_id] = "sf_wait_pr"; temp_data[chat_id] = {"sf": {"tag": "zenex", "srv": srv, "back": f"zx_srv_{srv}"}}
        send_message(chat_id, render_body_text(f"✏️ Send the OTP rate for <b>{html.escape(srv)}</b> (zenex). /cancel to stop."))
    elif data.startswith("zx_del_srv_"):
        srv = data.replace("zx_del_srv_", "")
        _old = bot_settings["zenex_services"].pop(srv, {})
        _dl = bot_settings.setdefault("zenex_deleted_srv", [])
        if srv.upper() not in [x.upper() for x in _dl]: _dl.append(srv.upper())
        bot_settings.get("panel_rates", {}).get("zenex", {}).pop(srv.upper(), None)
        _used = {r for cs in bot_settings["zenex_services"].values() for rs in cs.values() for r in rs}
        _sc = bot_settings.get("zenex_search_countries", [])
        bot_settings["zenex_search_countries"] = [r for r in _sc if r in _used or not any(r in rs for rs in _old.values())]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": "manage_zenex_srv", "id": call["id"]})

    elif data.startswith("zx_del_cnt_"):
        parts = data.split("_")
        srv, cnt = parts[3], parts[4]
        if cnt in bot_settings["zenex_services"].get(srv, {}): del bot_settings["zenex_services"][srv][cnt]
        save_db()
        handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"zx_srv_{srv}", "id": call["id"]})

    elif data == "manage_fj":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels below:"), reply_markup=fj_settings_keyboard())

    elif data == "toggle_fj":
        bot_settings["fj_on"] = not bot_settings["fj_on"]
        save_db()
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels below:"), reply_markup=fj_settings_keyboard())

    elif data == "add_fj":
        user_states[chat_id] = "wait_for_add_fj"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send Channel Username or Invite Link:\n<i>(Note: For private channels, use the numeric ID like -100...)</i>"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_fj", "style": "danger"}]]})

    elif data.startswith("del_fj_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fj_channels"]):
            del bot_settings["fj_channels"][idx]
            save_db()
            answer_callback(call["id"], "✅ Channel deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['link']} <b>FORCE JOIN SYSTEM</b>\nManage channels below:"), reply_markup=fj_settings_keyboard())

    elif data == "manage_admins":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['user']} <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())

    elif data == "add_adm":
        user_states[chat_id] = "wait_for_add_adm"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the User ID of the new Admin:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_admins", "style": "danger"}]]})

    elif data.startswith("del_adm_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["admins"]):
            del bot_settings["admins"][idx]
            save_db()
            answer_callback(call["id"], "✅ Admin deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['user']} <b>ADMIN MANAGEMENT</b>\nManage your bot admins below:"), reply_markup=admin_settings_keyboard())

    elif data.startswith("appr_adm_") or data.startswith("rej_adm_"):
        if chat_id != OWNER_ID:
            answer_callback(call["id"], "🚫 শুধু Owner এটা Approve/Reject করতে পারবে।", show_alert=True)
            return
        req_id = data.split("_", 2)[2]
        req = pending_admin_requests.get(req_id)
        if not req:
            answer_callback(call["id"], "⚠️ এই রিকুয়েস্টটি আর বৈধ নেই।", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text("⚠️ এই রিকুয়েস্টটি আর বৈধ নেই।"))
            return
        target_id, by_id = req["target"], req["by"]
        if data.startswith("appr_adm_"):
            if target_id not in bot_settings["admins"]:
                bot_settings["admins"].append(target_id)
                save_db()
            answer_callback(call["id"], "✅ Admin Approved!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['ok']} <b>APPROVED</b>\n\n🎯 <code>{target_id}</code> এখন থেকে Admin।"))
            send_message(target_id, render_body_text(f"{PEM['ok']} অভিনন্দন! Owner আপনাকে এই বটের <b>Admin</b> হিসেবে Approve করেছেন।"))
            if by_id != OWNER_ID:
                send_message(by_id, render_body_text(f"{PEM['ok']} আপনার পাঠানো Admin রিকুয়েস্ট (<code>{target_id}</code>) Owner Approve করেছেন।"))
        else:
            answer_callback(call["id"], "❌ Admin Rejected!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['no']} <b>REJECTED</b>\n\n🎯 <code>{target_id}</code> কে Admin করা হয়নি।"))
            if by_id != OWNER_ID:
                send_message(by_id, render_body_text(f"{PEM['no']} আপনার পাঠানো Admin রিকুয়েস্ট (<code>{target_id}</code>) Owner Reject করেছেন।"))
        del pending_admin_requests[req_id]

    elif data == "manage_otp_groups":
        edit_message(chat_id, msg_id, render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())

    elif data == "add_fw":
        user_states[chat_id] = "wait_for_add_fw_id"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Group ID/Username to forward messages to:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "danger"}]]})

    elif data.startswith("manage_fw_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            grp_id = bot_settings["fw_groups"][idx]["chat_id"]
            edit_message(chat_id, msg_id, render_body_text(f"🛡 <b>Manage Group:</b> {grp_id}"), reply_markup=specific_fw_group_keyboard(idx))

    elif data.startswith("add_fwbtn_"):
        idx = int(data.split("_")[2])
        user_states[chat_id] = "wait_for_add_fw_btn"
        temp_data[chat_id] = {"msg_id": msg_id, "fw_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send Custom Inline Button format:\n<code>Button Text - https://link.com</code>"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"manage_fw_{idx}", "style": "danger"}]]})

    elif data.startswith("del_fwbtn_"):
        parts = data.split("_")
        idx, b_idx = int(parts[2]), int(parts[3])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            if 0 <= b_idx < len(bot_settings["fw_groups"][idx]["buttons"]):
                del bot_settings["fw_groups"][idx]["buttons"][b_idx]
                save_db()
                answer_callback(call["id"], "✅ Button deleted!", show_alert=True)
                edit_message(chat_id, msg_id, render_body_text(f"🛡 <b>Manage Group:</b> {bot_settings['fw_groups'][idx]['chat_id']}"), reply_markup=specific_fw_group_keyboard(idx))

    elif data.startswith("del_fw_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["fw_groups"]):
            del bot_settings["fw_groups"][idx]
            save_db()
            answer_callback(call["id"], "✅ Group deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text("🛡 <b>OTP GROUP MANAGEMENT</b>\nManage settings below:"), reply_markup=otp_groups_list_keyboard())

    elif data == "edit_otp_link":
        user_states[chat_id] = "wait_for_otp_link"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the new OTP Group Link:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_otp_groups", "style": "danger"}]]})

    elif data == "manage_panels":
        api_count = len([p for p in bot_settings["panels"] if p.get("type") == "API Panel"])
        cpt_count = len([p for p in bot_settings["panels"] if p.get("type", "API Panel") == "Auto Captcha Panel"])
        text = f"{PEM['gear']} <b>Panel Management</b>\n\nSelect which type of panel system you want to manage:"
        kb = {"inline_keyboard": [
            [{"text": f"Manage API Panels ({api_count})", "icon_custom_emoji_id": "5336972142066047577", "callback_data": "manage_api_panels", "style": "primary"}],
            [{"text": f"Manage Auto Captcha Panels ({cpt_count})", "icon_custom_emoji_id": "5353022963132174959", "callback_data": "manage_cpt_panels", "style": "success"}],
            [{"text": "Back to System", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "system_settings", "style": "danger"}]
        ]}
        edit_message(chat_id, msg_id, render_body_text(text), reply_markup=kb)

    elif data in ["manage_api_panels", "manage_cpt_panels"]:
        p_type = "API Panel" if data == "manage_api_panels" else "Auto Captcha Panel"
        p_list = [p for p in bot_settings["panels"] if p.get("type", "API Panel") == p_type]
        icon = f"{PEM['world']} API" if p_type == 'API Panel' else f"{PEM['lock']} Auto Captcha"
        
        text = f"{icon} <b>{p_type}s Management</b>\n\n👀 <b>Active Monitors:</b> {len(p_list)}\n\n🟢 <b>Available Providers:</b>\n"
        for p in p_list:
            status = "Monitoring" if p['status'] == 'ON' else "Stopped"
            login_state = p.get('login_status', '')
            if p['type'] == 'Auto Captcha Panel':
                conf = f" {login_state}" if login_state else f"{PEM['ok']} Configured"
            else:
                conf = f"{PEM['ok']} Configured" if p.get('api_url') else f"{PEM['no']} Not Configured"
            text += f"• {p['name']}: {PEM['ok'] if p['status']=='ON' else PEM['no']} {status} | {conf}\n"
        edit_message(chat_id, msg_id, render_body_text(text), reply_markup=typed_panels_list_keyboard(p_type))

    elif data in ["add_api_panel", "add_cpt_panel"]:
        user_states[chat_id] = "wait_for_panel_name"
        p_type = "api" if data == "add_api_panel" else "logc"
        temp_data[chat_id] = {"msg_id": msg_id, "add_type": p_type}
        edit_message(chat_id, msg_id, render_body_text("📝 Please send the name of the New Provider:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"manage_{'api' if p_type=='api' else 'cpt'}_panels", "style": "danger"}]]})

    elif data.startswith("add_ptype_"):
        pass

    elif data in ["list_del_api", "list_del_cpt"]:
        p_type = "API Panel" if data == "list_del_api" else "Auto Captcha Panel"
        kb = []
        for idx, p in enumerate(bot_settings["panels"]):
            if p.get("type", "API Panel") == p_type:
                kb.append([{"text": f"Delete {p['name']}", "icon_custom_emoji_id": "5420130255174145507", "callback_data": f"do_del_pnl_{idx}", "style": "danger"}])
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"manage_{'api' if p_type=='API Panel' else 'cpt'}_panels", "style": "primary"}])
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['trash']} <b>Select a Provider to Delete:</b>"), reply_markup={"inline_keyboard": kb})

    elif data.startswith("do_del_pnl_"):
        idx = int(data.split("_")[3])
        if 0 <= idx < len(bot_settings["panels"]):
            p_type = bot_settings["panels"][idx].get("type", "API Panel")
            del bot_settings["panels"][idx]
            save_db()
            answer_callback(call["id"], "✅ Provider Deleted!", show_alert=True)
            handle_callback({"message": {"chat": {"id": chat_id}, "message_id": msg_id}, "data": f"manage_{'api' if p_type=='API Panel' else 'cpt'}_panels", "id": "internal"})

    elif data.startswith("tog_pnl_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["panels"]):
            p = bot_settings["panels"][idx]
            
            p["status"] = "ON" if p["status"] == "OFF" else "OFF"
            save_db()
            
            if p["type"] == "Auto Captcha Panel":
                text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>Login Status:</b> {p.get('login_status', 'Unknown')}\n<b>Login URL:</b> <code>{p.get('login_url', 'None')}</code>\n<b>User:</b> <code>{p.get('username', 'None')}</code>"
            else:
                text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Token:</b> <code>{p.get('token', 'None')}</code>"
            edit_message(chat_id, msg_id, render_body_text(text), reply_markup=panel_config_keyboard(idx))

    elif data.startswith("conf_pnl_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["panels"]):
            p = bot_settings["panels"][idx]
            if p["type"] == "Auto Captcha Panel":
                text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>Login Status:</b> {p.get('login_status', 'Unknown')}\n<b>Login URL:</b> <code>{p.get('login_url', 'None')}</code>\n<b>User:</b> <code>{p.get('username', 'None')}</code>\n<b>Num Col:</b> {p.get('num_col_name')} (Idx: {p.get('num_col_idx')})\n<b>Msg Col:</b> {p.get('msg_col_name')} (Idx: {p.get('msg_col_idx')})"
            else:
                text = f"⚙️ <b>Configure {p['name']}</b>\n\n<b>Type:</b> {p['type']}\n<b>Status:</b> {'🟢 Monitoring' if p['status'] == 'ON' else '🔴 Stopped'}\n<b>API URL:</b> <code>{p.get('api_url', 'None')}</code>\n<b>Token:</b> <code>{p.get('token', 'None')}</code>\n<b>Full API URL:</b> <code>{p.get('full_api_url', 'None')}</code>"
            edit_message(chat_id, msg_id, render_body_text(text), reply_markup=panel_config_keyboard(idx))

    elif data.startswith("set_p_api_"):
        idx = int(data.split("_")[3])
        user_states[chat_id] = "wait_for_p_api"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the API URL for this provider:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("set_p_tok_"):
        idx = int(data.split("_")[3])
        user_states[chat_id] = "wait_for_p_tok"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the Token for this provider:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("set_p_fapi_"):
        idx = int(data.split("_")[3])
        user_states[chat_id] = "wait_for_p_fapi"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the FULL API URL (Example: http://api.com/get?key=YOUR_TOKEN&start=0):"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("set_p_rec_"):
        idx = int(data.split("_")[3])
        user_states[chat_id] = "wait_for_p_rec"
        temp_data[chat_id] = {"msg_id": msg_id, "p_idx": idx}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the number of records to fetch (e.g. 10).\nType <code>0</code> for Unlimited:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"conf_pnl_{idx}", "style": "danger"}]]})

    elif data.startswith("test_p_conn_"):
        idx = int(data.split("_")[3])
        p = bot_settings["panels"][idx]
        if _panel_uses_bearer(p) and _aw_enabled():
            answer_callback(call["id"])
            send_message(chat_id, render_body_text(aw_status_text() + "\n\n<i>Webhook মোড চালু — Augestel-এ কোনো টেস্ট রিকোয়েস্ট পাঠানো হয়নি।</i>"))
            return
        wait_msg = send_message(chat_id, render_body_text("⏳ Testing connection. Please wait..."))
        wait_msg_id = wait_msg.get("result", {}).get("message_id") if wait_msg else None
        answer_callback(call["id"])
        
        try:
            parsed = []
            raw_text = ""
            
            if p["type"] == "Auto Captcha Panel":
                sess = panel_sessions.get(idx)
                if not sess:
                    success = attempt_auto_login(p, idx)
                    if not success:
                        if wait_msg_id: delete_message(chat_id, wait_msg_id)
                        send_message(chat_id, render_body_text(f"❌ <b>Auto Login Failed!</b>\nReason: {html.escape(str(p.get('login_status', 'Unknown')))}"))
                        return
                    sess = panel_sessions.get(idx)
                    
                login_url = p.get("login_url", "").strip()
                if not login_url.startswith("http"): login_url = "http://" + login_url
                msg_link = p.get("msg_link", "").strip()
                if not msg_link.startswith("http") and msg_link != "": msg_link = "http://" + msg_link
                check_url = msg_link if msg_link else f"{login_url.split('/login')[0]}/client/SMSCDRStats"
                
                # 🌟 test connection supports sAjaxSource & HTML table parser
                parsed, raw_text = fetch_cpt_panel_cdrs(p, sess, check_url)
                
            else:
                full_url = p.get("full_api_url", "").strip()
                url = p.get("api_url", "").strip()
                token = p.get("token", "").strip()
                if not full_url and not url:
                    if wait_msg_id: delete_message(chat_id, wait_msg_id)
                    send_message(chat_id, render_body_text("❌ Please Set API URL or Full API URL first!"))
                    return
                
                urls_to_try = []
                if full_url:
                    urls_to_try.append(full_url)
                else:
                    if "{token}" in url or "{key}" in url:
                        urls_to_try.append(url.replace("{token}", token).replace("{key}", token))
                    elif "token=" in url or "key=" in url:
                        urls_to_try.append(url)
                    else:
                        sep = '&' if '?' in url else '?'
                        urls_to_try.append(f"{url}{sep}token={token}")
                        urls_to_try.append(f"{url}{sep}key={token}&start=0")
                        urls_to_try.append(f"{url}{sep}key={token}")
                    
                parsed = []
                raw_text = ""
                headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
                if _panel_uses_bearer(p):
                    urls_to_try = [_panel_bearer_url(p, True)]
                    headers = dict(headers); headers.update({"Authorization": f"Bearer {token}", "Accept": "application/json"})
                for try_url in urls_to_try:
                    try:
                        res = requests.get(try_url, headers=headers, timeout=10)
                        raw_text = res.text
                        parsed = parse_panel_response(raw_text, p)
                        if parsed:
                            if not full_url and try_url != url and token:
                                p["api_url"] = try_url.replace(token, "{token}")
                                save_db()
                            break
                    except: pass
                 
            if wait_msg_id: delete_message(chat_id, wait_msg_id)
                 
            if parsed:
                txt = f"✅ <b>Connection Successful!</b>\n\n🎯 <b>Parsed Data Sample (Max 3):</b>\n\n"
                
                for i, sample in enumerate(parsed[:3]):
                    num = sample['number']
                    msg = sample['message']
                    otp = sample['otp']
                    
                    detected_app = detect_service(msg)
                    app_name = detected_app if detected_app else p.get("name", "Unknown")
                    app_full_name, prem_app_html = get_service_info_html(app_name, msg, hide_unknown=True)
                    
                    txt += f"<b>{i+1}.</b> {prem_app_html} <b>{app_full_name}</b>\n"
                    txt += f"📱 Number: <code>{num}</code>\n"
                    txt += f"📝 Full Msg: <code>{html.escape(msg)}</code>\n"
                    txt += f"🔐 OTP: <code>{otp}</code>\n"
                    txt += "➖" * 12 + "\n"
                    
                send_message(chat_id, render_body_text(txt))
            else:
                if p["type"] == "Auto Captcha Panel":
                    try:
                        soup = BeautifulSoup(raw_text, 'html.parser')
                        tables = soup.find_all('table')
                        if tables:
                            full_table_data = "🔍 FULL TABLE DATA (A-Z)\n" + "="*50 + "\n\n"
                            for t_idx, table in enumerate(tables):
                                full_table_data += f"--- Table {t_idx+1} ---\n"
                                rows = table.find_all('tr')
                                for r_idx, row in enumerate(rows):
                                    cols = row.find_all(['th', 'td'])
                                    col_texts = [f"[{c_idx+1}] {c.get_text(separator=' ', strip=True)}" for c_idx, c in enumerate(cols)]
                                    full_table_data += f"Row {r_idx+1}: {' | '.join(col_texts)}\n"
                                full_table_data += "\n" + "="*50 + "\n"
                            
                            send_document(chat_id, f"Full_Panel_Data_{idx}.txt", full_table_data.encode('utf-8'))
                            fail_txt = f"⚠️ <b>Connected, but couldn't parse OTP data!</b>\n\n<i>আমি ওই লিংকের সম্পূর্ণ (A-Z) ডাটা একটি Text File এ পাঠিয়েছি। ফাইলটি ওপেন করে সঠিক Column Number (যেমন: [1], [3]) চেক করে প্যানেলে আপডেট করে নাও।</i>"
                            send_message(chat_id, render_body_text(fail_txt))
                        else:
                            send_message(chat_id, render_body_text(f"⚠️ <b>Connected, but no HTML Table found!</b>\nMake sure the message link is correct."))
                    except Exception as e:
                        send_message(chat_id, render_body_text(f"❌ <b>Error parsing HTML:</b> {html.escape(str(e))}"))
                else:
                    safe_html = html.escape(str(raw_text)[:300])
                    send_message(chat_id, render_body_text(f"⚠️ <b>Connected, but couldn't find/parse OTP data.</b>\n\n<i>Make sure your API config is correct.</i>\n\nRaw HTML/Data (excerpt):\n<code>{safe_html}...</code>"))
        except Exception as e:
            if wait_msg_id: delete_message(chat_id, wait_msg_id)
            send_message(chat_id, render_body_text(f"❌ <b>Connection Failed!</b>\nError: {html.escape(str(e))}"))

    elif data == "dxa_control":
        if chat_id in user_states: del user_states[chat_id]
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>"), reply_markup=dxa_control_keyboard())

    elif data == "dxa_toggle_refotp":
        bot_settings["ref_need_otp"] = not bot_settings.get("ref_need_otp", True)
        save_db()
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>"), reply_markup=dxa_control_keyboard())

    elif data == "dxa_toggle_w":
        bot_settings["withdraw_on"] = not bot_settings["withdraw_on"]
        save_db()
        edit_message(chat_id, msg_id, render_body_text("🕹 <b>DXA CONTROL PANEL</b>"), reply_markup=dxa_control_keyboard())

    elif data == "manage_w_methods":
        edit_message(chat_id, msg_id, render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())

    elif data == "add_wm":
        user_states[chat_id] = "wait_for_add_wm"
        temp_data[chat_id] = {"msg_id": msg_id}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the name of the new Withdrawal Method:"), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "manage_w_methods", "style": "danger"}]]})

    elif data.startswith("del_wm_"):
        idx = int(data.split("_")[2])
        if 0 <= idx < len(bot_settings["w_methods"]):
            del bot_settings["w_methods"][idx]
            save_db()
            answer_callback(call["id"], "✅ Method deleted!", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text("💳 <b>WITHDRAWAL METHODS</b>\n\nManage your withdrawal methods below:"), reply_markup=w_methods_keyboard())

    elif data.startswith("dxa_"):
        key = data.replace("dxa_", "")
        key_map = {"min_w": "min_withdraw", "otp_r": "otp_reward", "ref_r": "refer_reward", "ref_otp_b": "ref_otp_bonus", "ref_otp_l": "ref_otp_limit", "cool": "cooldown", "num_req": "num_req", "num_share": "num_share", "sup_link": "support_link", "w_group": "w_group", "proof_group": "proof_group",
                   "voltx_r": "voltx_otp_reward", "zenex_r": "zenex_otp_reward", "stex_r": "stex_otp_reward", "bot_logo": "bot_logo_emoji_id",
                   "logo_voltx": "service_logo_emojis.voltx", "logo_zenex": "service_logo_emojis.zenex", "logo_stex": "service_logo_emojis.stex", "logo_manual": "service_logo_emojis.manual"}
        if key in key_map:
            temp_data[chat_id] = {"msg_id": msg_id, "key": key_map[key]}
            user_states[chat_id] = "set_dxa"
            cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_dxa_edit", "style": "danger"}]]}
            edit_message(chat_id, msg_id, render_body_text(f"📝 Please send the new value for <code>{key_map[key]}</code>:"), reply_markup=cancel_kb)
            answer_callback(call["id"])

    # ==========================================
    # Subscription — Admin Panel
    # ==========================================
    elif data == "sub_admin_main":
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in temp_data: del temp_data[chat_id]
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['money']} <b>SUBSCRIPTION SETTINGS</b>\n\nControl the paid-access system for your bot."), reply_markup=sub_admin_keyboard())

    elif data == "sub_toggle":
        bot_settings["sub_on"] = not bot_settings.get("sub_on", False)
        save_db()
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['money']} <b>SUBSCRIPTION SETTINGS</b>\n\nControl the paid-access system for your bot."), reply_markup=sub_admin_keyboard())

    elif data == "sub_manage_plans":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['num']} <b>SUBSCRIPTION PLANS</b>\n\nSet how many days & the price for each plan. Add as many as you like."), reply_markup=sub_plans_keyboard())

    elif data == "sub_addplan":
        temp_data[chat_id] = {"msg_id": msg_id}
        user_states[chat_id] = "wait_for_sub_plan_days"
        cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sub_manage_plans", "style": "danger"}]]}
        edit_message(chat_id, msg_id, render_body_text("📝 Send the number of Days for this plan (e.g. 10):"), reply_markup=cancel_kb)
        answer_callback(call["id"])

    elif data.startswith("sub_delplan_"):
        idx = int(data.split("_")[-1])
        if 0 <= idx < len(bot_settings.get("sub_plans", [])):
            del bot_settings["sub_plans"][idx]
            save_db()
            answer_callback(call["id"], "✅ Plan deleted!", show_alert=True)
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['num']} <b>SUBSCRIPTION PLANS</b>\n\nSet how many days & the price for each plan. Add as many as you like."), reply_markup=sub_plans_keyboard())

    elif data == "sub_manage_payment":
        edit_message(chat_id, msg_id, render_body_text(f"{PEM['money']} <b>PAYMENT METHODS</b>\n\nSet your bKash/Nagad number & Binance UID so users can pay you."), reply_markup=sub_payment_keyboard())

    elif data.startswith("sub_setpay_"):
        method = data.replace("sub_setpay_", "")
        temp_data[chat_id] = {"msg_id": msg_id, "method": method}
        user_states[chat_id] = "wait_for_sub_pay_value"
        label = "Binance UID" if method == "Binance" else f"{method} Number"
        cancel_kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sub_manage_payment", "style": "danger"}]]}
        edit_message(chat_id, msg_id, render_body_text(f"📝 Send your {label}:"), reply_markup=cancel_kb)
        answer_callback(call["id"])

    # ==========================================
    # Subscription — User Buy Flow
    # ==========================================
    elif data == "sub_buy_back":
        txt, kb = build_sub_menu(chat_id, locked=False)
        edit_message(chat_id, msg_id, txt, reply_markup=kb)

    elif data.startswith("sub_buy_"):
        if is_subscribed(chat_id):
            answer_callback(call["id"], "✅ You already have an active subscription!", show_alert=True)
            txt, kb = build_sub_menu(chat_id)
            edit_message(chat_id, msg_id, txt, reply_markup=kb)
            return
        idx = int(data.split("_")[-1])
        plans = bot_settings.get("sub_plans", [])
        if idx >= len(plans):
            answer_callback(call["id"], "❌ This plan no longer exists!", show_alert=True)
            return
        plan = plans[idx]
        pay = bot_settings.get("sub_payment", {})
        kb = []
        for m in ["bKash", "Nagad", "Binance"]:
            if pay.get(m):
                kb.append([{"text": m, "icon_custom_emoji_id": "5190899075968441286", "callback_data": f"sub_method_{idx}_{m}", "style": "primary"}])
        if not kb:
            answer_callback(call["id"], "❌ No payment method has been configured yet! Please contact support.", show_alert=True)
            return
        kb.append([{"text": "Back", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "sub_buy_back", "style": "danger"}])
        txt = render_body_text(f"{PEM['money']} <b>Plan:</b> {plan['days']} Days — {plan['price']} ৳\n\n📌 Select a Payment Method:")
        edit_message(chat_id, msg_id, txt, reply_markup={"inline_keyboard": kb})

    elif data.startswith("sub_method_"):
        rest = data[len("sub_method_"):]
        idx_str, method = rest.split("_", 1)
        idx = int(idx_str)
        plans = bot_settings.get("sub_plans", [])
        if idx >= len(plans):
            answer_callback(call["id"], "❌ This plan no longer exists!", show_alert=True)
            return
        plan = plans[idx]
        pay_value = bot_settings.get("sub_payment", {}).get(method, "")
        if not pay_value:
            answer_callback(call["id"], "❌ This payment method is not available!", show_alert=True)
            return
        label = "Binance UID" if method == "Binance" else f"{method} Number"
        txt = render_body_text(
            f"{PEM['money']} <b>Plan:</b> {plan['days']} Days — {plan['price']} ৳\n"
            f"🏦 <b>Method:</b> {method}\n"
            f"📌 <b>{label}:</b> <code>{pay_value}</code>\n"
            f"━━━━━━━━━━━━━━━\n"
            f"1️⃣ Send <b>{plan['price']} ৳</b> to the {label} above.\n"
            f"2️⃣ Then send <b>the {('Binance UID' if method == 'Binance' else 'number')} you sent from</b>:"
        )
        temp_data[chat_id] = {"days": plan["days"], "price": plan["price"], "method": method}
        user_states[chat_id] = "wait_sub_sender_info"
        kb = {"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "cancel_state", "style": "danger"}]]}
        edit_message(chat_id, msg_id, txt, reply_markup=kb)

    elif data.startswith("subapp_") or data.startswith("subrej_"):
        user_id_clicked = call["from"]["id"]
        if not is_admin(user_id_clicked):
            answer_callback(call["id"], "🚫 Only Bot Admins can process subscriptions!", show_alert=True)
            return

        action = "APPROVE" if data.startswith("subapp_") else "REJECT"
        req_id = data.replace("subapp_", "").replace("subrej_", "")

        if req_id in pending_subscriptions:
            req_data = pending_subscriptions[req_id]
            u_id = req_data["user_id"]
            days, price, method = req_data["days"], req_data["price"], req_data["method"]
            full_name = req_data.get("full_name", u_id)

            status_text = "APPROVED" if action == "APPROVE" else "REJECTED"
            emoji_icon_id = "5352694861990501856" if action == "APPROVE" else "5420130255174145507"
            new_caption = (f"{PEM['money']} <b>SUBSCRIPTION {status_text}</b>\n\n"
                            f"👤 <b>USER:</b> <a href='tg://user?id={u_id}'>{full_name}</a>\n"
                            f"🔢 <b>PLAN:</b> {days} Days\n💸 <b>AMOUNT:</b> {price} ৳\n🏦 <b>METHOD:</b> {method}\n\n"
                            f"🧾 <b>REQ ID:</b> {req_id}")
            kb = {"inline_keyboard": [[{"text": status_text, "icon_custom_emoji_id": emoji_icon_id, "callback_data": "ignore", "style": "success" if action == "APPROVE" else "danger"}]]}
            edit_message_caption(chat_id, msg_id, render_body_text(new_caption), reply_markup=kb)

            try:
                conn = get_db_conn()
                conn.execute("UPDATE subscriptions SET status = ? WHERE req_id = ?", ("approved" if action == "APPROVE" else "rejected", req_id))
                conn.commit()
            except Exception as e:
                print(f"⚠️ Failed to update subscription status in SQLite: {e}")

            if action == "APPROVE":
                new_expiry = set_subscription_expiry(u_id, days)
                send_message(u_id, render_body_text(f"{PEM['ok']} Your subscription has been approved!\n\n🔢 <b>Plan:</b> {days} Days\n📅 <b>Active Until:</b> {new_expiry.strftime('%Y-%m-%d %H:%M')} UTC"))
            else:
                send_message(u_id, render_body_text(f"{PEM['no']} Your {days}-Day subscription request was rejected. Please contact support if you believe this is a mistake."))

            del pending_subscriptions[req_id]
        else:
            answer_callback(call["id"], "❌ Request already processed!", show_alert=True)

    elif data == "back_to_services":
        local_srvs = set([b["service"] for b in number_batches.values() if b["numbers"]])
        stex_srvs = set(bot_settings.get("stex_services", {}).keys())
        voltx_srvs = set(bot_settings.get("voltx_services", {}).keys())
        zenex_srvs = set(bot_settings.get("zenex_services", {}).keys())
        all_services = local_srvs.union(stex_srvs).union(voltx_srvs).union(zenex_srvs).union(set(sf_services_map().keys()))
        
        if not all_services:
            edit_message(chat_id, msg_id, render_body_text(f"{PEM['no']} No numbers or services available!"))
        else:
            c_msg = bot_settings["custom_messages"].get("get_number", {})
            txt = render_body_text(c_msg.get("text", f"{PEM['pin']} Select Service"))
            
            apps_db = bot_settings.get("premium_apps", {})
            kb = []
            regular_services = sorted([s for s in all_services if "WORK" not in s.upper()])
            work_services = sorted([s for s in all_services if "WORK" in s.upper()])

            def _srv_button(s):
                emoji_id = "5352694861990501856" # Default icon
                for app_key, app_data in apps_db.items():
                    if s.upper() == app_key or s.upper() in app_key or app_key in s.upper():
                        if "id" in app_data:
                            emoji_id = app_data["id"]
                            break
                return {"text": ("🔒 " if lock_service_locked(s) else "") + f"{s}", "icon_custom_emoji_id": emoji_id, "callback_data": f"g_s_{s}", "style": "primary"}

            for s in regular_services:
                kb.append([_srv_button(s)])

            if work_services:
                kb.append([{"text": "── 🛠 OTP WORK ──", "icon_custom_emoji_id": "5420323438508155202", "callback_data": "ignore", "style": "primary"}])
                for s in work_services:
                    kb.append([_srv_button(s)])
            
            for b in c_msg.get("buttons", []): 
                b_copy = b.copy()
                if "style" not in b_copy: b_copy["style"] = "primary"
                kb.append([b_copy])
            kb.append([{"text": "Close", "icon_custom_emoji_id": "5420130255174145507", "callback_data": "close_msg", "style": "danger"}])
            
            edit_message(chat_id, msg_id, txt, reply_markup={"inline_keyboard": kb})

    elif data.startswith("toggle_prefix_"):
        rest = data.replace("toggle_prefix_", "")
        parts_p = rest.split("_", 1)
        service_p = parts_p[0]
        country_p = parts_p[1] if len(parts_p) > 1 else ""

        if chat_id in user_prefix_filter:
            # ইতিমধ্যে ON আছে -> OFF করে দাও
            del user_prefix_filter[chat_id]
            answer_callback(call["id"], "✅ Prefix filter turned OFF!", show_alert=True)
            handle_callback({"message": call["message"], "data": f"g_c_{service_p}_{country_p}", "id": call["id"]})
        else:
            user_states[chat_id] = "wait_for_prefix_value"
            temp_data[chat_id] = {"msg_id": msg_id, "service": service_p, "country": country_p}
            edit_message(chat_id, msg_id, render_body_text("📝 Send the Prefix (digits only, e.g. 2135654):\n\nOnly numbers starting with this prefix will be shown."), reply_markup={"inline_keyboard": [[{"text": "Cancel", "icon_custom_emoji_id": "5267490665117275176", "callback_data": f"g_c_{service_p}_{country_p}", "style": "danger"}]]})
        return

    elif data.startswith("g_s_"):
        service = data.split("g_s_")[1]
        if lock_blocked(chat_id, service):
            answer_callback(call["id"], "🔒 This service is locked by admin.", show_alert=True); return
        local_cnts = set([b["country"] for b in number_batches.values() if b["service"] == service and b["numbers"]])
        stex_cnts = set(bot_settings.get("stex_services", {}).get(service, {}).keys())
        voltx_cnts = set(bot_settings.get("voltx_services", {}).get(service, {}).keys())
        zenex_cnts = set(bot_settings.get("zenex_services", {}).get(service, {}).keys())
        sf_cnts = set(sf_services_map().get(service, {}).keys())
        all_countries = local_cnts.union(stex_cnts).union(voltx_cnts).union(zenex_cnts).union(sf_cnts)
        
        c_msg = bot_settings["custom_messages"].get("select_country", {})
        raw_txt = c_msg.get("text", "📌 Select a country for {service}:")
        if "Select a country for" in raw_txt:   # ডিফল্ট লেখা থাকলে নতুন ডিজাইনের লেখা
            raw_txt = "👉 Select a 🌐 country form list 🆓"
        raw_txt = raw_txt.replace("{service}", service)
        txt = render_body_text(raw_txt)
        
        flags_db = bot_settings.get("premium_flags", {})
        kb = []
        for c in all_countries:
            c_name = c.upper()
            emoji_id = None
            has_premium = False
            for flag_code, flag_data in flags_db.items():
                iso = flag_data.get("iso", "").upper()
                name = flag_data.get("name", "").upper()
                if c.upper() == iso or c.upper() == name or c.upper() in name or name in c.upper():
                    if "id" in flag_data:
                        emoji_id = flag_data["id"]
                        has_premium = True
                    if flag_data.get("name"): c_name = flag_data["name"].upper()
                    break
            # 🌟 নামের সাথে ভুল করে জমে থাকা কোনো ফ্ল্যাগ ইমোজি (বাল্ক-ইম্পোর্ট থেকে) সরিয়ে ফেলা
            c_name = re.sub(r'[\U0001F1E6-\U0001F1FF\U0001F300-\U0001FAFF\u2600-\u27BF]+', '', c_name).strip()
            # 🌟 শুধু প্রিমিয়াম ফ্ল্যাগ থাকলেই আইকন দেখাবে, সাধারণ ইউনিকোড ফ্ল্যাগ কখনোই দেখানো হবে না
            short_code = c.upper().strip()
            # 🌟 এই দেশে এই সার্ভিসের জন্য এখন কতগুলো নাম্বার Local Stock-এ আছে তা গুনে বাটনে দেখানো হচ্ছে।
            # কেউ নাম্বার নিলে সাথে সাথেই সেটা number_batches থেকে বাদ যায় (num_share অনুযায়ী),
            # তাই এই কাউন্ট এমনিতেই লাইভ কমতে থাকবে -- আলাদা কোনো কাউন্টার রাখতে হচ্ছে না।
            local_stock = sum(len(b["numbers"]) for b in number_batches.values() if b["service"] == service and b["country"] == c)
            if local_stock > 0 or c in stex_cnts or c in voltx_cnts or c in zenex_cnts or c in sf_cnts:
                stock_tag = ""
            else:
                stock_tag = " - 0"
            price_s = _fmt_bdt(get_country_price(service, c))
            label = short_code if (short_code and len(short_code) <= 4) else c_name
            btn_text = f"{label} {price_s}৳{stock_tag}"
            if lock_country_locked(c, service): btn_text = "🔒 " + btn_text
            btn = {"text": btn_text, "callback_data": f"g_c_{service}_{c}", "style": "success"}
            if emoji_id: btn["icon_custom_emoji_id"] = emoji_id
            kb.append([btn])
        
        for b in c_msg.get("buttons", []): 
            b_copy = b.copy()
            if "style" not in b_copy: b_copy["style"] = "primary"
            kb.append([b_copy])
            
        kb.append([{"text": "Change Service", "icon_custom_emoji_id": "5267490665117275176", "callback_data": "back_to_services", "style": "danger"}])
        edit_message(chat_id, msg_id, txt, reply_markup={"inline_keyboard": kb})

    elif data.startswith("g_c_") or data.startswith("c_n_"):
        if not is_admin(chat_id):
            _lp = re.sub(r"_(vtx|znx)$", "", data).split("_")
            if data.startswith("c_n_s_"):
                _lsv = _lp[-1]; _lcn = None
                try:
                    _lr = re.sub(r"\D", "", _lp[3]); _li = get_flag_and_code(_lr)[1] if _lr else None
                    _lcn = _li if _li and _li != "XX" else None
                except Exception: _lcn = None
            else:
                _lsv = _lp[2] if len(_lp) > 2 else ""; _lcn = _lp[3] if len(_lp) > 3 else None
            if lock_blocked(chat_id, _lsv, _lcn):
                answer_callback(call["id"], "🔒 Locked by admin — you can't take numbers from this right now.", show_alert=True); return
        # 🔒 সাবস্ক্রিপশন চেক (সিস্টেম অন থাকলে নাম্বার দেওয়ার আগেই আটকাবে)
        if is_sub_locked(chat_id):
            answer_callback(call["id"], "🔒 You need an active subscription to get numbers! Open the Subscription menu.", show_alert=True)
            return

        # ১. গ্লোবাল কুলডাউন চেক (সকল নাম্বার মেথডের জন্য)
        now = time.time()
        if now - user_cooldowns.get(chat_id, 0) < bot_settings["cooldown"]:
            answer_callback(call["id"], f"⌛ Please wait {int(bot_settings['cooldown'] - (now - user_cooldowns.get(chat_id, 0)))}s.", show_alert=True)
            return
        
        # কুলডাউন আপডেট
        user_cooldowns[chat_id] = now
        
        # আগের নাম্বার এক্সপায়ার করা
        expire_previous_number(chat_id)

        # যদি সার্চ নাম্বার থেকে আসে
        if data.startswith("c_n_s_"):
            is_voltx_req = data.endswith("_vtx")
            is_zenex_req = data.endswith("_znx")
            clean_data = data[:-4] if (is_voltx_req or is_zenex_req) else data
            parts_s = clean_data.split("_", 4)
            
            query = parts_s[3] if len(parts_s) > 3 else ""
            service_from_cb = parts_s[4] if len(parts_s) > 4 else None
            
            allowed_countries = bot_settings.get("search_countries", [])
            voltx_allowed = bot_settings.get("voltx_search_countries", [])
            zenex_allowed = bot_settings.get("zenex_search_countries", [])
            
            is_stex_allowed = any(query.startswith(c) for c in allowed_countries) if allowed_countries else False
            is_voltx_allowed = any(query.startswith(c) for c in voltx_allowed) if voltx_allowed else False
            is_zenex_allowed = any(query.startswith(c) for c in zenex_allowed) if zenex_allowed else False
            
            if not is_voltx_req and not is_zenex_req and not is_stex_allowed and not is_voltx_allowed and not is_zenex_allowed:
                answer_callback(call["id"], "❌ This country code is not allowed for search!", show_alert=True)
                return
                
            edit_message(chat_id, msg_id, render_body_text("⌛ <i>Processing... Finding Number...</i>"))
            wait_msg_id = msg_id
            
            found_indices = []
            for b_id, b_data in number_batches.items():
                for idx, n_obj in enumerate(b_data["numbers"]):
                    if n_obj["num"].replace("+", "").startswith(query) and chat_id not in n_obj.get("used_by", []):
                        found_indices.append((b_id, idx))
            
            fetched_nums = []
            if not found_indices:
                api_found = False
                req_count = bot_settings.get("num_req", 1)
                
                # প্রথমে Zenex চেক করবে
                if is_zenex_allowed or is_zenex_req:
                    zenex_keys = bot_settings.get("zenex_keys", [])
                    for _ in range(req_count):
                        if len(fetched_nums) >= req_count: break
                        for api_key in zenex_keys:
                            try:
                                headers = {"mapikey": api_key}
                                payload = {"range": query, "is_national": False, "remove_plus": False}
                                res = requests.post(f"{ZENEX_BASE_URL}/v1/getnum", json=payload, headers=headers, timeout=5)
                                resp_data = res.json()
                                if resp_data.get("meta", {}).get("code") == 200 and resp_data.get("data"):
                                    num_str = str(resp_data["data"].get("full_number", "")).replace("+", "")
                                    if not num_str: num_str = str(resp_data["data"].get("number", "")).replace("+", "")
                                    fetched_nums.append(num_str)
                                    zenex_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    api_found = True
                                    global total_assigned_stats
                                    total_assigned_stats += 1
                                    is_zenex_req = True
                                    break
                            except: continue

                # তারপর Voltx চেক করবে
                if len(fetched_nums) < req_count and (is_voltx_allowed or is_voltx_req) and not is_zenex_req:
                    voltx_keys = bot_settings.get("voltx_keys", [])
                    for _ in range(req_count):
                        if len(fetched_nums) >= req_count: break
                        for api_key in voltx_keys:
                            try:
                                headers = {"mauthapi": api_key}
                                payload = {"rid": query}
                                res = requests.post(f"{VOLTX_BASE_URL}/getnum", json=payload, headers=headers, timeout=5)
                                resp_data = res.json()
                                if resp_data.get("meta", {}).get("code") == 200 and resp_data.get("data"):
                                    num_str = str(resp_data["data"].get("no_plus_number", "")).replace("+", "")
                                    if not num_str: num_str = str(resp_data["data"].get("national_number", ""))
                                    fetched_nums.append(num_str)
                                    voltx_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    api_found = True
                                    total_assigned_stats += 1
                                    is_voltx_req = True # মার্ক করে দিলাম যাতে পরবর্তীতে Voltx রিকোয়েস্ট হিসেবে কাজ করে
                                    break
                            except: continue

                # Voltx/Zenex এ না পেলে বা আরও নাম্বার লাগলে StexSMS তে চেক করবে
                if len(fetched_nums) < req_count and (is_stex_allowed and not is_voltx_req and not is_zenex_req):
                    stex_keys = bot_settings.get("stex_keys", [])
                    for _ in range(req_count - len(fetched_nums)):
                        for api_key in stex_keys:
                            try:
                                headers = {"mauthapi": api_key}
                                res = requests.post(f"{STEX_BASE_URL}/getnum", json={"rid": query}, headers=headers, timeout=5)
                                resp_data = res.json()
                                if resp_data.get("meta", {}).get("code") == 200 and resp_data.get("data"):
                                    num_str = str(resp_data["data"].get("no_plus_number", "")).replace("+", "")
                                    if not num_str: num_str = str(resp_data["data"].get("national_number", ""))
                                    fetched_nums.append(num_str)
                                    stex_assigned_numbers[num_str] = chat_id
                                    try: record_number_taken(chat_id, num_str)
                                    except Exception: pass
                                    api_found = True
                                    total_assigned_stats += 1
                                    break
                            except: continue
                        
                if not api_found:
                    answer_callback(call["id"], "❌ Number out of stock!", show_alert=True)
                    delete_message(chat_id, wait_msg_id)
                    return
                save_db()
            else:
                with _number_claim_lock:
                    random.shuffle(found_indices)
                    for b_id, idx in found_indices:
                        if len(fetched_nums) >= _pu_count(number_batches.get(b_id)): break
                        if b_id not in number_batches or idx >= len(number_batches[b_id]["numbers"]): continue
                        n_obj = number_batches[b_id]["numbers"][idx]
                        if chat_id in n_obj.get("used_by", []) or n_obj.get("shares", 0) >= bot_settings.get("num_share", 1):
                            continue
                        num_str = n_obj["num"]
                        fetched_nums.append(num_str)
                        n_obj["shares"] += 1
                        n_obj["used_by"].append(chat_id)
                        record_number_taken(chat_id, n_obj.get("num"))
                        total_assigned_stats += 1
                        if n_obj["shares"] >= bot_settings.get("num_share", 1):
                            n_obj["to_remove"] = True
                            used_numbers_list.append(num_str)
                    for b_id in number_batches:
                        number_batches[b_id]["numbers"] = [n for n in number_batches[b_id]["numbers"] if not n.get("to_remove")]
                    save_db()
                if not fetched_nums:
                    answer_callback(call["id"], "❌ Number out of stock! (Someone else just took it, please try again)", show_alert=True)
                    delete_message(chat_id, wait_msg_id)
                    return
                
            vtx_ext = "_vtx" if is_voltx_req else "_znx" if is_zenex_req else ""
            srv_ext = f"_{service_from_cb}" if service_from_cb else ""
            src_tag = "voltx" if is_voltx_req else "zenex" if is_zenex_req else ("manual" if found_indices else "stex")
            text_numbers, kb_markup = build_number_screen(chat_id, service_from_cb, fetched_nums, src_tag,
                                                          f"c_n_s_{query}{srv_ext}{vtx_ext}", "search_number")
            edit_message(chat_id, wait_msg_id, text_numbers, reply_markup=kb_markup)
            user_active_sessions[chat_id] = {"msg_id": wait_msg_id, "nums": fetched_nums}
            return

        # যদি আপলোড করা বা সার্ভিস থেকে আসে
        parts = data.split("_")
        service = parts[2]
        country = parts[3]
        print(f"🔎 g_c/c_n lookup: data='{data}' service='{service}' country='{country}'", flush=True)

        available_indices = []
        # Check Local Stock First
        for b_id, b_data in number_batches.items():
            if b_data["service"] == service and b_data["country"] == country:
                for idx, n_obj in enumerate(b_data["numbers"]):
                    if chat_id not in n_obj.get("used_by", []):
                        available_indices.append((b_id, idx))
        print(f"🔎 available_indices found: {len(available_indices)}", flush=True)

        # 🌟 Prefix Filter সক্রিয় থাকলে, আগে সেই prefix-এর নাম্বার খোঁজা হবে;
        # না পেলে ফিল্টার অফ না করে, শুধু এইবারের জন্য random prefix থেকে ফলব্যাক নেওয়া হবে —
        # পরের বার আবার আগে সেই prefix-ই চেক হবে।
        active_prefix = user_prefix_filter.get(chat_id) if bot_settings.get("prefix_enabled", True) else None
        if active_prefix:
            filtered_indices = []
            for b_id, idx in available_indices:
                n_num = number_batches[b_id]["numbers"][idx]["num"].replace("+", "")
                if n_num.startswith(active_prefix):
                    filtered_indices.append((b_id, idx))
            if filtered_indices:
                available_indices = filtered_indices
            elif available_indices:
                # ওই prefix-এ নাম্বার নেই, কিন্তু service/country-তে অন্য prefix-এর নাম্বার আছে -> random fallback
                answer_callback(call["id"], f"⚠️ +{active_prefix} prefix-এ নাম্বার নেই। তাই র‍্যান্ডম prefix থেকে নাম্বার দেওয়া হচ্ছে!", show_alert=True)
                # available_indices অপরিবর্তিত থাকবে (সব prefix থেকে বাছাই হবে)

                # IF NO LOCAL STOCK, Check StexSMS, Voltx & Zenex Services
        if not available_indices:
            stex_srv_data = bot_settings.get("stex_services", {}).get(service, {}).get(country)
            voltx_srv_data = bot_settings.get("voltx_services", {}).get(service, {}).get(country)
            zenex_srv_data = bot_settings.get("zenex_services", {}).get(service, {}).get(country)
            
            target_range = None
            is_voltx = False
            is_zenex = False
            
            if zenex_srv_data and len(zenex_srv_data) > 0:
                target_range = random.choice(zenex_srv_data)
                is_zenex = True
            elif stex_srv_data and len(stex_srv_data) > 0:
                target_range = random.choice(stex_srv_data)
            elif voltx_srv_data and len(voltx_srv_data) > 0:
                target_range = random.choice(voltx_srv_data)
                is_voltx = True
                
            if target_range:
                user_cooldowns[chat_id] = 0
                vtx_flag = "_vtx" if is_voltx else "_znx" if is_zenex else ""
                handle_callback({"message": call["message"], "data": f"c_n_s_{target_range}_{service}{vtx_flag}", "id": call["id"]})
                return
            elif sf_has(service, country):
                user_cooldowns[chat_id] = 0
                sf_serve(call, chat_id, msg_id, service, country, data)
                return
            else:
                answer_callback(call["id"], "❌ Number out of stock or range missing!", show_alert=True)
                if data.startswith("c_n_"): delete_message(chat_id, msg_id)
                return

        random.shuffle(available_indices)
        
        fetched_nums = []
        _req_n = get_per_user_count(service, country)
        with _number_claim_lock:
            for b_id, idx in available_indices:
                if len(fetched_nums) >= _req_n: break
                if b_id not in number_batches or idx >= len(number_batches[b_id]["numbers"]): continue
                n_obj = number_batches[b_id]["numbers"][idx]
                if chat_id in n_obj.get("used_by", []) or n_obj.get("shares", 0) >= bot_settings.get("num_share", 1):
                    continue
                
                fetched_nums.append(n_obj["num"])
                n_obj["shares"] += 1
                n_obj["used_by"].append(chat_id)
                record_number_taken(chat_id, n_obj.get("num"))
                total_assigned_stats += 1
                
                if n_obj["shares"] >= bot_settings.get("num_share", 1):
                    n_obj["to_remove"] = True
                    used_numbers_list.append(n_obj["num"])

            for b_id in number_batches:
                number_batches[b_id]["numbers"] = [n for n in number_batches[b_id]["numbers"] if not n.get("to_remove")]
            save_db()

        if not fetched_nums:
            answer_callback(call["id"], "❌ You have already taken all numbers or stock is empty!", show_alert=True)
            if data.startswith("c_n_"): delete_message(chat_id, msg_id)
            return

        text_numbers, kb_markup = build_number_screen(chat_id, service, fetched_nums, "manual",
                                                      f"c_n_{service}_{country}", "get_number", prefix_info=(service, country))
        # সবসময় মেসেজ ইডিট করবে (Change Number করলেও নতুন মেসেজ আসবে না)
        try:
            edit_message(chat_id, msg_id, text_numbers, reply_markup=kb_markup)
            user_active_sessions[chat_id] = {"msg_id": msg_id, "nums": fetched_nums}
        except:
            # যদি মেসেজ ইডিট করা সম্ভব না হয় (যেমন অনেক আগের মেসেজ), তবে নতুন মেসেজ দিবে
            msg_res = send_message(chat_id, text_numbers, reply_markup=kb_markup)
            if msg_res and "result" in msg_res:
                user_active_sessions[chat_id] = {"msg_id": msg_res["result"]["message_id"], "nums": fetched_nums}

    elif data.startswith("wapp_") or data.startswith("wrej_"):
        # অ্যাডমিন চেক (User ID চেক করতে হবে)
        user_id_clicked = call["from"]["id"]
        if not is_admin(user_id_clicked):
            answer_callback(call["id"], "🚫 Only Bot Admins can process withdrawals!", show_alert=True)
            return
            
        action = "APPROVE" if data.startswith("wapp_") else "REJECT"
        req_id = data.replace("wapp_", "").replace("wrej_", "")
        
        if req_id in pending_withdrawals:
            req_data = pending_withdrawals[req_id]
            u_id, amt = req_data["user_id"], req_data["amount"]
            num = req_data["number"]
            full_name = req_data.get("full_name", u_id)
            
            if action == "APPROVE" and len(num) >= 7:
                masked_num = f"{num[:4]}❖DXA❖{num[-3:]}"
            else:
                masked_num = num
            
            status_text = "APPROVED" if action == "APPROVE" else "REJECTED"
            emoji_icon_id = "5352694861990501856" if action == "APPROVE" else "5420130255174145507"
            new_text = f"🎙 <b>WITHDRAWAL {status_text}</b>\n\n👤 <b>USER:</b> <a href='tg://user?id={u_id}'>{full_name}</a>\n💳 <b>WITHDRAWAL:</b> {amt} TK\n🍏 <b>NUMBER:</b> <code>{masked_num}</code>\n🏦 <b>METHOD:</b> {req_data['method']}\n\n🧾 <b>REQ ID:</b> {req_id}\n👨‍⚖️ <b>PROCESSED BY ADMIN</b>"
            
            kb = {"inline_keyboard": [[{"text": status_text, "icon_custom_emoji_id": emoji_icon_id, "callback_data": "ignore", "style": "success" if action == "APPROVE" else "danger"}]]}
            edit_message(chat_id, msg_id, render_body_text(new_text), reply_markup=kb)

            if bot_settings.get("proof_group"):
                try:
                    proof_kb = {"inline_keyboard": [[{"text": status_text, "icon_custom_emoji_id": emoji_icon_id, "callback_data": "ignore", "style": "success" if action == "APPROVE" else "danger"}]]}
                    send_message(bot_settings["proof_group"], render_body_text(new_text), reply_markup=proof_kb)
                except Exception as e:
                    print(f"⚠️ Failed to post proof to proof_group: {e}")

            if action == "REJECT":
                update_balance(u_id, amt) 
                send_message(u_id, render_body_text(f"❌ Your {amt} TK withdrawal request was rejected. Balance refunded."))
            else:
                send_message(u_id, render_body_text(f"{PEM['ok']} Your {amt} TK withdrawal request has been paid successfully!"))
            
            try:
                conn = get_db_conn()
                conn.execute(
                    "UPDATE withdrawals SET status = ? WHERE req_id = ?",
                    ("approved" if action == "APPROVE" else "rejected", req_id)
                )
                conn.commit()
            except Exception as e:
                print(f"⚠️ Failed to update withdrawal status in SQLite: {e}")

            del pending_withdrawals[req_id]
        else:
            answer_callback(call["id"], "❌ Request already processed!", show_alert=True)

# ==========================================
# Polling Loop
# ==========================================
def poll_otp_with_status(number_id, num_str, owner_id, api_key):
    headers = {"X-API-Key": api_key}
    for _ in range(150): # 150 * 4 seconds = 10 Minutes Polling
        try:
            res = requests.get(f"{STEX_BASE_URL}/api/v1/numbers/{number_id}/sms", headers=headers, timeout=10)
            data = res.json()
            if data.get("success") and data.get("otp"):
                otp = str(data["otp"])
                msg_text = data.get("message", f"Your code is {otp}")
                
                # 🌟 সম্পূর্ণ মেসেজ থেকে ড্যাশসহ বা বড় OTP খোঁজার ফিক্স
                extracted_otp = extract_otp_code(msg_text)
                if extracted_otp and len(extracted_otp) > len(otp):
                    otp = extracted_otp
                    
                # 🌟 সম্পূর্ণ মেসেজ থেকে সার্ভিস/অ্যাপ চেনার ফিক্স
                app_name = data.get("service", "Unknown")
                detected_app = detect_service(msg_text)
                if detected_app:
                    app_name = detected_app
                
                msg_hash = hashlib.md5(str(msg_text).encode()).hexdigest()[:10]
                unique_id = f"POLL_{number_id}_{otp}_{msg_hash}"
                if unique_id not in processed_otps:
                    processed_otps.add(unique_id)
                    
                    char, iso = get_flag_and_code(num_str)
                    app_full_name, prem_app_html = get_service_info_html(app_name, msg_text, hide_unknown=True)
                    
                    global recent_traffic
                    current_time = time.time()
                    recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                    recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num_str, "time": current_time, "bot": bot_owns_number(num_str)})
                    save_local_db()
                    
                    display_num = f"+{num_str}" if not str(num_str).startswith("+") else str(num_str)
                    masked = mask_number(display_num)
                    lang = detect_language(msg_text)
                            
                    prefix = display_num.replace("+", "")[:7]
                    unified_message = (
                                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                                f"✨ <b>OTP Received!</b>\n"
                                f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
                                f"📩 Prefix: <code>{prefix}</code>\n"
                                f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
                    )
                    display_msg = render_body_text(unified_message)

                    
                    for fw in bot_settings.get("fw_groups", []):
                        kb = [[{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]]
                        for btn in fw.get("buttons", []):
                            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                            kb.append([b_obj])
                        send_group_post(fw, display_msg, kb, locals())
                    
                    reward = get_service_reward("manual", num_str)
                    if reward > 0:
                        update_balance(owner_id, reward)

                    inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
                    inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)

                    send_otp_inbox(owner_id, inbox_msg, inbox_kb)
                    send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, reward=reward)
                    
                    increment_total_otps(owner_id)
                    record_otp_received(owner_id, reward, display_num)
                # 🌟 FIX: আগে এখানে `break` ছিল — প্রথম OTP পাওয়ার সাথে সাথে polling বন্ধ হয়ে যেত,
                # তাই একই নাম্বারে আসা ২য় OTP বটে আসতো না। এখন পুরো সময় (১০ মিনিট) polling চলবে,
                # আর ডুপ্লিকেট unique_id দিয়ে আটকানো আছে।
        except Exception as _e:
            print(f"poll_otp_with_status error: {_e}", flush=True)
        time.sleep(4)

def voltx_console_listener():
    global recent_traffic, bot_settings
    seen_console_hits = set()
    last_auto_update = time.time()
    
    while True:
        try:
            voltx_keys = bot_settings.get("voltx_keys", [])
            if voltx_keys:
                api_key = voltx_keys[0]
                headers = {"mauthapi": api_key}
                res = requests.get(f"{VOLTX_BASE_URL}/console", headers=headers, timeout=10)
                data = res.json()
                
                if data.get("meta", {}).get("code") == 200 and data.get("data", {}).get("hits"):
                    current_time = time.time()
                    new_hits = False
                    
                    for hit in data["data"]["hits"]:
                        range_str = str(hit.get("range", "")).replace("X", "")
                        if len(range_str) > 9:
                            range_str = range_str[:9]
                        sid = str(hit.get("sid", "Unknown"))
                        msg = str(hit.get("message", ""))
                        hit_time = hit.get("time", current_time * 1000) / 1000.0
                        
                        unique_hit = f"{range_str}_{sid}_{hit.get('time', 0)}"
                        if unique_hit not in seen_console_hits and range_str:
                            seen_console_hits.add(unique_hit)
                            if len(seen_console_hits) > 2000: seen_console_hits.clear()
                            
                            char, iso = get_flag_and_code(range_str)
                            app_full_name, _ = get_service_info_html(sid, msg, hide_unknown=True)
                            
                            recent_traffic.append({
                                "service": app_full_name,
                                "iso": iso,
                                "flag": char,
                                "number": f"{range_str}XXX", 
                                "time": hit_time,
                                "real_range": range_str
                            })
                            
                            # 🌟 কনসোল ফরোয়ার্ডিং লজিক
                            otp_val = extract_otp_code(msg)
                            otp_display = otp_val if otp_val else "Pending..."
                            
                            console_text = render_body_text(
                                f"<tg-emoji emoji-id='5352694861990501856'>✅</tg-emoji> "
                                f"<b>OTP RECEIVED SUCCESSFULLY</b>\n"
                                f"━━━━━━━━━━━━━━━━━━\n"
                                f"{char} <b>COUNTRY :</b> {iso}\n"
                                f"{get_flag_info_html(sid)[1] if isinstance(get_flag_info_html(sid), tuple) else ''} <b>SERVICE :</b> {app_full_name.upper()}\n"
                                f"<tg-emoji emoji-id='5337132498965010628'>🍏</tg-emoji> "
                                f"<b>RANGE :</b> <code>{range_str}</code>\n"
                                f"<tg-emoji emoji-id='5337255927735163754'>🔐</tg-emoji> "
                                f"<b>OTP :</b> <code>{otp_display}</code>\n"
                                f"━━━━━━━━━━━━━━━━━━\n"
                                f"<tg-emoji emoji-id='5395444784611480792'>📝</tg-emoji> "
                                f"<b>FULL SMS :</b>\n"
                                f"<code>{html.escape(msg)}</code>\n"
                                f"━━━━━━━━━━━━━━━━━━"
                            )
                            
                            buttons = {
                                "inline_keyboard": [
                                    [
                                        {"text": "OTP GROUP", "url": bot_settings.get("otp_link", "https://t.me/+wXWEWy2uXyQ0MTA1"), "icon_custom_emoji_id": "5420145051336485498"},
                                        {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                                    ]
                                ]
                            }
                            
                            # 🌟 শুধু বট থেকে অ্যাসাইন করা নাম্বারের OTP-ই গ্রুপে যাবে (রেঞ্জ-ম্যাচিং, কখনো কখনো একই রেঞ্জের অন্য নাম্বারও মিলে যেতে পারে)
                            is_assigned = False
                            for vtx_n in voltx_assigned_numbers.keys():
                                clean_vtx = str(vtx_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                if clean_vtx.startswith(range_str) or (range_str and range_str.startswith(clean_vtx[:9])):
                                    is_assigned = True
                                    break

                            if CONSOLE_FORWARD_GROUP and is_assigned:
                                api_call("sendMessage", {
                                    "chat_id": CONSOLE_FORWARD_GROUP,
                                    "text": console_text,
                                    "parse_mode": "HTML",
                                    "reply_markup": buttons
                                })
                            
                            new_hits = True
                            
                    if new_hits:
                        recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                        save_local_db()
                        
                    # 🌟 Auto ADD and DELETE logic every 2 minutes (120 seconds)
                    if current_time - last_auto_update > 120:
                        last_auto_update = current_time
                        changed = False
                        
                        if "voltx_services" not in bot_settings: bot_settings["voltx_services"] = {}
                        if "voltx_search_countries" not in bot_settings: bot_settings["voltx_search_countries"] = []
                        
                        srv_counts = Counter(t["service"].upper() for t in recent_traffic if "real_range" in t)
                        top_srvs = [s for s, c in srv_counts.most_common(6) if s.upper() not in {x.upper() for x in bot_settings.get("voltx_deleted_srv", [])}]
                        
                        for srv in top_srvs:
                            if srv not in bot_settings["voltx_services"]:
                                bot_settings["voltx_services"][srv] = {}
                                changed = True
                                
                            iso_counts = Counter(t["iso"] for t in recent_traffic if t.get("service", "").upper() == srv and "real_range" in t)
                            top_isos = [i for i, c in iso_counts.most_common(3)]
                            
                            for iso in top_isos:
                                full_country_name = get_flag_info_html(iso, return_full_name=True).title()
                                if full_country_name not in bot_settings["voltx_services"][srv]:
                                    bot_settings["voltx_services"][srv][full_country_name] = []
                                    changed = True
                                    
                                rng_counts = Counter(t["real_range"] for t in recent_traffic if t.get("service", "").upper() == srv and t.get("iso") == iso and "real_range" in t)
                                top_rngs = [r for r, c in rng_counts.most_common(2)]
                                
                                for rng in top_rngs:
                                    if rng not in bot_settings["voltx_services"][srv][full_country_name]:
                                        bot_settings["voltx_services"][srv][full_country_name].append(rng)
                                        changed = True
                                        
                                    country_code = rng[:3]
                                    if country_code not in bot_settings["voltx_search_countries"]:
                                        bot_settings["voltx_search_countries"].append(country_code)
                                        changed = True

                        # --- Auto DELETE Logic ---
                        services_to_remove = []
                        for srv, countries in list(bot_settings["voltx_services"].items()):
                            srv_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and "real_range" in t and current_time - t.get("time", 0) <= 120)
                            if srv_hit < 1:
                                services_to_remove.append(srv)
                                continue
                            
                            countries_to_remove = []
                            for country, ranges in list(countries.items()):
                                c_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and get_flag_info_html(t.get("iso"), return_full_name=True).title() == country and "real_range" in t and current_time - t.get("time", 0) <= 120)
                                if c_hit < 1:
                                    countries_to_remove.append(country)
                                    continue
                                
                                ranges_to_remove = []
                                for rng in ranges:
                                    r_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and t.get("real_range") == rng and current_time - t.get("time", 0) <= 120)
                                    if r_hit < 1: 
                                        ranges_to_remove.append(rng)
                                
                                for r in ranges_to_remove:
                                    ranges.remove(r)
                                    changed = True
                                    
                            for c in countries_to_remove:
                                del bot_settings["voltx_services"][srv][c]
                                changed = True
                                
                        for s in services_to_remove:
                            del bot_settings["voltx_services"][s]
                            changed = True
                            
                        if changed:
                            save_db()
                            
        except Exception as e:
            pass
        time.sleep(10)

def voltx_sms_listener():
    global processed_otps, recent_traffic, voltx_assigned_numbers
    while True:
        try:
            voltx_keys = bot_settings.get("voltx_keys", [])
            for api_key in voltx_keys:
                try:
                    headers = {"mauthapi": api_key}
                    res = requests.get(f"{VOLTX_BASE_URL}/success-otp", headers=headers, timeout=10)
                    resp_data = res.json()
                    
                    if resp_data.get("meta", {}).get("code") == 200 and "data" in resp_data and "otps" in resp_data["data"]:
                        for item in resp_data["data"]["otps"]:
                            num = str(item.get("number", "")).replace("+", "")
                            msg_text = str(item.get("message", ""))
                            otp = extract_otp_code(msg_text) or "CODE"
                            otp_id = str(item.get("otp_id", otp))
                            
                            app_name = "Voltx Service"
                            detected_app = detect_service(msg_text)
                            if detected_app: app_name = detected_app
                                
                            msg_hash = hashlib.md5(str(msg_text).encode()).hexdigest()[:10]
                            unique_id = f"VOLTX_{num}_{otp_id}_{msg_hash}"
                            
                            if unique_id not in processed_otps and num:
                                processed_otps.add(unique_id)
                                pass
                                
                                char, iso = get_flag_and_code(num)
                                app_full_name, prem_app_html = get_service_info_html(app_name, msg_text, hide_unknown=True)
                                current_time = time.time()
                                
                                recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                                recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num, "time": current_time, "bot": bot_owns_number(num)})
                                save_local_db()
                                
                                display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                                masked = mask_number(display_num)
                                lang = detect_language(msg_text)
                                
                                prefix = display_num.replace("+", "")[:7]
                                unified_message = (
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                                    f"✨ <b>OTP Received!</b>\n"
                                    f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
                                    f"📩 Prefix: <code>{prefix}</code>\n"
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
                                )
                                display_msg = render_body_text(unified_message)

                                # 🌟 আগে owner_id বের করা হচ্ছে, যাতে শুধু অ্যাসাইন করা নাম্বারের OTP-ই fw_groups-এ যায়
                                owner_id = None
                                clean_api_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                
                                for uid, session_data in list(user_active_sessions.items()):
                                    for act_num in session_data.get("nums", []):
                                        act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if act_clean == clean_api_num:
                                            owner_id = uid
                                            break
                                    if owner_id: break

                                if not owner_id:
                                    for uid, session_data in list(user_active_sessions.items()):
                                        for act_num in session_data.get("nums", []):
                                            act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                            if (len(act_clean) >= 8 and act_clean.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(act_clean[-8:])):
                                                owner_id = uid
                                                break
                                        if owner_id: break

                                if not owner_id:
                                    for vtx_n, n_owner in list(voltx_assigned_numbers.items()):
                                        clean_vtx = str(vtx_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if clean_vtx == clean_api_num:
                                            owner_id = n_owner
                                            break
                                if not owner_id:
                                    for vtx_n, n_owner in list(voltx_assigned_numbers.items()):
                                        clean_vtx = str(vtx_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if (len(clean_vtx) >= 8 and clean_vtx.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(clean_vtx[-8:])):
                                            owner_id = n_owner
                                            break

                                if owner_id:
                                    for fw in bot_settings.get("fw_groups", []):
                                        kb = []
                                        temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
                                        for btn in fw.get("buttons", []):
                                            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                                            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                                            temp_row.append(b_obj)
                                            if len(temp_row) == 2:
                                                kb.append(temp_row)
                                                temp_row = []
                                        if temp_row: kb.append(temp_row)
                                        kb.append([
                                        {"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                                        {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                                        ])
                                        send_group_post(fw, display_msg, kb, locals())

                                    
                                if not owner_id:
                                    owner_id = find_recent_owner(clean_api_num)
                                if owner_id:
                                    reward = get_service_reward("voltx", num)
                                    if reward > 0:
                                        update_balance(owner_id, reward)

                                    inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
                                    inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)

                                    send_otp_inbox(owner_id, inbox_msg, inbox_kb)
                                    send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, panel_username="VoltX", reward=reward)
                                    
                                    increment_total_otps(owner_id)
                                    record_otp_received(owner_id, reward, display_num)
                except: pass
        except: pass
        time.sleep(5)

def zenex_console_listener():
    global recent_traffic, bot_settings
    last_auto_update = time.time()
    zenex_last_hits = {} 
    
    while True:
        try:
            zenex_keys = bot_settings.get("zenex_keys", [])
            if zenex_keys:
                api_key = zenex_keys[0]
                headers = {"mapikey": api_key}
                res = requests.get(f"{ZENEX_BASE_URL}/v1/active-ranges", headers=headers, timeout=10)
                data = res.json()
                
                if data.get("success") and "data" in data and "active_ranges" in data["data"]:
                    current_time = time.time()
                    new_hits_added = False
                    
                    for hit in data["data"]["active_ranges"]:
                        range_str = str(hit.get("range", "")).replace("X", "").replace("x", "")
                        sid = str(hit.get("service", "Unknown")).upper()
                        hits_count = int(hit.get("hits", 1))
                        
                        if range_str:
                            char, iso = get_flag_and_code(range_str)
                            app_full_name, _ = get_service_info_html(sid, "", hide_unknown=True)
                            
                            range_key = f"{range_str}_{app_full_name}"
                            prev_hits = zenex_last_hits.get(range_key, 0)
                            
                            if hits_count > prev_hits:
                                new_hits = hits_count - prev_hits
                            else:
                                new_hits = hits_count
                                
                            zenex_last_hits[range_key] = hits_count
                            if new_hits > 150: new_hits = 150
                            
                            for _ in range(new_hits):
                                recent_traffic.append({
                                    "service": app_full_name,
                                    "iso": iso,
                                    "flag": char,
                                    "number": f"{range_str}XXX", 
                                    "time": current_time,
                                    "real_range": range_str,
                                    "source": "zenex"
                                })
                                new_hits_added = True
                            
                    if new_hits_added:
                        recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                        save_local_db()
                        
                    # 🌟 Auto ADD and DELETE logic every 2 minutes (Voltx-এর মতোই সবসময় চালু থাকবে, আলাদা টগল লাগবে না)
                    if current_time - last_auto_update > 120:
                        last_auto_update = current_time
                        changed = False
                        
                        if "zenex_services" not in bot_settings: bot_settings["zenex_services"] = {}
                        if "zenex_search_countries" not in bot_settings: bot_settings["zenex_search_countries"] = []
                        
                        srv_counts = Counter(t["service"].upper() for t in recent_traffic if t.get("source") == "zenex" and "real_range" in t)
                        top_srvs = [s for s, c in srv_counts.most_common(6) if s.upper() not in {x.upper() for x in bot_settings.get("zenex_deleted_srv", [])}]
                        
                        for srv in top_srvs:
                            if srv not in bot_settings["zenex_services"]:
                                bot_settings["zenex_services"][srv] = {}
                                changed = True
                                
                            iso_counts = Counter(t["iso"] for t in recent_traffic if t.get("service", "").upper() == srv and t.get("source") == "zenex" and "real_range" in t)
                            top_isos = [i for i, c in iso_counts.most_common(3)]
                            
                            for iso in top_isos:
                                full_country_name = get_flag_info_html(iso, return_full_name=True).title()
                                if full_country_name not in bot_settings["zenex_services"][srv]:
                                    bot_settings["zenex_services"][srv][full_country_name] = []
                                    changed = True
                                    
                                rng_counts = Counter(t["real_range"] for t in recent_traffic if t.get("service", "").upper() == srv and t.get("iso") == iso and t.get("source") == "zenex" and "real_range" in t)
                                top_rngs = [r for r, c in rng_counts.most_common(2)]
                                
                                for rng in top_rngs:
                                    if rng not in bot_settings["zenex_services"][srv][full_country_name]:
                                        bot_settings["zenex_services"][srv][full_country_name].append(rng)
                                        changed = True
                                        
                                    country_code = rng[:3]
                                    if country_code not in bot_settings["zenex_search_countries"]:
                                        bot_settings["zenex_search_countries"].append(country_code)
                                        changed = True

                        # --- Auto DELETE Logic ---
                        services_to_remove = []
                        for srv, countries in list(bot_settings["zenex_services"].items()):
                            srv_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and t.get("source") == "zenex" and "real_range" in t and current_time - t.get("time", 0) <= 120)
                            if srv_hit < 1:
                                services_to_remove.append(srv)
                                continue
                            
                            countries_to_remove = []
                            for country, ranges in list(countries.items()):
                                c_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and get_flag_info_html(t.get("iso"), return_full_name=True).title() == country and t.get("source") == "zenex" and "real_range" in t and current_time - t.get("time", 0) <= 120)
                                if c_hit < 1:
                                    countries_to_remove.append(country)
                                    continue
                                
                                ranges_to_remove = []
                                for rng in ranges:
                                    r_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and t.get("real_range") == rng and t.get("source") == "zenex" and current_time - t.get("time", 0) <= 120)
                                    if r_hit < 1: 
                                        ranges_to_remove.append(rng)
                                
                                for r in ranges_to_remove:
                                    ranges.remove(r)
                                    changed = True
                                    
                            for c in countries_to_remove:
                                del bot_settings["zenex_services"][srv][c]
                                changed = True
                                
                        for s in services_to_remove:
                            del bot_settings["zenex_services"][s]
                            changed = True
                            
                        if changed:
                            save_db()
                            
        except Exception as e:
            pass
        time.sleep(10)

def zenex_sms_listener():
    global processed_otps, recent_traffic, zenex_assigned_numbers
    while True:
        try:
            zenex_keys = bot_settings.get("zenex_keys", [])
            for api_key in zenex_keys:
                try:
                    headers = {"mapikey": api_key}
                    res = requests.get(f"{ZENEX_BASE_URL}/v1/numsuccess/info", headers=headers, timeout=10)
                    resp_data = res.json()
                    
                    if resp_data.get("meta", {}).get("code") == 200 and "data" in resp_data and "otps" in resp_data["data"]:
                        for item in resp_data["data"]["otps"]:
                            num = str(item.get("number", "")).replace("+", "")
                            msg_text = str(item.get("otp", ""))
                            otp = extract_otp_code(msg_text) or "CODE"
                            otp_id = str(item.get("nid", otp))
                            
                            app_name = "Zenex Service"
                            detected_app = detect_service(msg_text)
                            if detected_app: app_name = detected_app
                                
                            msg_hash = hashlib.md5(str(msg_text).encode()).hexdigest()[:10]
                            unique_id = f"ZENEX_{num}_{otp_id}_{msg_hash}"
                            
                            if unique_id not in processed_otps and num:
                                processed_otps.add(unique_id)
                                pass
                                
                                char, iso = get_flag_and_code(num)
                                app_full_name, prem_app_html = get_service_info_html(app_name, msg_text, hide_unknown=True)
                                current_time = time.time()
                                
                                recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                                recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num, "time": current_time, "bot": bot_owns_number(num)})
                                save_local_db()
                                
                                display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                                masked = mask_number(display_num)
                                lang = detect_language(msg_text)
                                
                                prefix = display_num.replace("+", "")[:7]
                                unified_message = (
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                                    f"✨ <b>OTP Received!</b>\n"
                                    f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
                                    f"📩 Prefix: <code>{prefix}</code>\n"
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
                                )
                                display_msg = render_body_text(unified_message)

                                # 🌟 আগে owner_id বের করা হচ্ছে, যাতে শুধু অ্যাসাইন করা নাম্বারের OTP-ই fw_groups-এ যায়
                                owner_id = None
                                clean_api_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                
                                for uid, session_data in list(user_active_sessions.items()):
                                    for act_num in session_data.get("nums", []):
                                        act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if act_clean == clean_api_num:
                                            owner_id = uid
                                            break
                                    if owner_id: break

                                if not owner_id:
                                    for uid, session_data in list(user_active_sessions.items()):
                                        for act_num in session_data.get("nums", []):
                                            act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                            if (len(act_clean) >= 8 and act_clean.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(act_clean[-8:])):
                                                owner_id = uid
                                                break
                                        if owner_id: break

                                if not owner_id:
                                    for znx_n, n_owner in list(zenex_assigned_numbers.items()):
                                        clean_znx = str(znx_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if clean_znx == clean_api_num:
                                            owner_id = n_owner
                                            break
                                if not owner_id:
                                    for znx_n, n_owner in list(zenex_assigned_numbers.items()):
                                        clean_znx = str(znx_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if (len(clean_znx) >= 8 and clean_znx.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(clean_vtx[-8:])):
                                            owner_id = n_owner
                                            break

                                if owner_id:
                                    for fw in bot_settings.get("fw_groups", []):
                                        kb = []
                                        temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
                                        for btn in fw.get("buttons", []):
                                            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                                            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                                            temp_row.append(b_obj)
                                            if len(temp_row) == 2:
                                                kb.append(temp_row)
                                                temp_row = []
                                        if temp_row: kb.append(temp_row)
                                        kb.append([
                                        {"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                                        {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                                        ])
                                        send_group_post(fw, display_msg, kb, locals())

                                    
                                if not owner_id:
                                    owner_id = find_recent_owner(clean_api_num)
                                if owner_id:
                                    reward = get_service_reward("zenex", num)
                                    if reward > 0:
                                        update_balance(owner_id, reward)

                                    inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
                                    inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)

                                    send_otp_inbox(owner_id, inbox_msg, inbox_kb)
                                    send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, panel_username="Zenex", reward=reward)
                                    
                                    increment_total_otps(owner_id)
                                    record_otp_received(owner_id, reward, display_num)
                except: pass
        except: pass
        time.sleep(5)

def global_sms_listener():
    global processed_otps, recent_traffic, stex_assigned_numbers
    last_auto_update = time.time()
    while True:
        try:
            stex_keys = bot_settings.get("stex_keys", [])
            print(f"🔁 Stex listener loop tick | keys configured: {len(stex_keys)}", flush=True)
            for api_key in stex_keys:
                try:
                    headers = {"mauthapi": api_key}
                    res = requests.get(f"{STEX_BASE_URL}/success-otp", headers=headers, timeout=10)
                    resp_data = res.json()
                    
                    otp_count = len(resp_data.get("data", {}).get("otps", [])) if isinstance(resp_data.get("data"), dict) else 0
                    print(f"🔎 Stex API check | key ...{api_key[-4:]} | HTTP {res.status_code} | meta: {resp_data.get('meta')} | otps in response: {otp_count}", flush=True)
                    
                    if resp_data.get("meta", {}).get("code") == 200 and "data" in resp_data and "otps" in resp_data["data"]:
                        for item in resp_data["data"]["otps"]:
                            num = str(item.get("number", "")).replace("+", "")
                            msg_text = str(item.get("message", ""))
                            otp = extract_otp_code(msg_text) or "CODE"
                            otp_id = str(item.get("otp_id", otp))
                            
                            app_name = "Stex Service"
                            detected_app = detect_service(msg_text)
                            if detected_app: app_name = detected_app
                                
                            msg_hash = hashlib.md5(str(msg_text).encode()).hexdigest()[:10]
                            unique_id = f"STEX_{num}_{otp_id}_{msg_hash}"
                            
                            if unique_id not in processed_otps and num:
                                processed_otps.add(unique_id)
                                pass
                                
                                char, iso = get_flag_and_code(num)
                                app_full_name, prem_app_html = get_service_info_html(app_name, msg_text, hide_unknown=True)
                                current_time = time.time()
                                
                                recent_traffic = [t for t in recent_traffic if current_time - t.get("time", 0) <= 3600]
                                stex_range = num.replace("X", "").replace("x", "").strip()
                                if len(stex_range) > 9: stex_range = stex_range[:9]
                                recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num, "time": current_time, "real_range": stex_range, "bot": bot_owns_number(num)})
                                save_local_db()
                                
                                display_num = f"+{num}" if not str(num).startswith("+") else str(num)
                                masked = mask_number(display_num)
                                lang = detect_language(msg_text)
                                
                                prefix = display_num.replace("+", "")[:7]
                                unified_message = (
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n"
                                    f"✨ <b>OTP Received!</b>\n"
                                    f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
                                    f"📩 Prefix: <code>{prefix}</code>\n"
                                    f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖"
                                )
                                display_msg = render_body_text(unified_message)

                                owner_id = None
                                clean_api_num = str(num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                
                                for uid, session_data in list(user_active_sessions.items()):
                                    for act_num in session_data.get("nums", []):
                                        act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if act_clean == clean_api_num:
                                            owner_id = uid
                                            break
                                    if owner_id: break

                                if not owner_id:
                                    for uid, session_data in list(user_active_sessions.items()):
                                        for act_num in session_data.get("nums", []):
                                            act_clean = str(act_num).replace("+", "").replace(" ", "").replace("-", "").strip()
                                            if (len(act_clean) >= 8 and act_clean.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(act_clean[-8:])):
                                                owner_id = uid
                                                break
                                        if owner_id: break
                                    
                                if not owner_id:
                                    for stex_n, n_owner in list(stex_assigned_numbers.items()):
                                        clean_stex = str(stex_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if clean_stex == clean_api_num:
                                            owner_id = n_owner
                                            break
                                if not owner_id:
                                    for stex_n, n_owner in list(stex_assigned_numbers.items()):
                                        clean_stex = str(stex_n).replace("+", "").replace(" ", "").replace("-", "").strip()
                                        if (len(clean_stex) >= 8 and clean_stex.endswith(clean_api_num[-8:])) or (len(clean_api_num) >= 8 and clean_api_num.endswith(clean_stex[-8:])):
                                            owner_id = n_owner
                                            break

                                if owner_id:
                                    for fw in bot_settings.get("fw_groups", []):
                                        kb = []
                                        temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
                                        for btn in fw.get("buttons", []):
                                            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
                                            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
                                            temp_row.append(b_obj)
                                            if len(temp_row) == 2:
                                                kb.append(temp_row)
                                                temp_row = []
                                        if temp_row: kb.append(temp_row)
                                        kb.append([
                                            {"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                                            {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}
                                        ])
                                        send_group_post(fw, display_msg, kb, locals())
                                    
                                        
                                if not owner_id:
                                    owner_id = find_recent_owner(clean_api_num)
                                if owner_id:
                                    reward = get_service_reward("stex", num)
                                    if reward > 0:
                                        update_balance(owner_id, reward)

                                    inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
                                    inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)

                                    send_otp_inbox(owner_id, inbox_msg, inbox_kb)
                                    send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, panel_username="StexSMS", reward=reward)
                                    
                                    increment_total_otps(owner_id)
                                    record_otp_received(owner_id, reward, display_num)
                except Exception as e:
                    print(f"❌ Stex key ...{api_key[-4:]} request FAILED: {type(e).__name__}: {e}", flush=True)

            # 🌟 Auto ADD and DELETE logic for StexSMS every 2 minutes (same as Voltx)
            current_time = time.time()
            if current_time - last_auto_update > 120:
                last_auto_update = current_time
                changed = False

                if "stex_services" not in bot_settings: bot_settings["stex_services"] = {}
                if "stex_search_countries" not in bot_settings: bot_settings["stex_search_countries"] = []

                stex_traffic_count = len([t for t in recent_traffic if "real_range" in t])
                print(f"🔄 Stex auto-add cycle running | stex-tagged traffic entries in last hour: {stex_traffic_count}", flush=True)

                srv_counts = Counter(t["service"].upper() for t in recent_traffic if "real_range" in t)
                top_srvs = [s for s, c in srv_counts.most_common(6)]

                for srv in top_srvs:
                    if srv not in bot_settings["stex_services"]:
                        bot_settings["stex_services"][srv] = {}
                        changed = True

                    iso_counts = Counter(t["iso"] for t in recent_traffic if t.get("service", "").upper() == srv and "real_range" in t)
                    top_isos = [i for i, c in iso_counts.most_common(3)]

                    for iso in top_isos:
                        full_country_name = get_flag_info_html(iso, return_full_name=True).title()
                        if full_country_name not in bot_settings["stex_services"][srv]:
                            bot_settings["stex_services"][srv][full_country_name] = []
                            changed = True

                        rng_counts = Counter(t["real_range"] for t in recent_traffic if t.get("service", "").upper() == srv and t.get("iso") == iso and "real_range" in t)
                        top_rngs = [r for r, c in rng_counts.most_common(2)]

                        for rng in top_rngs:
                            if rng not in bot_settings["stex_services"][srv][full_country_name]:
                                bot_settings["stex_services"][srv][full_country_name].append(rng)
                                changed = True

                            country_code = rng[:3]
                            if country_code not in bot_settings["stex_search_countries"]:
                                bot_settings["stex_search_countries"].append(country_code)
                                changed = True

                # --- Auto DELETE Logic ---
                services_to_remove = []
                for srv, countries in list(bot_settings["stex_services"].items()):
                    srv_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and "real_range" in t and current_time - t.get("time", 0) <= 120)
                    if srv_hit < 1:
                        services_to_remove.append(srv)
                        continue

                    countries_to_remove = []
                    for country, ranges in list(countries.items()):
                        c_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and get_flag_info_html(t.get("iso"), return_full_name=True).title() == country and "real_range" in t and current_time - t.get("time", 0) <= 120)
                        if c_hit < 1:
                            countries_to_remove.append(country)
                            continue

                        ranges_to_remove = []
                        for rng in ranges:
                            r_hit = sum(1 for t in recent_traffic if t.get("service", "").upper() == srv.upper() and t.get("real_range") == rng and current_time - t.get("time", 0) <= 120)
                            if r_hit < 1:
                                ranges_to_remove.append(rng)

                        for r in ranges_to_remove:
                            ranges.remove(r)
                            changed = True

                    for c in countries_to_remove:
                        del bot_settings["stex_services"][srv][c]
                        changed = True

                for s in services_to_remove:
                    del bot_settings["stex_services"][s]
                    changed = True

                if changed:
                    save_db()

        except: pass
        time.sleep(5)


def safe_handle_message(msg):
    try:
        handle_message(msg)
    except Exception:
        import traceback
        print(f"❌ handle_message CRASHED:\n{traceback.format_exc()}", flush=True)

def safe_handle_callback(cq):
    try:
        handle_callback(cq)
    except Exception:
        import traceback
        print(f"❌ handle_callback CRASHED:\n{traceback.format_exc()}", flush=True)

# ==========================================================
# 🔥 SCARFACE API PANEL INTEGRATION (auto services / hidden ranges / permissions / activity log)
# ==========================================================
SF_BASE = "https://nexaotpservice.com/api/v1"
IPRN_DEFAULT_BASE = "https://api.2oo9.cloud/MXS47FLFX0U/tnevs/@public/api"
SF_HOLD_SECS = 20 * 60
SF_RANGE_TTL = 6 * 3600
SF_LIVE_SECS = 30 * 60
SF_ACTIONS = {"view": "Open Panel / Traffic", "toggle": "Panel ON/OFF", "sync": "Service Add/Sync",
              "svc_del": "Service Delete", "key": "API Key Add/Replace/Delete", "rate": "OTP Rate Change", "rename": "Service Rename", "traffic": "Live Traffic ON/OFF"}
sf_pending = {}
_sf_seq = [0]
sf_view_pass = {}
_sf_lock = threading.RLock()


def _sf_panels():
    return bot_settings.setdefault("sf_panels", {})

def _sf_mask(k):
    k = str(k or "")
    return ("••••" + k[-4:]) if len(k) > 4 else "••••"

def _sf_name_of(uid):
    return f"<code>{uid}</code>"

def _iprn_base():
    return (bot_settings.get("iprn_base") or IPRN_DEFAULT_BASE).strip()

def _sf_req(pn, method, path, payload=None, timeout=12):
    """(status, json). pn = panel dict (or a bare key string for ScarFace). Supports ScarFace (X-API-Key) and IPRN Route (mauthapi)."""
    if isinstance(pn, str): pn = {"key": pn}
    if pn.get("type") == "iprn":
        base = str(pn.get("base") or _iprn_base()).rstrip("/"); hdr = {"mauthapi": pn["key"], "Content-Type": "application/json"}
    else:
        base = SF_BASE; hdr = {"X-API-Key": pn["key"], "Content-Type": "application/json"}
    for attempt in range(2):
        try:
            r = requests.request(method, base + path, headers=hdr, json=payload, timeout=timeout)
            if r.status_code == 429 and attempt == 0:
                try: ra = float(r.headers.get("Retry-After", "2"))
                except Exception: ra = 2
                time.sleep(min(max(ra, 1), 15)); continue
            try: return r.status_code, r.json()
            except Exception: return r.status_code, {}
        except Exception as e:
            return 0, {"error": str(e)}
    return 429, {}

# ---------------- permissions ----------------
def sf_can(uid, action):
    if uid == OWNER_ID: return True
    if not is_admin(uid): return False
    if action == "view" and sf_view_pass.get(uid, 0) > time.time(): return True
    p = bot_settings.get("sf_perms", {}).get(str(uid))
    if not p: return False
    if p.get("level") == "full": return True
    return action in p.get("allow", [])

def sf_log_add(uid, action, detail):
    lg = bot_settings.setdefault("sf_log", [])
    lg.append({"t": time.time(), "a": uid, "act": action, "d": str(detail)[:160]})
    if len(lg) > 500: del lg[:len(lg) - 500]
    try: save_db()
    except Exception: pass

# ---------------- data helpers ----------------
def _sf_canon_service(sid):
    sid = re.sub(r"[_\s]+", " ", str(sid or "")).strip().replace(" ", "-") if "_" in str(sid) else str(sid or "").strip()
    known = set(b["service"] for b in number_batches.values())
    for t in ("stex", "voltx", "zenex"): known |= set(bot_settings.get(f"{t}_services", {}).keys())
    for k in known:
        if str(k).lower() == sid.lower(): return k
    return sid.upper()

def _sf_country_key(iso, svc):
    name = None
    for _c, fd in bot_settings.get("premium_flags", {}).items():
        if fd.get("iso") == iso and fd.get("name"): name = fd["name"]; break
    name = re.sub(r"[_\s]+", " ", str(name or ISO_COUNTRY_NAMES.get(iso, iso))).strip().upper()
    cands = set()
    for t in ("stex", "voltx", "zenex"): cands |= set(bot_settings.get(f"{t}_services", {}).get(svc, {}).keys())
    cands |= set(b["country"] for b in number_batches.values() if b["service"] == svc)
    for k in cands:
        if str(k).strip().upper() in (name, iso): return k
    return name

def _sf_ts(v, default):
    try: return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except Exception: return default

def _sf_rate(svc, country=None, num=None):
    """OTP rate: (service+country) → service → legacy override → default."""
    svc_u = str(svc or "").upper()
    ck = country
    if not ck and num:
        try:
            _c, iso = get_flag_and_code(num)
            if iso and iso != "XX": ck = _sf_country_key(iso, svc)
        except Exception: ck = None
    if ck:
        r = bot_settings.get("sf_crates", {}).get(svc_u, {}).get(str(ck).upper())
        if r is not None: return float(r)
    r = bot_settings.get("sf_rates", {}).get(svc_u)
    if r is not None: return float(r)
    o = bot_settings.get("service_reward_override", {}).get(svc_u)
    if o is not None: return float(o)
    return float(bot_settings.get("sf_otp_reward", bot_settings.get("otp_reward", 0.1)))

def _sf_alias(name):
    return bot_settings.get("sf_alias", {}).get(name, name)

def sf_sync(pid):
    """Pull services/ranges from /liveaccess into this panel only."""
    pn = _sf_panels().get(pid)
    if not pn or not pn.get("enabled"): return False, "panel off"
    st, js = _sf_req(pn, "GET", "/liveaccess")
    if st != 200: return False, f"HTTP {st}"
    data = (js or {}).get("data", {}) or {}
    now = time.time()
    with _sf_lock:
        rng = pn.setdefault("rng", {})
        for _sv in list(rng.keys()):   # migrate old 2-letter ISO keys
            for _k in [k for k in rng[_sv] if len(k) == 2 and k.isupper()]: rng[_sv].pop(_k, None)
        deleted = set(pn.get("deleted", []))
        for s in data.get("services", []) or []:
            raw = str(s.get("sid", "")).strip()
            if not raw or raw in deleted: continue
            svc = _sf_alias(_sf_canon_service(raw))
            hits = int(s.get("hit_count", 0) or 0)
            per = max(1, len(s.get("ranges", []) or [1]))
            for r in s.get("ranges", []) or []:
                pre = re.sub(r"\D", "", str(r))
                if len(pre) < 3: continue
                _c, iso = get_flag_and_code(pre)
                if not iso or iso == "XX": continue
                ck = _sf_country_key(iso, svc)
                if f"{svc}|{ck}".upper() in {str(x).upper() for x in pn.get("deleted_c", [])}: continue
                e = rng.setdefault(svc, {}).setdefault(ck, {}).setdefault(pre, {})
                e["t"] = now; e["hits"] = max(hits // per, 1); e["raw"] = raw
        for svc in list(rng.keys()):
            for iso in list(rng[svc].keys()):
                for pre in list(rng[svc][iso].keys()):
                    if now - rng[svc][iso][pre].get("t", 0) > SF_RANGE_TTL: del rng[svc][iso][pre]
                if not rng[svc][iso]: del rng[svc][iso]
            if not rng[svc]: del rng[svc]
        pn["last_sync"] = now
    save_db()
    return True, "ok"

def sf_services_map():
    """{SERVICE: {ISO: [prefix,...]}} for enabled panels only (hot ranges first). Users never see ranges."""
    out = {}
    for pid, pn in list(_sf_panels().items()):
        if not pn.get("enabled"): continue
        for svc, cs in pn.get("rng", {}).items():
            for iso, rs in cs.items():
                for pre, e in rs.items():
                    out.setdefault(svc, {}).setdefault(iso, []).append((e.get("hits", 0), pid, pre))
    return {s: {c: [(p, r) for _h, p, r in sorted(v, reverse=True)] for c, v in cs.items()} for s, cs in out.items()}

def sf_has(service, country):
    return bool(sf_services_map().get(service, {}).get(country))

def _sf_baseline(pn, nid):
    """Mark every SMS the number already has as OLD so only brand-new OTPs are delivered."""
    try:
        if pn.get("type") == "iprn":
            st, js = _sf_req(pn, "GET", "/success-otp", timeout=10)
            for it in (((js or {}).get("data") or {}).get("otps") or []):
                processed_otps.add(f"IP_{it.get('otp_id')}")
        else:
            st, js = _sf_req(pn, "POST", "/numbers/batch-otps", {"ids": [nid]}, timeout=10)
            for it in ((js or {}).get("data") or {}).get(nid, []) or []:
                processed_otps.add(f"SF_{nid}_{it.get('id') or it.get('code')}")
    except Exception as e:
        print(f"SF baseline err: {e}", flush=True)

def sf_allocate(chat_id, service, country, count=1):
    cands = list(sf_services_map().get(service, {}).get(country, []))
    nums = []
    tries = 0
    for pid, pre in cands:
        if len(nums) >= count or tries >= 8: break
        pn = _sf_panels().get(pid)
        if not pn: continue
        tries += 1
        num = nid = None; at = time.time()
        if pn.get("type") == "iprn":
            st, js = _sf_req(pn, "POST", "/getnum", {"rid": pre}, timeout=15)
            d = (js or {}).get("data") if isinstance(js, dict) else None
            if st == 200 and isinstance(d, dict) and (d.get("full_number") or d.get("number")):
                num = re.sub(r"\D", "", str(d.get("full_number") or d.get("number"))); nid = num
        else:
            st, js = _sf_req(pn, "POST", "/numbers/allocate", {"prefix": pre}, timeout=15)
            if st in (200, 201) and isinstance(js, dict) and js.get("msisdn") and js.get("id"):
                num = re.sub(r"\D", "", str(js["msisdn"])); nid = js["id"]; at = _sf_ts(js.get("allocatedAt"), time.time()) - 2
        if not num: continue
        _sf_baseline(pn, nid)
        with _sf_lock:
            bot_settings.setdefault("sf_assigned", {})[num] = {"chat": chat_id, "nid": nid, "panel": pid, "svc": service, "t": time.time(), "at": at}
        number_service_map[_clean_n(num)] = service
        nums.append(num)
        try: record_number_taken(chat_id, num)
        except Exception: pass
    if nums:
        global total_assigned_stats
        total_assigned_stats += len(nums)
        save_db()
    return nums

def sf_serve(call, chat_id, msg_id, service, country, data):
    edit_message(chat_id, msg_id, render_body_text("⌛ <i>Processing... Finding Number...</i>"))
    nums = sf_allocate(chat_id, service, country, max(1, int(get_per_user_count(service, country) or 1)))
    if not nums:
        answer_callback(call["id"], "❌ Number out of stock!", show_alert=True)
        if data.startswith("c_n_"): delete_message(chat_id, msg_id)
        else: edit_message(chat_id, msg_id, render_body_text("❌ Number out of stock!"))
        return
    txt, kb = build_number_screen(chat_id, service, nums, "sf", f"c_n_{service}_{country}", "get_number", prefix_info=(service, country))
    edit_message(chat_id, msg_id, txt, reply_markup=kb)
    user_active_sessions[chat_id] = {"msg_id": msg_id, "nums": nums}

# ---------------- OTP listener ----------------
def _sf_deliver(num, otp_item, ent, pn):
    global recent_traffic
    msg_text = str(otp_item.get("rawMessage") or otp_item.get("code") or "")
    otp = str(otp_item.get("code") or "") or extract_otp_code(msg_text) or "CODE"
    detected = detect_service(msg_text) or otp_item.get("service") or ent.get("svc") or "Service"
    char, iso = get_flag_and_code(num)
    app_full_name, prem_app_html = get_service_info_html(detected, msg_text, hide_unknown=True)
    now_t = time.time()
    recent_traffic = [t for t in recent_traffic if now_t - t.get("time", 0) <= 3600]
    recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num, "time": now_t, "bot": True,
                           "real_range": num[:7], "source": "sf"})
    save_local_db()
    display_num = f"+{num}"
    masked = mask_number(display_num)
    lang = detect_language(msg_text)
    prefix = num[:7]
    display_msg = render_body_text(
        f"➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n✨ <b>OTP Received!</b>\n"
        f"{get_flag_info_html(display_num)} {iso} | {prem_app_html} {masked} {lang_full_name(lang)}\n"
        f"📩 Prefix: <code>{prefix}</code>\n➖➖➖➖➖➖➖➖➖➖➖➖➖➖")
    owner_id = ent["chat"]
    for fw in bot_settings.get("fw_groups", []):
        kb = []
        temp_row = [{"text": "📋 Copy OTP", "icon_custom_emoji_id": "5353022963132174959", "copy_text": {"text": otp}, "style": "success"}]
        for btn in fw.get("buttons", []):
            b_obj = {"text": btn["text"], "url": btn["url"], "style": "primary"}
            if "icon_custom_emoji_id" in btn: b_obj["icon_custom_emoji_id"] = btn["icon_custom_emoji_id"]
            temp_row.append(b_obj)
            if len(temp_row) == 2: kb.append(temp_row); temp_row = []
        if temp_row: kb.append(temp_row)
        kb.append([{"text": "MAIN CHANNEL", "url": MAIN_CHANNEL_LINK, "icon_custom_emoji_id": "5352877703043258544", "style": "primary"},
                   {"text": "NUMBER BOT", "url": BOT_LINK, "icon_custom_emoji_id": "5789428375261023681", "style": "danger"}])
        try: send_group_post(fw, display_msg, kb, locals())
        except Exception: pass
    svc = ent.get("svc")
    reward = get_service_reward("sf", num, svc)
    if reward > 0: update_balance(owner_id, reward)
    inbox_msg = build_otp_card(app_full_name, prem_app_html, iso, display_num, reward, owner_id, otp=otp)
    inbox_kb = build_otp_button_kb(otp, msg_text, reward=reward, prem_app_html=prem_app_html)
    send_otp_inbox(owner_id, inbox_msg, inbox_kb)
    send_otp_details_log(owner_id, app_full_name, iso, display_num, otp, panel_username=pn.get("name", "ScarFace"), reward=reward)
    increment_total_otps(owner_id)
    record_otp_received(owner_id, reward, display_num)
    st = bot_settings.setdefault("sf_stats", {})
    k = str(svc or "").upper()
    st[k] = st.get(k, 0) + 1

_sf_seen_hits = set()
def _sf_iprn_traffic(pn):
    """IPRN /console live feed → LIVE TRAFFIC entries."""
    global recent_traffic
    if not bot_settings.get("live_traffic_on", True): return
    st, js = _sf_req(pn, "GET", "/console")
    if st != 200: return
    now_t = time.time(); added = 0
    for h in reversed(((js or {}).get("data") or {}).get("hits") or []):
        num = re.sub(r"\D", "", str(h.get("number", "")))
        key = f"{num}_{h.get('time')}"
        if not num or key in _sf_seen_hits: continue
        _sf_seen_hits.add(key)
        char, iso = get_flag_and_code(num)
        if not iso or iso == "XX": continue
        svc = h.get("service_name") or h.get("sender") or "Service"
        app_full_name, _p = get_service_info_html(svc, str(h.get("message", "")), hide_unknown=True)
        recent_traffic.append({"service": app_full_name, "iso": iso, "flag": char, "number": num, "time": now_t, "bot": False,
                               "real_range": str(h.get("range", "")).replace("X", "") or num[:7], "source": "sf"})
        added += 1
    if len(_sf_seen_hits) > 5000: _sf_seen_hits.clear()
    if added:
        recent_traffic = [t for t in recent_traffic if now_t - t.get("time", 0) <= 3600]
        save_local_db()

def sf_sms_listener():
    last_sync = {}
    last_tr = {}
    while True:
        try:
            now = time.time()
            asg = bot_settings.setdefault("sf_assigned", {})
            for n in [n for n, e in list(asg.items()) if now - e.get("t", 0) > SF_HOLD_SECS + 60]:
                asg.pop(n, None)
            for pid, pn in list(_sf_panels().items()):
                if pn.get("enabled") and now - last_sync.get(pid, 0) > 60:
                    last_sync[pid] = now
                    try: sf_sync(pid)
                    except Exception as e: print(f"SF sync err: {e}", flush=True)
                if pn.get("type") == "iprn":
                    if pn.get("enabled") and now - last_tr.get(pid, 0) > 15:
                        last_tr[pid] = now
                        try: _sf_iprn_traffic(pn)
                        except Exception as e: print(f"IPRN traffic err: {e}", flush=True)
                    if not any(e.get("panel") == pid for e in asg.values()): continue
                    st, js = _sf_req(pn, "GET", "/success-otp")
                    if st != 200: continue
                    for it in (((js or {}).get("data") or {}).get("otps") or []):
                        n = re.sub(r"\D", "", str(it.get("number", ""))); ent = asg.get(n)
                        if not ent or ent.get("panel") != pid: continue
                        uid = f"IP_{it.get('otp_id')}"
                        if uid in processed_otps: continue
                        processed_otps.add(uid)
                        try: _sf_deliver(n, {"code": it.get("code"), "rawMessage": it.get("message"), "service": it.get("service_name") or it.get("sender")}, ent, pn)
                        except Exception as e: print(f"IPRN deliver err: {e}", flush=True)
                    save_local_db()
                    continue
                mine = {e["nid"]: (n, e) for n, e in list(asg.items()) if e.get("panel") == pid}
                if not mine: continue
                st, js = _sf_req(pn, "POST", "/numbers/batch-otps", {"ids": list(mine.keys())})
                if st != 200: continue
                for nid, items in ((js or {}).get("data") or {}).items():
                    if nid not in mine or not isinstance(items, list): continue
                    n, ent = mine[nid]
                    for it in items:
                        uid = f"SF_{nid}_{it.get('id') or it.get('code')}"
                        if uid in processed_otps: continue
                        processed_otps.add(uid)
                        if _sf_ts(it.get("receivedAt"), time.time()) < ent.get("at", 0): continue   # old SMS from before this allocation
                        try: _sf_deliver(n, it, ent, pn)
                        except Exception as e: print(f"SF deliver err: {e}", flush=True)
                save_local_db()
        except Exception as e:
            print(f"SF listener err: {e}", flush=True)
        time.sleep(4)

# ---------------- actions (permission-gated) ----------------
def sf_exec(actor, action, p):
    pans = _sf_panels()
    if action == "toggle":
        pn = pans.get(p["pid"])
        if not pn: return "Panel not found"
        pn["enabled"] = not pn.get("enabled")
        if pn["enabled"]:
            pn["deleted"] = []
            sf_sync(p["pid"])
        else:
            pn["rng"] = {}      # only THIS panel's services/ranges removed
        sf_log_add(actor, action, f"{pn['name']} → {'ON' if pn['enabled'] else 'OFF'}")
        return f"{pn['name']} is now {'ON' if pn['enabled'] else 'OFF'}"
    if action == "traffic":
        global recent_traffic
        on = not bot_settings.get("live_traffic_on", True)
        bot_settings["live_traffic_on"] = on
        if not on:
            recent_traffic = [t for t in recent_traffic if not (t.get("source") == "sf" and t.get("bot") is False)]
            save_local_db()
        sf_log_add(actor, action, f"Live Traffic → {'ON' if on else 'OFF'}")
        return f"Live Traffic is now {'ON' if on else 'OFF'}"
    if action == "sync":
        ok, m = sf_sync(p["pid"]); sf_log_add(actor, action, f"{pans.get(p['pid'],{}).get('name')} sync: {m}")
        return f"Sync: {m}"
    if action == "key":
        mode = p["mode"]
        if mode == "add":
            pid = f"p{int(time.time())}"
            _t = p.get("type", "sf"); _lbl = "IPRN Route" if _t == "iprn" else "ScarFace"
            pans[pid] = {"name": p.get("name") or f"{_lbl} {len(pans)+1}", "key": p["key"], "enabled": False, "rng": {}, "deleted": [], "type": _t}
            if _t == "iprn": pans[pid]["base"] = p.get("base") or ""
            sf_log_add(actor, action, f"Added key {_sf_mask(p['key'])} ({pans[pid]['name']})")
            return f"Panel added (OFF). Turn it ON to sync."
        pn = pans.get(p["pid"])
        if not pn: return "Panel not found"
        if mode == "replace":
            pn["key"] = p["key"]
            if p.get("base"): pn["base"] = p["base"]
            sf_log_add(actor, action, f"Replaced key of {pn['name']} → {_sf_mask(p['key'])}")
            return "Key replaced"
        if mode == "delete":
            pans.pop(p["pid"], None)
            for n in [n for n, e in bot_settings.get("sf_assigned", {}).items() if e.get("panel") == p["pid"]]:
                bot_settings["sf_assigned"].pop(n, None)
            sf_log_add(actor, action, f"Deleted panel {pn['name']}")
            return "Panel + key + its services deleted"
    if action == "svc_del" and p.get("all_iprn"):
        svc, cnt = p["svc"], p.get("country")
        for pn in pans.values():
            if pn.get("type") != "iprn": continue
            cs = pn.get("rng", {}).get(svc)
            if not cs: continue
            if cnt:
                cs.pop(cnt, None)
                pn.setdefault("deleted_c", []).append(f"{svc}|{cnt}")
                if not cs: pn["rng"].pop(svc, None)
            else:
                raws = {e.get("raw") for c2 in cs.values() for e in c2.values()}
                pn["rng"].pop(svc, None); pn.setdefault("deleted", []).extend([x for x in raws if x])
        if cnt: bot_settings.get("sf_crates", {}).get(svc.upper(), {}).pop(str(cnt).upper(), None)
        else:
            bot_settings.get("sf_crates", {}).pop(svc.upper(), None); bot_settings.get("sf_rates", {}).pop(svc.upper(), None)
        sf_log_add(actor, action, f"IPRN delete {svc}{' / ' + cnt if cnt else ''}")
        return f"{svc}{' / ' + cnt if cnt else ''} deleted"
    if action == "svc_del":
        pn = pans.get(p["pid"])
        if not pn: return "Panel not found"
        if p["svc"] == "*":
            n_all = len(pn.get("rng", {})); raws_all = {e.get("raw") for cs in pn.get("rng", {}).values() for rs in cs.values() for e in rs.values()}
            pn["rng"] = {}; pn.setdefault("deleted", []).extend([x for x in raws_all if x])
            sf_log_add(actor, action, f"Deleted ALL services ({n_all}) of {pn['name']}")
            return f"All {n_all} services deleted"
        raws = {e.get("raw") for cs in pn.get("rng", {}).get(p["svc"], {}).values() for e in cs.values()}
        pn.get("rng", {}).pop(p["svc"], None)
        pn.setdefault("deleted", []).extend([x for x in raws if x])
        bot_settings.get("sf_rates", {}).pop(p["svc"].upper(), None)
        bot_settings.get("sf_stats", {}).pop(p["svc"].upper(), None)
        sf_log_add(actor, action, f"Deleted service {p['svc']} ({pn['name']})")
        return f"Service {p['svc']} deleted"
    if action == "rate" and p["svc"] == "*":
        bot_settings["sf_otp_reward"] = float(p["rate"]); sf_log_add(actor, action, f"Default rate = {p['rate']}")
        return f"Default rate = {p['rate']}"
    if action == "rate" and p.get("country"):
        bot_settings.setdefault("sf_crates", {}).setdefault(p["svc"].upper(), {})[str(p["country"]).upper()] = float(p["rate"])
        sf_log_add(actor, action, f"Rate {p['svc']}/{p['country']} = {p['rate']}")
        return f"{p['svc']} / {p['country']} rate = {p['rate']}"
    if action == "rate":
        bot_settings.setdefault("sf_rates", {})[p["svc"].upper()] = float(p["rate"])
        sf_log_add(actor, action, f"Rate {p['svc']} = {p['rate']}")
        return f"{p['svc']} rate = {p['rate']}"
    if action == "rename":
        old, new = p["svc"], p["new"]
        bot_settings.setdefault("sf_alias", {})[old] = new
        for pn in pans.values():
            if old in pn.get("rng", {}): pn["rng"][new] = pn["rng"].pop(old)
        r = bot_settings.get("sf_rates", {})
        if old.upper() in r: r[new.upper()] = r.pop(old.upper())
        s = bot_settings.get("sf_stats", {})
        if old.upper() in s: s[new.upper()] = s.pop(old.upper())
        sf_log_add(actor, action, f"Renamed {old} → {new}")
        return f"Renamed to {new}"
    return "Unknown action"

def sf_do(uid, chat_id, action, p, desc):
    """Run now if allowed, else send Approve/Reject request to Owner."""
    if sf_can(uid, action):
        res = sf_exec(uid, action, p)
        send_message(chat_id, render_body_text(f"✅ {html.escape(res)}"), reply_markup=sf_menu_kb(uid, _sf_panels().get(p.get("pid"), {}).get("type") or p.get("type", "sf")))
        return
    _sf_seq[0] += 1; rid = _sf_seq[0]
    sf_pending[rid] = {"admin": uid, "chat": chat_id, "action": action, "p": p, "desc": desc, "t": time.time()}
    send_message(OWNER_ID, render_body_text(
        f"🔔 <b>SCARFACE APPROVAL #{rid}</b>\n➖➖➖➖➖➖➖➖\n👤 Admin: {_sf_name_of(uid)}\n🛠 {html.escape(SF_ACTIONS.get(action, action))}\n📝 {html.escape(desc)}"),
        reply_markup={"inline_keyboard": [[{"text": "Approve", "callback_data": f"sfa_ok_{rid}", "style": "success"},
                                           {"text": "Reject", "callback_data": f"sfa_no_{rid}", "style": "danger"}]]})
    send_message(chat_id, render_body_text(f"⏳ <b>Permission needed</b> — request #{rid} sent to Owner."))

# ---------------- UI ----------------
def sf_menu_kb(uid, ptype="sf"):
    kb = []
    ip = ptype == "iprn"
    for pid, pn in _sf_panels().items():
        if (pn.get("type") == "iprn") != ip: continue
        kb.append([{"text": f"{pn['name']}: {'ON' if pn.get('enabled') else 'OFF'} ({_sf_mask(pn['key'])})", "callback_data": f"sfp_p_{pid}", "style": "success" if pn.get("enabled") else "danger"}])
    if ip:
        kb.append([{"text": "Add API Key", "callback_data": "sfp_addt_ip", "style": "success"}])
        kb.append([{"text": "Manage Services", "callback_data": "ipx_sv", "style": "primary"}])
        lt = bot_settings.get("live_traffic_on", True)
        kb.append([{"text": f"Live Traffic: {'ON' if lt else 'OFF'}", "callback_data": "sfp_lt", "style": "success" if lt else "danger"}])
    else:
        kb.append([{"text": "Default Rate", "callback_data": "sfp_dr", "style": "success"}])
        kb.append([{"text": "Add API Key", "callback_data": "sfp_addt_sf", "style": "primary"}, {"text": "Traffic Monitor", "callback_data": "sfp_tr", "style": "success"}])
    kb.append([{"text": "Back", "callback_data": "sfp_back", "style": "danger"}])
    return {"inline_keyboard": kb}

def _ipx_map():
    m = {}
    for pn in _sf_panels().values():
        if pn.get("type") != "iprn": continue
        for svc, cs in pn.get("rng", {}).items():
            for c, rs in cs.items(): m.setdefault(svc, {}).setdefault(c, set()).update(rs.keys())
    return m

def _sf_show(chat_id, msg_id, text, kb):
    r = edit_message(chat_id, msg_id, render_body_text(text), reply_markup=kb)
    return r

def _sf_svc_list(pid):
    return sorted(_sf_panels().get(pid, {}).get("rng", {}).keys())

def sf_traffic_text():
    now = time.time(); lines = ["📊 <b>ScarFace Traffic</b>"]
    st = bot_settings.get("sf_stats", {}); rates = bot_settings.get("sf_rates", {})
    for pid, pn in _sf_panels().items():
        lines.append(f"\n<b>{html.escape(pn['name'])}</b> [{'ON' if pn.get('enabled') else 'OFF'}]")
        for svc, cs in sorted(pn.get("rng", {}).items()):
            rate = rates.get(svc.upper(), bot_settings.get("sf_otp_reward", bot_settings.get("otp_reward", 0.1)))
            lines.append(f"• <b>{html.escape(svc)}</b> | OTP: {st.get(svc.upper(), 0)} | Rate: {rate}")
            for iso, rs in cs.items():
                live = sum(1 for e in rs.values() if now - e.get("t", 0) <= SF_LIVE_SECS)
                hits = sum(e.get("hits", 0) for e in rs.values())
                lines.append(f"   {iso}: ranges {len(rs)} | hits {hits} | {'🟢 Available' if live else '🔴 Stale'}")
    t = "\n".join(lines)
    return t[:3800] if len(t) > 3800 else t

def sf_handle_callback(call):
    chat_id = call["message"]["chat"]["id"]; msg_id = call["message"]["message_id"]
    uid = call.get("from", {}).get("id"); data = call.get("data", "")
    if not is_admin(uid):
        answer_callback(call["id"], "🚫 Admin only", show_alert=True); return
    # --- owner decision ---
    if data.startswith("sfa_"):
        if uid != OWNER_ID: answer_callback(call["id"], "🚫 Only the Owner!", show_alert=True); return
        _, act, rid_s = data.split("_"); req = sf_pending.pop(int(rid_s), None)
        if not req: answer_callback(call["id"], "Already handled", show_alert=True); return
        if act == "ok":
            if req["action"] == "view":
                sf_view_pass[req["admin"]] = time.time() + 900
                sf_log_add(req["admin"], "view", "Owner approved panel access (15 min)")
                send_message(req["chat"], render_body_text("✅ Owner approved. Panel unlocked for 15 minutes."), reply_markup=sf_menu_kb(req["admin"]))
            else:
                res = sf_exec(req["admin"], req["action"], req["p"])
                send_message(req["chat"], render_body_text(f"✅ Approved: {html.escape(res)}"), reply_markup=sf_menu_kb(req["admin"]))
            edit_message(chat_id, msg_id, render_body_text(f"✅ #{rid_s} Approved"))
        else:
            send_message(req["chat"], render_body_text("❌ Owner rejected your request."))
            sf_log_add(req["admin"], req["action"], "Request rejected by Owner")
            edit_message(chat_id, msg_id, render_body_text(f"❌ #{rid_s} Rejected"))
        answer_callback(call["id"]); return
    # --- view gate ---
    if not sf_can(uid, "view"):
        answer_callback(call["id"], "Permission needed — request sent to Owner", show_alert=True)
        sf_do(uid, chat_id, "view", {}, "Wants to open ScarFace Panel Management")
        return
    answer_callback(call["id"])
    pans = _sf_panels()
    if data.startswith("ipx_"):
        m = _ipx_map(); svs = sorted(m)
        back_kb = [[{"text": "Back", "callback_data": "sfp_ip", "style": "danger"}]]
        if data == "ipx_sv":
            kb = [[{"text": f"{s_} ({len(m[s_])})", "callback_data": f"ipx_s_{i}", "style": "primary"}] for i, s_ in enumerate(svs[:80])] + back_kb
            _sf_show(chat_id, msg_id, f"📦 <b>IPRN Services</b> ({len(svs)}) — tap a service", {"inline_keyboard": kb}); return
        parts = data.split("_"); kind = parts[1]; i = int(parts[2]) if len(parts) > 2 else 0
        if i >= len(svs): _sf_show(chat_id, msg_id, "Updated — reopen Manage Services", {"inline_keyboard": back_kb}); return
        svc = svs[i]; cs = sorted(m[svc])
        if kind == "s":
            kb = []
            for j, c in enumerate(cs):
                r = bot_settings.get("sf_crates", {}).get(svc.upper(), {}).get(c.upper())
                kb.append([{"text": f"{c} ({len(m[svc][c])} ranges) — {r if r is not None else _sf_rate(svc, c)}", "callback_data": f"ipx_c_{i}_{j}", "style": "primary"}])
            kb.append([{"text": "Delete Service", "callback_data": f"ipx_ds_{i}", "style": "danger"}])
            kb.append([{"text": "Back", "callback_data": "ipx_sv", "style": "danger"}])
            _sf_show(chat_id, msg_id, f"📂 <b>{html.escape(svc)}</b>\nCountry list — tap a country to set its OTP rate or delete it.", {"inline_keyboard": kb}); return
        j = int(parts[3]) if len(parts) > 3 else 0
        if kind in ("c", "rt", "dc") and j >= len(cs): return
        cnt = cs[j] if kind in ("c", "rt", "dc") else None
        if kind == "c":
            _sf_show(chat_id, msg_id, f"🌍 <b>{html.escape(svc)} / {html.escape(cnt)}</b>\nRanges: {len(m[svc][cnt])}\n💰 OTP rate: {_sf_rate(svc, cnt)}",
                     {"inline_keyboard": [[{"text": "Set OTP Rate", "callback_data": f"ipx_rt_{i}_{j}", "style": "success"}, {"text": "Delete Country", "callback_data": f"ipx_dc_{i}_{j}", "style": "danger"}],
                                          [{"text": "Back", "callback_data": f"ipx_s_{i}", "style": "danger"}]]}); return
        if kind == "rt":
            user_states[chat_id] = "sf_wait_crt"; temp_data[chat_id] = {"sf": {"svc": svc, "country": cnt}}
            send_message(chat_id, render_body_text(f"✏️ Send the OTP rate for <b>{html.escape(svc)} / {html.escape(cnt)}</b> (e.g. 0.15). /cancel")); return
        if kind == "dc":
            sf_do(uid, chat_id, "svc_del", {"svc": svc, "country": cnt, "all_iprn": True, "type": "iprn"}, f"Delete {svc} / {cnt}"); return
        if kind == "ds":
            sf_do(uid, chat_id, "svc_del", {"svc": svc, "all_iprn": True, "type": "iprn"}, f"Delete service {svc}"); return
        return
    if data == "sfp_ip":
        _sf_show(chat_id, msg_id, "🌐 <b>IPRN Control</b>\nSend your API key — numbers, services & traffic sync automatically.", sf_menu_kb(uid, "iprn"))
    elif data == "sfp_menu":
        _sf_show(chat_id, msg_id, "🔥 <b>ScarFace API Panel</b>\nToggle a panel ON to auto-sync its services.", sf_menu_kb(uid))
    elif data == "sfp_back":
        edit_message(chat_id, msg_id, render_body_text("⚙️ System Settings"), reply_markup=system_settings_keyboard())
    elif data == "sfp_tr":
        _sf_show(chat_id, msg_id, sf_traffic_text(), {"inline_keyboard": [[{"text": "Back", "callback_data": "sfp_menu", "style": "danger"}]]})
    elif data.startswith("sfp_olg"):
        if uid != OWNER_ID: answer_callback(call["id"], "🚫 Owner only", show_alert=True); return
        if data == "sfp_olgs":
            user_states[chat_id] = "sf_wait_olg"; temp_data[chat_id] = {"sf": {}}
            send_message(chat_id, render_body_text("📨 Send the group/channel Chat ID (e.g. <code>-1001234567890</code>) or @username.\nMake the bot an admin there first. /cancel to stop.")); return
        if data == "sfp_olgx":
            bot_settings["otp_log_chat"] = ""; save_db(); sf_log_add(uid, "olg", "OTP log group disabled")
        cur = bot_settings.get("otp_log_chat", OTP_DETAILS_LOG_CHAT)
        _sf_show(chat_id, msg_id, f"📨 <b>OTP Details Log Group</b>\nCurrent: <code>{cur or 'OFF'}</code>\nEvery received OTP's full details are sent here.",
                 {"inline_keyboard": [[{"text": "Set / Change", "callback_data": "sfp_olgs", "style": "success"},
                                       {"text": "Turn OFF", "callback_data": "sfp_olgx", "style": "danger"}],
                                      [{"text": "Back", "callback_data": "system_settings", "style": "danger"}]]})
    elif data == "sfp_ib":
        user_states[chat_id] = "sf_wait_ib"; temp_data[chat_id] = {"sf": {}}
        send_message(chat_id, render_body_text(f"🌐 Send your IPRN <b>Base Path</b> once (from the panel's API page). After this you only need to send API keys.\nNow: <code>{html.escape(_iprn_base())}</code>\n/cancel to stop."))
    elif data == "sfp_lt":
        sf_do(uid, chat_id, "traffic", {"type": "iprn"}, "Toggle Live Traffic ON/OFF")
    elif data == "sfp_dr":
        user_states[chat_id] = "sf_wait_rt"; temp_data[chat_id] = {"sf": {"svc": "*"}}
        send_message(chat_id, render_body_text(f"✏️ Send the default ScarFace OTP rate (now {bot_settings.get('sf_otp_reward', bot_settings.get('otp_reward', 0.1))}). /cancel to stop."))
    elif data == "sfp_add":
        _sf_show(chat_id, msg_id, "➕ <b>Add Panel</b>\nChoose panel type:", {"inline_keyboard": [
            [{"text": "ScarFace", "callback_data": "sfp_addt_sf", "style": "primary"}, {"text": "IPRN Route", "callback_data": "sfp_addt_ip", "style": "success"}],
            [{"text": "Back", "callback_data": "sfp_menu", "style": "danger"}]]})
    elif data in ("sfp_addt_sf", "sfp_addt_ip"):
        _t = "iprn" if data.endswith("ip") else "sf"
        user_states[chat_id] = "sf_wait_key"; temp_data[chat_id] = {"sf": {"mode": "add", "type": _t}}
        send_message(chat_id, render_body_text(("🔑 Send your IPRN <b>API key</b> only. (Advanced: <code>BASE_URL | API_KEY</code>)" if _t == "iprn" else "🔑 Send the new API key (optionally <code>Name | KEY</code>).") + " /cancel to stop.\nYour message is deleted after reading."))
    elif data.startswith("sfp_p_"):
        pid = data[6:]; pn = pans.get(pid)
        if not pn: return
        kb = {"inline_keyboard": [
            [{"text": f"Turn {'OFF' if pn.get('enabled') else 'ON'}", "callback_data": f"sfp_tg_{pid}", "style": "danger" if pn.get("enabled") else "success"},
             {"text": "Sync Now", "callback_data": f"sfp_sy_{pid}", "style": "primary"}],
            [{"text": "Services", "callback_data": f"sfp_sv_{pid}", "style": "success"},
             {"text": "Delete ALL Services", "callback_data": f"sfp_da_{pid}", "style": "danger"}],
            [{"text": "Replace Key", "callback_data": f"sfp_rk_{pid}", "style": "primary"},
             {"text": "Delete Panel", "callback_data": f"sfp_dp_{pid}", "style": "danger"}],
            [{"text": "Back", "callback_data": "sfp_ip" if pn.get("type") == "iprn" else "sfp_menu", "style": "danger"}]]}
        n = sum(len(cs) for cs in pn.get("rng", {}).values())
        _sf_show(chat_id, msg_id, f"🔥 <b>{html.escape(pn['name'])}</b> [{'ON' if pn.get('enabled') else 'OFF'}] • {'IPRN Route' if pn.get('type') == 'iprn' else 'ScarFace'}\n🔑 Key: <code>{_sf_mask(pn['key'])}</code>\n📦 Services: {len(pn.get('rng', {}))} | Countries: {n}", kb)
    elif data.startswith("sfp_tg_"):
        pid = data[7:]; sf_do(uid, chat_id, "toggle", {"pid": pid}, f"Toggle panel {pans.get(pid, {}).get('name')}")
    elif data.startswith("sfp_sy_"):
        pid = data[7:]; sf_do(uid, chat_id, "sync", {"pid": pid}, f"Sync panel {pans.get(pid, {}).get('name')}")
    elif data.startswith("sfp_da_"):
        pid = data[7:]; sf_do(uid, chat_id, "svc_del", {"pid": pid, "svc": "*"}, f"Delete ALL services of {pans.get(pid, {}).get('name')}")
    elif data.startswith("sfp_rk_"):
        pid = data[7:]; user_states[chat_id] = "sf_wait_key"; temp_data[chat_id] = {"sf": {"mode": "replace", "pid": pid, "type": pans.get(pid, {}).get("type", "sf")}}
        send_message(chat_id, render_body_text("🔑 Send the new API key" + (" (or <code>BASE_URL | API_KEY</code>)" if pans.get(pid, {}).get("type") == "iprn" else "") + ". /cancel to stop."))
    elif data.startswith("sfp_dp_"):
        pid = data[7:]; sf_do(uid, chat_id, "key", {"mode": "delete", "pid": pid}, f"Delete panel/key {pans.get(pid, {}).get('name')}")
    elif data.startswith("sfp_sv_"):
        pid = data[7:]; svs = _sf_svc_list(pid)
        kb = [[{"text": s, "callback_data": f"sfp_s_{pid}_{i}", "style": "primary"}] for i, s in enumerate(svs[:60])]
        kb.append([{"text": "Back", "callback_data": f"sfp_p_{pid}", "style": "danger"}])
        _sf_show(chat_id, msg_id, f"📦 <b>Services</b> ({len(svs)})", {"inline_keyboard": kb})
    elif data.startswith("sfp_s_"):
        _, _, pid, i = data.split("_"); svs = _sf_svc_list(pid)
        if int(i) >= len(svs): return
        svc = svs[int(i)]; cs = pans[pid]["rng"][svc]
        rate = bot_settings.get("sf_rates", {}).get(svc.upper(), bot_settings.get("sf_otp_reward", bot_settings.get("otp_reward", 0.1)))
        det = "\n".join(f"• {c}: {len(r)} ranges" for c, r in cs.items())
        kb = {"inline_keyboard": [[{"text": "Rename", "callback_data": f"sfp_rn_{pid}_{i}", "style": "primary"},
                                    {"text": "Rate", "callback_data": f"sfp_rt_{pid}_{i}", "style": "success"}],
                                   [{"text": "Delete", "callback_data": f"sfp_ds_{pid}_{i}", "style": "danger"}],
                                   [{"text": "Back", "callback_data": f"sfp_sv_{pid}", "style": "danger"}]]}
        _sf_show(chat_id, msg_id, f"📦 <b>{html.escape(svc)}</b>\n💰 Rate: {rate}\n📨 OTPs: {bot_settings.get('sf_stats', {}).get(svc.upper(), 0)}\n{det}", kb)
    elif data.startswith(("sfp_rn_", "sfp_rt_", "sfp_ds_")):
        _, kind, pid, i = data.split("_"); svs = _sf_svc_list(pid)
        if int(i) >= len(svs): return
        svc = svs[int(i)]
        if kind == "ds": sf_do(uid, chat_id, "svc_del", {"pid": pid, "svc": svc}, f"Delete service {svc}")
        else:
            user_states[chat_id] = "sf_wait_rn" if kind == "rn" else "sf_wait_rt"; temp_data[chat_id] = {"sf": {"svc": svc}}
            send_message(chat_id, render_body_text(f"✏️ Send the {'new name' if kind == 'rn' else 'OTP rate (number)'} for <b>{html.escape(svc)}</b>. /cancel to stop."))
    # ---- owner-only ----
    elif data in ("sfp_perm", "sfp_log") or data.startswith(("sfp_pa_", "sfp_pt_", "sfp_pl_", "sfp_lg_")):
        if uid != OWNER_ID: answer_callback(call["id"], "🚫 Owner only", show_alert=True); return
        perms = bot_settings.setdefault("sf_perms", {})
        if data == "sfp_perm":
            kb = [[{"text": f"{a} — {perms.get(str(a), {}).get('level', 'limited').upper()}", "callback_data": f"sfp_pa_{a}", "style": "primary"}]
                  for a in bot_settings.get("admins", []) if a != OWNER_ID]
            kb.append([{"text": "Back", "callback_data": "manage_admins", "style": "danger"}])
            _sf_show(chat_id, msg_id, "🛡 <b>ScarFace Admin Permissions</b>", {"inline_keyboard": kb})
        elif data.startswith("sfp_pa_"):
            a = data[7:]; p = perms.setdefault(a, {"level": "limited", "allow": []})
            kb = [[{"text": f"Level: {p['level'].upper()} (tap)", "callback_data": f"sfp_pl_{a}", "style": "success" if p["level"] == "full" else "danger"}]]
            for k, v in SF_ACTIONS.items():
                on = p["level"] == "full" or k in p["allow"]
                kb.append([{"text": f"{'✅' if on else '❌'} {v}", "callback_data": f"sfp_pt_{a}_{k}", "style": "success" if on else "danger"}])
            kb.append([{"text": "Revoke All", "callback_data": f"sfp_pt_{a}_REVOKE", "style": "danger"}, {"text": "History", "callback_data": f"sfp_lg_{a}", "style": "primary"}])
            kb.append([{"text": "Back", "callback_data": "sfp_perm", "style": "danger"}])
            _sf_show(chat_id, msg_id, f"🛡 Admin {a}\nFull = no approval needed. Limited = only ticked actions run; rest need Owner approval.", {"inline_keyboard": kb})
        elif data.startswith("sfp_pl_"):
            a = data[7:]; p = perms.setdefault(a, {"level": "limited", "allow": []})
            p["level"] = "limited" if p["level"] == "full" else "full"; save_db()
            sf_log_add(uid, "perm", f"Admin {a} level → {p['level']}")
            call["data"] = f"sfp_pa_{a}"; sf_handle_callback(call)
        elif data.startswith("sfp_pt_"):
            _, _, a, k = data.split("_", 3); p = perms.setdefault(a, {"level": "limited", "allow": []})
            if k == "REVOKE": p["level"] = "limited"; p["allow"] = []; sf_view_pass.pop(int(a), None)
            else:
                if p["level"] == "full": p["level"] = "limited"; p["allow"] = [x for x in SF_ACTIONS if x != k]
                elif k in p["allow"]: p["allow"].remove(k)
                else: p["allow"].append(k)
            save_db(); sf_log_add(uid, "perm", f"Admin {a} perms: {p['level']} {p['allow']}")
            call["data"] = f"sfp_pa_{a}"; sf_handle_callback(call)
        else:  # logs
            a = data[7:] if data.startswith("sfp_lg_") else None
            rows = [r for r in bot_settings.get("sf_log", []) if a is None or str(r["a"]) == a][-25:]
            t = "\n".join(f"{datetime.fromtimestamp(r['t']).strftime('%m-%d %H:%M')} | <code>{r['a']}</code> | {html.escape(r['act'])}: {html.escape(r['d'])}" for r in reversed(rows)) or "No activity yet."
            _sf_show(chat_id, msg_id, "📜 <b>Activity Log</b>\n" + t[:3600], {"inline_keyboard": [[{"text": "Back", "callback_data": "manage_admins", "style": "danger"}]]})

def sf_handle_message(msg):
    """Returns True if message consumed by a ScarFace input state."""
    chat_id = msg["chat"]["id"]; st = user_states.get(chat_id)
    if not st or not str(st).startswith("sf_wait_"): return False
    uid = msg.get("from", {}).get("id")
    if not is_admin(uid): return False
    txt = (msg.get("text") or "").strip()
    if txt.startswith("/"):
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        send_message(chat_id, render_body_text("Cancelled."), reply_markup=sf_menu_kb(uid)); return True
    ctx = (temp_data.get(chat_id) or {}).get("sf", {})
    user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
    if st == "sf_wait_ib":
        if not txt.startswith("http"):
            send_message(chat_id, render_body_text("❌ Must start with https://")); return True
        bot_settings["iprn_base"] = txt.rstrip("/"); save_db(); sf_log_add(uid, "iprn", "Base URL changed")
        send_message(chat_id, render_body_text("✅ Base URL saved. Now just add your API key."), reply_markup=sf_menu_kb(uid, "iprn")); return True
    if st == "sf_wait_crt":
        try: r = float(txt)
        except Exception:
            send_message(chat_id, render_body_text("❌ Send a number (e.g. 0.15).")); return True
        sf_do(uid, chat_id, "rate", {"svc": ctx["svc"], "country": ctx["country"], "rate": r, "type": "iprn"}, f"Rate {ctx['svc']}/{ctx['country']} = {r}"); return True
    if st == "sf_wait_pr":
        try: r = float(txt)
        except Exception:
            send_message(chat_id, render_body_text("❌ Send a number (e.g. 0.15).")); return True
        bot_settings.setdefault("panel_rates", {}).setdefault(ctx["tag"], {})[ctx["srv"].upper()] = r
        save_db(); sf_log_add(uid, "rate", f"{ctx['tag']} {ctx['srv']} rate = {r}")
        send_message(chat_id, render_body_text(f"✅ {html.escape(ctx['srv'])} OTP rate = {r}"), reply_markup={"inline_keyboard": [[B("Back", ctx["back"], "primary")]]}); return True
    if st == "sf_wait_olg":
        if uid != OWNER_ID: return True
        cid = txt.strip()
        if re.fullmatch(r"-?\d+", cid): cid = int(cid)
        r = send_message(cid, render_body_text("✅ OTP log group connected."))
        if not (isinstance(r, dict) and r.get("ok")):
            send_message(chat_id, render_body_text("❌ Could not send there. Add the bot as admin in that group/channel and check the Chat ID.")); return True
        bot_settings["otp_log_chat"] = str(cid); save_db(); sf_log_add(uid, "olg", f"OTP log group → {cid}")
        send_message(chat_id, render_body_text(f"✅ OTP details will now go to <code>{cid}</code>."), reply_markup=system_settings_keyboard()); return True
    if st == "sf_wait_key":
        try: delete_message(chat_id, msg["message_id"])
        except Exception: pass
        name = None; key = txt; base = None
        parts = [x.strip() for x in txt.split("|")]
        if ctx.get("type") == "iprn":
            if len(parts) == 3: name, base, key = parts
            elif len(parts) == 2: base, key = parts
            else:
                key = parts[0]
            tmp = {"type": "iprn", "key": key, "base": base or (_sf_panels().get(ctx.get("pid"), {}).get("base") or _iprn_base())}
            code, _js = _sf_req(tmp, "GET", "/liveaccess")
        else:
            if len(parts) == 2: name, key = parts
            code, _js = _sf_req(key, "GET", "/wallet/balance")
        if code in (401, 403) or code == 0 or (ctx.get("type") == "iprn" and not tmp["base"].startswith("http")):
            _why = (str((_js or {}).get("error", ""))[:160] if isinstance(_js, dict) else "") or str(_js)[:160]
            _hint = {0: "Cannot reach the panel (check Base URL / internet / host firewall)", 401: "Invalid API key", 403: "Account suspended or key blocked", 404: "Base URL is wrong (endpoint not found)"}.get(code, "Check key and Base URL")
            send_message(chat_id, render_body_text(f"❌ HTTP {code} — {html.escape(_hint)}\n<code>{html.escape(_why)}</code>\nTry: <code>BASE_URL | API_KEY</code> using the Base Path from your IPRN panel's API page.")); return True
        p = {"mode": ctx.get("mode"), "key": key, "name": name, "type": ctx.get("type", "sf"), "base": base}
        if ctx.get("pid"): p["pid"] = ctx["pid"]
        sf_do(uid, chat_id, "key", p, f"{ctx.get('mode')} API key {_sf_mask(key)}")
    elif st == "sf_wait_rn":
        new = re.sub(r"[_]+", "-", txt.upper())[:30]
        if not new: return True
        sf_do(uid, chat_id, "rename", {"svc": ctx["svc"], "new": new}, f"Rename {ctx['svc']} → {new}")
    elif st == "sf_wait_rt":
        try: r = float(txt)
        except Exception:
            send_message(chat_id, render_body_text("❌ Send a number.")); return True
        sf_do(uid, chat_id, "rate", {"svc": ctx["svc"], "rate": r}, f"Rate {ctx['svc']} = {r}")
    return True


# ==========================================================
# 📦 BULK NUMBER REQUEST SYSTEM (user requests N numbers → admin approves → .txt file; OTPs come to bot)
# ==========================================================
BULK_MAX = 500
BULK_OWNER_TTL = 7 * 24 * 3600

def bulk_enabled():
    return bool(bot_settings.get("bulk_on", True))

def _bulk_stock():
    """{service: {country: fresh_count}} — only untouched numbers (nobody holds them)."""
    out = {}
    for b in number_batches.values():
        c = sum(1 for n in b["numbers"] if n.get("shares", 0) == 0 and not n.get("used_by"))
        if c and not lock_service_locked(b["service"]) and not lock_country_locked(b["country"], b["service"]): out.setdefault(b["service"], {})[b["country"]] = out.get(b["service"], {}).get(b["country"], 0) + c
    return out

def _bulk_owner(clean_num):
    bn = bot_settings.get("bulk_numbers", {})
    e = bn.get(clean_num)
    if e and time.time() - e["t"] <= BULK_OWNER_TTL: return e["uid"]
    return None

def bulk_claim(service, country, qty, uid):
    """Atomically take qty fresh numbers out of stock (exclusive: never given to anyone else)."""
    global total_assigned_stats
    got = []
    with _number_claim_lock:
        for b in number_batches.values():
            if b["service"] != service or b["country"] != country: continue
            keep = []
            for n in b["numbers"]:
                if len(got) < qty and n.get("shares", 0) == 0 and not n.get("used_by"):
                    got.append(n["num"])
                else:
                    keep.append(n)
            b["numbers"] = keep
            if len(got) >= qty: break
        bn = bot_settings.setdefault("bulk_numbers", {})
        now = time.time()
        for k in [k for k, v in bn.items() if now - v["t"] > BULK_OWNER_TTL]: bn.pop(k, None)
        for n in got:
            c = _clean_num_key(n)
            bn[c] = {"uid": uid, "t": now}
            number_service_map[_clean_n(n)] = service
            used_numbers_list.append(n)
        total_assigned_stats += len(got)
        save_db()
    return got

def bulk_handle_message(msg):
    chat_id = msg["chat"]["id"]
    if msg["chat"].get("type", "private") != "private": return False
    text = (msg.get("text") or "").strip()
    st = user_states.get(chat_id)
    if text == "BULK NUMBER" and bulk_enabled():
        user_states.pop(chat_id, None)
        stock = _bulk_stock()
        if not stock:
            send_message(chat_id, render_body_text("❌ No numbers available right now.")); return True
        svs = sorted(stock)
        kb = [[{"text": f"{s} ({sum(stock[s].values())})", "callback_data": f"blk_s_{i}", "style": "primary"}] for i, s in enumerate(svs)]
        send_message(chat_id, render_body_text("📦 <b>BULK NUMBER</b>\nSelect a service:"), reply_markup={"inline_keyboard": kb}); return True
    if st == "wait_blk_qty":
        if text.startswith("/") or text in ("GET NUMBER", "LIVE TRAFFIC", "MY ACCOUNT", "LEADERBOARD", "SUPPORT", "BULK NUMBER"):
            user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
            return False if text != "BULK NUMBER" else bulk_handle_message(msg)
        td = temp_data.get(chat_id, {}).get("blk", {})
        if not text.isdigit() or int(text) < 1:
            send_message(chat_id, render_body_text("❌ Send a valid number (e.g. 50).")); return True
        qty = min(int(text), BULK_MAX)
        service, country = td.get("service"), td.get("country")
        avail = _bulk_stock().get(service, {}).get(country, 0)
        if avail < 1:
            user_states.pop(chat_id, None); send_message(chat_id, render_body_text("❌ Out of stock.")); return True
        reqs = bot_settings.setdefault("bulk_reqs", {})
        if any(r["uid"] == chat_id and r["status"] == "pending" for r in reqs.values()):
            user_states.pop(chat_id, None); send_message(chat_id, render_body_text("⏳ You already have a pending request.")); return True
        user_states.pop(chat_id, None); temp_data.pop(chat_id, None)
        rid = str(int(time.time() * 1000))[-9:]
        frm = msg.get("from", {})
        reqs[rid] = {"uid": chat_id, "service": service, "country": country, "qty": qty, "status": "pending", "t": time.time(),
                     "name": (frm.get("first_name") or "") + (f" @{frm['username']}" if frm.get("username") else "")}
        if len(reqs) > 300:
            for k in [k for k, v in reqs.items() if v["status"] != "pending"][:100]: reqs.pop(k, None)
        save_db()
        kb = {"inline_keyboard": [[{"text": "Approve", "callback_data": f"blk_ok_{rid}", "style": "success"},
                                   {"text": "Reject", "callback_data": f"blk_no_{rid}", "style": "danger"}]]}
        body = (f"📦 <b>BULK REQUEST #{rid}</b>\n👤 {html.escape(reqs[rid]['name'])} (<code>{chat_id}</code>)\n"
                f"🛠 {html.escape(str(service))} | {html.escape(str(country))}\n🔢 Requested: {qty} | In stock: {avail}")
        for a in set(bot_settings.get("admins", []) + [OWNER_ID]):
            try: send_message(a, render_body_text(body), reply_markup=kb)
            except Exception: pass
        send_message(chat_id, render_body_text(f"⏳ Request for <b>{qty}</b> numbers sent. Wait for admin approval."))
        return True
    return False

def bulk_handle_callback(call):
    chat_id = call["message"]["chat"]["id"]; msg_id = call["message"]["message_id"]
    uid = call.get("from", {}).get("id"); data = call.get("data", "")
    if data == "blk_tg":
        if uid != OWNER_ID: answer_callback(call["id"], "Owner only", show_alert=True); return
        bot_settings["bulk_on"] = not bulk_enabled(); save_db()
        answer_callback(call["id"], f"Bulk Number {'ON' if bulk_enabled() else 'OFF'}")
        edit_message(chat_id, msg_id, render_body_text("⚙️ <b>System Settings</b>"), reply_markup=system_settings_keyboard())
        try: api_call("sendMessage", {"chat_id": chat_id, "text": f"🔄 Menu updated. (Bulk Number: {'ON' if bulk_enabled() else 'OFF'})", "reply_markup": main_menu(chat_id), "disable_notification": True})
        except Exception: pass
        return
    if data.startswith(("blk_ok_", "blk_no_")):
        if not is_admin(uid): answer_callback(call["id"], "Admin only", show_alert=True); return
        rid = data[7:]; r = bot_settings.get("bulk_reqs", {}).get(rid)
        if not r or r["status"] != "pending":
            answer_callback(call["id"], "Already handled", show_alert=True)
            edit_message(chat_id, msg_id, render_body_text(f"ℹ️ #{rid} already handled")); return
        if data.startswith("blk_no_"):
            r["status"] = "rejected"; save_db()
            send_message(r["uid"], render_body_text("❌ Your bulk number request was rejected."))
            edit_message(chat_id, msg_id, render_body_text(f"❌ #{rid} Rejected by <code>{uid}</code>")); answer_callback(call["id"]); return
        r["status"] = "approved"   # lock first so a double click can't allocate twice
        nums = bulk_claim(r["service"], r["country"], r["qty"], r["uid"])
        if not nums:
            r["status"] = "rejected"; save_db()
            send_message(r["uid"], render_body_text("❌ Sorry, numbers ran out. Please try again later."))
            edit_message(chat_id, msg_id, render_body_text(f"❌ #{rid} out of stock")); answer_callback(call["id"], "Out of stock", show_alert=True); return
        r["given"] = len(nums); save_db()
        send_document(r["uid"], f"{r['service']}_{r['country']}_{len(nums)}.txt", "\n".join(n if str(n).startswith("+") else "+" + str(n) for n in nums))
        send_message(r["uid"], render_body_text(f"✅ <b>Approved!</b> {len(nums)} {html.escape(str(r['service']))} numbers sent as file.\n📩 OTPs will arrive here in the bot and the reward is added to your balance automatically."))
        edit_message(chat_id, msg_id, render_body_text(f"✅ #{rid} Approved by <code>{uid}</code> — {len(nums)} numbers sent"))
        answer_callback(call["id"]); return
    # user selection steps
    if not bulk_enabled(): answer_callback(call["id"], "Bulk Number is OFF", show_alert=True); return
    stock = _bulk_stock(); svs = sorted(stock)
    if data.startswith("blk_s_"):
        i = int(data[6:])
        if i >= len(svs): answer_callback(call["id"], "Updated, reopen BULK NUMBER", show_alert=True); return
        cs = sorted(stock[svs[i]])
        kb = [[{"text": f"{c} ({stock[svs[i]][c]})", "callback_data": f"blk_c_{i}_{j}", "style": "success"}] for j, c in enumerate(cs)]
        edit_message(chat_id, msg_id, render_body_text(f"📦 <b>{html.escape(svs[i])}</b>\nSelect a country:"), reply_markup={"inline_keyboard": kb}); answer_callback(call["id"])
    elif data.startswith("blk_c_"):
        _, _, i, j = data.split("_"); i, j = int(i), int(j)
        if i >= len(svs) or j >= len(stock[svs[i]]): answer_callback(call["id"], "Updated, reopen BULK NUMBER", show_alert=True); return
        service = svs[i]; country = sorted(stock[service])[j]
        user_states[chat_id] = "wait_blk_qty"; temp_data[chat_id] = {"blk": {"service": service, "country": country}}
        edit_message(chat_id, msg_id, render_body_text(f"📦 <b>{html.escape(service)} | {html.escape(country)}</b>\nIn stock: {stock[service][country]}\n\n✍️ Send how many numbers you want (max {BULK_MAX}):"))
        answer_callback(call["id"])


# ==========================================================
# 🔒 SERVICE / COUNTRY LOCK SYSTEM (owner locks → users can't take numbers; admins exempt)
# ==========================================================
_lk_rev = {}

def _lk_norm(country):
    """country key / name / iso → one normalized token (ISO if known)."""
    c = re.sub(r"\s+", " ", str(country or "")).strip().upper()
    if not c: return ""
    if not _lk_rev:
        for iso, nm in ISO_COUNTRY_NAMES.items(): _lk_rev[str(nm).upper()] = iso
        for _k, fd in bot_settings.get("premium_flags", {}).items():
            if fd.get("name") and fd.get("iso"): _lk_rev.setdefault(str(fd["name"]).upper(), str(fd["iso"]).upper())
    if c in ISO_COUNTRY_NAMES: return c
    return _lk_rev.get(c, c)

def lock_service_locked(service):
    return str(service or "").upper() in {str(x).upper() for x in bot_settings.get("lock_services", [])}

def lock_country_locked(country, service=None):
    n = _lk_norm(country)
    if not n: return False
    if n in {_lk_norm(x) for x in bot_settings.get("lock_countries", [])}: return True
    if service:
        return f"{str(service).upper()}|{n}" in set(bot_settings.get("lock_svc_countries", []))
    return False

def lock_blocked(uid, service, country=None):
    if is_admin(uid): return False
    return lock_service_locked(service) or (country is not None and lock_country_locked(country, service))

def _lk_all_services():
    s = set(b["service"] for b in number_batches.values())
    for t in ("stex", "voltx", "zenex"): s |= set(bot_settings.get(f"{t}_services", {}).keys())
    s |= set(sf_services_map().keys())
    return sorted(s)

def _lk_countries(service=None):
    c = set()
    svs = [service] if service else _lk_all_services()
    for sv in svs:
        c |= set(b["country"] for b in number_batches.values() if b["service"] == sv)
        for t in ("stex", "voltx", "zenex"): c |= set(bot_settings.get(f"{t}_services", {}).get(sv, {}).keys())
        c |= set(sf_services_map().get(sv, {}).keys())
    return sorted(c)

def _lk_toggle(lst_name, item):
    lst = bot_settings.setdefault(lst_name, [])
    if item in lst: lst.remove(item)
    else: lst.append(item)
    save_db()

def lock_handle_callback(call):
    chat_id = call["message"]["chat"]["id"]; msg_id = call["message"]["message_id"]; uid = call.get("from", {}).get("id"); d = call.get("data", "")
    if uid != OWNER_ID:
        answer_callback(call["id"], "🚫 Owner only", show_alert=True); return
    answer_callback(call["id"])
    def show(t, kb): edit_message(chat_id, msg_id, render_body_text(t), reply_markup={"inline_keyboard": kb})
    back = lambda cb: [{"text": "Back", "callback_data": cb, "style": "danger"}]
    svs = _lk_all_services()
    if d == "lkm_menu":
        show(f"🔒 <b>Lock Manager</b>\nLocked services: {len(bot_settings.get('lock_services', []))}\nLocked countries (all services): {len(bot_settings.get('lock_countries', []))}\nService-specific country locks: {len(bot_settings.get('lock_svc_countries', []))}\n\nLocked items show 🔒 to users and can't be used. Admins are exempt.",
             [[{"text": "Services", "callback_data": "lkm_sv", "style": "primary"}, {"text": "Countries (all services)", "callback_data": "lkm_ct", "style": "primary"}], back("system_settings")])
    elif d == "lkm_sv":
        kb = []
        for i, s_ in enumerate(svs[:80]):
            lk = lock_service_locked(s_)
            kb.append([{"text": f"{'🔒' if lk else '🔓'} {s_}", "callback_data": f"lkm_ts_{i}", "style": "danger" if lk else "success"},
                       {"text": "Countries ▶", "callback_data": f"lkm_sc_{i}", "style": "primary"}])
        kb.append(back("lkm_menu")); show("🔒 <b>Services</b> — tap to lock/unlock, ▶ for that service's countries", kb)
    elif d.startswith("lkm_ts_"):
        i = int(d[7:])
        if i < len(svs): _lk_toggle("lock_services", svs[i].upper())
        call["data"] = "lkm_sv"; lock_handle_callback(call)
    elif d.startswith("lkm_sc_") or d.startswith("lkm_tc_"):
        parts = d.split("_"); i = int(parts[2])
        if i >= len(svs): return
        cs = _lk_countries(svs[i])
        if d.startswith("lkm_tc_") and int(parts[3]) < len(cs):
            _lk_toggle("lock_svc_countries", f"{svs[i].upper()}|{_lk_norm(cs[int(parts[3])])}")
        kb = []
        for j, c in enumerate(cs[:80]):
            lk = f"{svs[i].upper()}|{_lk_norm(c)}" in set(bot_settings.get("lock_svc_countries", []))
            kb.append([{"text": f"{'🔒' if lk else '🔓'} {c}", "callback_data": f"lkm_tc_{i}_{j}", "style": "danger" if lk else "success"}])
        kb.append(back("lkm_sv")); show(f"🔒 <b>{html.escape(svs[i])}</b> — country locks (this service only)", kb)
    elif d == "lkm_ct" or d.startswith("lkm_tg_"):
        cs = _lk_countries()
        if d.startswith("lkm_tg_") and int(d[7:]) < len(cs): _lk_toggle("lock_countries", _lk_norm(cs[int(d[7:])]))
        kb = []
        for j, c in enumerate(cs[:80]):
            lk = lock_country_locked(c)
            kb.append([{"text": f"{'🔒' if lk else '🔓'} {c}", "callback_data": f"lkm_tg_{j}", "style": "danger" if lk else "success"}])
        kb.append(back("lkm_menu")); show("🔒 <b>Countries</b> — locked for ALL services", kb)


def main():
    global BOT_USERNAME
    res = api_call("getMe")
    if res.get("ok"): BOT_USERNAME = res["result"]["username"]
    print(f"🤖 Bot is starting... @{BOT_USERNAME}")
    ws_start_sidecar()
    start_webhook_server()
    
    threading.Thread(target=panel_monitor_thread, daemon=True).start()
    threading.Thread(target=global_sms_listener, daemon=True).start()
    threading.Thread(target=voltx_sms_listener, daemon=True).start()
    threading.Thread(target=voltx_console_listener, daemon=True).start()
    threading.Thread(target=zenex_sms_listener, daemon=True).start()
    threading.Thread(target=sf_sms_listener, daemon=True).start()
    threading.Thread(target=zenex_console_listener, daemon=True).start()
    print("📡 Background APIs & Global SMS Listener Started!")
    
    # 🌟 PRO-LEVEL FAST SYSTEM: 500 Workers Pool
    executor = ThreadPoolExecutor(max_workers=500)
    
    offset = None
    while True:
        try:
            params = {"timeout": 50, "allowed_updates": ["message", "callback_query"]}
            if offset is not None:
                params["offset"] = offset
            updates = api_call("getUpdates", params)
            if updates and "result" in updates:
                for update in updates["result"]:
                    offset = update["update_id"] + 1
                    if "message" in update:
                        msg = update["message"]
                        print(f"📨 MSG from {msg['chat']['id']} ({msg['chat'].get('type')}): {msg.get('text','')[:50]}")
                        executor.submit(safe_handle_message, msg)
                    elif "callback_query" in update:
                        cq = update["callback_query"]
                        print(f"🔘 CALLBACK from {cq['from']['id']}: {cq.get('data','')[:50]}")
                        executor.submit(safe_handle_callback, cq)
            elif updates and not updates.get("ok"):
                print(f"⚠️ getUpdates error: {updates}")
        except Exception as e:
            print(f"❌ Main loop error: {e}")
            time.sleep(2)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        print("❌ FATAL STARTUP ERROR:", flush=True)
        traceback.print_exc()
