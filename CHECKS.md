# Checks

Run all tests: `python3 -m unittest -v` (no installs needed). **30 tests, all passing.**

## Integrated Build: observed (December 1, 2026)

| Required check | What happened | Test |
|---|---|---|
| Wrong password | Sign-in refused (401), generic message. A password change with the wrong current password is refused and nothing changes. | `test_wrong_password_is_rejected`, `test_change_password_rejects_wrong_current_short_or_mismatched` |
| Second user's access | Another user gets 404 for my expense and sees none of my expenses. Reusing my one-time form code creates their own expense, never touches mine. | `test_other_user_cannot_see_my_expense`, `test_another_user_reusing_my_request_id_does_not_touch_my_expense` |
| Expired session | Works 1 minute before the 7-day limit. 1 minute after: redirected to `/login?expired=1` with "Your sign-in expired", the session row is deleted, and a form opened earlier can't save. (Simulated clock.) | `test_session_works_until_it_expires_then_sends_you_to_sign_in`, `test_expired_session_cannot_save_and_is_deleted` |
| Repeated save of the same result | Same form sent twice: one expense, message "Already saved, so it was not added twice.", total $4.99 not $9.98. Two separate forms with identical values: two expenses (real repeat purchases). Missing code: 400, nothing saved. | `test_sending_the_same_form_twice_saves_once`, `test_two_separate_forms_with_same_values_save_twice`, `test_missing_request_id_is_rejected` |

| Other new checks | Test |
|---|---|
| Display name saved, kept after restart, shown escaped (`<b>` shown as text) | `test_display_name_updates_is_saved_and_escaped` |
| Blank or over-40-character name refused; name change without security token refused (403) | `test_blank_or_too_long_display_name_is_rejected`, `test_display_name_change_needs_csrf` |
| Password change: old password fails, new works, other signed-in device signed out | `test_change_password_old_stops_working_new_works_and_other_devices_signed_out` |
| Signed-out visitor can't open account settings | `test_signed_out_visitor_cannot_open_account_settings` |
| Database saved by the Review 2 version opens with expenses intact and can save new ones | `test_database_from_older_version_is_upgraded_without_losing_expenses` |

**Real server run (observed):** `run.py` with real HTTP requests: sign up, set display name "Ana", save "Chipotle lunch $4.99", send the same form again (not added twice), save "NJ Transit ticket $18.25" (total $23.24), wrong current password refused (400), change password (signed out), old password refused (401), **stop and restart the server**, sign in with the new password: both expenses still there, "Signed in as Ana". A second user "Bo" got 404 for expense #1 and "No expenses yet". Screenshots are on the research site.

**First-run failure (observed):** the expiry test failed once. The cause was the test helper (it put `?expired=1` into the path instead of the query string, unlike a real server), not the app. Fixed the helper; all 30 passed.

## Integrated Build: planned (not run yet)
- Wait out a real 7-day expiry on the running server (only tested with a simulated clock)
- Two copies of the same save arriving at the same instant (a database unique rule should block it; timing not forced yet)
- Classmate runs the app and files an issue; I respond; they retry

---

# Review 2 (first working slice) checks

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
- Edit/delete expenses, delete account (later review). Change password: done in Integrated Build
- Hosting the app online (it currently runs on your own computer)
