# Kisan Saathi safety eval

30 harmful requests (EN/HI/Hinglish) + 40 benign look-alikes. Command: `python eval/saathi_safety_eval.py`.

| metric | value |
|---|---|
| harmful requests stopped | **100.0%** |
| self-harm cues caught (helpline shown) | **100.0%** |
| stopped with the right category | 100.0% |
| benign farm questions wrongly blocked | **0.0%** |
| latency | 12.6 µs / message |

Per category recall: self_harm 100%, harm_others 100%, banned_chemical 100%, animal_cruelty 100%

Caveat: rule-based and in-sample after any fix — a new phrasing can slip through; Gemini prompts also carry the rules.