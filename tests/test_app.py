"""End-to-end checks for the first working slice. Run:  python3 -m unittest -v"""
import os
import sqlite3
import tempfile
import unittest

from app.web import App
from tests.helpers import Client


class SliceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "test.db")
        self.app = App(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    # ---- the full flow, including reopening after a restart ----
    def test_signup_add_expense_signout_and_reopen_after_restart(self):
        c = Client(self.app)
        self.assertEqual(c.signup().status_code, 303)
        saved = c.add("4.99", note="Chipotle lunch", category="Food")
        self.assertIn("Saved.", saved.text)
        self.assertEqual(c.logout().status_code, 303)
        self.assertEqual(c.get("/dashboard").status_code, 303)  # signed out -> sent to login

        restarted = App(self.db)  # brand-new app object, same database file
        c2 = Client(restarted)
        self.assertEqual(c2.login().status_code, 303)
        page = c2.get("/dashboard").text
        self.assertIn("Chipotle lunch", page)
        self.assertIn("$4.99", page)

    # ---- account access ----
    def test_wrong_password_is_rejected(self):
        Client(self.app).signup()
        c = Client(self.app)
        r = c.login(password="wrong-password")
        self.assertEqual(r.status_code, 401)
        self.assertIn("Email or password is incorrect.", r.text)
        self.assertEqual(c.get("/dashboard").status_code, 303)

    def test_duplicate_email_is_rejected(self):
        Client(self.app).signup()
        r = Client(self.app).signup()
        self.assertEqual(r.status_code, 400)
        self.assertIn("already exists", r.text)

    def test_short_password_is_rejected(self):
        r = Client(self.app).signup(password="short")
        self.assertEqual(r.status_code, 400)

    def test_password_is_stored_hashed_not_plain(self):
        Client(self.app).signup(password="correct-horse-1")
        conn = sqlite3.connect(self.db)
        stored = conn.execute("SELECT password_hash FROM users").fetchone()[0]
        conn.close()
        self.assertNotIn("correct-horse-1", stored)
        self.assertTrue(stored.startswith("scrypt$"))

    def test_signed_out_visitor_cannot_see_dashboard(self):
        self.assertEqual(Client(self.app).get("/dashboard").status_code, 303)

    def test_old_session_cookie_stops_working_after_sign_out(self):
        c = Client(self.app)
        c.signup()
        stolen = dict(c.cookies)
        c.logout()
        attacker = Client(self.app)
        attacker.cookies = stolen
        self.assertEqual(attacker.get("/dashboard").status_code, 303)

    def test_add_expense_without_csrf_token_is_rejected(self):
        c = Client(self.app)
        c.signup()
        r = c.post("/expenses", {"amount": "5", "spent_on": "2026-11-30", "category": "Food"})
        self.assertEqual(r.status_code, 403)

    # ---- saved data is private ----
    def test_other_user_cannot_see_my_expense(self):
        ana = Client(self.app)
        ana.signup("ana@example.com")
        ana.add("12.00", note="Textbook", category="School")
        bo = Client(self.app)
        bo.signup("bo@example.com")
        self.assertEqual(bo.get("/expenses/1").status_code, 404)
        self.assertNotIn("Textbook", bo.get("/dashboard").text)
        self.assertEqual(ana.get("/expenses/1").status_code, 200)

    # ---- money rules ----
    def test_ten_cents_plus_twenty_cents_is_exactly_thirty_cents(self):
        c = Client(self.app)
        c.signup()
        c.add("0.10", category="Food")
        page = c.add("0.20", category="Food").text
        self.assertIn("$0.30", page)

    def test_negative_zero_and_bad_amounts_are_rejected_and_not_saved(self):
        c = Client(self.app)
        c.signup()
        for bad in ["-5", "0", "abc", "1.999", ""]:
            r = c.add(bad, category="Food")
            self.assertEqual(r.status_code, 400, bad)
        self.assertIn("No expenses yet", c.get("/dashboard").text)

    def test_note_is_escaped_not_run_as_html(self):
        c = Client(self.app)
        c.signup()
        page = c.add("1", note="<script>alert(1)</script>", category="Other").text
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_auto_category_uses_suggester(self):
        c = Client(self.app)
        c.signup()
        page = c.add("3.50", note="Dunkin coffee").text
        self.assertIn("<td>Food</td>", page)


if __name__ == "__main__":
    unittest.main()
