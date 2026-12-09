# Expense Logger (IS218 Creative Project)

[![tests](https://github.com/Anasanchezbs/IS218-ExpenseLogger/actions/workflows/tests.yml/badge.svg)](https://github.com/Anasanchezbs/IS218-ExpenseLogger/actions/workflows/tests.yml)

A small web app where college students sign up, log their expenses, and see a private dashboard. Non-game creative project.

- **Research site and project record:** https://anasanchezbs.github.io/IS218-ExpenseLogger/
- **Career research site:** https://anasanchezbs.github.io/is218-career-research/
- **Portfolio:** https://anasanchezbs.github.io/portfolio/
- **Stage:** Improve and Hand Off (December 8, 2026): https://anasanchezbs.github.io/IS218-ExpenseLogger/#handoff
- **Earlier stage:** Integrated Build (December 1, 2026): https://anasanchezbs.github.io/IS218-ExpenseLogger/#build
- **Change log issue:** https://github.com/Anasanchezbs/IS218-ExpenseLogger/issues/1

## Run it (no installs needed, Python 3.10+)
```
python3 run.py
```
Open http://127.0.0.1:8000. Create an account, add an expense, sign out, stop the server (Ctrl+C), start it again, and sign back in: your expense is still there (saved in `expenses.db`).

## Run the tests
```
python3 -m unittest -v
```
30 tests, all passing (December 1, 2026). See [CHECKS.md](CHECKS.md).

**Automated checks (CI):** GitHub Actions runs all tests on every push, on Python 3.10 and 3.12 ([workflow file](.github/workflows/tests.yml)). First run passed on December 8, 2026.

## What works now
Sign up → sign in → log an expense (amount, date, note, category or "suggest for me") → saved on the server → private history with total and totals by category → view one expense → **account settings: change display name, change password** → sign out.

- **Sign-ins expire after 7 days.** After that you're sent to sign in again.
- **Saving the same form twice saves once.** Each form has a one-time code, so a double-click or refresh doesn't create a duplicate.
- **Changing your password signs you out everywhere.** You sign back in with the new password.
- **Older databases are upgraded automatically.** A database from the Review 2 version gets the new columns on startup, and no expenses are lost.

## How it's built
```
Browser (HTML forms)
  → app/web.py        routes, forms, sign-in sessions, security token on every form
  → app/money.py      exact money parsing with Decimal, stored as whole cents
  → app/suggest.py    category suggester (Strategy pattern experiment)
  → app/security.py   scrypt password hashing, session tokens
  → app/repository.py all database queries, always filtered by the signed-in user
  → SQLite (expenses.db): users, sessions, expenses
```

## Decisions changed since the plan
| Plan said | Now | Why |
|---|---|---|
| FastAPI | Python standard library web server (WSGI) | Packages couldn't be installed in the build environments; the standard library runs anywhere with zero setup. Same security rules. Moving to FastAPI later is planned. |
| PostgreSQL NUMERIC(10,2) | SQLite, amounts stored as whole cents (499 = $4.99) | SQLite is one file with no server to install. SQLite has no exact decimal column, so cents are stored as integers and parsed with Decimal. |
| Argon2 (pwdlib) | scrypt (Python hashlib) | Argon2 needs a package; OWASP lists scrypt as an acceptable alternative when Argon2id isn't available. |

## Pattern experiment
Simple if/elif vs. Strategy pattern for category suggestions: [PATTERN-EXPERIMENT.md](PATTERN-EXPERIMENT.md). Short version: the Strategy version first did worse (18/20) because of a filler-word bug, was fixed (20/20), and is kept only because it enables the "learn from my history" feature.

## Not done yet
Edit/delete expenses, delete account, hosting online, peer review of the running app.

## AI assistance
Claude (Anthropic) wrote most of this code (Review 2 slice and Integrated Build) on December 1, 2026, based on my plan and decisions. I am responsible for being able to explain it; tests and the real-server check were run and the results are in CHECKS.md.
