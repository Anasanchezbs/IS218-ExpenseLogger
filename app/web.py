"""The web app: a small WSGI application built with the Python standard library.

Flow: sign up / sign in -> log an expense -> it's saved -> private history -> account
settings (display name, password) -> sign out.
"""
import datetime
import html
import re
import sqlite3
import time
from http.cookies import SimpleCookie
from urllib.parse import parse_qs

from . import repository as repo
from .db import connect, init_db
from .money import InvalidAmount, format_cents, parse_amount_to_cents
from .security import hash_password, new_token, token_hash, verify_password
from .suggest import CATEGORIES, ChainSuggester, HistorySuggester, KeywordSuggester

COOKIE = "session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_NOTE = 200
MAX_NAME = 40
SESSION_SECONDS = 7 * 24 * 60 * 60  # a sign-in lasts 7 days, then you sign in again


class Response:
    def __init__(self, body="", status="200 OK", headers=None):
        self.body, self.status = body, status
        self.headers = headers or [("Content-Type", "text/html; charset=utf-8")]


def redirect(location, extra_headers=None):
    return Response("", "303 See Other", [("Location", location)] + (extra_headers or []))


def not_found():
    return Response(page("Not found", "<h1>Not found</h1><p><a href='/dashboard'>Back to dashboard</a></p>"),
                    "404 Not Found")


def e(text) -> str:
    """Escape anything from users before putting it in HTML."""
    return html.escape(str(text), quote=True)


def label_for(user):
    """What we call the user on screen: their display name, or their email if none is set."""
    return user["display_name"] or user["email"]


def page(title, body, user_label=None, csrf=None):
    nav = ""
    if user_label:
        nav = (f"<nav class='links'><span class='who'>Signed in as {e(user_label)}</span>"
               f"<a href='/dashboard'>Dashboard</a><a href='/account'>Account settings</a>"
               f"<form method='post' action='/logout' class='inline'><input type='hidden' name='csrf' value='{e(csrf)}'>"
               f"<button type='submit' class='ghost'>Sign out</button></form></nav>")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)} · Expense Logger</title>
