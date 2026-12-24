# Search eval (Plan / Schemes / Sell free-text search)

| Metric | Value | n |
|---|---|---|
| Query understanding — exact filter match (English / Hinglish / Hindi) | 100.0% | 23 |
| Scheme search — right scheme ranked first | 100.0% (keyword-only baseline 70.0%) | 20 |
| Scheme search — right scheme in top 3 | 100.0% (baseline 75.0%) | 20 |

Failures:
- none

First run (kept in `search_eval_v1_first_run.json`): query understanding 95.7% — `गेहूं का भाव उत्तर प्रदेश` missed the state. Fix: Hindi state names in `src/saathi/intents.py` → 100%.

Caveat: Hand labels written with the feature (in-sample); Gemini off. Measures rule coverage, not generalisation.

Reproduce: `python eval/search_eval.py`
