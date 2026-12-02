"""Money helpers: parse user input exactly with Decimal and store whole cents.

Decision (Review 2): SQLite has no exact decimal column type, so amounts are
stored as integer cents. All parsing uses Decimal, never float.
"""
from decimal import Decimal, InvalidOperation

MAX_CENTS = 9_999_999_999  # $99,999,999.99, same limit as the planned NUMERIC(10,2)


class InvalidAmount(ValueError):
    pass


def parse_amount_to_cents(text: str) -> int:
    """Turn user text like '4.99' or '$12' into cents (499, 1200).

    Rejects blanks, non-numbers, more than 2 decimal places, zero and negatives.
    """
    cleaned = (text or "").strip().replace("$", "").replace(",", "")
    if not cleaned:
        raise InvalidAmount("Enter an amount.")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise InvalidAmount("Amount must be a number, like 4.99.")
    if not value.is_finite():
        raise InvalidAmount("Amount must be a number, like 4.99.")
    if value != value.quantize(Decimal("0.01")):
        raise InvalidAmount("Use at most 2 decimal places.")
    if value <= 0:
        raise InvalidAmount("Amount must be more than $0.")
    cents = int(value * 100)
    if cents > MAX_CENTS:
        raise InvalidAmount("Amount is too large.")
    return cents


def format_cents(cents: int) -> str:
    """499 -> '$4.99'"""
    return f"${Decimal(cents) / 100:,.2f}"
