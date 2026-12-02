# Checks: Review 2 (first working slice)

Run all tests: `python3 -m unittest -v` (no installs needed)

## Observed (December 1, 2026, Python 3.13; 17 tests, all passing)

| Area | Check | Test |
|---|---|---|
| Full flow | Sign up → save expense → sign out → **new app instance on the same database** → sign in → expense still there | `test_signup_add_expense_signout_and_reopen_after_restart` |
| Account | Wrong password rejected, with a message that doesn't reveal which emails exist | `test_wrong_password_is_rejected` |
| Account | Duplicate email rejected | `test_duplicate_email_is_rejected` |
| Account | Password under 8 characters rejected | `test_short_password_is_rejected` |
| Account | Password stored as a scrypt hash, never plain text | `test_password_is_stored_hashed_not_plain` |
| Account | Signed-out visitor is sent to the login page | `test_signed_out_visitor_cannot_see_dashboard` |
| Account | An old session cookie stops working after sign out | `test_old_session_cookie_stops_working_after_sign_out` |
| Security | Saving an expense without the form's security token is refused | `test_add_expense_without_csrf_token_is_rejected` |
| Saved data | Another user gets "not found" for my expense and never sees it on their dashboard | `test_other_user_cannot_see_my_expense` |
| Money rule | $0.10 + $0.20 shows exactly $0.30 | `test_ten_cents_plus_twenty_cents_is_exactly_thirty_cents` |
| Money rule | -5, 0, "abc", 1.999 and blank are rejected and nothing is saved | `test_negative_zero_and_bad_amounts_are_rejected_and_not_saved` |
| Security | A note containing `<script>` is shown as text, not run | `test_note_is_escaped_not_run_as_html` |
| Pattern | Simple vs. Strategy compared on 20 notes (see PATTERN-EXPERIMENT.md) | `tests/test_suggest.py` |

**Real server check (observed):** started `run.py` and used real HTTP requests to sign up, save "NJ Transit ticket $12.50" (auto-categorized as Transportation), sign out, **stop and restart the server**, sign in again: the expense was still there.

**Run 1 failure (observed):** the pattern test failed the first time (Strategy 18/20). Cause and fix are in PATTERN-EXPERIMENT.md.

## Planned (not run yet)
- Classmate runs the app without coaching and records an issue (peer review)
- Pattern experiment on 10 real notes from a classmate
- Edit/delete expenses, change password, delete account (later review)
- Hosting the app online (it currently runs on your own computer)
