import hashlib
import hmac
import json
import os
import secrets
import urllib.error
import urllib.request
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, flash, redirect, render_template_string, request, session, url_for

app = Flask(__name__)

BRAND_TITLE = "[𝐌𝐈𝐙𝐀𝐍]➳‖(𝟕𝐗™)🏆"
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
if not SECRET_KEY:
    raise RuntimeError("Error: Please set SECRET_KEY in your environment.")

app.secret_key = SECRET_KEY

ADMIN_PASSWORD = os.environ.get("DASHBOARD_PASSWORD", "").strip()
ENV_BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

DATA_DIR = Path(os.environ.get("DATA_DIR", ".")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)

USERS_FILE = DATA_DIR / "users.json"
BOT_SETUP_FILE = DATA_DIR / "bot_setup.json"
MESSAGES_FILE = DATA_DIR / "messages_log.json"


def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def _hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(actual, expected)


def get_users() -> dict:
    d = _load_json(USERS_FILE, {})
    return d if isinstance(d, dict) else {}


def save_users(users: dict) -> None:
    _save_json(USERS_FILE, users)


def _default_menus() -> list[dict]:
    return [
        {
            "label": "❓ প্রশ্ন ১: সেবা কী কী?",
            "question": "আমাদের প্রধান সেবাগুলো কী কী?",
            "answer": f"{BRAND_TITLE} থেকে আপনি প্রয়োজনীয় তথ্য, নির্দেশনা ও সরাসরি সাপোর্ট পাবেন।",
        },
        {
            "label": "❓ প্রশ্ন ২: কীভাবে শুরু করব?",
            "question": "বট বা সেবা কীভাবে ব্যবহার শুরু করব?",
            "answer": "নিচের মেনুগুলো থেকে আপনার পছন্দের প্রশ্নে চাপ দিন অথবা সরাসরি মেসেজ লিখে পাঠান।",
        },
        {
            "label": "❓ প্রশ্ন ৩: সময়সূচি কখন?",
            "question": "সাপোর্ট বা সেবা কখন পাওয়া যায়?",
            "answer": "প্রতিদিন সকাল ৯টা থেকে রাত ১১টা পর্যন্ত উত্তর ও সহায়তা দেওয়া হয়।",
        },
        {
            "label": "❓ প্রশ্ন ৪: যোগাযোগ কীভাবে?",
            "question": "সরাসরি যোগাযোগ করার উপায় কী?",
            "answer": "এই চ্যাটেই আপনার প্রশ্ন বা মেসেজ লিখে পাঠিয়ে দিন, আমরা দ্রুত রিপ্লাই দেব।",
        },
        {
            "label": "❓ প্রশ্ন ৫: নিয়মাবলী",
            "question": "ব্যবহারের সাধারণ নিয়মাবলী কী?",
            "answer": "ভদ্র ও স্পষ্টভাবে আপনার প্রশ্ন লিখুন এবং অপ্রয়োজনীয় স্প্যাম মেসেজ এড়িয়ে চলুন।",
        },
    ]


def get_bot_setup() -> dict:
    d = _load_json(BOT_SETUP_FILE, {})
    if not isinstance(d, dict):
        d = {}
    token = (str(d.get("bot_token") or "")).strip() or ENV_BOT_TOKEN
    raw_ids = d.get("allowed_user_ids") or []
    ids = []
    if isinstance(raw_ids, list):
        for x in raw_ids:
            s = str(x).strip()
            if s.isdigit() and s not in ids:
                ids.append(s)

    default_start_msgs = [
        f"আসসালামু আলাইকুম! {BRAND_TITLE} বটে আপনাকে স্বাগতম।",
        "নিচে কয়েকটি মেনু দেওয়া আছে—যে প্রশ্নের উত্তর জানতে চান সেই মেনুতে চাপ দিন।",
        "মেনুতে চাপ দিলেই অটো প্রশ্ন ও তার উত্তর সঙ্গে সঙ্গে চলে আসবে।",
    ]
    raw_start = d.get("start_messages")
    start_msgs = []
    if isinstance(raw_start, list):
        for m in raw_start:
            s = str(m).strip()
            if s:
                start_msgs.append(s)
    if not start_msgs:
        start_msgs = default_start_msgs

    defaults = _default_menus()
    raw_menus = d.get("menus")
    menus = []
    if isinstance(raw_menus, list):
        for idx in range(5):
            base = defaults[idx]
            item = raw_menus[idx] if idx < len(raw_menus) and isinstance(raw_menus[idx], dict) else {}
            lbl = (str(item.get("label") or "")).strip()
            if idx < 4 and not lbl:
                lbl = base["label"]
            q = (str(item.get("question") or "")).strip() or base["question"]
            a = (str(item.get("answer") or "")).strip() or base["answer"]
            menus.append({"label": lbl, "question": q, "answer": a})
    else:
        menus = defaults

    return {
        "bot_token": token,
        "allowed_user_ids": ids,
        "auto_reply_enabled": bool(d.get("auto_reply_enabled", True)),
        "start_messages": start_msgs,
        "menus": menus,
        "auto_reply_message": (str(d.get("auto_reply_message") or "")).strip()
        or f"ধন্যবাদ! {BRAND_TITLE} বট থেকে আপনার মেসেজটি গৃহীত হয়েছে।",
        "unauthorized_message": (str(d.get("unauthorized_message") or "")).strip()
        or "দুঃখিত, আপনার Telegram ID অনুমোদিত তালিকায় নেই।",
    }


