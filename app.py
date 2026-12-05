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
  padding: 20px 12px;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Bengali", sans-serif;
  background-color: #d9e6d5;
  background-image:
    radial-gradient(circle at 18px 18px, rgba(55, 92, 62, 0.14) 2px, transparent 2.5px),
    radial-gradient(circle at 46px 46px, rgba(36, 129, 207, 0.12) 2px, transparent 2.5px);
  background-size: 64px 64px;
  color: #111827;
}
.wrap {
  max-width: 560px;
  margin: 0 auto;
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 20px;
  box-shadow: 0 6px 20px rgba(15, 23, 42, 0.12);
}
.brand {
  margin: 0 0 6px;
  font-size: 21px;
  color: #111827;
  font-weight: 800;
}
.sub {
  margin: 0 0 16px;
  font-size: 14px;
  color: #1f2937;
  line-height: 1.55;
}
.nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-bottom: 12px;
  margin-bottom: 16px;
  border-bottom: 1px solid #e2e8f0;
}
.nav-links {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.pill {
  background: #e7f5ec;
  color: #14532d;
  border: 1px solid #86efac;
  padding: 5px 11px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}
.nav-btn {
  text-decoration: none;
  padding: 7px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 700;
  background: #f1f5f9;
  color: #111827;
  border: 1px solid #cbd5e1;
}
.nav-btn.active {
  background: #2481cf;
  color: #ffffff;
  border-color: #2481cf;
}
.nav-btn.danger {
  background: #fef2f2;
  color: #991b1b;
  border-color: #fca5a5;
}
.card {
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 12px;
  padding: 15px;
  margin-bottom: 15px;
}
.card h2 {
  margin: 0 0 8px;
  font-size: 16px;
  color: #111827;
  font-weight: 800;
}
label {
  display: block;
  margin: 12px 0 6px;
  font-size: 13px;
  font-weight: 700;
  color: #111827;
}
input[type="text"], input[type="password"], textarea {
  width: 100%;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1.5px solid #64748b;
  background: #ffffff;
  color: #111827;
  font-size: 14px;
  font-weight: 500;
  font-family: inherit;
}
input[type="text"]::placeholder,
input[type="password"]::placeholder,
textarea::placeholder {
  color: #6b7280;
}
input[type="text"]:focus,
input[type="password"]:focus,
textarea:focus {
  outline: none;
  border-color: #2481cf;
  box-shadow: 0 0 0 3px rgba(36, 129, 207, 0.18);
}
textarea { min-height: 90px; resize: vertical; }
button {
  margin-top: 12px;
  padding: 10px 14px;
  border: 1px solid #2481cf;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  background: #2481cf;
  color: #ffffff;
}
button.btn-blue {
  background: #1d6fb3;
  border-color: #1d6fb3;
  color: #ffffff;
  margin-left: 8px;
}
button.btn-del {
  margin-top: 0;
  padding: 6px 10px;
  font-size: 