<style>
:root{{--ink:#17233B;--muted:#5B6B82;--line:#E3E8F0;--bg:#F3F5F9;--card:#FFFFFF;--accent:#0E7C66;--accent-soft:#E3F4EF;--warn:#B42318;--warn-soft:#FDECEA}}
*{{box-sizing:border-box}}
body{{margin:0;font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
header.top{{background:var(--ink);color:#fff}}
header.top .bar{{max-width:1040px;margin:0 auto;padding:14px 24px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}}
.brand{{font-weight:800;font-size:1.15rem;letter-spacing:-.01em;color:#fff;text-decoration:none;display:flex;align-items:center;gap:10px;margin-right:auto}}
.brand .dot{{width:28px;height:28px;border-radius:8px;background:var(--accent);display:inline-grid;place-items:center;font-size:.95rem}}
nav.links{{display:flex;align-items:center;gap:16px;flex-wrap:wrap;font-size:.95rem}}
nav.links a{{color:#D7DEEA;text-decoration:none}} nav.links a:hover{{color:#fff;text-decoration:underline}}
nav.links .who{{color:#9FB0C8}}
main{{max-width:1040px;margin:0 auto;padding:32px 24px 56px}}
h1{{font-size:1.9rem;letter-spacing:-.02em;margin:0 0 20px}} h2{{font-size:1.15rem;margin:0 0 14px}}
a{{color:var(--accent)}}
.card,form:not(.inline){{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px;box-shadow:0 1px 2px rgba(23,35,59,.04),0 8px 24px rgba(23,35,59,.05)}}
form:not(.inline){{margin-bottom:24px}}
.card form:not(.inline){{border:0;box-shadow:none;padding:0;margin:0}}
form.inline{{display:inline;margin:0}}
label{{display:block;margin:14px 0 6px;font-weight:600;font-size:.92rem}}
input,select{{font:inherit;padding:10px 12px;width:100%;border:1px solid #CBD3DF;border-radius:10px;background:#FBFCFE;color:var(--ink)}}
input:focus,select:focus{{outline:3px solid #9AD8C8;outline-offset:1px;border-color:var(--accent)}}
button{{font:inherit;font-weight:600;padding:11px 18px;margin-top:18px;cursor:pointer;border:0;border-radius:10px;background:var(--accent);color:#fff}}
button:hover{{filter:brightness(1.08)}} button:focus-visible,a:focus-visible{{outline:3px solid #F2B705;outline-offset:2px}}
button.ghost{{margin:0;padding:7px 14px;background:transparent;color:#fff;border:1px solid #4A5B78}}
.error,.ok{{padding:12px 16px;border-radius:12px;margin:0 0 18px;font-weight:500}}
.error{{background:var(--warn-soft);color:var(--warn);border:1px solid #F5C2BC}}
.ok{{background:var(--accent-soft);color:#0B5C4C;border:1px solid #A9DCC9}}
.ok a{{color:#0B5C4C;font-weight:700}}
small{{display:block;color:var(--muted);margin-top:6px;font-size:.85rem}}
.grid{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start;margin-bottom:24px}}
@media (max-width:760px){{.grid{{grid-template-columns:1fr}}}}
.summary h2{{color:var(--muted);font-size:.95rem;font-weight:600;text-transform:uppercase;letter-spacing:.06em}}
.total{{display:block;font-size:2.8rem;font-weight:800;letter-spacing:-.03em;color:var(--ink);margin-top:4px}}
ul.cats{{list-style:none;padding:0;margin:18px 0 0}}
ul.cats li{{margin:12px 0 0;font-size:.95rem}}
ul.cats .row{{display:flex;justify-content:space-between}} ul.cats .amt{{font-weight:700}}
ul.cats .track{{height:8px;background:#EDF1F6;border-radius:99px;margin-top:6px;overflow:hidden}}
ul.cats .fill{{height:100%;background:var(--accent);border-radius:99px}}
table{{border-collapse:collapse;width:100%}} th,td{{padding:12px 10px;text-align:left;border-bottom:1px solid var(--line)}}
th{{font-size:.8rem;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}}
tr:last-child td{{border-bottom:0}} td:nth-child(4),th:nth-child(4){{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}}
td:nth-child(2){{color:var(--muted)}} td a{{text-decoration:none;font-weight:600}}
.narrow{{max-width:440px;margin:24px auto 0}}
.empty{{color:var(--muted)}}
</style></head><body><header class="top"><div class="bar"><a class="brand" href="/"><span class="dot">$</span>Expense Logger</a>{nav}</div></header><main>{body}</main></body></html>"""


class App:
    """A WSGI application. `db_path` is the SQLite file that stores everything."""

    def __init__(self, db_path="expenses.db", secure_cookies=False,
                 session_seconds=SESSION_SECONDS, clock=time.time):
        self.db_path = db_path
        self.secure_cookies = secure_cookies
        self.session_seconds = session_seconds
        self.clock = clock  # tests swap in a fake clock to check expiry without waiting 7 days
        init_db(db_path)

    # ---- WSGI entry point ----
    def __call__(self, environ, start_response):
        conn = connect(self.db_path)
        try:
            resp = self.route(conn, environ)
        finally:
            conn.close()
        headers = resp.headers + [("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY")]
        start_response(resp.status, headers)
        return [resp.body.encode("utf-8")]

    # ---- helpers ----
    @staticmethod
    def form(environ):
        try:
            size = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            size = 0
        raw = environ["wsgi.input"].read(size).decode("utf-8") if size else ""
        return {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}

    @staticmethod
    def query(environ):
        return {k: v[0] for k, v in parse_qs(environ.get("QUERY_STRING", "")).items()}

    def current_session(self, conn, environ):
        """Returns (session, user, expired). expired=True means a real sign-in ran out of time."""
        cookie = SimpleCookie(environ.get("HTTP_COOKIE", ""))
        if COOKIE not in cookie:
            return None, None, False
        session = repo.get_session(conn, token_hash(cookie[COOKIE].value))
        if not session:
            return None, None, False
        if session["expires_at"] is None or session["expires_at"] <= int(self.clock()):
            repo.delete_session(conn, session["token_hash"])  # expired: remove it for good
            return None, None, True
        return session, repo.get_user(conn, session["user_id"]), False

    def session_cookie(self, token, max_age=None):
        parts = [f"{COOKIE}={token}", "Path=/", "HttpOnly", "SameSite=Lax"]
        if max_age is not None:
            parts.append(f"Max-Age={max_age}")
        if self.secure_cookies:
            parts.append("Secure")
        return ("Set-Cookie", "; ".join(parts))

    def start_session(self, conn, user_id):
        token = new_token()
        expires_at = int(self.clock()) + self.session_seconds
        repo.create_session(conn, token_hash(token), user_id, new_token(), expires_at)
        return self.session_cookie(token, max_age=self.session_seconds)

    @staticmethod
    def forbidden():
        return Response(page("Error", "<p class='error'>Request could not be verified.</p>"), "403 Forbidden")

    # ---- routing ----
    def route(self, conn, environ):
        method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "/")
        session, user, expired = self.current_session(conn, environ)

        if path == "/":
            return redirect("/dashboard" if user else "/login")
        if path == "/signup":
            return self.signup(conn, environ) if method == "POST" else Response(self.auth_page("signup"))
        if path == "/login":
            if method == "POST":
                return self.login(conn, environ)
            notice = ""
            if self.query(environ).get("expired"):
                notice = "Your sign-in expired. Please sign in again."
            elif self.query(environ).get("password_changed"):
                notice = "Password changed. Please sign in with your new password."
            return Response(self.auth_page("login", notice=notice))

        # Everything below requires a signed-in user.
        if not user:
            clear = [self.session_cookie("", max_age=0)] if expired else []
            return redirect("/login?expired=1" if expired else "/login", clear)
        if path == "/logout" and method == "POST":
            return self.logout(conn, environ, session)
        if path == "/dashboard" and method == "GET":
            return Response(self.dashboard(conn, user, session))
        if path == "/expenses" and method == "POST":
            return self.add_expense(conn, environ, user, session)
        if path == "/account" and method == "GET":
            return Response(self.account_page(user, session))
        if path == "/account/name" and method == "POST":
            return self.change_name(conn, environ, user, session)
        if path == "/account/password" and method == "POST":
            return self.change_password(conn, environ, user, session)
        m = re.fullmatch(r"/expenses/(\d+)", path)
        if m and method == "GET":
            return self.expense_detail(conn, user, session, int(m.group(1)))
        return not_found()

    # ---- account pages ----
    def auth_page(self, kind, error="", email="", notice=""):
        title = "Create an account" if kind == "signup" else "Sign in"
        other = ("<p>Already have an account? <a href='/login'>Sign in</a></p>" if kind == "signup"
                 else "<p>New here? <a href='/signup'>Create an account</a></p>")
        err = f"<p class='error' role='alert'>{e(error)}</p>" if error else ""
        err += f"<p class='ok' role='status'>{e(notice)}</p>" if notice else ""
        hint = "<small>At least 8 characters.</small>" if kind == "signup" else ""
        return page(title, f"""<div class="narrow"><h1>{title}</h1>{err}
<form method="post" action="/{kind}">
<label for="email">Email</label><input id="email" name="email" type="email" required value="{e(email)}">
<label for="password">Password</label><input id="password" name="password" type="password" required>{hint}
<button type="submit">{title}</button></form>{other}</div>""")

    def signup(self, conn, environ):
        f = self.form(environ)
        email, password = f.get("email", "").strip().lower(), f.get("password", "")
        if not EMAIL_RE.match(email):
            return Response(self.auth_page("signup", "Enter a valid email address.", email), "400 Bad Request")
        if len(password) < 8:
            return Response(self.auth_page("signup", "Password must be at least 8 characters.", email), "400 Bad Request")
        try:
            user_id = repo.create_user(conn, email, hash_password(password))
        except sqlite3.IntegrityError:
            return Response(self.auth_page("signup", "An account with that email already exists.", email), "400 Bad Request")
        return redirect("/dashboard", [self.start_session(conn, user_id)])

    def login(self, conn, environ):
        f = self.form(environ)
        email, password = f.get("email", "").strip().lower(), f.get("password", "")
        user = repo.get_user_by_email(conn, email)
        if not user or not verify_password(password, user["password_hash"]):
            # Same message either way, so the page doesn't reveal which emails have accounts.
            return Response(self.auth_page("login", "Email or password is incorrect.", email), "401 Unauthorized")
        return redirect("/dashboard", [self.start_session(conn, user["id"])])

    def logout(self, conn, environ, session):
        if self.form(environ).get("csrf") != session["csrf_token"]:
            return self.forbidden()
        repo.delete_session(conn, session["token_hash"])
        return redirect("/login", [self.session_cookie("", max_age=0)])

    # ---- expenses ----
    def dashboard(self, conn, user, session, error="", saved_id=None, values=None, repeated=False):
        values = values or {}
        rows = repo.list_expenses(conn, user["id"])
        total = repo.total_cents(conn, user["id"])
        by_cat = repo.totals_by_category(conn, user["id"])
        today = datetime.date.today().isoformat()
        err = f"<p class='error' role='alert'>{e(error)}</p>" if error else ""
        ok = ""
        if saved_id and repeated:
            ok = (f"<p class='ok' role='status'>Already saved, so it was not added twice. "
                  f"<a href='/expenses/{saved_id}'>View expense #{saved_id}</a></p>")
        elif saved_id:
            ok = f"<p class='ok' role='status'>Saved. <a href='/expenses/{saved_id}'>View expense #{saved_id}</a></p>"
        options = "<option value='auto'>Suggest for me (from the note)</option>" + "".join(
            f"<option{' selected' if values.get('category') == c else ''}>{c}</option>" for c in CATEGORIES)
        table = "<p class='empty'>No expenses yet. Add your first one above.</p>"
        if rows:
            table = "<table><tr><th>Date</th><th>Category</th><th>Note</th><th>Amount</th></tr>" + "".join(
                f"<tr><td>{e(r['spent_on'])}</td><td>{e(r['category'])}</td>"
                f"<td><a href='/expenses/{r['id']}'>{e(r['note']) or '(no note)'}</a></td>"
                f"<td>{format_cents(r['amount_cents'])}</td></tr>" for r in rows) + "</table>"
        cats = "".join(
            f"<li><div class='row'><span>{e(c['category'])}</span><span class='amt'>{format_cents(c['cents'])}</span></div>"
            f"<div class='track'><div class='fill' style='width:{round(100 * c['cents'] / total) if total else 0}%'></div></div></li>"
            for c in by_cat)
        body = f"""<h1>{e(user['display_name'] + "'s" if user['display_name'] else "My")} expenses</h1>{err}{ok}
<div class="grid"><div class="card"><h2>Add an expense</h2>
<form method="post" action="/expenses">
<input type="hidden" name="csrf" value="{e(session['csrf_token'])}">
<input type="hidden" name="request_id" value="{e(new_token())}">
<label for="amount">Amount ($)</label><input id="amount" name="amount" inputmode="decimal" required placeholder="4.99" value="{e(values.get('amount', ''))}">
<label for="spent_on">Date</label><input id="spent_on" name="spent_on" type="date" required value="{e(values.get('spent_on', today))}">
<label for="note">Note</label><input id="note" name="note" maxlength="{MAX_NOTE}" placeholder="Chipotle lunch" value="{e(values.get('note', ''))}">
<label for="category">Category</label><select id="category" name="category">{options}</select>
<button type="submit">Save expense</button></form></div>
<div class="card summary"><h2>Total: <span class="total">{format_cents(total)}</span></h2>
<ul class="cats">{cats}</ul></div></div>
<div class="card"><h2>History</h2>{table}</div>"""
        return page("Dashboard", body, label_for(user), session["csrf_token"])

    def add_expense(self, conn, environ, user, session):
        f = self.form(environ)
        if f.get("csrf") != session["csrf_token"]:
            return self.forbidden()
        request_id = f.get("request_id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", request_id):
            return Response(self.dashboard(conn, user, session, "Please reload the page and try again.", values=f),
                            "400 Bad Request")
        note = f.get("note", "").strip()[:MAX_NOTE]
        try:
            cents = parse_amount_to_cents(f.get("amount", ""))
            spent_on = datetime.date.fromisoformat(f.get("spent_on", "")).isoformat()
        except InvalidAmount as ex:
            return Response(self.dashboard(conn, user, session, str(ex), values=f), "400 Bad Request")
        except ValueError:
            return Response(self.dashboard(conn, user, session, "Enter a valid date.", values=f), "400 Bad Request")
        category = f.get("category", "auto")
        if category == "auto":
            suggester = ChainSuggester(HistorySuggester(repo.notes_with_categories(conn, user["id"])), KeywordSuggester())
            category = suggester.suggest(note)
        elif category not in CATEGORIES:
            return Response(self.dashboard(conn, user, session, "Choose a category from the list.", values=f), "400 Bad Request")
        expense_id, created = repo.add_expense(conn, user["id"], cents, category, spent_on, note, request_id)
        if not created:
            # Same form sent again (double-click, refresh, or a retry): don't save it twice.
            return Response(self.dashboard(conn, user, session, saved_id=expense_id, repeated=True))
        return Response(self.dashboard(conn, user, session, saved_id=expense_id))

    def expense_detail(self, conn, user, session, expense_id):
        row = repo.get_expense(conn, user["id"], expense_id)
        if not row:  # missing OR someone else's: same 404, so ids can't be probed
            return not_found()
        body = f"""<h1>Expense #{row['id']}</h1>
<p class="total">{format_cents(row['amount_cents'])}</p>
<p><strong>Category:</strong> {e(row['category'])}<br><strong>Date:</strong> {e(row['spent_on'])}<br>
<strong>Note:</strong> {e(row['note']) or '(none)'}<br><strong>Saved:</strong> {e(row['created_at'])} UTC</p>
<p><a href="/dashboard">Back to dashboard</a></p>"""
        body = f'<div class="card narrow" style="max-width:560px;margin:0">{body}</div>'
        return Response(page(f"Expense #{row['id']}", body, label_for(user), session["csrf_token"]))

    # ---- account settings ----
    def account_page(self, user, session, name_msg="", pw_msg="", name_error="", pw_error=""):
        def msg(text, cls):
            role = "alert" if cls == "error" else "status"
            return f"<p class='{cls}' role='{role}'>{e(text)}</p>" if text else ""
        csrf = e(session["csrf_token"])
        body = f"""<h1>Account settings</h1>
<p>Email: <strong>{e(user['email'])}</strong></p>
<h2>Display name</h2>{msg(name_error, 'error')}{msg(name_msg, 'ok')}
<form method="post" action="/account/name">
<input type="hidden" name="csrf" value="{csrf}">
<label for="display_name">Display name</label>
<input id="display_name" name="display_name" maxlength="{MAX_NAME}" required value="{e(user['display_name'])}">
<small>Shown at the top of your pages instead of your email. Up to {MAX_NAME} characters.</small>
<button type="submit">Save name</button></form>
<h2>Change password</h2>{msg(pw_error, 'error')}{msg(pw_msg, 'ok')}
<form method="post" action="/account/password">
<input type="hidden" name="csrf" value="{csrf}">
<label for="current_password">Current password</label><input id="current_password" name="current_password" type="password" required>
<label for="new_password">New password</label><input id="new_password" name="new_password" type="password" required>
<small>At least 8 characters. Changing it signs you out everywhere.</small>
<label for="confirm_password">Confirm new password</label><input id="confirm_password" name="confirm_password" type="password" required>
<button type="submit">Change password</button></form>"""
        return page("Account settings", body, label_for(user), session["csrf_token"])

    def change_name(self, conn, environ, user, session):
        f = self.form(environ)
        if f.get("csrf") != session["csrf_token"]:
            return self.forbidden()
        name = " ".join(f.get("display_name", "").split())  # trim and collapse spaces
        if not name or len(name) > MAX_NAME:
            return Response(self.account_page(user, session, name_error=f"Display name must be 1 to {MAX_NAME} characters."),
                            "400 Bad Request")
        repo.update_display_name(conn, user["id"], name)
        user = repo.get_user(conn, user["id"])
        return Response(self.account_page(user, session, name_msg="Display name saved."))

    def change_password(self, conn, environ, user, session):
        f = self.form(environ)
        if f.get("csrf") != session["csrf_token"]:
            return self.forbidden()
        current, new, confirm = f.get("current_password", ""), f.get("new_password", ""), f.get("confirm_password", "")
        error = ""
        if not verify_password(current, user["password_hash"]):
            error = "Current password is incorrect."
        elif len(new) < 8:
            error = "New password must be at least 8 characters."
        elif new != confirm:
            error = "New passwords don't match."
        elif new == current:
            error = "New password must be different from the current one."
        if error:
            return Response(self.account_page(user, session, pw_error=error), "400 Bad Request")
        repo.update_password_hash(conn, user["id"], hash_password(new))
        repo.delete_all_sessions(conn, user["id"])  # anyone signed in with the old password is signed out
        return redirect("/login?password_changed=1", [self.session_cookie("", max_age=0)])