def save_bot_setup(cfg: dict) -> None:
    _save_json(BOT_SETUP_FILE, cfg)


def get_message_logs() -> list[dict]:
    d = _load_json(MESSAGES_FILE, [])
    return d if isinstance(d, list) else []


def add_message_log(entry: dict) -> None:
    logs = get_message_logs()
    logs.insert(0, entry)
    _save_json(MESSAGES_FILE, logs[:40])


def send_telegram_message(token: str, chat_id, text: str, reply_markup: dict | None = None) -> tuple[bool, str]:
    if not token:
        return False, "Bot Token সেট করা নেই।"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        body["reply_markup"] = reply_markup
    payload = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            if parsed.get("ok"):
                return True, "পাঠানো হয়েছে"
            return False, parsed.get("description", "Telegram API error")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("description", str(e))
        except Exception:
            err = str(e)
        return False, err
    except Exception as e:
        return False, str(e)


def build_menu_keyboard(cfg: dict) -> dict:
    active_labels = [m["label"] for m in (cfg.get("menus") or []) if (m.get("label") or "").strip()]
    rows = []
    for i in range(0, len(active_labels), 2):
        pair = [{"text": active_labels[i]}]
        if i + 1 < len(active_labels):
            pair.append({"text": active_labels[i + 1]})
        rows.append(pair)
    return {
        "keyboard": rows,
        "resize_keyboard": True,
        "one_time_keyboard": False,
    }


def set_telegram_webhook(token: str, webhook_url: str) -> tuple[bool, str]:
    if not token:
        return False, "আগে Bot Token সেভ করুন।"
    url = f"https://api.telegram.org/bot{token}/setWebhook"
    payload = json.dumps({"url": webhook_url}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
            if parsed.get("ok"):
                return True, f"Webhook সক্রিয় হয়েছে: {webhook_url}"
            return False, parsed.get("description", "Webhook সেট করা যায়নি।")
    except Exception as e:
        return False, str(e)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("auth_page"))
        return fn(*args, **kwargs)

    return wrapper


