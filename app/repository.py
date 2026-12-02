"""All database queries live here. Every query uses ? placeholders (never string
building), and every expense query is filtered by user_id, which always comes
from the signed-in session, never from the browser."""
import sqlite3


# ---- users ---------------------------------------------------------------
def create_user(conn: sqlite3.Connection, email: str, password_hash: str) -> int:
    cur = conn.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (email, password_hash))
    conn.commit()
    return cur.lastrowid


def get_user_by_email(conn, email: str):
    return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_user(conn, user_id: int):
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def update_display_name(conn, user_id: int, display_name: str) -> None:
    conn.execute("UPDATE users SET display_name = ? WHERE id = ?", (display_name, user_id))
    conn.commit()


def update_password_hash(conn, user_id: int, password_hash: str) -> None:
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
    conn.commit()


# ---- sessions ------------------------------------------------------------
def create_session(conn, token_hash: str, user_id: int, csrf_token: str, expires_at: int) -> None:
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, csrf_token, expires_at) VALUES (?, ?, ?, ?)",
        (token_hash, user_id, csrf_token, expires_at),
    )
    conn.commit()


def get_session(conn, token_hash: str):
    return conn.execute("SELECT * FROM sessions WHERE token_hash = ?", (token_hash,)).fetchone()


def delete_session(conn, token_hash: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
    conn.commit()


def delete_all_sessions(conn, user_id: int) -> None:
    """Signs the user out everywhere (used after a password change)."""
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.commit()


# ---- expenses ------------------------------------------------------------
def add_expense(conn, user_id: int, amount_cents: int, category: str, spent_on: str, note: str,
                request_id: str = None):
    """Saves an expense and returns (id, created). If this user already saved this exact
    form (same request_id), nothing new is saved and the existing id comes back with
    created=False. The UNIQUE index in db.py makes this hold even if two copies of the
    request arrive at the same moment."""
    if request_id:
        found = get_expense_by_request(conn, user_id, request_id)
        if found:
            return found["id"], False
    try:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, amount_cents, category, spent_on, note, request_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, amount_cents, category, spent_on, note, request_id),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        found = get_expense_by_request(conn, user_id, request_id) if request_id else None
        if found:
            return found["id"], False
        raise
    return cur.lastrowid, True


def get_expense_by_request(conn, user_id: int, request_id: str):
    return conn.execute(
        "SELECT * FROM expenses WHERE user_id = ? AND request_id = ?", (user_id, request_id)
    ).fetchone()


def list_expenses(conn, user_id: int):
    return conn.execute(
        "SELECT * FROM expenses WHERE user_id = ? ORDER BY spent_on DESC, id DESC", (user_id,)
    ).fetchall()


def get_expense(conn, user_id: int, expense_id: int):
    """Returns None if the expense doesn't exist OR belongs to someone else."""
    return conn.execute(
        "SELECT * FROM expenses WHERE id = ? AND user_id = ?", (expense_id, user_id)
    ).fetchone()


def total_cents(conn, user_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents), 0) AS t FROM expenses WHERE user_id = ?", (user_id,)
    ).fetchone()
    return row["t"]


def totals_by_category(conn, user_id: int):
    return conn.execute(
        "SELECT category, SUM(amount_cents) AS cents FROM expenses WHERE user_id = ? "
        "GROUP BY category ORDER BY cents DESC",
        (user_id,),
    ).fetchall()


def notes_with_categories(conn, user_id: int):
    """Past (note, category) pairs, newest first. Used by the history suggester."""
    rows = conn.execute(
        "SELECT note, category FROM expenses WHERE user_id = ? AND note != '' ORDER BY id DESC",
        (user_id,),
    ).fetchall()
    return [(r["note"], r["category"]) for r in rows]
