"""Pattern experiment: suggesting a category from the expense note.

Simple approach: one function with if/elif keyword checks.
Strategy pattern: every suggester has the same `suggest(note)` method, so the
app can swap or chain them without changing the web code.
Both are compared on the same 20 sample notes in tests/test_suggest.py.
"""
from typing import List, Optional, Tuple

CATEGORIES = ["Food", "Transportation", "School", "Housing", "Entertainment", "Other"]

KEYWORDS = {
    "Food": ["chipotle", "pizza", "coffee", "starbucks", "dunkin", "grocer", "shoprite", "lunch", "dinner", "mcdonald"],
    "Transportation": ["nj transit", "path train", "uber", "lyft", "gas", "parking", "train", "bus", "toll"],
    "School": ["textbook", "book", "tuition", "lab fee", "calculator", "printing", "njit"],
    "Housing": ["rent", "electric", "internet", "wifi", "utilities"],
    "Entertainment": ["netflix", "spotify", "movie", "concert", "game", "hulu"],
}


# ---- Simple approach (baseline) -------------------------------------------
def simple_suggest(note: str) -> str:
    text = (note or "").lower()
    if any(w in text for w in KEYWORDS["Food"]):
        return "Food"
    elif any(w in text for w in KEYWORDS["Transportation"]):
        return "Transportation"
    elif any(w in text for w in KEYWORDS["School"]):
        return "School"
    elif any(w in text for w in KEYWORDS["Housing"]):
        return "Housing"
    elif any(w in text for w in KEYWORDS["Entertainment"]):
        return "Entertainment"
    return "Other"


# ---- Strategy pattern ------------------------------------------------------
class KeywordSuggester:
    """Same keyword rules as simple_suggest, behind the shared suggest() method."""

    def __init__(self, keywords=KEYWORDS):
        self.keywords = keywords

    def suggest(self, note: str) -> Optional[str]:
        text = (note or "").lower()
        for category, words in self.keywords.items():
            if any(w in text for w in words):
                return category
        return None


# Run 1 of the experiment matched on filler words ("for", "the"), so
# "Gas for the car" copied the category of "birthday cake for mom". Run 2 ignores these.
STOP_WORDS = {"the", "for", "and", "with", "from", "to", "at", "of", "a", "an", "my", "in", "on"}


def _meaningful_words(text: str) -> set:
    return {w for w in (text or "").lower().split() if len(w) > 2 and w not in STOP_WORDS}


class HistorySuggester:
    """Reuses the category this user picked before for a note sharing a meaningful word."""

    def __init__(self, history: List[Tuple[str, str]]):
        self.history = history  # (note, category), newest first

    def suggest(self, note: str) -> Optional[str]:
        words = _meaningful_words(note)
        for past_note, category in self.history:
            if words & _meaningful_words(past_note):
                return category
        return None


class ChainSuggester:
    """Tries each strategy in order; the first answer wins, otherwise 'Other'."""

    def __init__(self, *strategies):
        self.strategies = strategies

    def suggest(self, note: str) -> str:
        for s in self.strategies:
            result = s.suggest(note)
            if result:
                return result
        return "Other"
