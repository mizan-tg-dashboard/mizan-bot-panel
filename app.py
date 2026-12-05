import hashlib
import hmac
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from functools import wraps
from pathlib import Path
from flask import Flask, flash, jsonify, redirect, render_template_string, request, session, url_for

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
ALLOWED_USERS_FILE = DATA_DIR / "allowed_users.json"
BOT_CONFIG_FILE = DATA_DIR / "bot_config.json"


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


def get_bot_config() -> dict:
    data = _load_json(BOT_CONFIG_FILE, {})
    if not isinstance(data, dict):
        data = {}
    token = (str(data.get("bot_token") or "")).strip() or ENV_BOT_TOKEN
    reply_text = (str(data.get("auto_reply_text") or "")).strip() or (
        f"স্বাগতম! {BRAND_TITLE} অটো-রিপ্লাই সিস্টেম সক্রিয় আছে।"
    )
    denied_text = (str(data.get("denied_text") or "")).strip() or (
        "দুঃখিত, আপনি সম্মতিপ্রাপ্ত তালিকায় নেই।"
    )
    enabled = bool(data.get("auto_reply_enabled", True))
    return {
        "bot_token": token,
        "auto_reply_enabled": enabled,
        "auto_reply_text": reply_text,
        "denied_text": denied_text,
    }


def save_bot_config(cfg: dict) -> None:
    _save_json(BOT_CONFIG_FILE, cfg)


def _tg_api_call(token: str, method: str, payload: dict) -> tuple[bool, dict]:
    if not token:
        return False, {"description": "BOT_TOKEN সেট করা নেই।"}
    url = f"https://api.telegram.org/bot{token}/{method}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            parsed = json.loads(raw) if raw else {}
            return bool(parsed.get("ok")), parsed
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode("utf-8"))
        except Exception:
            err_body = {"description": str(e)}
        return False, err_body
    except Exception as e:
        return False, {"description": str(e)}


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("logged_in_user"):
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "message": "লগইন প্রয়োজন।"}), 401
            return redirect(url_for("auth_page"))
        return view_func(*args, **kwargs)

    return wrapped


