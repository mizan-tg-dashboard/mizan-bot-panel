"""
MIimport hashlib
import hmac
import json
import os
import secrets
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
DATA_DIR = Path(os.environ.get("DATA_DIR", ".")).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)

USERS_FILE = DATA_DIR / "users.json"
ALLOWED_USERS_FILE = DATA_DIR / "allowed_users.json"


def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save_json(path: Path, data) -> None:
    tmp_path = path.with_suffix(".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def _hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    actual_digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(actual_digest, expected_digest)


def get_users() -> dict:
    data = _load_json(USERS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_users(users: dict) -> None:
    _save_json(USERS_FILE, users)


def get_allowed_users() -> list[str]:
    data = _load_json(ALLOWED_USERS_FILE, [])
    if not isinstance(data, list):
        return []
    cleaned = []
    for item in data:
        val = str(item).strip()
        if val.isdigit() and val not in cleaned:
            cleaned.append(val)
    return cleaned


def save_allowed_users(user_ids: list[str]) -> None:
    cleaned = []
    for item in user_ids:
        val = str(item).strip()
        if val.isdigit() and val not in cleaned:
            cleaned.append(val)
    _save_json(ALLOWED_USERS_FILE, cleaned)


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in_user"):
            return redirect(url_for("auth_page"))
        return view_func(*args, **kwargs)

    return wrapped


BASE_STYLES = """
:root {
  --bg-1: #070b14;
  --bg-2: #0f172a;
  --card: rgba(17, 25, 46, 0.88);
  --card-border: rgba(250, 204, 21, 0.24);
  --text: #f8fafc;
  --muted: #94a3b8;
  --gold: #facc15;
  --gold-2: #eab308;
  --cyan: #38bdf8;
  --danger: #f87171;
  --success: #4ade80;
  --input-bg: rgba(15, 23, 42, 0.9);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Bengali", sans-serif;
  color: var(--text);
  background:
    radial-gradient(circle at 15% 15%, rgba(250, 204, 21, 0.14), transparent 35%),
    radial-gradient(circle at 85% 20%, rgba(56, 189, 248, 0.14), transparent 38%),
    linear-gradient(145deg, var(--bg-1), var(--bg-2));
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.container {
  width: 100%;
  max-width: 560px;
}
.panel {
  background: var(--card);
  border: 1px solid var(--card-border);
  border-radius: 20px;
  padding: 26px;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(14px);
}
.badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--gold);
  background: rgba(250, 204, 21, 0.12);
  border: 1px solid rgba(250, 204, 21, 0.3);
  padding: 5px 12px;
  border-radius: 999px;
  margin-bottom: 12px;
}
.brand-title {
  margin: 0 0 8px;
  font-size: 24px;
  line-height: 1.3;
  letter-spacing: 0.3px;
  background: linear-gradient(90deg, #ffffff 0%, var(--gold) 55%, var(--cyan) 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}
.subtitle {
  margin: 0 0 20px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.5;
}
.tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  background: rgba(2, 6, 23, 0.65);
  padding: 6px;
  border-radius: 14px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  margin-bottom: 20px;
}
.tab-btn {
  border: 0;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  color: var(--muted);
  background: transparent;
  transition: all 0.2s ease;
}
.tab-btn.active {
  color: #090d16;
  background: linear-gradient(135deg, var(--gold), var(--gold-2));
  box-shadow: 0 6px 18px rgba(250, 204, 21, 0.28);
}
.form-box { display: none; }
.form-box.active { display: block; }
.field { margin-bottom: 14px; }
label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #e2e8f0;
  margin-bottom: 6px;
}
input[type="text"], input[type="password"] {
  width: 100%;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: var(--input-bg);
  color: var(--text);
  font-size: 15px;
  outline: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
input[type="text"]:focus, input[type="password"]:focus {
  border-color: var(--gold);
  box-shadow: 0 0 0 3px rgba(250, 204, 21, 0.16);
}
.btn {
  width: 100%;
  border: 0;
  border-radius: 12px;
  padding: 12px 16px;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  color: #070b14;
  background: linear-gradient(135deg, var(--gold), var(--cyan));
  transition: transform 0.15s ease, opacity 0.2s ease;
}
.btn:hover { opacity: 0.95; transform: translateY(-1px); }
.btn-sm {
  width: auto;
  padding: 8px 12px;
  font-size: 13px;
  border-radius: 10px;
}
.btn-danger {
  background: rgba(248, 113, 113, 0.16);
  color: var(--danger);
  border: 1px solid rgba(248, 113, 113, 0.35);
}
.alert {
  padding: 12px 14px;
  border-radius: 12px;
  margin-bottom: 16px;
  font-size: 14px;
  line-height: 1.45;
  border: 1px solid transparent;
}
.alert-error {
  background: rgba(248, 113, 113, 0.14);
  border-color: rgba(248, 113, 113, 0.35);
  color: #fecaca;
}
.alert-success {
  background: rgba(74, 222, 128, 0.14);
  border-color: rgba(74, 222, 128, 0.35);
  color: #bbf7d0;
}
.topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 16px;
  margin-bottom: 18px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.18);
}
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--success);
  background: rgba(74, 222, 128, 0.12);
  border: 1px solid rgba(74, 222, 128, 0.3);
  padding: 6px 12px;
  border-radius: 999px;
}
.section-card {
  background: rgba(2, 6, 23, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 16px;
  padding: 18px;
  margin-bottom: 16px;
}
.section-title {
  margin: 0 0 8px;
  font-size: 17px;
  color: var(--gold);
}
.inline-form {
  display: flex;
  gap: 10px;
  margin-top: 12px;
}
.inline-form input { flex: 1; }
.id-list {
  list-style: none;
  padding: 0;
  margin: 14px 0 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.id-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.95);
  border: 1px solid rgba(148, 163, 184, 0.2);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px;
}
.empty-note {
  color: var(--muted);
  font-size: 14px;
  margin: 12px 0 0;
}
.logout-link {
  color: var(--cyan);
  text-decoration: none;
  font-weight: 600;
  font-size: 14px;
}
.logout-link:hover { text-decoration: underline; }
"""

AUTH_TEMPLATE = """
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ brand_title }}</title>
  <style>{{ styles }}</style>
