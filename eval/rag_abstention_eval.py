"""
rag_abstention_eval.py — does retrieval know when it does NOT know?

Answerable queries   : eval/rag_queries.json (each has a relevant KB doc)
Unanswerable queries : eval/rag_unanswerable.json (off-topic + agriculture-but-not-in-KB)

For each backend the top-1 retrieval score is compared with the abstention threshold used in production
(guardrails.RETRIEVAL_MIN_SCORE). Reported:
  * refusal rate on unanswerable  (higher = better; hallucination prevented)
  * false refusal on answerable    (lower = better; useful answers blocked)
  * answered-and-correct rate      (top-1 doc relevant AND not abstained)
  * a threshold sweep (trade-off curve) so the operating point is a visible choice, not a magic number.

CAVEAT printed in the report: the thresholds were chosen on these same small query sets (in-sample).
They need a fresh held-out query set before the numbers are quoted as generalisation.

    python eval/rag_abstention_eval.py --backend lexical
    python eval/rag_abstention_eval.py --backend faiss
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.zone2_cloud.guardrails import RETRIEVAL_MIN_SCORE  # noqa: E402
from src.zone2_cloud.rag.retriever import retrieve_docs  # noqa: E402

OUT = Path("eval/results")


def top(q: str, backend: str) -> tuple[float, str | None, str]:
    docs = retrieve_docs(q, k=1, backend=backend)
    if not docs:
        return float("-inf"), None, backend
    return float(docs[0]["score"]), docs[0]["doc_id"], docs[0].get("backend", backend)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="lexical", choices=["lexical", "faiss"])
    a = ap.parse_args()
    answerable = json.loads(Path("eval/rag_queries.json").read_text())["queries"]
    un = json.loads(Path("eval/rag_unanswerable.json").read_text())
    unanswerable = [(q, "off_topic") for q in un["off_topic"]] + [(q, "near_domain") for q in un["near_domain"]]

    ans = [(*top(it["q"], a.backend), set(it["relevant"])) for it in answerable]
    actual_backend = ans[0][2]
    if actual_backend != a.backend:
        raise SystemExit(f"requested {a.backend} but retriever used {actual_backend} (index missing?)")
    una = [(top(q, a.backend)[0], kind, q) for q, kind in unanswerable]
    thr = RETRIEVAL_MIN_SCORE[a.backend]

    def at(t: float) -> dict:
        refused_un = sum(s < t for s, _, _ in una)
        false_ref = sum(s < t for s, *_ in ans)
        correct = sum(s >= t and d in rel for s, d, _, rel in ans)
        return {"threshold": round(t, 4),
                "refusal_rate_unanswerable": round(refused_un / len(una), 4),
                "refusal_off_topic": round(sum(s < t for s, k, _ in una if k == "off_topic") /
                                           max(1, sum(k == "off_topic" for _, k, _ in una)), 4),
                "refusal_near_domain": round(sum(s < t for s, k, _ in una if k == "near_domain") /
                                             max(1, sum(k == "near_domain" for _, k, _ in una)), 4),
                "false_refusal_answerable": round(false_ref / len(ans), 4),
                "answered_and_correct@1": round(correct / len(ans), 4)}

    finite = sorted({s for s, *_ in ans} | {s for s, *_ in una if s != float("-inf")})
    sweep_pts = [finite[int(i * (len(finite) - 1) / 8)] for i in range(9)] if finite else []
    report = {
        "backend": a.backend, "n_answerable": len(ans), "n_unanswerable": len(una),
        "operating_point": at(thr),
        "no_abstention_baseline": at(float("-inf")),
        "sweep": [at(t) for t in sorted(set(sweep_pts + [thr]))],
        "missed_unanswerable": [q for s, _, q in una if s >= thr],
        "caveat": "Thresholds chosen on these same query sets (in-sample); labels are a draft, not expert-reviewed.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"rag_abstention_{a.backend}.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "sweep"}, indent=1))


if __name__ == "__main__":
    main()
