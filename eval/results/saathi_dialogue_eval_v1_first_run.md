# Kisan Saathi dialogue eval

12 scripted conversations, 28 turns (EN/HI/Hinglish). Offline. `python eval/saathi_dialogue_eval.py`

| variant | turns passed | whole conversations passed |
|---|---|---|
| v2 single-turn (dialogue layer off) | 60.7% | 25.0% |
| **v3 dialogue layer on** | **96.4%** | **91.7%** |

Remaining failures (v3):
- *crop carried from earlier turn* — `my onion has purple blotch`: intent general not in ['disease']

What the baseline gets wrong: animal check expects an animal photo; crop carried from earlier turn; didn't understand the options; follow-up to another state; language switch mid-conversation; leaf check expects a crop photo; plan then confirm tracking; plan then decline; price without crop, then crop name

Caveat: scripted and in-sample after fixes; the live Gemini path (free-form understanding) is measured separately.