"""
saathi_eval.py — Kisan Saathi: intent routing + plain RAG vs agentic RAG (+ optional live-LLM stage).

Offline part (free, deterministic, no network):
  A. Intent routing     accuracy, macro-F1, per-intent recall, confusions, latency      (eval/saathi_intents.json)
  B. Retrieval          plain RAG (retrieve once, always answer) vs agentic RAG (grade + rewrite + abstain),
                        with ablation (grade only, no rewrite) and a MIN_SCORE sweep tuned on the TUNE split
                        and reported on the held-out TEST split                           (eval/saathi_rag_set.json)

Live part (--gemini, needs GEMINI_ENABLED=true + GEMINI_API_KEY; stays inside the free-tier BudgetGuard):
  C. Answer quality     citation validity, Hindi-script compliance, web-search success, LLM-judge faithfulness,
                        end-to-end latency. Uses at most ~2*N + U Gemini calls (default N=8, U=4 -> ~20 calls).

Run:  .venv/bin/python eval/saathi_eval.py            # offline A+B
      .venv/bin/python eval/saathi_eval.py --gemini   # + C (free tier; prints calls used)
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.saathi import agentic_rag, intents, knowledge_index

OUT = ROOT / "eval" / "results"


# ---------------------------------------------------------------------------
# A. Intent routing
# ---------------------------------------------------------------------------

def eval_intents(name: str = "saathi_intents.json") -> dict:
    items = json.loads((ROOT / "eval" / name).read_text())["items"]
    preds, lat = [], []
    for text, gold in items:
        t0 = time.perf_counter()
        p = intents.classify(text)["intent"]
        lat.append((time.perf_counter() - t0) * 1e6)
        preds.append((text, gold, p))
    labels = sorted({g for _, g, _ in preds} | {p for _, _, p in preds})
    per = {}
    for lab in labels:
        tp = sum(1 for _, g, p in preds if g == lab and p == lab)
        fp = sum(1 for _, g, p in preds if g != lab and p == lab)
        fn = sum(1 for _, g, p in preds if g == lab and p != lab)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        per[lab] = {"precision": round(prec, 3), "recall": round(rec, 3),
                    "f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0, "n": tp + fn}
    gold_labels = [lab for lab in labels if per[lab]["n"]]
    scripts = defaultdict(lambda: [0, 0])
    for text, g, p in preds:
        s = "hindi" if re.search(r"[\u0900-\u097F]", text) else ("english" if re.fullmatch(r"[\x00-\x7F]+", text) else "mixed")
        scripts[s][0] += g == p
        scripts[s][1] += 1
    return {
        "n": len(items),
        "accuracy": round(sum(g == p for _, g, p in preds) / len(preds), 4),
        "macro_f1": round(statistics.mean(per[lab]["f1"] for lab in gold_labels), 4),
        "per_intent": per,
        "by_script_accuracy": {k: {"acc": round(c / n, 3), "n": n} for k, (c, n) in scripts.items()},
        "confusions": Counter(f"{g} -> {p}" for _, g, p in preds if g != p).most_common(),
        "errors": [{"text": t, "gold": g, "pred": p} for t, g, p in preds if g != p],
        "latency_us_p50": round(statistics.median(lat), 1),
        "latency_us_p95": round(sorted(lat)[int(0.95 * len(lat)) - 1], 1),
    }


# ---------------------------------------------------------------------------
# B. Retrieval: plain vs agentic
# ---------------------------------------------------------------------------

def _split(items: list, part: str) -> list:
    return [x for i, x in enumerate(items) if (i % 2 == 0) == (part == "tune")]


def _plain(q: str) -> dict:
    docs = knowledge_index.search(q, k=3)
    return {"status": "kb" if docs else "abstain", "docs": docs, "calls": 1}


def _agentic(q: str, rewrites: bool = True) -> dict:
    saved = agentic_rag.MAX_REWRITES
    if not rewrites:
        agentic_rag.MAX_REWRITES = 0
    try:
        r = agentic_rag.run(q, allow_llm_rewrite=False, allow_web=False)
    finally:
        agentic_rag.MAX_REWRITES = saved
    return {**r, "calls": sum(1 for s in r["trace"] if s["step"] == "retrieve")}


def score(fn, answerable: list, unanswerable: list) -> dict:
    hit1 = hit3 = answered_wrong = false_abstain = 0
    calls = []
    for q, gold in answerable:
        r = fn(q)
        calls.append(r["calls"])
        ids = [d["doc_id"] for d in r["docs"]] if r["status"] == "kb" else []
        if r["status"] != "kb":
            false_abstain += 1
        elif any(g in ids[:3] for g in gold):
            hit3 += 1
            hit1 += ids[0] in gold
        else:
            answered_wrong += 1
    abstain_ok = 0
    for q in unanswerable:
        r = fn(q)
        calls.append(r["calls"])
        abstain_ok += r["status"] != "kb"
    na, nu = len(answerable), len(unanswerable)
    correct = hit3 + abstain_ok  # right doc for answerable + refusal for unanswerable
    return {
        "answerable_hit@1": round(hit1 / na, 4), "answerable_hit@3": round(hit3 / na, 4),
        "answerable_wrong_doc": round(answered_wrong / na, 4), "false_abstain": round(false_abstain / na, 4),
        "unanswerable_abstain": round(abstain_ok / nu, 4),
        "unanswerable_confident_answer": round(1 - abstain_ok / nu, 4),
        "overall_correct": round(correct / (na + nu), 4),
        "balanced_correct": round(0.5 * hit3 / na + 0.5 * abstain_ok / nu, 4),
        "avg_retrieval_calls": round(statistics.mean(calls), 3), "n_answerable": na, "n_unanswerable": nu,
    }


def eval_retrieval() -> dict:
    data = json.loads((ROOT / "eval" / "saathi_rag_set.json").read_text())
    A, U = data["answerable"], data["unanswerable"]
    tuneA, tuneU, testA, testU = _split(A, "tune"), _split(U, "tune"), _split(A, "test"), _split(U, "test")
    current = agentic_rag.MIN_SCORE
    sweep = []
    for thr in [3, 4, 5, 6, 7, 8, 9, 10, 11, 12]:
        agentic_rag.MIN_SCORE = float(thr)
        sweep.append({"min_score": thr, **score(_agentic, tuneA, tuneU)})
    best = max(sweep, key=lambda r: (r["balanced_correct"], -abs(r["min_score"] - current)))
    agentic_rag.MIN_SCORE = float(best["min_score"])
    test_best = score(_agentic, testA, testU)
    agentic_rag.MIN_SCORE = current
    return {
        "current_min_score": current,
        "full_set": {
            "plain_rag": score(_plain, A, U),
            "agentic_grade_only": score(lambda q: _agentic(q, rewrites=False), A, U),
            "agentic_grade_rewrite": score(_agentic, A, U),
        },
        "held_out": {
            "tune_sweep": sweep, "chosen_min_score_on_tune": best["min_score"],
            "test_plain_rag": score(_plain, testA, testU),
            "test_agentic_current": score(_agentic, testA, testU),
            "test_agentic_tuned": test_best,
        },
        "examples": [{"q": q, "trace": _agentic(q)["trace"]} for q, _ in A[34:37]] + [{"q": q, "trace": _agentic(q)["trace"]} for q in U[:2]],
    }


# ---------------------------------------------------------------------------
# C. Live LLM stage (optional, free-tier budgeted)
# ---------------------------------------------------------------------------

JUDGE = """You are grading an agricultural assistant's answer for faithfulness.
SOURCES:
{sources}