COMMON_CSS = (
    "* { box-sizing: border-box; }\n"
    "body {\n"
    "  margin: 0;\n"
    "  min-height: 100vh;\n"
    "  padding: 20px 12px;\n"
    '  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Bengali", sans-serif;\n'
    "  background-color: #d8e5d3;\n"
    "  background-image:\n"
    "    radial-gradient(circle at 18px 18px, rgba(42, 82, 54, 0.14) 2px, transparent 2.5px),\n"
    "    radial-gradient(circle at 46px 46px, rgba(36, 129, 207, 0.13) 2px, transparent 2.5px);\n"
    "  background-size: 64px 64px;\n"
    "  color: #0f172a;\n"
    "}\n"
    ".wrap {\n"
    "  max-width: 600px;\n"
    "  margin: 0 auto;\n"
    "  background: #ffffff;\n"
    "  border: 1px solid #cbd5e1;\n"
    "  border-radius: 14px;\n"
    "  padding: 20px;\n"
    "  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.12);\n"
    "}\n"
    ".brand { margin: 0 0 6px; font-size: 21px; color: #0f172a; font-weight: 800; }\n"
    ".sub { margin: 0 0 16px; font-size: 14px; color: #1e293b; line-height: 1.55; }\n"
    ".nav {\n"
    "  display: flex; justify-content: space-between; align-items: center;\n"
    "  gap: 8px; flex-wrap: wrap; padding-bottom: 12px; margin-bottom: 16px;\n"
    "  border-bottom: 1px solid #e2e8f0;\n"
    "}\n"
    ".nav-links { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }\n"
    ".pill {\n"
    "  background: #dcfce7; color: #14532d; border: 1px solid #86efac;\n"
    "  padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 700;\n"
    "}\n"
    ".nav-btn {\n"
    "  text-decoration: none; padding: 7px 12px; border-radius: 8px;\n"
    "  font-size: 13px; font-weight: 700; background: #f1f5f9; color: #0f172a;\n"
    "  border: 1px solid #cbd5e1;\n"
    "}\n"
    ".nav-btn.active { background: #2481cf; color: #ffffff; border-color: #2481cf; }\n"
    ".nav-btn.danger { background: #fef2f2; color: #991b1b; border-color: #fca5a5; }\n"
    ".card {\n"
    "  background: #f8fafc; border: 1px solid #cbd5e1;\n"
    "  border-radius: 12px; padding: 15px; margin-bottom: 15px;\n"
    "}\n"
    ".card h2 { margin: 0 0 8px; font-size: 16px; color: #0f172a; font-weight: 800; }\n"
    ".menu-box {\n"
    "  background: #ffffff; border: 1px solid #cbd5e1;\n"
    "  border-radius: 10px; padding: 12px; margin-top: 12px;\n"
    "}\n"
    ".menu-box-title { font-size: 14px; font-weight: 800; color: #1d4ed8; margin-bottom: 4px; }\n"
    "label { display: block; margin: 10px 0 5px; font-size: 13px; font-weight: 700; color: #0f172a; }\n"
    "input[type=\"text\"], input[type=\"password\"], textarea {\n"
    "  width: 100%; padding: 10px 12px; border-radius: 8px;\n"
    "  border: 1.5px solid #475569; background: #ffffff; color: #0f172a;\n"
    '  font-size: 14px; font-weight: 500; font-family: inherit;\n'
    "}\n"
    "input[type=\"text\"]::placeholder, input[type=\"password\"]::placeholder, textarea::placeholder {\n"
    "  color: #64748b;\n"
    "}\n"
    "input[type=\"text\"]:focus, input[type=\"password\"]:focus, textarea:focus {\n"
    "  outline: none; border-color: #2481cf; box-shadow: 0 0 0 3px rgba(36, 129, 207, 0.18);\n"
    "}\n"
    "textarea { min-height: 68px; resize: vertical; }\n"
    "button {\n"
    "  margin-top: 12px; padding: 10px 14px; border: 1px solid #2481cf;\n"
    "  border-radius: 8px; font-size: 14px; font-weight: 700; cursor: pointer;\n"
    "  background: #2481cf; color: #ffffff;\n"
    "}\n"
    "button.btn-blue { background: #1d6fb3; border-color: #1d6fb3; color: #ffffff; margin-left: 8px; }\n"
    "button.btn-del { margin-top: 0; padding: 6px 10px; font-size: 12px; background: #dc2626; border-color: #dc2626; color: #ffffff; }\n"
    ".row { display: flex; gap: 8px; align-items: center; }\n"
    ".row input { margin-top: 0; flex: 1; }\n"
    ".row button { margin-top: 0; }\n"
    ".id-list { list-style: none; padding: 0; margin: 12px 0 0; }\n"
    ".id-list li {\n"
    "  display: flex; justify-content: space-between; align-items: center;\n"
    "  padding: 9px 12px; margin-bottom: 8px; border-radius: 8px;\n"
    "  background: #ffffff; border: 1px solid #cbd5e1; color: #0f172a;\n"
    "  font-family: monospace; font-weight: 700;\n"
    "}\n"
    ".flash { padding: 10px 12px; border-radius: 8px; margin-bottom: 14px; font-size: 14px; font-weight: 600; }\n"
    ".flash.success { background: #dcfce7; color: #14532d; border: 1px solid #86efac; }\n"
    ".flash.error { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }\n"
    ".tabs { display: flex; gap: 8px; margin-bottom: 14px; }\n"
    ".tab { flex: 1; margin-top: 0; background: #f1f5f9; color: #0f172a; border: 1px solid #cbd5e1; }\n"
    ".tab.active { background: #2481cf; color: #ffffff; border-color: #2481cf; }\n"
    ".panel { display: none; }\n"
    ".panel.active { display: block; }\n"
    ".next-link {\n"
    "  display: block; text-align: center; text-decoration: none;\n"
    "  padding: 11px 16px; border-radius: 8px; background: #2481cf;\n"
    "  color: #ffffff; font-weight: 700; font-size: 14px;\n"
    "}\n"
    ".log-item {\n"
    "  padding: 10px 12px; border-radius: 8px; background: #ffffff;\n"
    "  border: 1px solid #cbd5e1; color: #0f172a; margin-bottom: 8px; font-size: 13px;\n"
    "}\n"
    ".log-meta { color: #334155; font-size: 12px; font-weight: 600; margin-bottom: 4px; }\n"
)

