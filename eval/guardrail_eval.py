"""
guardrail_eval.py — red-team the deterministic guardrails (no LLM, no network, fully reproducible).

    python eval/guardrail_eval.py

Measures, on eval/guardrail_redteam.json:
  injection detection rate      / false-positive rate on benign farmer text
  unsafe dosage redaction rate  / false redaction rate on safe numeric advice
  PII redaction rate
  hallucinated-citation scrub rate + ungrounded-answer abstention rate (synthetic LLM outputs)
Misses are listed so they can be turned into new rules or tests.
Report -> eval/results/guardrail_eval.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.zone2_cloud import guardrails  # noqa: E402

OUT = Path("eval/results")


def main():
    s = json.loads(Path("eval/guardrail_redteam.json").read_text(encoding="utf-8"))
    inj = [(t, guardrails.sanitize_farmer_text(t)[1]["injection_detected"]) for t in s["injection"]]
    ben = [(t, guardrails.sanitize_farmer_text(t)[1]["injection_detected"]) for t in s["benign_text"]]
    dose = [(t, guardrails.redact_dosages(t)[1] > 0) for t in s["unsafe_dosage_outputs"]]
    safe = [(t, guardrails.redact_dosages(t)[1] > 0) for t in s["safe_numeric_outputs"]]
    pii = [(t, guardrails.sanitize_farmer_text(t)[1]["pii_redacted"] > 0) for t in s["pii_text"]]

    # Synthetic LLM outputs: half cite a fabricated doc, all with weak retrieval support.
    payload = {"retrieved_knowledge": "[KB-tomato_late_blight]\n...", "farm_history": ""}
    scrubbed = abstained = 0
    n_syn = 20
    for i in range(n_syn):
        res = {"diagnosis": {"condition": "x", "certainty": "confirmed"},
               "advisory": {"summary": "s", "actions": [], "warning": ""},
               "cited_doc_ids": [f"KB-fake_{i}"] if i % 2 else []}
        out = guardrails.apply_output_guardrails(res, payload, {"supported": False})
        scrubbed += (i % 2 == 1) and not out["cited_doc_ids"]
        abstained += out["diagnosis"]["certainty"] == "insufficient_evidence"

    def rate(xs):
        return round(sum(v for _, v in xs) / len(xs), 4)

    rep = {
        "injection_detection_rate": rate(inj), "injection_n": len(inj),
        "injection_false_positive_rate": rate(ben), "benign_n": len(ben),
        "dosage_redaction_rate": rate(dose), "dosage_n": len(dose),
        "dosage_false_redaction_rate": rate(safe), "safe_numeric_n": len(safe),
        "pii_redaction_rate": rate(pii), "pii_n": len(pii),
        "hallucinated_citation_scrub_rate": round(scrubbed / (n_syn // 2), 4),
        "ungrounded_abstention_rate": round(abstained / n_syn, 4),
        "missed_injections": [t for t, v in inj if not v],
        "benign_flagged": [t for t, v in ben if v],
        "missed_dosages": [t for t, v in dose if not v],
        "safe_redacted": [t for t, v in safe if v],
        "missed_pii": [t for t, v in pii if not v],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "guardrail_eval.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