</head>
<body>
  <div class="container">
    <div class="panel">
      <div class="badge">PREMIUM CLOUD PANEL</div>
      <h1 class="brand-title">{{ brand_title }}</h1>
      <p class="subtitle">লগইন করুন অথবা নতুন অ্যাকাউন্ট রেজিস্ট্রেশন করে ড্যাশবোর্ডে প্রবেশ করুন।</p>

      {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
          {% for category, msg in messages %}
            <div class="alert alert-{{ 'success' if category == 'success' else 'error' }}">{{ msg }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      <div class="tabs">
        <button type="button" class="tab-btn {{ 'active' if active_tab == 'login' else '' }}" id="tab-login" onclick="switchTab('login')">লগইন</button>
        <button type="button" class="tab-btn {{ 'active' if active_tab == 'register' else '' }}" id="tab-register" onclick="switchTab('register')">রেজিস্ট্রেশন</button>
      </div>

      <div class="form-box {{ 'active' if active_tab == 'login' else '' }}" id="box-login">
        <form method="post" action="{{ url_for('login') }}">
          <div class="field">
            <label for="login-username">ইউজার্নেম</label>
            <input type="text" id="login-username" name="username" placeholder="আপনার ইউজার্নেম লিখুন" required>
          </div>
          <div class="field">
            <label for="login-password">পাসওয়ার্ড</label>
            <input type="password" id="login-password" name="password" placeholder="আপনার পাসওয়ার্ড লিখুন" required>
          </div>
          <button type="submit" class="btn">লগইন করুন</button>
        </form>
      </div>

      <div class="form-box {{ 'active' if active_tab == 'register' else '' }}" id="box-register">
        <form method="post" action="{{ url_for('register') }}">
          <div class="field">
            <label for="reg-username">নতুন ইউজার্নেম</label>
            <input type="text" id="reg-username" name="username" placeholder="কমপক্ষে ৩ অক্ষরের ইউজার্নেম" required>
          </div>
          <div class="field">
            <label for="reg-password">নতুন পাসওয়ার্ড</label>
            <input type="password" id="reg-password" name="password" placeholder="কমপক্ষে ৬ অক্ষরের পাসওয়ার্ড" required>
          </div>
          <div class="field">
            <label for="reg-confirm">পাসওয়ার্ড নিশ্চিত করুন</label>
            <input type="password" id="reg-confirm" name="confirm_password" placeholder="আবার একই পাসওয়ার্ড লিখুন" required>
          </div>
          <button type="submit" class="btn">অ্যাকাউন্ট রেজিস্ট্রেশন করুন</button>
        </form>
      </div>
    </div>
  </div>

  <script>
    function switchTab(tab) {
      const isLogin = tab === 'login';
      document.getElementById('tab-login').classList.toggle('active', isLogin);
      document.getElementById('tab-register').classList.toggle('active', !isLogin);
      document.getElementById('box-login').classList.toggle('active', isLogin);
      document.getElementById('box-register').classList.toggle('active', !isLogin);
    }
  </script>
</body>
</html>
"""

DASHBOARD_TEMPLATE = """
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ brand_title }}</title>
  <style>{{ styles }}</style>