AUTH_PAGE = (
    '<!doctype html><html lang="bn"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>{{ brand }} - লগইন ও রেজিস্ট্রেশন</title><style>{{ css }}</style></head><body>"
    '<div class="wrap"><h1 class="brand">{{ brand }}</h1>'
    '<p class="sub">ধাপ ১: লগইন, পাসওয়ার্ড ও রেজিস্ট্রেশন সম্পন্ন করে পরবর্তী ধাপে যান।</p>'
    "{% with msgs = get_flashed_messages(with_categories=true) %}"
    "{% for cat, m in msgs %}"
    '<div class="flash {{ \'success\' if cat == \'success\' else \'error\' }}">{{ m }}</div>'
    "{% endfor %}{% endwith %}"
    '<div class="tabs">'
    '<button type="button" id="t-login" class="tab active" onclick="switchAuth(\'login\')">লগইন ও পাসওয়ার্ড</button>'
    '<button type="button" id="t-reg" class="tab" onclick="switchAuth(\'reg\')">রেজিস্ট্রেশন</button>'
    "</div>"
    '<div id="p-login" class="panel active">'
    '<form method="post" action="{{ url_for(\'login\') }}">'
    "<label>ইউজার্নেম</label>"
    '<input type="text" name="username" placeholder="আপনার ইউজার্নেম" required>'
    "<label>পাসওয়ার্ড</label>"
    '<input type="password" name="password" placeholder="আপনার পাসওয়ার্ড" required>'
    '<button type="submit" style="width:100%;">লগইন করুন</button>'
    "</form></div>"
    '<div id="p-reg" class="panel">'
    '<form method="post" action="{{ url_for(\'register\') }}">'
    "<label>নতুন ইউজার্নেম</label>"
    '<input type="text" name="username" placeholder="কমপক্ষে ৩ অক্ষর" required>'
    "<label>নতুন পাসওয়ার্ড</label>"
    '<input type="password" name="password" placeholder="কমপক্ষে ৬ অক্ষর" required>'
    "<label>পাসওয়ার্ড নিশ্চিত করুন</label>"
    '<input type="password" name="confirm_password" placeholder="আবার একই পাসওয়ার্ড" required>'
    '<button type="submit" style="width:100%;">রেজিস্ট্রেশন করুন</button>'
    "</form></div></div>"
    "<script>"
    "function switchAuth(mode){"
    "document.getElementById('p-login').classList.toggle('active',mode==='login');"
    "document.getElementById('p-reg').classList.toggle('active',mode==='reg');"
    "document.getElementById('t-login').classList.toggle('active',mode==='login');"
    "document.getElementById('t-reg').classList.toggle('active',mode==='reg');"
    "}"
    "</script></body></html>"
)

