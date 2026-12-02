# Pattern experiment: Strategy pattern vs. a simple if/elif function

**Question:** for suggesting an expense category from its note, is the Strategy pattern worth it compared with one simple function?

**Setup** (`app/suggest.py`, `tests/test_suggest.py`)
- **Simple:** `simple_suggest(note)`, one function with `if/elif` keyword checks.
- **Strategy:** every suggester has the same `suggest(note)` method. `KeywordSuggester` (same keywords as the simple version) and `HistorySuggester` (reuses the category this student chose before for a similar note) are chained with `ChainSuggester`.
- Same 20 sample notes for both, plus a short fake history of 2 past notes.

## Results (observed, December 1, 2026)

| Run | Simple if/elif | Strategy (history + keywords) |
|---|---|---|
| 1 | 20/20 | **18/20** |
| 2 (after fix) | 20/20 | 20/20 |

**Run 1 surprise:** the Strategy version did *worse*. "Gas for the car" and "Used textbook for FIN315" were filed as Other because the history strategy matched on the word **"for"** in an old note, "birthday cake for mom."
**Fix:** the history strategy now ignores filler words (for, the, and, ...). A regression test (`test_filler_words_do_not_cause_false_matches`) keeps that bug from coming back.

## What I concluded
- **Keyword rules alone:** the simple function is just as accurate and easier to read. On its own, the Strategy pattern adds code without adding accuracy.
- **Where Strategy helps:** it let me *add* a second idea (learning from the student's own history) and swap the order of strategies without touching the web code. `test_history_strategy_can_be_swapped_in_without_changing_callers` shows a past choice overriding the keyword guess.
- **Decision:** keep the Strategy version in the app, because the history feature is the reason to have it. If I drop history later, I'd go back to the simple function.

## Honest limits
- I wrote the 20 sample notes and the keyword list together with AI help, so 20/20 is not surprising: the test is biased toward the keywords. **Planned:** have a classmate type 10 real notes and compare both approaches on those.
- The history list was only 2 notes; real accuracy with a longer history is untested.