BASE_STYLES = """
:root {
  --bg-1: #070b14;
  --bg-2: #0f172a;
  --card: rgba(17, 25, 46, 0.9);
  --card-border: rgba(250, 204, 21, 0.25);
  --text: #f8fafc;
  --muted: #94a3b8;
  --gold: #facc15;
  --gold-2: #eab308;
  --cyan: #38bdf8;
  --danger: #f87171;
  --success: #4ade80;
  --input-bg: rgba(15, 23, 42, 0.92);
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
  max-width: 600px;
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
  margin: 0 0 18px;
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
input[type="text"], input[type="password"], textarea {
  width: 100%;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: var(--input-bg);
  color: var(--text);
  font-size: 15px;
  outline: none;
  font-family: inherit;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
textarea { min-height: 78px; resize: vertical; }
input:focus, textarea:focus {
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
.btn-secondary {
  background: rgba(56, 189, 248, 0.16);
  color: var(--cyan);
  border: 1px solid rgba(56, 189, 248, 0.35);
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
.checkbox-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  font-size: 14px;
}
.btn-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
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
        <div class="status-pill">● সিস্টেম লাইভ | {{ current_user }}</div>
        <a class="logout-link" href="{{ url_for('logout') }}">লগআউট</a>
      </div>

      <h1 class="brand-title">{{ brand_title }}</h1>
      <p class="subtitle">এই ড্যাশবোর্ড পেজ থেকেই সম্মতিপ্রাপ্ত Telegram user ID এবং বট অটো-রিপ্লাই পরিচালনা করুন।</p>

      <div id="live-alert-box"></div>

      <div class="section-card">
        <h2 class="section-title">সম্মতিপ্রাপ্ত Telegram user ID</h2>
        <p class="subtitle" style="margin-bottom: 10px;">বট শুধু এই তালিকায় থাকা এবং সম্মতি দেওয়া ব্যক্তিদের উত্তর দেবে।</p>

        <form id="add-user-form" class="inline-form">
          <input type="text" id="tg-user-input" name="telegram_user_id" inputmode="numeric" pattern="[0-9]+" placeholder="যেমন: 7512014637" required>
          <button type="submit" class="btn btn-sm">যুক্ত করুন</button>
        </form>

        <div id="allowed-users-container"></div>
      </div>

      <div class="section-card">
        <h2 class="section-title">টেলিগ্রাম বট ও অটো-রিপ্লাই সেটিংস</h2>
        <p class="subtitle" style="margin-bottom: 12px;">বট টোকেন সংরক্ষণ, অটো-রিপ্লাই বার্তা এবং Webhook সেটআপ করুন।</p>

        <form id="bot-config-form">
          <div class="field">
            <label for="bot-token-input">Bot Token</label>
            <input type="password" id="bot-token-input" name="bot_token" value="{{ bot_config.bot_token }}" placeholder="123456789:ABCdef...">
          </div>

          <div class="checkbox-row">
            <input type="checkbox" id="auto-reply-enabled" name="auto_reply_enabled" {{ 'checked' if bot_config.auto_reply_enabled else '' }}>
            <label for="auto-reply-enabled" style="margin:0; cursor:pointer;">অটো-রিপ্লাই সক্রিয় রাখুন</label>
          </div>

          <div class="field">
            <label for="auto-reply-text">সম্মতিপ্রাপ্ত ইউজারের জন্য অটো-রিপ্লাই মেসেজ</label>
            <textarea id="auto-reply-text" name="auto_reply_text" required>{{ bot_config.auto_reply_text }}</textarea>
          </div>

          <div class="field">
            <label for="denied-text">তালিকার বাইরের ইউজারের জন্য বার্তা</label>
            <input type="text" id="denied-text" name="denied_text" value="{{ bot_config.denied_text }}" required>
          </div>

          <div class="btn-row">
            <button type="submit" class="btn btn-sm">সেটিংস সেভ করুন</button>
            <button type="button" id="set-webhook-btn" class="btn btn-sm btn-secondary">Webhook চালু করুন</button>
          </div>
        </form>
      </div>
    </div>
  </div>

  <script>
    let allowedUsers = {{ allowed_users | tojson }};

    function showAlert(message, type = "success") {
      const box = document.getElementById("live-alert-box");
      const cls = type === "success" ? "alert-success" : "alert-error";
      box.innerHTML = `<div class="alert ${cls}">${escapeHtml(message)}</div>`;
    }

    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    function renderUsersList() {
      const container = document.getElementById("allowed-users-container");
      if (!allowedUsers || allowedUsers.length === 0) {
        container.innerHTML = `<p class="empty-note">এখনও কোনো Telegram user ID যুক্ত করা হয়নি।</p>`;
        return;
      }
      const items = allowedUsers.map(uid => `
        <li class="id-item">
          <span>${escapeHtml(uid)}</span>
          <button type="button" class="btn btn-sm btn-danger" onclick="removeUser('${escapeHtml(uid)}')">মুছুন</button>
        </li>
      `).join("");
      container.innerHTML = `<ul class="id-list">${items}</ul>`;
    }

    document.getElementById("add-user-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("tg-user-input");
      const uid = input.value.trim();
      const res = await fetch("/api/users/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ telegram_user_id: uid })
      });
      const data = await res.json();
      if (data.ok) {
        allowedUsers = data.allowed_users;
        renderUsersList();
        input.value = "";
        showAlert(data.message, "success");
      } else {
        showAlert(data.message || "যুক্ত করা যায়নি।", "error");
      }
    });

    async function removeUser(uid) {
      const res = await fetch("/api/users/remove", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ telegram_user_id: uid })
      });
      const data = await res.json();
      if (data.ok) {
        allowedUsers = data.allowed_users;
        renderUsersList();
        showAlert(data.message, "success");
      } else {
        showAlert(data.message || "মুছা যায়নি।", "error");
      }
    }

    document.getElementById("bot-config-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        bot_token: document.getElementById("bot-token-input").value.trim(),
        auto_reply_enabled: document.getElementById("auto-reply-enabled").checked,
        auto_reply_text: document.getElementById("auto-reply-text").value,
        denied_text: document.getElementById("denied-text").value.trim()
      };
      const res = await fetch("/api/bot-config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      showAlert(data.message, data.ok ? "success" : "error");
    });

    document.getElementById("set-webhook-btn").addEventListener("click", async () => {
      const webhookUrl = `${window.location.origin}/webhook`;
      const res = await fetch("/api/set-webhook", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ webhook_url: webhookUrl })
      });
      const data = await res.json();
      showAlert(data.message, data.ok ? "success" : "error");
    });

    renderUsersList();
  </script>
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
        bot_config=get_bot_config(),
    )


@app.route("/api/users/add", methods=["POST"])
@login_required
def api_add_telegram_user():
    data = request.get_json(silent=True) or {}
    raw_id = str(data.get("telegram_user_id") or "").strip()
    if not raw_id.isdigit():
        return jsonify({"ok": False, "message": "সঠিক সংখ্যাযুক্ত Telegram user ID দিন।"}), 400

    allowed = get_allowed_users()
    if raw_id in allowed:
        return jsonify({"ok": False, "message": "এই Telegram user ID ইতিমধ্যে তালিকায় আছে।"}), 400

    allowed.append(raw_id)
    save_allowed_users(allowed)
    return jsonify({
        "ok": True,
        "message": f"Telegram user ID ({raw_id}) সফলভাবে যুক্ত হয়েছে।",
        "allowed_users": allowed,
    })


@app.route("/api/users/remove", methods=["POST"])
@login_required
def api_remove_telegram_user():
    data = request.get_json(silent=True) or {}
    raw_id = str(data.get("telegram_user_id") or "").strip()
    allowed = get_allowed_users()
    if raw_id in allowed:
        allowed.remove(raw_id)
        save_allowed_users(allowed)
        return jsonify({
            "ok": True,
            "message": f"Telegram user ID ({raw_id}) তালিকা থেকে মুছে ফেলা হয়েছে।",
            "allowed_users": allowed,
        })
    return jsonify({"ok": False, "message": "আইডিটি তালিকায় পাওয়া যায়নি।"}), 404


@app.route("/api/bot-config", methods=["POST"])
@login_required
def api_save_bot_config():
    data = request.get_json(silent=True) or {}
    current = get_bot_config()
    new_token = str(data.get("bot_token") or "").strip() or current["bot_token"]
    enabled = bool(data.get("auto_reply_enabled", True))
    reply_text = str(data.get("auto_reply_text") or "").strip() or current["auto_reply_text"]
    denied_text = str(data.get("denied_text") or "").strip() or current["denied_text"]

    save_bot_config({
        "bot_token": new_token,
        "auto_reply_enabled": enabled,
        "auto_reply_text": reply_text,
        "denied_text": denied_text,
    })
    return jsonify({"ok": True, "message": "বট ও অটো-রিপ্লাই সেটিংস সেভ হয়েছে।"})


@app.route("/api/set-webhook", methods=["POST"])
@login_required
def api_set_webhook():
    cfg = get_bot_config()
    token = cfg["bot_token"]
    if not token:
        return jsonify({"ok": False, "message": "আগে Bot Token বসিয়ে সেটিংস সেভ করুন।"}), 400

    data = request.get_json(silent=True) or {}
    webhook_url = str(data.get("webhook_url") or "").strip() or f"{request.url_root.rstrip('/')}/webhook"
    ok, resp = _tg_api_call(token, "setWebhook", {"url": webhook_url})
    if ok:
        return jsonify({"ok": True, "message": f"Webhook সফলভাবে চালু হয়েছে: {webhook_url}"})
    return jsonify({"ok": False, "message": f"Webhook সেট করা যায়নি: {resp.get('description', 'অজানা ত্রুটি')}"}), 400


@app.route("/webhook", methods=["POST"])
def telegram_webhook():
    update = request.get_json(silent=True) or {}
    msg = update.get("message") or update.get("edited_message") or {}
    sender = msg.get("from") or {}
    chat = msg.get("chat") or {}

    user_id = str(sender.get("id") or "").strip()
    chat_id = chat.get("id")

    if not user_id or chat_id is None:
        return jsonify({"ok": True})

    cfg = get_bot_config()
    token = cfg["bot_token"]
    if not token or not cfg["auto_reply_enabled"]:
        return jsonify({"ok": True})

    allowed = get_allowed_users()
    if user_id in allowed:
        text_to_send = cfg["auto_reply_text"]
    else:
        text_to_send = cfg["denied_text"]

    _tg_api_call(token, "sendMessage", {
        "chat_id": chat_id,
        "text": text_to_send,
    })
    return jsonify({"ok": True})


@app.route("/logout", methods=["GET"])
def logout():
    session.clear()
    flash("আপনি সফলভাবে লগআউট হয়েছেন।", "success")
    return redirect(url_for("auth_page", tab="login"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)form>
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
    app.run(host="0.0.0.0", port=port)