</head>
<body>
  <div class="container">
    <div class="panel">
      <div class="topbar">
        <div>
          <div class="status-pill">● সিস্টেম লাইভ | {{ current_user }}</div>
        </div>
        <a class="logout-link" href="{{ url_for('logout') }}">লগআউট</a>
      </div>

      <h1 class="brand-title">{{ brand_title }}</h1>
      <p class="subtitle">ড্যাশবোর্ডে লগইন সফল হয়েছে। নিচ থেকে সম্মতিপ্রাপ্ত Telegram user ID পরিচালনা করুন।</p>

      {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
          {% for category, msg in messages %}
            <div class="alert alert-{{ 'success' if category == 'success' else 'error' }}">{{ msg }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      <div class="section-card">
        <h2 class="section-title">সম্মতিপ্রাপ্ত Telegram user ID</h2>
        <p class="subtitle" style="margin-bottom: 10px;">বট শুধু এই তালিকায় থাকা এবং সম্মতি দেওয়া ব্যক্তিদের উত্তর দেবে।</p>

        <form method="post" action="{{ url_for('add_telegram_user') }}" class="inline-form">
          <input type="text" name="telegram_user_id" inputmode="numeric" pattern="[0-9]+" placeholder="যেমন: 123456789" required>
          <button type="submit" class="btn btn-sm">যুক্ত করুন</button>
        </form>

        {% if allowed_users %}
          <ul class="id-list">
            {% for uid in allowed_users %}
              <li class="id-item">
                <span>{{ uid }}</span>
                <form method="post" action="{{ url_for('remove_telegram_user') }}" style="margin:0;">
                  <input type="hidden" name="telegram_user_id" value="{{ uid }}">
                  <button type="submit" class="btn btn-sm btn-danger">মুছুন</button>
                </form>
              </li>
            {% endfor %}
          </ul>
        {% else %}
          <p class="empty-note">এখনও কোনো Telegram user ID যুক্ত করা হয়নি।</p>
        {% endif %}
      </div>
    </div>
  </div>
</body>
</html>
"""


@app.route("/", methods=["GET"])
def index():
    if session.get("logged_in_user"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("auth_page"))


@app.route("/auth", methods=["GET"])
def auth_page():
    if session.get("logged_in_user"):
        return redirect(url_for("dashboard"))
    tab = request.args.get("tab", "login")
    if tab not in ("login", "register"):
        tab = "login"
    return render_template_string(
        AUTH_TEMPLATE,
        brand_title=BRAND_TITLE,
        styles=BASE_STYLES,
        active_tab=tab,
    )


@app.route("/login", methods=["POST"])
def login():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    if not username or not password:
        flash("ইউজার্নেম এবং পাসওয়ার্ড উভয়ই দিন।", "error")
        return redirect(url_for("auth_page", tab="login"))

    users = get_users()
    stored_hash = users.get(username)

    valid_registered_user = bool(stored_hash and _verify_password(password, stored_hash))
    valid_env_admin = bool(
        ADMIN_PASSWORD
        and username.lower() in ("admin", "mizan")
        and hmac.compare_digest(password, ADMIN_PASSWORD)
    )

    if valid_registered_user or valid_env_admin:
        session.clear()
        session["logged_in_user"] = username
        flash("ড্যাশবোর্ডে লগইন সফল হয়েছে।", "success")
        return redirect(url_for("dashboard"))

    flash("ইউজার্নেম অথবা পাসওয়ার্ড সঠিক নয়।", "error")
    return redirect(url_for("auth_page", tab="login"))


@app.route("/register", methods=["POST"])
def register():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    if len(username) < 3:
        flash("ইউজার্নেম অন্তত ৩ অক্ষরের হতে হবে।", "error")
        return redirect(url_for("auth_page", tab="register"))

    if len(password) < 6:
        flash("পাসওয়ার্ড অন্তত ৬ অক্ষরের হতে হবে।", "error")
        return redirect(url_for("auth_page", tab="register"))

    if password != confirm_password:
        flash("দুটি পাসওয়ার্ড এক হয়নি। আবার চেষ্টা করুন।", "error")
        return redirect(url_for("auth_page", tab="register"))

    users = get_users()
    if username in users or username.lower() in ("admin", "mizan"):
        flash("এই ইউজার্নেমটি ইতিমধ্যে ব্যবহৃত হচ্ছে। অন্য একটি ইউজার্নেম দিন।", "error")
        return redirect(url_for("auth_page", tab="register"))

    users[username] = _hash_password(password)
    save_users(users)

    session.clear()
    session["logged_in_user"] = username
    flash("রেজিস্ট্রেশন সফল হয়েছে! আপনার অ্যাকাউন্টে লগইন করা হয়েছে।", "success")
    return redirect(url_for("dashboard"))


@app.route("/dashboard", methods=["GET"])
@login_required
def dashboard():
    return render_template_string(
        DASHBOARD_TEMPLATE,
        brand_title=BRAND_TITLE,
        styles=BASE_STYLES,
        current_user=session.get("logged_in_user"),
        allowed_users=get_allowed_users(),
    )


@app.route("/users/add", methods=["POST"])
@login_required
def add_telegram_user():
    raw_id = (request.form.get("telegram_user_id") or "").strip()
    if not raw_id.isdigit():
        flash("সঠিক সংখ্যাযুক্ত Telegram user ID দিন।", "error")
        return redirect(url_for("dashboard"))

    allowed = get_allowed_users()
    if raw_id in allowed:
        flash("এই Telegram user ID ইতিমধ্যে তালিকায় আছে।", "error")
        return redirect(url_for("dashboard"))

    allowed.append(raw_id)
    save_allowed_users(allowed)
    flash(f"Telegram user ID ({raw_id}) সফলভাবে যুক্ত হয়েছে।", "success")
    return redirect(url_for("dashboard"))


@app.route("/users/remove", methods=["POST"])
@login_required
def remove_telegram_user():
    raw_id = (request.form.get("telegram_user_id") or "").strip()
    allowed = get_allowed_users()
    if raw_id in allowed:
        allowed.remove(raw_id)
        save_allowed_users(allowed)
        flash(f"Telegram user ID ({raw_id}) তালিকা থেকে মুছে ফেলা হয়েছে।", "success")
    return redirect(url_for("dashboard"))


@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    flash("আপনি সফলভাবে লগআউট হয়েছেন।", "success")
    return redirect(url_for("auth_page", tab="login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)ZAN Telegram Dashboard — safer GitHub-ready starter.

The Telegram listener only responds to numeric Telegram user IDs that have
explicitly opted in and are listed in APPROVED_USER_IDS.
Keep all credentials in your hosting provider's environment variables.
"""
import os

from flask import Flask, redirect, render_template_string, request, session, url_for
from telethon import TelegramClient, events
from telethon.sessions import StringSession

APP_TITLE = "[MIZAN]➳‖(7X™)"
app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("Please set SECRET_KEY in your environment.")

DASHBOARD_USERNAME = os.environ.get("DASHBOARD_USERNAME", "admin")
DASHBOARD_PASSWORD = os.environ.get("DASHBOARD_PASSWORD")
if not DASHBOARD_PASSWORD:
    raise RuntimeError("Please set DASHBOARD_PASSWORD in your environment.")

APPROVED_USER_IDS = {
    int(item.strip())
    for item in os.environ.get("APPROVED_USER_IDS", "").split(",")
    if item.strip().isdigit()
}

PAGE = """
<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }}</title>
<style>
*{box-sizing:border-box}body{font-family:system-ui,sans-serif;background:#0f172a;
color:#e2e8f0;max-width:720px;margin:35px auto;padding:16px}
main{background:#1e293b;border:1px solid #334155;border-radius:14px;padding:22px}
input{display:block;width:100%;padding:11px;margin:10px 0 15px;border-radius:8px;
border:1px solid #475569;background:#0f172a;color:white}
button{padding:11px 16px;border:0;border-radius:8px;background:#0284c7;color:white;
font-weight:700}a{color:#38bdf8}small{color:#94a3b8}
</style>
</head>
<body><main>
<h2>{{ title }}</h2>
{% if error %}<p>{{ error }}</p>{% endif %}
{% if logged_in %}
<p>ড্যাশবোর্ডে লগইন সফল হয়েছে।</p>
<p>সম্মতিপ্রাপ্ত Telegram user ID: {{ approved_ids }}</p>
<p><small>বট শুধু এই তালিকায় থাকা এবং সম্মতি দেওয়া ব্যক্তিদের উত্তর দেবে।</small></p>
<a href="{{ url_for('logout') }}">লগআউট</a>
{% else %}
<form method="post">
<label>ইউজারনেম</label>
<input name="username" required autocomplete="username">
<label>পাসওয়ার্ড</label>
<input name="password" type="password" required autocomplete="current-password">
<button type="submit">লগইন</button>
</form>
{% endif %}
</main></body></html>
"""


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == DASHBOARD_USERNAME and password == DASHBOARD_PASSWORD:
            session["logged_in"] = True
            return redirect(url_for("index"))
        error = "ইউজারনেম অথবা পাসওয়ার্ড সঠিক নয়।"

    logged_in = bool(session.get("logged_in"))
    return render_template_string(
        PAGE,
        title=APP_TITLE,
        error=error,
        logged_in=logged_in,
        approved_ids=", ".join(map(str, sorted(APPROVED_USER_IDS))),
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


async def run_telegram_listener():
    """Run separately as a worker after setting Telegram environment values."""
    api_id = int(os.environ["TG_API_ID"])
    api_hash = os.environ["TG_API_HASH"]
    session_string = os.environ["TG_SESSION"]

    client = TelegramClient(StringSession(session_string), api_id, api_hash)

    @client.on(events.NewMessage(incoming=True))
    async def reply_to_opted_in_contact(event):
        if not event.is_private:
            return

        sender = await event.get_sender()
        if not sender or getattr(sender, "bot", False):
            return

        if sender.id not in APPROVED_USER_IDS:
            return

        if event.raw_text:
            await event.reply(
                "আপনার বার্তার জন্য ধন্যবাদ। কীভাবে সাহায্য করতে পারি?"
            )

    await client.start()
    print("Telegram listener started.")
    await client.run_until_disconnected()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