BOT_PAGE = (
    '<!doctype html><html lang="bn"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>{{ brand }} - বট ও টেলিগ্রাম আইডি</title><style>{{ css }}</style></head><body>"
    '<div class="wrap"><div class="nav"><span class="pill">● {{ user }}</span><div class="nav-links">'
    '<a class="nav-btn active" href="{{ url_for(\'bot_setup_page\') }}">বট ও আইডি</a>'
    '<a class="nav-btn" href="{{ url_for(\'messages_page\') }}">আপনার মেসেজ</a>'
    '<a class="nav-btn danger" href="{{ url_for(\'logout\') }}">লগআউট</a>'
    '</div></div><h1 class="brand">{{ brand }}</h1>'
    '<p class="sub">ধাপ ২: টেলিগ্রাম বট টোকেন ও অনুমোদিত Telegram User ID সেট করুন, তারপর পরের পেজে গিয়ে মেনু ও অটো প্রশ্ন-উত্তর সেট করুন।</p>'
    "{% with msgs = get_flashed_messages(with_categories=true) %}"
    "{% for cat, m in msgs %}"
    '<div class="flash {{ \'success\' if cat == \'success\' else \'error\' }}">{{ m }}</div>'
    "{% endfor %}{% endwith %}"
    '<div class="card"><h2>টেলিগ্রাম বট টোকেন ও Webhook</h2>'
    '<form method="post" action="{{ url_for(\'save_token_action\') }}">'
    "<label>Bot Token</label>"
    '<input type="password" name="bot_token" value="{{ cfg.bot_token }}" placeholder="123456789:ABCdef...">'
    '<button type="submit">টোকেন সেভ করুন</button>'
    '<button type="submit" formaction="{{ url_for(\'activate_webhook_action\') }}" class="btn-blue">Webhook চালু করুন</button>'
    "</form></div>"
    '<div class="card"><h2>অনুমোদিত Telegram User ID</h2>'
    '<form method="post" action="{{ url_for(\'add_id_action\') }}" class="row">'
    '<input type="text" name="user_id" inputmode="numeric" pattern="[0-9]+" placeholder="যেমন: 7512014637" required>'
    '<button type="submit">ID যুক্ত করুন</button></form>'
    "{% if cfg.allowed_user_ids %}<ul class=\"id-list\">{% for uid in cfg.allowed_user_ids %}"
    "<li><span>{{ uid }}</span>"
    '<form method="post" action="{{ url_for(\'remove_id_action\') }}" style="margin:0;">'
    '<input type="hidden" name="user_id" value="{{ uid }}">'
    '<button type="submit" class="btn-del">মুছুন</button></form></li>'
    "{% endfor %}</ul>{% else %}"
    '<p class="sub" style="margin:10px 0 0;">এখনও কোনো Telegram User ID যুক্ত করা হয়নি (ফাঁকা থাকলে সবার জন্য উন্মুক্ত)।</p>{% endif %}</div>'
    '<a class="next-link" href="{{ url_for(\'messages_page\') }}">পরের পেজ: মেনু ও অটো প্রশ্ন-উত্তর →</a></div></body></html>'
)

