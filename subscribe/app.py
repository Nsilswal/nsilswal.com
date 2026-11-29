"""Email subscriptions for nsilswal.com.

Routes:
  POST /subscribe          form post from the site (field: email)
  GET  /confirm?t=TOKEN    double opt-in confirmation
  GET  /unsubscribe?t=TOKEN
  POST /notify             called by the deploy workflow; emails new posts once
  GET  /health

Env: RESEND_API_KEY, NOTIFY_SECRET, FROM_EMAIL, BASE_URL, SITE_URL, DB_PATH
"""
import hmac
import html
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from contextlib import closing

from flask import Flask, Response, request

app = Flask(__name__)

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
NOTIFY_SECRET = os.environ.get("NOTIFY_SECRET", "")
FROM_EMAIL = os.environ.get("FROM_EMAIL", "Nirvan Silswal <posts@email.nsilswal.com>")
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
SITE_URL = os.environ.get("SITE_URL", "https://nsilswal.com").rstrip("/")
DB_PATH = os.environ.get("DB_PATH", "/data/subscribers.db")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
NTFY_INCLUDE_EMAIL = os.environ.get("NTFY_INCLUDE_EMAIL") == "1"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with closing(db()) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS subscribers (
            email TEXT PRIMARY KEY,
            token TEXT UNIQUE NOT NULL,
            confirmed INTEGER NOT NULL DEFAULT 0,
            created REAL NOT NULL,
            last_confirm_sent REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS sent_posts (guid TEXT PRIMARY KEY, sent REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
        """)


init_db()


def page(title, msg):
    body = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · Nirvan Silswal</title>
<link rel="stylesheet" href="{SITE_URL}/style.css"></head><body>
<div id="menu"><a class="title" href="{SITE_URL}/">Nirvan Silswal</a></div>
<div id="content"><h1>{html.escape(title)}</h1><p>{msg}</p>
<p><a href="{SITE_URL}/">Back to the site</a></p></div></body></html>"""
    return Response(body, mimetype="text/html")


def send(messages):
    """Send via Resend. messages: list of dicts. Batches of 100."""
    for i in range(0, len(messages), 100):
        chunk = messages[i:i + 100]
        url = "https://api.resend.com/emails" if len(chunk) == 1 else "https://api.resend.com/emails/batch"
        payload = chunk[0] if len(chunk) == 1 else chunk
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), method="POST",
            headers={"Authorization": f"Bearer {RESEND_API_KEY}",
                     "Content-Type": "application/json",
                     "User-Agent": "nsilswal-subscribe/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()


def ping_owner(event, email):
    """Push notification to the site owner via ntfy.sh. Never blocks or fails the request."""
    if not NTFY_TOPIC:
        return
    with closing(db()) as c:
        total = c.execute("SELECT COUNT(*) FROM subscribers WHERE confirmed=1").fetchone()[0]
    who = f" ({email})" if NTFY_INCLUDE_EMAIL else ""
    msg = f"{event}{who}. Confirmed subscribers: {total}"

    def go():
        try:
            req = urllib.request.Request(f"https://ntfy.sh/{NTFY_TOPIC}", data=msg.encode(), method="POST",
                                         headers={"Title": "nsilswal.com", "Tags": "email"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


@app.post("/subscribe")
def subscribe():
    if request.form.get("website"):  # honeypot: bots fill every field
        return page("Check your email", "If that address is valid, a confirmation link is on its way.")
    email = (request.form.get("email") or "").strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 254:
        return page("Hmm", "That doesn't look like an email address."), 400

    now = time.time()
    with closing(db()) as c, c:
        row = c.execute("SELECT * FROM subscribers WHERE email=?", (email,)).fetchone()
        if row and row["confirmed"]:
            return page("Already subscribed", "You're already on the list.")
        if row and now - row["last_confirm_sent"] < 600:
            return page("Check your email", "A confirmation link was sent recently. Check your inbox and spam folder.")
        token = row["token"] if row else secrets.token_urlsafe(24)
        if not row:
            c.execute("INSERT INTO subscribers (email, token, created) VALUES (?,?,?)", (email, token, now))
        c.execute("UPDATE subscribers SET last_confirm_sent=? WHERE email=?", (now, email))

    link = f"{BASE_URL}/confirm?t={token}"
    send([{
        "from": FROM_EMAIL, "to": [email],
        "subject": "Confirm your subscription to nsilswal.com",
        "text": f"Click to confirm you want new posts from nsilswal.com by email:\n\n{link}\n\n"
                f"If you didn't ask for this, ignore this email.\n",
    }])
    return page("Check your email", "Click the link in the email to confirm. Check spam if you don't see it.")


@app.get("/confirm")
def confirm():
    t = request.args.get("t", "")
    with closing(db()) as c, c:
        row = c.execute("SELECT email, confirmed FROM subscribers WHERE token=?", (t,)).fetchone()
        cur = c.execute("UPDATE subscribers SET confirmed=1 WHERE token=?", (t,))
    if cur.rowcount:
        if not row["confirmed"]:
            ping_owner("New subscriber", row["email"])
        return page("Subscribed", "Thanks. You'll get an email when I post something new.")
    return page("Link not valid", "This link has expired or is wrong. Try subscribing again."), 404


@app.route("/unsubscribe", methods=["GET", "POST"])
def unsubscribe():
    t = request.args.get("t", "")
    with closing(db()) as c, c:
        row = c.execute("SELECT email, confirmed FROM subscribers WHERE token=?", (t,)).fetchone()
        c.execute("DELETE FROM subscribers WHERE token=?", (t,))
    if row and row["confirmed"]:
        ping_owner("Unsubscribed", row["email"])
    return page("Unsubscribed", "You won't get any more emails.")


def fetch_feed():
    req = urllib.request.Request(f"{SITE_URL}/feed.xml?nocache={int(time.time())}",
                                 headers={"User-Agent": "nsilswal-subscribe/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    return [{k: (item.findtext(k) or "").strip() for k in ("title", "link", "guid", "description")}
            for item in root.iter("item")]


@app.post("/notify")
def notify():
    auth = request.headers.get("Authorization", "")
    if not NOTIFY_SECRET or not hmac.compare_digest(auth, f"Bearer {NOTIFY_SECRET}"):
        return {"error": "unauthorized"}, 401
    posts = fetch_feed()
    now = time.time()
    with closing(db()) as c, c:
        baselined = c.execute("SELECT v FROM meta WHERE k='baselined'").fetchone()
        sent = {r["guid"] for r in c.execute("SELECT guid FROM sent_posts")}
        new = [p for p in posts if p["guid"] and p["guid"] not in sent]
        if not baselined:
            # First run: record existing posts without emailing them.
            c.executemany("INSERT OR IGNORE INTO sent_posts VALUES (?,?)", [(p["guid"], now) for p in posts])
            c.execute("INSERT INTO meta VALUES ('baselined', '1')")
            return {"baselined": len(posts)}
        subs = c.execute("SELECT email, token FROM subscribers WHERE confirmed=1").fetchall()

    emailed = []
    for p in reversed(new):  # oldest first
        msgs = []
        for s in subs:
            unsub = f"{BASE_URL}/unsubscribe?t={s['token']}"
            msgs.append({
                "from": FROM_EMAIL, "to": [s["email"]],
                "subject": p["title"],
                "text": f"{p['title']}\n\n{p['description']}\n\nRead it: {p['link']}\n\n"
                        f"--\nYou subscribed to new posts on nsilswal.com.\nUnsubscribe: {unsub}\n",
                "headers": {"List-Unsubscribe": f"<{unsub}>",
                            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"},
            })
        send(msgs)
        with closing(db()) as c, c:
            c.execute("INSERT OR IGNORE INTO sent_posts VALUES (?,?)", (p["guid"], time.time()))
        emailed.append(p["title"])
    return {"emailed_posts": emailed, "subscribers": len(subs)}


@app.get("/health")
def health():
    return {"ok": True}
