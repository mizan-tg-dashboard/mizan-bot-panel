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
    return {
        "bot_token": token,
        "allowed_user_ids": ids,
        "auto_reply_enabled": bool(d.get("auto_reply_enabled", True)),
        "auto_reply_message": (str(d.get("auto_reply_message") or "")).strip()
        or f"স্বাগতম! {BRAND_TITLE} বট থেকে আপনার মেসেজটি গৃহীত হয়েছে।",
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


def send_telegram_message(token: str, chat_id, text: str) -> tuple[bool, str]:
    if not token:
        return False, "Bot Token সেট করা নেই।"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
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


COMMON_CSS = """
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  padding: 24px 14px;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Bengali", sans-serif;
  background: radial-gradient(circle at top, #1e3a8a 0%, #070b14 62%);
  color: #ffffff;
}
.wrap {
  max-width: 560px;
  margin: 0 auto;
  background: #0f172a;
  border: 1.5px solid #facc15;
  border-radius: 18px;
  padding: 24px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.65);
}
.brand {
  margin: 0 0 6px;
  font-size: 22px;
  color: #fde047;
}
.sub {
  margin: 0 0 18px;
  font-size: 14px;
  color: #e2e8f0;
  line-height: 1.55;
}
.nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  margin-bottom: 18px;
  border-bottom: 1px solid #334155;
}
.nav-links {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.pill {
  background: #14532d;
  color: #86efac;
  border: 1px solid #22c55e;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}
.nav-btn {
  text-decoration: none;
  padding: 7px 12px;
  border-radius: 9px;
  font-size: 13px;
  font-weight: 700;
  background: #1e293b;
  color: #ffffff;
  border: 1px solid #475569;
}
.nav-btn.active {
  background: #facc15;
  color: #090d16;
  border-color: #facc15;
}
.nav-btn.danger {
  background: #450a0a;
  color: #fecaca;
  border-color: #ef4444;
}
.card {
  background: #111c33;
  border: 1px solid #334155;
  border-radius: 14px;
  padding: 16px;
  margin-bottom: 16px;
}
.card h2 {
  margin: 0 0 8px;
  font-size: 16px;
  color: #fde047;
}
label {
  display: block;
  margin: 12px 0 6px;
  font-size: 13px;
  font-weight: 700;
  color: #f8fafc;
}
input[type="text"], input[type="password"], textarea {
  width: 100%;
  padding: 11px 13px;
  border-radius: 10px;
  border: 1.5px solid #64748b;
  background: #ffffff;
  color: #090d16;
  font-size: 14px;
  font-weight: 600;
  font-family: inherit;
}
input[type="text"]::placeholder,
input[type="password"]::placeholder,
textarea::placeholder {
  color: #475569;
  font-weight: 500;
}
input[type="text"]:focus,
input[type="password"]:focus,
textarea:focus {
  outline: none;
  border-color: #facc15;
  box-shadow: 0 0 0 3px rgba(250, 204, 21, 0.35);
}
textarea { min-height: 86px; resize: vertical; }
button {
  margin-top: 12px;
  padding: 10px 15px;
  border: 0;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 800;
  cursor: pointer;
  background: #facc15;
  color: #090d16;
}
button.btn-blue {
  background: #38bdf8;
  color: #090d16;
  margin-left: 8px;
}
button.btn-del {
  margin-top: 0;
  padding: 6px 10px;
  font-size: 12px;
  background: #7f1d1d;
  color: #ffffff;
  border: 1px solid #f87171;
}
.row {
  display: flex;
  gap: 8px;
  align-items: center;
}
.row input { margin-top: 0; flex: 1; }
.row button { margin-top: 0; }
.id-list {
  list-style: none;
  padding: 0;
  margin: 12px 0 0;
}
.id-list li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 9px 12px;
  margin-bottom: 8px;
  border-radius: 10px;
  background: #090d16;
  border: 1px solid #475569;
  color: #ffffff;
  font-family: monospace;
  font-weight: 700;
}
.flash {
  padding: 10px 12px;
  border-radius: 10px;
  margin-bottom: 14px;
  font-size: 14px;
  font-weight: 600;
}
.flash.success { background: #14532d; color: #dcfce7; border: 1px solid #22c55e; }
.flash.error { background: #450a0a; color: #fee2e2; border: 1px solid #ef4444; }
.tabs { display: flex; gap: 8px; margin-bottom: 14px; }
.tab { flex: 1; margin-top: 0; background: #1e293b; color: #ffffff; border: 1px solid #475569; }
.tab.active { background: #facc15; color: #090d16; border-color: #facc15; }
.panel { display: none; }
.panel.active { display: block; }
.next-link {
  display: block;
  text-align: center;
  text-decoration: none;
  padding: 12px 16px;
  border-radius: 12px;
  background: linear-gradient(90deg, #facc15, #38bdf8);
  color: #090d16;
  font-weight: 800;
  font-size: 14px;
}
.log-item {
  padding: 10px 12px;
  border-radius: 10px;
  background: #090d16;
  border: 1px solid #475569;
  color: #ffffff;
  margin-bottom: 8px;
  font-size: 13px;
}
.log-meta { color: #cbd5e1; font-size: 12px; margin-bottom: 4px; }
"""

AUTH_PAGE = """
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ brand }} - লগইন ও রেজিস্ট্রেশন</title>
  <style>{{ css }}</style>
</head>
<body>
  <div class="wrap">
    <h1 class="brand">{{ brand }}</h1>
    <p class="sub">ধাপ ১: লগইন, পাসওয়ার্ড ও রেজিস্ট্রেশন সম্পন্ন করে পরবর্তী ধাপে যান।</p>

    {% with msgs = get_flashed_messages(with_categories=true) %}
      {% for cat, m in msgs %}
        <div class="flash {{ 'success' if cat == 'success' else 'error' }}">{{ m }}</div>
      {% endfor %}
    {% endwith %}

    <div class="tabs">
      <button type="button" id="t-login" class="tab active" onclick="switchAuth('login')">লগইন ও পাসওয়ার্ড</button>
      <button type="button" id="t-reg" class="tab" onclick="switchAuth('reg')">রেজিস্ট্রেশন</button>
    </div>

    <div id="p-login" class="panel active">
      <form method="post" action="{{ url_for('login') }}">
        <label>ইউজার্নেম</label>
        <input type="text" name="username" placeholder="আপনার ইউজার্নেম" required>
        <label>পাসওয়ার্ড</label>
        <input type="password" name="password" placeholder="আপনার পাসওয়ার্ড" required>
        <button type="submit" style="width:100%;">লগইন করুন</button>
      </form>
    </div>

    <div id="p-reg" class="panel">
      <form method="post" action="{{ url_for('register') }}">
        <label>নতুন ইউজার্নেম</label>
        <input type="text" name="username" placeholder="কমপক্ষে ৩ অক্ষর" required>
        <label>নতুন পাসওয়ার্ড</label>
        <input type="password" name="password" placeholder="কমপক্ষে ৬ অক্ষর" required>
        <label>পাসওয়ার্ড নিশ্চিত করুন</label>
        <input type="password" name="confirm_password" placeholder="আবার একই পাসওয়ার্ড" required>
        <button type="submit" style="width:100%;">রেজিস্ট্রেশন করুন</button>
      </form>
    </div>
  </div>
  <script>
    function switchAuth(mode) {
      document.getElementById('p-login').classList.toggle('active', mode === 'login');
      document.getElementById('p-reg').classList.toggle('active', mode === 'reg');
      document.getElementById('t-login').classList.toggle('active', mode === 'login');
      document.getElementById('t-reg').classList.toggle('active', mode === 'reg');
    }
  </script>
</body>
</html>
"""

BOT_PAGE = """
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ brand }} - বট ও টেলিগ্রাম আইডি</title>
  <style>{{ css }}</style>
</head>
<body>
  <div class="wrap">
    <div class="nav">
      <span class="pill">● {{ user }}</span>
      <div class="nav-links">
        <a class="nav-btn active" href="{{ url_for('bot_setup_page') }}">বট ও আইডি</a>
        <a class="nav-btn" href="{{ url_for('messages_page') }}">আপনার মেসেজ</a>
        <a class="nav-btn danger" href="{{ url_for('logout') }}">লগআউট</a>
      </div>
    </div>

    <h1 class="brand">{{ brand }}</h1>
    <p class="sub">ধাপ ২: টেলিগ্রাম বট টোকেন ও অনুমোদিত Telegram User ID সেট করুন, তারপর পরের পেজে গিয়ে আপনার মেসেজ সেট করুন।</p>

    {% with msgs = get_flashed_messages(with_categories=true) %}
      {% for cat, m in msgs %}
        <div class="flash {{ 'success' if cat == 'success' else 'error' }}">{{ m }}</div>
      {% endfor %}
    {% endwith %}

    <div class="card">
      <h2>টেলিগ্রাম বট টোকেন ও Webhook</h2>
      <form method="post" action="{{ url_for('save_token_action') }}">
        <label>Bot Token</label>
        <input type="password" name="bot_token" value="{{ cfg.bot_token }}" placeholder="123456789:ABCdef...">
        <button type="submit">টোকেন সেভ করুন</button>
        <button type="submit" formaction="{{ url_for('activate_webhook_action') }}" class="btn-blue">Webhook চালু করুন</button>
      </form>
    </div>

    <div class="card">
      <h2>অনুমোদিত Telegram User ID</h2>
      <form method="post" action="{{ url_for('add_id_action') }}" class="row">
        <input type="text" name="user_id" inputmode="numeric" pattern="[0-9]+" placeholder="যেমন: 7512014637" required>
        <button type="submit">ID যুক্ত করুন</button>
      </form>

      {% if cfg.allowed_user_ids %}
        <ul class="id-list">
          {% for uid in cfg.allowed_user_ids %}
            <li>
              <span>{{ uid }}</span>
              <form method="post" action="{{ url_for('remove_id_action') }}" style="margin:0;">
                <input type="hidden" name="user_id" value="{{ uid }}">
                <button type="submit" class="btn-del">মুছুন</button>
              </form>
            </li>
          {% endfor %}
        </ul>
      {% else %}
        <p class="sub" style="margin:10px 0 0;">এখনও কোনো Telegram User ID যুক্ত করা হয়নি।</p>
      {% endif %}
    </div>

    <a class="next-link" href="{{ url_for('messages_page') }}">পরের পেজ: আপনার মেসেজ →</a>
  </div>
</body>
</html>
"""

MESSAGES_PAGE = """
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ brand }} - আপনার মেসেজ</title>
  <style>{{ css }}</style>
</head>
<body>
  <div class="wrap">
    <div class="nav">
      <span class="pill">● {{ user }}</span>
      <div class="nav-links">
        <a class="nav-btn" href="{{ url_for('bot_setup_page') }}">← বট ও আইডি</a>
        <a class="nav-btn active" href="{{ url_for('messages_page') }}">আপনার মেসেজ</a>
        <a class="nav-btn danger" href="{{ url_for('logout') }}">লগআউট</a>
      </div>
    </div>

    <h1 class="brand">{{ brand }}</h1>
    <p class="sub">ধাপ ৩: বটে মেসেজ এলে আপনার সেট করা অটো-রিপ্লাই মেসেজ স্বয়ংক্রিয়ভাবে যাবে।</p>

    {% with msgs = get_flashed_messages(with_categories=true) %}
      {% for cat, m in msgs %}
        <div class="flash {{ 'success' if cat == 'success' else 'error' }}">{{ m }}</div>
      {% endfor %}
    {% endwith %}

    <div class="card">
      <h2>আপনার অটো-রিপ্লাই মেসেজ</h2>
      <form method="post" action="{{ url_for('save_messages_action') }}">
        <label style="display:flex;align-items:center;gap:8px;margin-top:4px;">
          <input type="checkbox" name="auto_reply_enabled" {{ 'checked' if cfg.auto_reply_enabled else '' }}>
          <span>অটো-রিপ্লাই সক্রিয় রাখুন</span>
        </label>

        <label>অনুমোদিত Telegram ID থেকে মেসেজ এলে আপনার উত্তর</label>
        <textarea name="auto_reply_message" required>{{ cfg.auto_reply_message }}</textarea>

        <label>অনুমোদিত তালিকার বাইরের ID থেকে মেসেজ এলে উত্তর</label>
        <input type="text" name="unauthorized_message" value="{{ cfg.unauthorized_message }}" required>

        <button type="submit">মেসেজ সেভ করুন</button>
      </form>
    </div>

    <div class="card">
      <h2>সাম্প্রতিক বট মেসেজ লগ</h2>
      {% if logs %}
        {% for item in logs %}
          <div class="log-item">
            <div class="log-meta">{{ item.time }} | ID: {{ item.user_id }} | {{ item.status }}</div>
            <div><strong>মেসেজ:</strong> {{ item.incoming }}</div>
            <div><strong>রিপ্লাই:</strong> {{ item.reply }}</div>
          </div>
        {% endfor %}
      {% else %}
        <p class="sub" style="margin:0;">এখনও কোনো মেসেজ লগ হয়নি।</p>
      {% endif %}
    </div>
  </div>
</body>
</html>
"""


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
    reply_msg = (request.form.get("auto_reply_message") or "").strip()
    unauth_msg = (request.form.get("unauthorized_message") or "").strip()
    if reply_msg:
        cfg["auto_reply_message"] = reply_msg
    if unauth_msg:
        cfg["unauthorized_message"] = unauth_msg
    save_bot_setup(cfg)
    flash("আপনার মেসেজ সেটিংস সেভ হয়েছে।", "success")
    return redirect(url_for("messages_page"))


@app.route("/webhook", methods=["POST"])
def webhook():
    upd = request.get_json(silent=True) or {}
    msg = upd.get("message") or upd.get("edited_message") or {}
    sender = msg.get("from") or {}
    chat = msg.get("chat") or {}
    user_id = str(sender.get("id") or "").strip()
    chat_id = chat.get("id")
    incoming_text = str(msg.get("text") or "[মিডিয়া/অন্যান্য মেসেজ]")

    if not user_id or chat_id is None:
        return "ok", 200

    cfg = get_bot_setup()
    if not cfg["bot_token"] or not cfg["auto_reply_enabled"]:
        return "ok", 200

    allowed = user_id in cfg["allowed_user_ids"]
    reply_text = cfg["auto_reply_message"] if allowed else cfg["unauthorized_message"]
    ok, status_msg = send_telegram_message(cfg["bot_token"], chat_id, reply_text)

    add_message_log({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "user_id": user_id,
        "incoming": incoming_text,
        "reply": reply_text,
        "status": "অনুমোদিত (" + status_msg + ")" if allowed else "অননুমোদিত (" + status_msg + ")",
    })
    return "ok", 200


@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    return redirect(url_for("auth_page"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
