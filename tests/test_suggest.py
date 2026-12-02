"""Pattern experiment: simple if/elif function vs. Strategy pattern, same 20 notes.
Run:  python3 -m unittest tests.test_suggest -v
Printed results are copied into PATTERN-EXPERIMENT.md."""
import unittest

from app.suggest import ChainSuggester, HistorySuggester, KeywordSuggester, simple_suggest

# 20 sample notes with the category a student would expect.
SAMPLES = [
    ("Chipotle lunch", "Food"), ("Starbucks latte", "Food"), ("ShopRite groceries", "Food"),
    ("Pizza with roommates", "Food"), ("NJ Transit monthly pass", "Transportation"),
    ("Uber to Newark Penn", "Transportation"), ("Gas for the car", "Transportation"),
    ("Parking garage", "Transportation"), ("Used textbook for FIN315", "School"),
    ("Printing at library", "School"), ("Lab fee", "School"), ("Rent December", "Housing"),
    ("Internet bill", "Housing"), ("Netflix", "Entertainment"), ("Concert tickets", "Entertainment"),
    ("Spotify student plan", "Entertainment"), ("Haircut", "Other"),
    ("Birthday gift for mom", "Other"),
    ("Chipotle burrito bowl", "Food"),  # also in history below
    ("Mom birthday flowers", "Other"),  # history should help here
]

# Pretend this student previously filed these notes:
HISTORY = [("birthday cake for mom", "Other"), ("chipotle with friends", "Food")]


def accuracy(fn):
    return sum(fn(note) == want for note, want in SAMPLES)


class PatternExperiment(unittest.TestCase):
    def test_simple_and_keyword_strategy_agree_on_every_note(self):
        keyword_only = ChainSuggester(KeywordSuggester())
        for note, _ in SAMPLES:
            self.assertEqual(simple_suggest(note), keyword_only.suggest(note), note)

    def test_compare_accuracy(self):
        simple = accuracy(simple_suggest)
        chained = accuracy(ChainSuggester(HistorySuggester(HISTORY), KeywordSuggester()).suggest)
        print(f"\nsimple if/elif: {simple}/20 correct | Strategy (history + keywords): {chained}/20 correct")
        self.assertGreaterEqual(simple, 15)       # goal from the plan: at least 15 of 20
        self.assertGreaterEqual(chained, simple)  # adding a strategy should not make it worse

    def test_filler_words_do_not_cause_false_matches(self):
        # Regression test for run 1: "for" alone must not link two unrelated notes.
        s = HistorySuggester([("birthday cake for mom", "Other")])
        self.assertIsNone(s.suggest("Gas for the car"))

    def test_history_strategy_can_be_swapped_in_without_changing_callers(self):
        s = ChainSuggester(HistorySuggester([("weekly dunkin run", "Other")]), KeywordSuggester())
        self.assertEqual(s.suggest("dunkin iced coffee"), "Other")  # history wins over keywords


if __name__ == "__main__":
    unittest.main()