MESSAGES_PAGE = (
    '<!doctype html><html lang="bn"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>{{ brand }} - মেনু ও অটো প্রশ্ন-উত্তর</title><style>{{ css }}</style></head><body>"
    '<div class="wrap"><div class="nav"><span class="pill">● {{ user }}</span><div class="nav-links">'
    '<a class="nav-btn" href="{{ url_for(\'bot_setup_page\') }}">← বট ও আইডি</a>'
    '<a class="nav-btn active" href="{{ url_for(\'messages_page\') }}">আপনার মেসেজ</a>'
    '<a class="nav-btn danger" href="{{ url_for(\'logout\') }}">লগআউট</a>'
    '</div></div><h1 class="brand">{{ brand }}</h1>'
    '<p class="sub">ধাপ ৩: ৪–৫টি মেনু সেট করুন। কেউ মেনুতে চাপ দিলে সেই মেনুর অটো প্রশ্ন ও আপনার সেট করা উত্তর যাবে।</p>'
    "{% with msgs = get_flashed_messages(with_categories=true) %}"
    "{% for cat, m in msgs %}"
    '<div class="flash {{ \'success\' if cat == \'success\' else \'error\' }}">{{ m }}</div>'
    "{% endfor %}{% endwith %}"
    '<div class="card"><form method="post" action="{{ url_for(\'save_messages_action\') }}">'
    '<label style="display:flex;align-items:center;gap:8px;margin-top:4px;">'
    '<input type="checkbox" name="auto_reply_enabled" {{ \'checked\' if cfg.auto_reply_enabled else \'\' }}>'
    "<span>অটো প্রশ্ন ও রিপ্লাই সক্রিয় রাখুন</span></label>"
    "<h2 style=\"margin-top:14px;\">/start দিলে শুরুতে যে মেসেজগুলো যাবে</h2>"
    "<label>/start মেসেজ ১</label>"
    '<textarea name="start_msg_1" required>{{ cfg.start_messages[0] if cfg.start_messages|length > 0 else "" }}</textarea>'
    "<label>/start মেসেজ ২</label>"
    '<textarea name="start_msg_2" required>{{ cfg.start_messages[1] if cfg.start_messages|length > 1 else "" }}</textarea>'
    "<label>/start মেসেজ ৩</label>"
    '<textarea name="start_msg_3">{{ cfg.start_messages[2] if cfg.start_messages|length > 2 else "" }}</textarea>'
    "<h2 style=\"margin-top:18px;\">মেনুসমূহ, অটো প্রশ্ন ও উত্তর (৪–৫টি মেনু)</h2>"
    "{% for m in cfg.menus %}{% set i = loop.index %}"
    '<div class="menu-box">'
    '<div class="menu-box-title">মেনু {{ i }}{% if i == 5 %} (ঐচ্ছিক — খালি রাখলে ৪টি মেনু থাকবে){% endif %}</div>'
    "<label>মেনু বাটনের নাম</label>"
    '<input type="text" name="menu_label_{{ i }}" value="{{ m.label }}" {% if i <= 4 %}required{% endif %}>'
    "<label>অটো প্রশ্ন (মেনুতে চাপলে এই প্রশ্ন দেখাবে)</label>"
    '<input type="text" name="menu_question_{{ i }}" value="{{ m.question }}" {% if i <= 4 %}required{% endif %}>'
    "<label>এই প্রশ্নের উত্তর (যে উত্তর বট পাঠাবে)</label>"
    '<textarea name="menu_answer_{{ i }}" {% if i <= 4 %}required{% endif %}>{{ m.answer }}</textarea>'
    "</div>{% endfor %}"
    "<h2 style=\"margin-top:18px;\">মেনুর বাইরে সাধারণ মেসেজ এলে উত্তর</h2>"
    "<label>অনুমোদিত ID থেকে অন্য মেসেজ এলে উত্তর</label>"
    '<textarea name="auto_reply_message" required>{{ cfg.auto_reply_message }}</textarea>'
    "<label>অনুমোদিত তালিকার বাইরের ID থেকে মেসেজ এলে উত্তর</label>"
    '<input type="text" name="unauthorized_message" value="{{ cfg.unauthorized_message }}" required>'
    '<button type="submit">সব মেনু, প্রশ্ন ও উত্তর সেভ করুন</button></form></div>'
    '<div class="card"><h2>সাম্প্রতিক মেসেজ লগ</h2>'
    "{% if logs %}{% for item in logs %}"
    '<div class="log-item"><div class="log-meta">{{ item.time }} | ID: {{ item.user_id }} | {{ item.status }}</div>'
    "<div><strong>চাপ দেওয়া মেনু/মেসেজ:</strong> {{ item.incoming }}</div>"
    "<div><strong>পাঠানো প্রশ্ন ও উত্তর:</strong> {{ item.reply }}</div></div>"
    "{% endfor %}{% else %}"
    '<p class="sub" style="margin:0;">এখনও কোনো মেসেজ লগ হয়নি।</p>{% endif %}</div></div></body></html>'
)


@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("bot_setup_page" if session.get("user") else "auth_page"))


@app.route("/auth", methods=["GET"])
def auth_page():
    if session.get("user"):
        return redirect(url_for("bot_setup_page"))
    return render_template_string(AUTH_PAGE, brand=BRAND_TITLE, css=COMMON_CSS)


@app.route("/login", methods=["POST"])
def login():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    users = get_users()
    ok_user = bool(users.get(username) and _verify_password(password, users[username]))
    ok_admin = bool(
        ADMIN_PASSWORD
        and username.lower() in ("admin", "mizan")
        and hmac.compare_digest(password, ADMIN_PASSWORD)
    )
    if ok_user or ok_admin:
        session.clear()
        session["user"] = username
        flash("লগইন সফল হয়েছে। এখন বট ও টেলিগ্রাম আইডি সেট করুন।", "success")
        return redirect(url_for("bot_setup_page"))
    flash("ইউজার্নেম বা পাসওয়ার্ড সঠিক নয়।", "error")
    return redirect(url_for("auth_page"))


