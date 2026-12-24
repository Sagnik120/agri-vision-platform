# Kisan Saathi dialogue eval

12 scripted conversations, 28 turns (EN/HI/Hinglish). Offline. `python eval/saathi_dialogue_eval.py`

| variant | turns passed | whole conversations passed |
|---|---|---|
| v2 single-turn (dialogue layer off) | 64.3% | 33.3% |
| **v3 dialogue layer on** | **100.0%** | **100.0%** |

What the baseline gets wrong: animal check expects an animal photo; didn't understand the options; follow-up to another state; language switch mid-conversation; leaf check expects a crop photo; plan then confirm tracking; plan then decline; price without crop, then crop name

Caveat: scripted and in-sample after fixes; the live Gemini path (free-form understanding) is measured separately.