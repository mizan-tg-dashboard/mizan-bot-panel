"""
MIZAN Telegram Dashboard — safer GitHub-ready starter.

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