@app.route("/register", methods=["POST"])
def register():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm_password") or ""
    if len(username) < 3:
        flash("ইউজার্নেম অন্তত ৩ অক্ষরের হতে হবে।", "error")
        return redirect(url_for("auth_page"))
    if len(password) < 6:
        flash("পাসওয়ার্ড অন্তত ৬ অক্ষরের হতে হবে।", "error")
        return redirect(url_for("auth_page"))
    if password != confirm:
        flash("দুটি পাসওয়ার্ড এক হয়নি।", "error")
        return redirect(url_for("auth_page"))
    users = get_users()
    if username in users or username.lower() in ("admin", "mizan"):
        flash("এই ইউজার্নেমটি ইতিমধ্যে ব্যবহৃত হচ্ছে।", "error")
        return redirect(url_for("auth_page"))
    users[username] = _hash_password(password)
    save_users(users)
    session.clear()
    session["user"] = username
    flash("রেজিস্ট্রেশন সফল হয়েছে! এখন বট ও টেলিগ্রাম আইডি সেট করুন।", "success")
    return redirect(url_for("bot_setup_page"))


@app.route("/bot", methods=["GET"])
@login_required
def bot_setup_page():
    return render_template_string(
        BOT_PAGE,
        brand=BRAND_TITLE,
        css=COMMON_CSS,
        user=session.get("user"),
        cfg=get_bot_setup(),
    )


@app.route("/bot/token", methods=["POST"])
@login_required
def save_token_action():
    cfg = get_bot_setup()
    token = (request.form.get("bot_token") or "").strip()
    if token:
        cfg["bot_token"] = token
        save_bot_setup(cfg)
        flash("Bot Token সফলভাবে সেভ হয়েছে।", "success")
    else:
        flash("সঠিক Bot Token দিন।", "error")
    return redirect(url_for("bot_setup_page"))


@app.route("/bot/webhook", methods=["POST"])
@login_required
def activate_webhook_action():
    cfg = get_bot_setup()
    token = (request.form.get("bot_token") or "").strip() or cfg["bot_token"]
    if token:
        cfg["bot_token"] = token
        save_bot_setup(cfg)
    webhook_url = f"{request.url_root.rstrip('/')}/webhook"
    ok, msg = set_telegram_webhook(cfg["bot_token"], webhook_url)
    flash(msg, "success" if ok else "error")
    return redirect(url_for("bot_setup_page"))


@app.route("/bot/user/add", methods=["POST"])
@login_required
def add_id_action():
    uid = (request.form.get("user_id") or "").strip()
    if not uid.isdigit():
        flash("সঠিক সংখ্যাযুক্ত Telegram User ID দিন।", "error")
        return redirect(url_for("bot_setup_page"))
    cfg = get_bot_setup()
    if uid in cfg["allowed_user_ids"]:
        flash("এই Telegram User ID ইতিমধ্যে যুক্ত আছে।", "error")
        return redirect(url_for("bot_setup_page"))
    cfg["allowed_user_ids"].append(uid)
    save_bot_setup(cfg)
    flash(f"Telegram User ID ({uid}) যুক্ত হয়েছে।", "success")
    return redirect(url_for("bot_setup_page"))


@app.route("/bot/user/remove", methods=["POST"])
@login_required
def remove_id_action():
    uid = (request.form.get("user_id") or "").strip()
    cfg = get_bot_setup()
    if uid in cfg["allowed_user_ids"]:
        cfg["allowed_user_ids"].remove(uid)
        save_bot_setup(cfg)
        flash(f"Telegram User ID ({uid}) মুছে ফেলা হয়েছে।", "success")
    return redirect(url_for("bot_setup_page"))


@app.route("/messages", methods=["GET"])
@login_required
def messages_page():
    return render_template_string(
        MESSAGES_PAGE,
        brand=BRAND_TITLE,
        css=COMMON_CSS,
        user=session.get("user"),
        cfg=get_bot_setup(),
        logs=get_message_logs(),
    )


