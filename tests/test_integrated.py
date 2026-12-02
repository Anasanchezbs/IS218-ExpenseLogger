"""Checks for the Integrated Build: account settings, expired sessions, repeated saves,
and upgrading a database saved by the older version. Run:  python3 -m unittest -v"""
import os
import sqlite3
import tempfile
import unittest

from app.security import hash_password
from app.web import App, SESSION_SECONDS
from tests.helpers import Client


class FakeClock:
    """Lets a test jump forward in time instead of waiting 7 days."""
    def __init__(self, now=1_800_000_000):
        self.now = now

    def __call__(self):
        return self.now


class IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "test.db")
        self.clock = FakeClock()
        self.app = App(self.db, clock=self.clock)

    def tearDown(self):
        self.tmp.cleanup()

    def count_expenses(self):
        conn = sqlite3.connect(self.db)
        n = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
        conn.close()
        return n

    # ---- expired session ----
    def test_session_works_until_it_expires_then_sends_you_to_sign_in(self):
        c = Client(self.app)
        c.signup()
        self.clock.now += SESSION_SECONDS - 60          # one minute before expiry: still signed in
        self.assertEqual(c.get("/dashboard").status_code, 200)
        self.clock.now += 120                           # one minute after expiry
        r = c.get("/dashboard")
        self.assertEqual(r.status_code, 303)
        self.assertEqual(r.header("Location"), ["/login?expired=1"])
        self.assertIn("sign-in expired", c.get("/login?expired=1").text)

    def test_expired_session_cannot_save_and_is_deleted(self):
        c = Client(self.app)
        c.signup()
        form = c.expense_form("9.00", category="Food")  # form was open before expiry
        self.clock.now += SESSION_SECONDS + 1
        self.assertEqual(c.post("/expenses", form).status_code, 303)
        self.assertEqual(self.count_expenses(), 0)
        conn = sqlite3.connect(self.db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 0)
        conn.close()

    # ---- repeated request to save the same result ----
    def test_sending_the_same_form_twice_saves_once(self):
        c = Client(self.app)
        c.signup()
        form = c.expense_form("4.99", note="Chipotle lunch", category="Food")
        first = c.post("/expenses", form)
        second = c.post("/expenses", form)              # double-click / refresh / retry
        self.assertIn("Saved.", first.text)
        self.assertIn("Already saved, so it was not added twice.", second.text)
        self.assertEqual(self.count_expenses(), 1)
        self.assertIn("$4.99</span>", second.text)      # total is $4.99, not $9.98

    def test_two_separate_forms_with_same_values_save_twice(self):
        # Buying the same coffee twice is real; only a repeated *form* is blocked.
        c = Client(self.app)
        c.signup()
        c.add("2.50", note="Coffee", category="Food")
        c.add("2.50", note="Coffee", category="Food")
        self.assertEqual(self.count_expenses(), 2)

    def test_missing_request_id_is_rejected(self):
        c = Client(self.app)
        c.signup()
        r = c.post("/expenses", {"csrf": c.csrf(), "amount": "1", "spent_on": "2026-11-30", "category": "Food"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.count_expenses(), 0)

    def test_another_user_reusing_my_request_id_does_not_touch_my_expense(self):
        ana = Client(self.app)
        ana.signup("ana@example.com")
        form = ana.expense_form("12.00", note="Textbook", category="School")
        ana.post("/expenses", form)
        bo = Client(self.app)
        bo.signup("bo@example.com")
        stolen = dict(form, csrf=bo.csrf(), note="Bo lunch", amount="7.00", category="Food")
        r = bo.post("/expenses", stolen)
        self.assertIn("Saved.", r.text)                  # Bo gets his own new expense
        self.assertNotIn("Textbook", r.text)
        self.assertEqual(self.count_expenses(), 2)

    # ---- display name ----
    def test_display_name_updates_is_saved_and_escaped(self):
        c = Client(self.app)
        c.signup()
        r = c.set_name("  Ana   <b>S</b>  ")
        self.assertIn("Display name saved.", r.text)
        page = c.get("/dashboard").text
        self.assertIn("Signed in as Ana &lt;b&gt;S&lt;/b&gt;", page)
        self.assertNotIn("<b>S</b>", page)
        c2 = Client(App(self.db, clock=self.clock))     # restart: still saved
        c2.login()
        self.assertIn("Ana &lt;b&gt;S&lt;/b&gt;", c2.get("/account").text)

    def test_blank_or_too_long_display_name_is_rejected(self):
        c = Client(self.app)
        c.signup()
        self.assertEqual(c.set_name("   ").status_code, 400)
        self.assertEqual(c.set_name("x" * 41).status_code, 400)

    def test_display_name_change_needs_csrf(self):
        c = Client(self.app)
        c.signup()
        self.assertEqual(c.post("/account/name", {"display_name": "Hacker"}).status_code, 403)

    # ---- password change ----
    def test_change_password_old_stops_working_new_works_and_other_devices_signed_out(self):
        phone, laptop = Client(self.app), Client(self.app)
        phone.signup()
        laptop.login()
        r = laptop.change_password("correct-horse-1", "new-battery-2")
        self.assertEqual(r.header("Location"), ["/login?password_changed=1"])
        self.assertEqual(phone.get("/dashboard").status_code, 303)   # other device signed out
        self.assertEqual(laptop.get("/dashboard").status_code, 303)
        self.assertEqual(Client(self.app).login(password="correct-horse-1").status_code, 401)
        self.assertEqual(Client(self.app).login(password="new-battery-2").status_code, 303)

    def test_change_password_rejects_wrong_current_short_or_mismatched(self):
        c = Client(self.app)
        c.signup()
        cases = [
            (("wrong-password", "new-battery-2"), "Current password is incorrect."),
            (("correct-horse-1", "short"), "at least 8 characters"),
            (("correct-horse-1", "new-battery-2", "typo-battery-2"), "don&#x27;t match"),
        ]
        for args, message in cases:
            r = c.change_password(*args)
            self.assertEqual(r.status_code, 400, message)
            self.assertIn(message, r.text)
        self.assertEqual(c.get("/dashboard").status_code, 200)       # still signed in
        self.assertEqual(Client(self.app).login().status_code, 303)  # old password unchanged

    def test_signed_out_visitor_cannot_open_account_settings(self):
        self.assertEqual(Client(self.app).get("/account").status_code, 303)

    # ---- upgrading a database from the first working slice ----
    def test_database_from_older_version_is_upgraded_without_losing_expenses(self):
        old = os.path.join(self.tmp.name, "old.db")
        conn = sqlite3.connect(old)
        conn.executescript("""
            CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')));
            CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
                csrf_token TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')));
            CREATE TABLE expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0), category TEXT NOT NULL,
                spent_on TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')));
        """)
        conn.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)",
                     ("ana@example.com", hash_password("correct-horse-1")))
        conn.execute("INSERT INTO expenses (user_id, amount_cents, category, spent_on, note) "
                     "VALUES (1, 1500, 'School', '2026-11-20', 'Old saved expense')")
        conn.commit()
        conn.close()
        c = Client(App(old))
        c.login()
        self.assertIn("Old saved expense", c.get("/dashboard").text)
        self.assertIn("Saved.", c.add("1.00", category="Food").text)


if __name__ == "__main__":
    unittest.main()