ANSWER:
{answer}

Reply with ONE word: FAITHFUL if every factual claim in the answer is supported by the sources (generic safety
advice like "consult your KVK" is allowed), otherwise UNFAITHFUL."""


def _pace(text_llm, headroom: int = 3) -> None:
    """Wait until this minute has room for one more Saathi turn (up to ~3 Gemini calls), so the budget guard never
    has to refuse a call mid-eval (a refusal would be scored as a quality failure) and we stay under the free RPM."""
    while text_llm.BUDGET.status()["last_minute"] > text_llm.BUDGET.status()["rpm"] - headroom:
        time.sleep(5)


def eval_live(n: int, u: int) -> dict:
    import os
    os.environ.setdefault("TRANSLATION_ENABLED", "false")
    from src.saathi import assistant
    from src.zone2_cloud.gemini import text_llm
    from src.zone3_memory.db import engine, farm_memory

    if not text_llm.gemini_ready():
        return {"skipped": "GEMINI_ENABLED/GEMINI_API_KEY not set"}
    tmp = ROOT / "var" / "eval_saathi.db"
    farm_memory.DEFAULT_DB_PATH = tmp
    os.environ.pop("DATABASE_URL", None)
    engine.init_schema()
    before = text_llm.BUDGET.status()["used_today"]
    data = json.loads((ROOT / "eval" / "saathi_rag_set.json").read_text())
    rows = []
    for i, (q, _gold) in enumerate(data["answerable"][:n]):
        lang = "hi" if i % 2 else "en"
        _pace(text_llm)
        t0 = time.perf_counter()
        r = assistant.respond("FARM-001", q, lang=lang, allow_web=False)
        lat = (time.perf_counter() - t0) * 1000
        cited = set(re.findall(r"\[((?:KB|G|C|S|L)-[\w-]+)\]", r["answer"]))
        allowed = {s["id"] for s in r["sources"]}
        verdict = None
        if r["answered_by"].startswith("gemini") and r["sources"]:
            docs = {d["doc_id"]: d for d in knowledge_index.all_docs()}
            src = "\n\n".join(f"[{s['id']}] {docs[s['id']]['text'][:1500]}" for s in r["sources"] if s["id"] in docs)
            # 20 tokens, not 5: newer models split the verdict word into several tokens ("FA" + "ITH" + "FUL").
            v = text_llm.generate_text(JUDGE.format(sources=src, answer=r["answer"]), temperature=0.0, max_tokens=20)
            word = re.sub(r"[^A-Z]", "", (v or "").upper())
            verdict = None if not word else (word.startswith("FAITHFUL") or ("FAITHFUL" in word and "UNFAITHFUL" not in word))
        deva = len(re.findall(r"[\u0900-\u097F]", r["answer"])) / max(1, len(re.findall(r"\w", r["answer"])))
        rows.append({"q": q, "lang": lang, "answered_by": r["answered_by"], "latency_ms": round(lat),
                     "citations_valid": cited <= allowed, "has_citation": bool(cited),
                     "hindi_ok": (deva > 0.5) if lang == "hi" else None, "faithful": verdict,
                     "removed_citations": r["guardrails"]["citations_removed"]})
    web = []
    for q in data["unanswerable"][:u]:
        _pace(text_llm)
        t0 = time.perf_counter()
        r = agentic_rag.run(q, allow_llm_rewrite=True, allow_web=True)
        urls = [s["url"] for s in r["sources"] if s.get("url")]
        web.append({"q": q, "status": r["status"], "n_sources": len(urls), "latency_ms": round((time.perf_counter() - t0) * 1000),
                    "gov_or_research_sources": sum(bool(re.search(r"\.gov\.in|icar|\.nic\.in|krishi|agri|\.ac\.in|\.org", x)) for x in urls)})
    llm_rows = [x for x in rows if x["answered_by"].startswith("gemini")]
    judged = [x["faithful"] for x in llm_rows if x["faithful"] is not None]
    hi_rows = [x["hindi_ok"] for x in rows if x["hindi_ok"] is not None and x["answered_by"].startswith("gemini")]
    return {
        "n_answerable": len(rows), "n_llm_answers": len(llm_rows),
        "citation_validity": round(sum(x["citations_valid"] for x in llm_rows) / max(1, len(llm_rows)), 3),
        "answers_with_citation": round(sum(x["has_citation"] for x in llm_rows) / max(1, len(llm_rows)), 3),
        "faithfulness_llm_judge": round(sum(judged) / len(judged), 3) if judged else None, "judged": len(judged),
        "hindi_script_compliance": round(sum(hi_rows) / len(hi_rows), 3) if hi_rows else None,
        "latency_ms_p50": statistics.median([x["latency_ms"] for x in rows]) if rows else None,
        "web_search_success": round(sum(w["status"] == "web" for w in web) / max(1, len(web)), 3),
        "web_latency_ms_p50": statistics.median([w["latency_ms"] for w in web]) if web else None,
        "gemini_calls_used": text_llm.BUDGET.status()["used_today"] - before,
        "rows": rows, "web": web,
    }


def to_md(r: dict) -> str:
    a, b = r["intents"], r["retrieval"]
    fs, ho = b["full_set"], b["held_out"]
    lines = ["# Kisan Saathi eval", "", "Generated by `eval/saathi_eval.py`. Offline, deterministic.", "",
             "## A. Intent routing (rule-based, EN / HI / Hinglish)", "",
             f"- n = {a['n']}, **accuracy {a['accuracy']:.1%}**, macro-F1 {a['macro_f1']:.3f}, latency p50 {a['latency_us_p50']} µs / p95 {a['latency_us_p95']} µs",
             "- By script: " + ", ".join(f"{k} {v['acc']:.0%} (n={v['n']})" for k, v in a["by_script_accuracy"].items()),
             "- Errors: " + "; ".join(f"“{e['text']}” {e['gold']}→{e['pred']}" for e in a["errors"]) if a["errors"] else "- Errors: none", "",
             "| intent | precision | recall | F1 | n |", "|---|---|---|---|---|"]
    lines += [f"| {k} | {v['precision']:.2f} | {v['recall']:.2f} | {v['f1']:.2f} | {v['n']} |" for k, v in a["per_intent"].items()]
    h = r["intents_holdout"]
    lines += ["", (f"**Held-out set** (`saathi_intents_holdout.json`, written before this router version was run on it): "
              f"n = {h['n']}, **accuracy {h['accuracy']:.1%}**, macro-F1 {h['macro_f1']:.3f}"),
              "- Held-out errors: " + ("; ".join(f"“{e['text']}” {e['gold']}→{e['pred']}" for e in h["errors"]) or "none")]
    lines += ["", "## B. Retrieval: plain RAG vs agentic RAG (offline: no LLM rewrite, no web)", "",
              (f"Full set: {fs['plain_rag']['n_answerable']} answerable + {fs['plain_rag']['n_unanswerable']} unanswerable questions. "
              f"MIN_SCORE = {b['current_min_score']}."), "",
              "| variant | hit@1 | hit@3 | wrong doc | false abstain | abstain on unanswerable | balanced correct | retrieval calls |",
              "|---|---|---|---|---|---|---|---|"]
    for name, s in fs.items():
        lines.append(f"| {name} | {s['answerable_hit@1']:.1%} | {s['answerable_hit@3']:.1%} | {s['answerable_wrong_doc']:.1%} | "
                     f"{s['false_abstain']:.1%} | {s['unanswerable_abstain']:.1%} | {s['balanced_correct']:.1%} | {s['avg_retrieval_calls']} |")
    lines += ["", f"**Held-out:** MIN_SCORE chosen on the tune split = {ho['chosen_min_score_on_tune']}; scored on the test split:", "",
              "| test split | hit@3 | false abstain | abstain on unanswerable | balanced correct |", "|---|---|---|---|---|"]
    for name in ("test_plain_rag", "test_agentic_current", "test_agentic_tuned"):
        s = ho[name]
        lines.append(f"| {name} | {s['answerable_hit@3']:.1%} | {s['false_abstain']:.1%} | {s['unanswerable_abstain']:.1%} | {s['balanced_correct']:.1%} |")
    live = r.get("live")
    lines += ["", "## C. Live LLM stage", ""]
    if not live or live.get("skipped"):
        lines.append(f"Not run ({(live or {}).get('skipped', 'pass --gemini')}). See SETUP_GUIDE.md → 'Run the Gemini evals'.")
    else:
        lines += [f"- LLM answers: {live['n_llm_answers']}/{live['n_answerable']}; citation validity {live['citation_validity']:.0%}; answers with ≥1 citation {live['answers_with_citation']:.0%}",
                  f"- Faithfulness (Gemini-as-judge, n={live['judged']}): {live['faithfulness_llm_judge']}",
                  f"- Hindi script compliance: {live['hindi_script_compliance']}; latency p50 {live['latency_ms_p50']} ms",
                  f"- Web-search fallback success on unanswerable: {live['web_search_success']:.0%} (p50 {live['web_latency_ms_p50']} ms)",
                  f"- Gemini calls used: {live['gemini_calls_used']} (free-tier budget guard)"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini", action="store_true", help="also run the live LLM stage (free tier, budgeted)")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--u", type=int, default=4)
    args = ap.parse_args()
    res = {"intents": eval_intents(), "intents_holdout": eval_intents("saathi_intents_holdout.json"),
           "retrieval": eval_retrieval()}
    if args.gemini:
        res["live"] = eval_live(args.n, args.u)
    else:  # an offline rerun must not erase the last (paid-for, budgeted) live result
        prev = OUT / "saathi_eval.json"
        old = json.loads(prev.read_text()).get("live") if prev.exists() else None
        if old and not old.get("skipped"):
            res["live"] = {**old, "carried_over": True}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "saathi_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    (OUT / "saathi_eval.md").write_text(to_md(res))
    print(to_md(res))


if __name__ == "__main__":
    main()