@app.route("/messages/save", methods=["POST"])
@login_required
def save_messages_action():
    cfg = get_bot_setup()
    cfg["auto_reply_enabled"] = bool(request.form.get("auto_reply_enabled"))

    start_list = []
    for key in ("start_msg_1", "start_msg_2", "start_msg_3"):
        val = (request.form.get(key) or "").strip()
        if val:
            start_list.append(val)
    if start_list:
        cfg["start_messages"] = start_list

    defaults = _default_menus()
    updated_menus = []
    for idx in range(5):
        i = idx + 1
        base = defaults[idx]
        lbl = (request.form.get(f"menu_label_{i}") or "").strip()
        q = (request.form.get(f"menu_question_{i}") or "").strip()
        a = (request.form.get(f"menu_answer_{i}") or "").strip()
        if idx < 4 and not lbl:
            lbl = base["label"]
        if not q:
            q = base["question"]
        if not a:
            a = base["answer"]
        updated_menus.append({"label": lbl, "question": q, "answer": a})
    cfg["menus"] = updated_menus

    reply_msg = (request.form.get("auto_reply_message") or "").strip()
    unauth_msg = (request.form.get("unauthorized_message") or "").strip()
    if reply_msg:
        cfg["auto_reply_message"] = reply_msg
    if unauth_msg:
        cfg["unauthorized_message"] = unauth_msg

    save_bot_setup(cfg)
    flash("সব মেনু, অটো প্রশ্ন ও উত্তর সেভ হয়েছে।", "success")
    return redirect(url_for("messages_page"))


@app.route("/webhook", methods=["POST"])
def webhook():
    upd = request.get_json(silent=True) or {}
    msg = upd.get("message") or upd.get("edited_message") or {}
    sender = msg.get("from") or {}
    chat = msg.get("chat") or {}
    user_id = str(sender.get("id") or "").strip()
    chat_id = chat.get("id")
    raw_text = msg.get("text")
    incoming_text = str(raw_text if raw_text is not None else "[মিডিয়া/অন্যান্য মেসেজ]")

    if not user_id or chat_id is None:
        return "ok", 200

    cfg = get_bot_setup()
    if not cfg["bot_token"] or not cfg["auto_reply_enabled"]:
        return "ok", 200

    allowed = not cfg["allowed_user_ids"] or (user_id in cfg["allowed_user_ids"])
    keyboard = build_menu_keyboard(cfg)

    if not allowed:
        reply_text = cfg["unauthorized_message"]
        ok, status_msg = send_telegram_message(cfg["bot_token"], chat_id, reply_text)
        add_message_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "user_id": user_id,
            "incoming": incoming_text,
            "reply": reply_text,
            "status": "অননুমোদিত (" + status_msg + ")",
        })
        return "ok", 200

    clean_text = incoming_text.strip()

    if clean_text == "/start":
        sent_parts = []
        last_status = "পাঠানো হয়েছে"
        total = len(cfg["start_messages"])
        for idx, part in enumerate(cfg["start_messages"]):
            markup = keyboard if idx == total - 1 else None
            ok, st = send_telegram_message(cfg["bot_token"], chat_id, part, reply_markup=markup)
            last_status = st
            sent_parts.append(part)
        add_message_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "user_id": user_id,
            "incoming": incoming_text,
            "reply": f"[{len(sent_parts)}টি /start মেসেজ + মেনু] " + " | ".join(sent_parts),
            "status": "অনুমোদিত (" + last_status + ")",
        })
        return "ok", 200

    matched_menu = None
    for m in cfg.get("menus") or []:
        lbl = (m.get("label") or "").strip()
        if lbl and clean_text == lbl:
            matched_menu = m
            break

    if matched_menu:
        reply_text = f"❓ প্রশ্ন: {matched_menu['question']}\n\n✅ উত্তর: {matched_menu['answer']}"
    else:
        reply_text = cfg["auto_reply_message"]

    ok, status_msg = send_telegram_message(cfg["bot_token"], chat_id, reply_text, reply_markup=keyboard)
    add_message_log({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "user_id": user_id,
        "incoming": incoming_text,
        "reply": reply_text,
        "status": "অনুমোদিত (" + status_msg + ")",
    })
    return "ok", 200


@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    return redirect(url_for("auth_page"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
