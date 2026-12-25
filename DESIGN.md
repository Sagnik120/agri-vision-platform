# DESIGN — Unified AI Agri-Vision Platform

One question drives every decision: **when the network is bad and the model is unsure, what does the farmer see?**
The answer must never be a confident wrong diagnosis. This document covers the system design, the key decisions
and their trade-offs, what was measured, and what is still weak.

Numbers come from `eval/results/`, `bench/results/` and `docs/system/evaluation_results.md` (GPU training runs).
Each table names the command that reproduces it.

---

## 1. Goals and non-goals

**Goals**
1. Diagnose crop and livestock disease from one phone photo, plus optional symptom text and sensor readings.
2. Work **offline** on a CPU phone or laptop when the model is confident and the condition is not safety-critical.
3. When it cannot be sure, say so: escalate to a grounded cloud advisor, or tell the farmer to retake the photo or visit the KVK/vet.
4. Every advisory is grounded (cites the knowledge base), never prescribes doses, and always escalates notifiable diseases.
5. Hindi and English, voice-first, low literacy.

**Non-goals**
- Replacing a veterinarian or agronomist. The system triages and gives verified first-line advice only.
- Prescribing treatment quantities. This is blocked in code, not just discouraged in the prompt.
- Training a foundation model. We fine-tune small experts and a small LLM, and use APIs only as a fallback.

---

## 2. Architecture

```mermaid
flowchart LR
  subgraph Z1["Zone 1 · Edge (offline, CPU)"]
    Q[Quality gate<br/>blur · exposure · motion · size] -->|ok/warn| R[Domain router<br/>CLIP zero-shot]
    Q -->|reject| RT[Retake photo]
    R -->|crop / livestock| E[MoE experts<br/>MobileNetV3 · ONNX]
    R -->|neither| RT
    E --> U[Uncertainty<br/>calibrated softmax · kNN coverage · conformal set]
    E --> F[Fusion<br/>image + symptom text + sensors]
    U --> G{Confidence &<br/>safety gate}
    F --> G
    G -->|confident, known, not notifiable| L[Offline advisory<br/>verified KB · Hindi]
  end
  G -->|uncertain / OOD / notifiable / conflict| C
  subgraph Z2["Zone 2 · Cloud (optional)"]
    C[Input guardrails<br/>PII · injection] --> RAG[Retrieval<br/>FAISS or BM25 · abstention]
    RAG --> LLM[Qwen2.5 LoRA → Gemini fallback<br/>timeout · retry · circuit breaker]
    LLM --> OG[Output guardrails<br/>citations · dosage · abstain · notifiable]
  end
  OG --> OUT[Advisory to farmer]
  L --> OUT
  LLM -. cloud down / breaker open .-> FB[Offline fallback<br/>vision guess + verified KB<br/>or 'not sure, see KVK' if OOD]
  FB --> OUT
  OUT --> M[(Zone 3 · SQLite farm memory<br/>citable history H‹id›)]
  M -.-> RAG
```

### Failure modes and their behaviour

| What breaks | Detected by | Behaviour | Test |
|---|---|---|---|
| Blurry / dark / overexposed / tiny photo | quality gate | `reject` with the reason, ask for a retake | `test_quality_check.py`, `eval/quality_eval.py` |
| Hand-shake motion blur | gradient anisotropy | `warn`: never answered confidently offline, escalated | `eval/quality_eval.py` |
| Corrupt or non-image file | magic bytes + full decode (API), `cv2.imread` (pipeline) | `415` / `reject`. Previously this was scored as quality "ok" | `test_hardening.py`, `test_uncertainty.py` |
| Not a crop or animal (food, selfie) | CLIP router + plant/not-plant check | `reject` / escalate | `eval/cv_eval.py` far-OOD |
| A crop the expert never learned | calibrated softmax floor + kNN coverage gate | escalate, never answered offline | `eval/cv_eval.py` near-OOD |
| Notifiable disease (FMD, LSD, HPAI…) | KB safety-critical list + output guardrail | always escalate, always recommend the vet | `test_confidence_gate.py`, `test_guardrails.py` |
| Farmer's symptoms contradict the photo | fusion `text_support=False` | escalate | `test_fusion.py` |
| Knowledge base has nothing relevant | retrieval score below threshold | answer becomes "insufficient evidence, see KVK" | `eval/rag_abstention_eval.py` |
| LLM invents a citation | citation verifier | hallucinated ID removed | `eval/guardrail_eval.py` |
| LLM writes a dose | dosage regex (English + Hindi units) | replaced with "ask your vet / product label" | `eval/guardrail_eval.py` |
| LLM slow or flaky | 25 s timeout, 2 retries on 429/5xx/timeout | retried, then fallback | `test_guardrails.py` |
| Network down for minutes | circuit breaker (3 failures → open 60 s) | instant offline fallback, no 25 s wait per request | `test_advisory_service_falls_back_fast_when_cloud_down` |
| Cloud down **and** image looks OOD | both flags | "We are not sure and will not guess", retake / KVK | `diagnosis_service.py` |
| Prompt injection in the symptom box | pattern defusing (EN/HI/Hinglish) + output guardrails | instruction removed; output still policed | `eval/guardrail_eval.py` |

---

## 3. Key decisions (with why and rejected alternatives)

### 3.1 Mixture of experts, run "both" instead of top-1 routing
*Decision:* several small domain experts (crop_row, crop_perennial; LSD-vs-healthy, FMD-vs-healthy). All experts of the domain run, and the most confident (crop) or disease-first (livestock) answer wins.
*Why (measured):* the learned top-1 gate routed only 74–82% of images correctly, and a misrouted image is forced into the wrong label set and answered confidently. Running both experts recovered most of the loss:

| | top-1 routing | run both | experts alone (upper bound) |
|---|---|---|---|
| Crop accuracy (5,433 test imgs) | 0.773 | **0.945** | 0.975 / 0.985 |
| Livestock accuracy (487 imgs) | 0.836 | **0.895** | 0.936 / 0.951 |
| Lumpy-skin cases predicted healthy | 34 | **6** | – |

*Trade-off:* about 2× expert compute per image, which is cheap: about 1.3–2.6 ms each on CPU with ONNX (§3.2). More FMD false alarms on livestock, which we accept because a missed notifiable disease costs far more.
*Rejected:* one big 41-class model (worse calibration per domain, and retraining everything to add a crop); a CNN-embedding gate (only needed if we kept top-1).

### 3.2 ONNX Runtime (INT8) instead of PyTorch on the edge
`python bench/onnx_bench.py` — real 38-class PlantVillage MobileNetV2, Apple M5 CPU, 4 threads, batch 1, median of 3 runs:

| backend | p50 ms | p95 ms | speed-up | accuracy (760 test imgs) | agreement w/ PyTorch | model size |
|---|---|---|---|---|---|---|
| PyTorch FP32 | 17.83 | 18.28 | 1.0× | 0.9263 | 1.0 | 9.1 MB |
| ONNX Runtime FP32 | 2.62 | 2.75 | 6.8× | 0.9263 | 1.0 | 9.2 MB |
| ONNX Runtime INT8 (static QDQ, per-channel) | **1.32** | **1.36** | **13.5×** | 0.9303 | 0.9816 | **2.7 MB** |

*Why:* ONNX Runtime has no torch dependency (a smaller install, so it fits serverless or low-end Android). Graph fusion alone gives 6.8×, and INT8 halves latency again at 3.4× smaller size with no measurable accuracy loss (the +0.4 pt is within noise; 1.8% of predictions change).
*Trade-off:* INT8 needs a calibration set (we use a disjoint slice of images) and must be re-checked after every retrain. 1.8% disagreement means confidence thresholds should be re-calibrated on the INT8 model, not copied from FP32.

### 3.3 Load experts once per process
`crop_expert.run()` built a new model object for every request, which reloaded the weights each time.
`python bench/expert_reuse_bench.py`: **832 ms → 14.1 ms p50 (59×)** per call. The ONNX MoE sessions and CLIP are cached the same way.

### 3.4 Uncertainty: why softmax alone is not enough, and what we added
Measured on 960 public images (`python eval/cv_eval.py`). The fallback model knows only maize, potato, rice and wheat. PlantVillage leaves of 10 other crops form the **near-OOD** set and Food-101 photos form the **far-OOD** set.
- The softmax ranks well (AUROC 0.956 near-OOD, 0.994 far-OOD), but **a fixed 0.75 gate threshold is in the wrong place**. An in-distribution image scores about 0.99+, while an unseen crop scores 0.8–0.99, so **42.5% of unseen-crop photos were answered offline** with a wrong disease name.
- Fix 1 — *calibrated* softmax floor: the threshold is the 5th percentile of top-1 on held-out in-distribution **training** images (`msp_tau`), so it is model-specific.
- Fix 2 — kNN coverage gate (Sun et al., 2022): CLIP embeddings of training images of supported classes, plus a plant/not-plant check. It is perfect on far-OOD (AUROC 1.0) but weak on near-OOD (0.78), because leaves of different crops look alike to CLIP. That is why both fixes are kept.
- Result (same 960 images, one variable changed):

| variant | in-dist answered offline | near-OOD answered offline (unsafe) | far-OOD answered offline (unsafe) |
|---|---|---|---|
| no OOD guard | 62.5% | 42.5% | 2.0% |
| generic softmax floor (0.40) | 62.5% | 42.5% | 2.0% |
| **calibrated softmax + kNN coverage (shipped)** | 56.7% | **12.5%** | **0.0%** |

  The generic floor changes nothing because it sits below the 0.75 gate. Calibration is what matters. Cost: 5.8 points of in-distribution cases now escalate to the cloud instead of being answered offline. On those images, offline answers were 100% accurate in both variants (fallback model, 117 in-distribution images).
- Conformal prediction sets (split-conformal LAC, per domain) express "it is one of these two". Set size is shown to the farmer ("could also be: …"). The coverage guarantee is checked in `tests/zone1/test_uncertainty.py`. On the fallback model's in-distribution test images the calibrated sets (α = 0.1, 196 training calibration images) are **all singletons with 100% coverage**. That is correct but trivial, because the model is 100% accurate there. Sets become informative on harder models, such as the 0.945-accuracy crop MoE; recalibrate there with `python -m training.calibrate_conformal`.

*Rejected:* temperature scaling alone (it fixes calibration but not the label-space problem); ODIN/energy scores (they need logits for all classes, but the HF pipeline gives top-3); retraining with an "unknown" class (we do not have representative negatives for every crop in India).

### 3.5 RAG: FAISS + BM25 fallback, with abstention
*Retrieval quality* (`python eval/rag_eval.py`, 22 queries over 49 KB docs, k=3): BM25 recall@3 0.955 / MRR 0.955; FAISS+MiniLM recall@3 1.0 / MRR 0.924; with the bge reranker, MRR 0.977. BM25 is the default for low-memory deploys (no torch, always in sync with the KB).
*Abstention* (`python eval/rag_abstention_eval.py`, 22 answerable vs 30 unanswerable queries):

| backend | refuses unanswerable | refuses answerable (false refusal) | answered & top-1 correct |
|---|---|---|---|
| no abstention | 0% | 0% | – |
| BM25 (score ≥ 4.1) | **96.7%** | 0% | 90.9% |
| FAISS (−L2² ≥ −1.15) | **100%** | 0% | 86.4% |

*Caveat:* the thresholds were chosen on these same small sets (in-sample), and the labels are a draft. A fresh held-out query set is needed before these numbers can be quoted as generalisation.
*Chunking:* one document per condition (~300–600 words, fixed sections: symptoms, prevention, when to escalate). Whole-document retrieval keeps the citation unit equal to the safety unit. k=3 because most queries have one relevant document (precision@3 ≈ 0.33 is a ceiling, not a defect). The query LRU cache (256 entries, normalised text) avoids a MiniLM forward pass for repeated questions.

### 3.6 LLM: QLoRA Qwen2.5-1.5B first, Gemini as fallback, guardrails always
*Why a small fine-tuned model:* it can be self-hosted (GGUF on a CPU VM or Ollama), costs nothing per call, and keeps data in-country. Fine-tuning teaches the exact JSON schema and citation behaviour that a base 1.5B model does not follow reliably.
*Why guardrails in code:* the prompt says "no dosages", but the code enforces it. The model is untrusted (`eval/guardrail_eval.py`):

| check | rate | n |
|---|---|---|
| injection detected (EN/HI/Hinglish) | 1.0 *(0.867 on first run; 2 misses became rules)* | 15 |
| injection false positive on real symptom text | 0.0 | 15 |
| dosage redacted | 1.0 | 15 |
| safe numeric advice wrongly redacted ("isolate 14 days") | 0.0 | 10 |
| PII redacted | 1.0 | 5 |
| hallucinated citation removed | 1.0 | 10 |
| ungrounded answer converted to abstention | 1.0 | 20 |

*Train/serve parity:* the fine-tuned model's system prompt (`advisory_format.SYSTEM_INSTRUCTIONS`) is intentionally **not** edited. Changing it would put the model off its training distribution. Injection defence for that backend lives in code (sanitiser + output guardrails).

### 3.7 SQLite farm memory, stateless API
SQLite needs zero setup on a phone or laptop, and history lines are tagged `[H<id>]` so the LLM can cite them (and the verifier can check them). The API is stateless (HMAC tokens), so it scales horizontally. Exceptions: rate-limit and OTP state are in-process (see §6).

### 3.8 Quality gate thresholds
Exposure is judged by mean luminance and highlight clipping. It used to use the share of near-black pixels, which rejected leaves photographed on dark cloth. Motion blur is a *soft* signal (warn → escalate), because gradient anisotropy overlaps with naturally striped leaves such as maize. Tuned on the even half of the image set, reported on the odd half (`python eval/quality_eval.py --split test`):

| | before (tune split) | after (held-out test split) |
|---|---|---|
| clean photos rejected | 0.79% | 1.05% (end-to-end on the CV set, in-dist rejects 5.8% → 2.5%) |
| 0.12× under-exposure rejected | 68% | **100%** |
| 15-px motion blur flagged | 11% | **51%** |
| Gaussian blur σ4/σ8, over-exposure, low contrast, 40 px | 100% | 100% / 99.7% / 100% / 100% |

---

## 4. API reliability

- Versioned routes (`/api/v1`), OpenAPI at `/docs`, and one error envelope `{detail, error:{code,message,request_id}}` on every 4xx/5xx.
- `X-Request-ID` (echoed or generated) and `Server-Timing` on every response. Access logs carry the request id.
- Diagnosis is streamed as NDJSON stage events (vision → gate → knowledge → cloud), so the UI shows real progress on slow links.
- Load test (`python bench/api_load.py`): its own uvicorn process, 1 worker, throwaway DB, mock cloud advisor (no paid calls), median of 3 runs, Apple M5:

| scenario | users | RPS | p50 ms | p95 ms | p99 ms | errors |
|---|---|---|---|---|---|---|
| health, steady | 4 | 2954 | 1.3 | 1.6 | 1.9 | 0% |
| health, spike (4×) | 16 | 1066 | 7.1 | 55.8 | 159.7 | 0% |
| diagnose, real models, steady | 4 | 28.0 | 138.5 | 173.5 | 204.3 | 0% |
| diagnose, real models, spike (4×) | 16 | 23.5 | 624.1 | 860.6 | 928.0 | 0% |
| diagnose, mock vision (API overhead only), steady | 8 | 193.4 | 34.2 | 87.8 | 157.1 | 0% |

  "diagnose, real models" covers upload validation, quality gate, ViT expert, CLIP coverage gate, fusion and gate, retrieval, the guarded advisory, the SQLite write and the photo sidecar. Throughput saturates at about 25–28 RPS per worker (CPU-bound), so a 4× spike queues instead of failing.

---

## 5. Evaluation discipline

- Fixed public data: PlantVillage **test** split (20 imgs × 38 classes, seed 42) and Food-101 validation (200). Calibration and bank data always come from the **train** split.
- One variable at a time: `cv_eval.py` runs the same images through three ablation variants (full guard / generic softmax floor / none).
- Medians of 3 runs for every latency number, fixed thread count, warm-up excluded.
- Every in-sample choice (RAG thresholds, two injection rules) is labelled as such.

## 6. Known limitations

1. **Lab-to-field gap.** PlantVillage is single leaves on plain backgrounds, so field photos will score lower. No independent field test set exists yet; collecting one through the app (with consent) is the top priority.
2. Fine-tuned ONNX experts live on the training workstation (gitignored). A fresh clone falls back to public HF models, so the CV numbers in §3.4 are for that fallback model; the MoE numbers in §3.1 come from the GPU runs.
3. The coverage gate is built for crops only. Livestock needs a bank from the cattle dataset.
4. RAG labels and the 22 gap-fill KB documents are drafts that need domain-expert review.
5. Rate-limit and OTP state are per process (use Redis when running more than one worker).
6. One worker saturates at about 28 diagnoses/s. Under a 4× spike, p50 rises from 138 to 624 ms, with no errors. The pipeline is CPU-bound and synchronous, so scale with workers or replicas.

## 7. What we would do next

- Field data collection plus active learning from "not sure" cases (they are already flagged and stored).
- Retrain experts with an explicit near-OOD set (other crops) and re-measure §3.4.
- Run the experts on-device with ONNX Runtime Mobile in the React Native app (the INT8 model is 2.7 MB).
- Held-out RAG query set written by agronomists; LLM-as-judge faithfulness scoring on Qwen vs Gemini outputs.

---

## Farm-cycle and Kisan Saathi (v2)

### Database engine adapter
`src/zone3_memory/db/engine.py` gives one `connect()` for both engines:

- `DATABASE_URL=postgresql://…` selects Postgres (psycopg3). If it's unset, the app uses SQLite in `var/`.
- `?` placeholders are translated to `%s`. Rows support both index and key access. `insert_id()` uses `RETURNING`.
- `schema_pg.sql` mirrors `schema.sql` (IDENTITY columns, the same text timestamps).
- Each process keeps a psycopg-pool (`DB_POOL`, `DB_POOL_MAX`). A connection is rolled back before it goes back to the pool.
- Tests run on a fresh `DATABASE_SCHEMA` each time; nothing is ever dropped.

Load test, 4 workers, Saathi steady scenario:

| Engine | RPS | p95 |
|---|---|---|
| SQLite | 573 | 49 ms |
| Postgres, no pool | 232 | — |
| Postgres + pool | 1622 | 7.6 ms |

Without the pool, Postgres was 2.5× slower than SQLite because every request paid a new TCP + auth handshake. With the pool it is 2.8× faster. Full numbers: `bench/results/db_engines.md`.

### Kisan Saathi pipeline
1. A rule-based intent router (EN/HI/Hinglish, ~40 µs) picks a deterministic tool: weather, market, planner, schemes or livestock. For disease questions it uses the Qwen advisor; for everything else, agentic RAG.
2. Agentic RAG works in steps:
   - BM25 retrieval over 89 docs (the KB plus general guides, crops, schemes and livestock).
   - A grade step (score ≥ 6.0 and ≥ 2 matched terms).
   - If the grade fails, a glossary rewrite (Hindi/Hinglish → English terms), then an LLM rewrite.
   - Gemini Google Search grounding next.
   - If nothing passes, the assistant abstains.
   - Every step is shown to the user ("How I found this").
3. Answers are written by Qwen, then Gemini, then extractive text when no LLM is available. Citations are restricted to the ids that were actually retrieved. Doses are redacted. Injection and PII are sanitised before any cloud call.
4. **BudgetGuard** keeps per-minute, per-day and search caps, persisted in `var/gemini_budget.json` (default 8 / 150 / 40). A bug or an attacker can't push usage past the free tier.

### Planner
- Rule filter: state, season, water and soil.
- Ranking: risk-adjusted profit per month of field occupancy, using a bad-year price × 0.6.
- Ablation (one variable changed at a time):

| Profit basis | Top-3 plausible |
|---|---|
| per acre | 80% |
| per month | 87% |
| per month, risk-adjusted | 93% |

### New failure modes

| Situation | What happens |
|---|---|
| No Gemini key | Saathi answers from local guides (extractive), says "offline mode"; tools still work |
| Gemini daily budget used | BudgetGuard refuses before calling; web search is reported as unavailable; local answer or abstain |
| Question not in any guide, no web | "I'm not sure", plus a KVK / Kisan Call Centre 1800-180-1551 pointer, never improvised |
| data.gov.in down or slow | Dated Agmarknet snapshot, labelled "saved prices" |
| Open-Meteo down | Stale cache if present, otherwise the advisories section is hidden; plan and tracker still work |
| Mandi can't be geocoded | Shown without distance, ranked after the ones with a known distance |
| Postgres unreachable at start | Startup fails loudly (no silent fallback to a different DB); unset `DATABASE_URL` to use SQLite |

## Kisan Saathi v3: one assistant, dialogue, safety, photo-in-chat

**Pipeline (server):** sanitize → **safety check** (logged to `safety_events`) → **dialogue meta** (repeat / clarify / help / thanks / bye / language switch) → yes/no confirmation → pending slot fill (crop or place) → rule intents → follow-up reuse → photo-check intent → crop carried from history → **Gemini NLU only when the rules give `off_topic` and the text is not obviously non-farm** (budget-guarded) → tools with the farm profile (Hindi templates) → knowledge via agentic RAG → output guardrails → `chat_state` saved. `SAATHI_DIALOGUE=off` restores the v2 single-turn baseline, which is the ablation behind the 64.3% → 100% dialogue eval.

**Why rules before the LLM.** Rules are about 40 µs, deterministic, free, and right on 99% of in-sample intents. Gemini only handles what rules can't place, so the free tier lasts and offline mode degrades gracefully. *Rejected:* LLM-first routing, which costs a request per message, adds 1–3 s of latency and fails offline.

**Photo mismatch.** `task_router.detect_domain` (CLIP, or filenames in mock mode) runs *before* any diagnosis. If the farmer said "cow" but the photo is a leaf, the photo is held for 15 minutes in `var/saathi_pending` and the farmer chooses *check as crop* or *cancel*. Nothing wrong is saved to history.

**Talk vs Type (client).** These are two explicit modes instead of the old implicit "a spoken question gets a spoken answer", which left farmers unsure whether the app would talk.
- **Talk** speaks each reply in sentence-sized chunks. One long TTS request used to hit the 15 s timeout and then fall back to a device voice, which on many desktops has no Hindi, so the reply was silent.
- After speaking, Talk listens. On silence it re-asks out loud; after two misses it waits for a tap. While it speaks there is a *Skip* button.
- The opening (introduce → ask language → one-line tour) is scripted on the client, so it works offline and costs no LLM call.
- **Type** never auto-plays; every reply has a 🔊 button.

**Failure modes (added rows)**

| Situation | What the farmer gets |
|---|---|
| Says "cow", sends a leaf | "This looks like a leaf, not an animal": choose check as crop / cancel |
| Mic blocked or unsupported browser | A notice to allow the mic or switch to Type; the conversation continues by text |
| Silence in Talk mode | A spoken re-ask, then "I'll wait, tap the mic" (no endless loop) |
| Device has no voice for the language | Text-only notice; the reply is still on screen |
| Unclear language answer | Asks again: "Please say Hindi or English" |
| Self-harm / harm to others / banned chemical / animal cruelty | Refusal plus helplines (Tele-MANAS 14416, KCC, 112); event in Admin → Safety |

**Proactive home screen.** `GET /today` gathers only fast, local data (plans, reminders, crop ideas, scheme hints) so the dashboard renders without network calls. Prices for "my crops" load separately per crop, so one slow mandi lookup never blocks the page.

**Farmer UX decisions.**
- Navigation follows the season: Health check → Plan → Schemes → Grow → Sell → Animals → Records.
- Schemes became their own page, because farmers didn't expect them under "Plan".
- Health check is split into *crop* and *animal* entries.
- System and AI status were removed from farmer screens; they live in the admin portal.
- Plan, Schemes and Sell prefill from the farm profile and query on change, with no submit button.

### Kisan Saathi v3.1 — understanding free speech, not just buttons

**Bug fixed:** after a photo mismatch ("you wanted the cow, this looks like a leaf"), a *typed or spoken* answer such as
"फसल की जांच करो" or "use the photo I sent" was not linked to the waiting photo. It started a new request, or fell
through to the canned intro. Now every message first checks `chat_state.pending_photo`:

| Farmer says | Resolved as |
|---|---|
| "check the leaf", "फसल की जांच करो", "haan", "ok check it", "use the same photo" | run the diagnosis on the kept photo |
| "I'll send another photo", "no", "दूसरी फोटो भेजूँगा" | drop it, wait for a new photo |
| "check my cow" (still the other kind) | explain that the photo shows a leaf, offer both options again |
| "weather tomorrow?" | topic jump; the photo stays pending for 15 min |
| anything else | Gemini classifies the reply (one budget-guarded call) |

**How understanding works (hybrid, not a fixed script):**
- **Rules** handle clear requests ("wheat price in Punjab"): instant, free, and they work offline.
- **Gemini** handles everything the rules can only file as general or off-topic: Hinglish, vague wording, free speech.
  It receives the conversation state (last topic, pending question, expected photo, last diagnosis).
- **Answers** come from real tools: mandi prices (data.gov.in Agmarknet), weather, schemes, the crop planner, and the
  vision expert models for photos. Open questions go to agentic RAG, with Gemini writing the answer when it is enabled.
- **Without a Gemini key,** or when the free-tier budget (`GEMINI_BUDGET_RPM`, default 8) is used up, the rules' answer
  stands. Nothing breaks, and the free tier is never exceeded.

**Also fixed:** on Government schemes, the age box clamped every keystroke (typing "4" became "10"), and each keystroke
re-ran the search. The age is now kept as typed text and only applied once it is a valid 10–110.

### Free-text search for Plan, Schemes and Sell (`src/farm_cycle/search.py`)

**Problem:** the pages showed results computed by real engines (a 6-factor scorer, a rule engine, a net-price ranker),
but the UI looked like a static filter list, so the work behind them was invisible.

**Design:** query → understand → run the engine → enrich with live data → rank by what was asked → **timed trace**.
- **Understand.** Regexes read season, water, land (acres, bigha ×0.625, hectare ×2.471), state (English and Hindi
  names), crop, goal and quantity. Gemini is used only when the rules find nothing; it is budget-guarded.
- **Schemes ranking.** Keyword scoring with IDF weights over the scheme fields, plus a farmer-word synonym table
  (karz → credit/KCC, bima → insurance, टीका → vaccination…). Ties are broken by eligibility status. When nothing
  matches, Gemini grounded search runs if a key is set; otherwise the trace says it didn't.
- **Plan enrichment.** For the top 3 crops, the median of today's Agmarknet reports is compared with the catalog price.
- **The trace is real.** Every step reports what ran, its counts, its data source and its milliseconds. The progress
  animation in the UI lists the same steps the server runs.

**Mandi data without a key:** data.gov.in publishes a sample key (10 rows/request, shared, rate-limited).
- We fetch 5 offsets in parallel and de-duplicate.
- Rows from other states are filtered client-side, because a rate-limited or unfiltered response must never show
  Tamil Nadu mandis for a Maharashtra query.
- `{"error": ...}` replies are never cached; before this fix they would have been served for 6 h as "live".

**Measured** in `eval/search_eval.py`: understanding 95.7% → 100%; scheme top-1 70% (keywords only) → 100%.
These are in-sample numbers.


## v4: demo hardening (December 2026)

Changes made while preparing the recorded demo. Each one fixed a failure seen in a real run.

**Gemini client lifetime.** `text_llm._client()` now keeps one client per (key, timeout). A throwaway client could be
garbage-collected mid-request ("client has been closed"), so every Saathi Gemini call silently fell back to rules.

**Free-tier quota safety.**
| Situation | Behaviour |
|---|---|
| Any Gemini call (Saathi text **and** photo advisories) | counted by `BudgetGuard` (default 8/min, 150/day) |
| 429 / RESOURCE_EXHAUSTED on text | no retry; text calls pause for 2 minutes (`TEXT_QUOTA_COOLDOWN_S`) |
| 429 on the photo advisory | `retry_with_backoff(..., retry_quota=False)`: never re-sent |
| 429 on Google Search grounding | search pauses for 1 hour; text answers continue |
| Search not available on the plan | `GEMINI_SEARCH_RPD=0` turns web search off; answers come from the vetted KB |

**Photo domain router.** CLIP compared one "plant leaf" prompt against "cow" and lost on a close-up of a rotting tomato
fruit. It now sums several prompts per domain (leaf, diseased fruit/vegetable, field crop, stem/pod/grain; cow, buffalo/goat,
skin/hoof/udder close-up; and non-farm prompts). Spot check: tomato fruit → crop 0.994; PlantVillage 127/127 crop;
far-OOD 34/34 none; both cattle photos livestock.

**Domain guard.** `diagnosis_service.domain_mismatch()` turns a crop record with an animal disease (or the reverse) into
"Unknown / insufficient evidence" before anything is saved. Word lists avoid false hits ("foot rot", "cowpea").

**Photo storage.** Images are stored as `var/uploads/<observation_id>.<ext>`. Saving now deletes other extensions for the same
id, so a leftover file from another database can never show on a new record.

**Mandi prices never dead-end.** If a state has no recent report for a crop, `best_markets` repeats the search for all of
India and labels it (`fallback_from_state`, plus a `widen` trace step). Mandis within 800 km are ranked first, and Saathi
won't name a "best" mandi that is farther away. Price reports below 20% of the median are dropped as reporting slips.

**Hindi without the gated model.** IndicTrans2 is optional (`TRANSLATION_ENABLED=false`). Gemini writes Hindi answers
directly, and Hindi photo results are translated in one Gemini call (`assistant.translate_many_hi`).

**Saathi opening.** Every conversation opens the same way: Namaste → "Hindi or English?" → the capabilities intro in
the chosen language. The remembered-language shortcut was removed.

**Vision re-evaluated on the active MoE.** On the public PlantVillage eval set (n=754), top-1 accuracy is 80.8% and
macro-F1 is 0.77, versus 94.5% on the GPU test split. The gap comes mostly from the MoE gate sending some species to the
wrong expert. Conformal calibration on the MoE gives qhat = 1.0, so prediction sets are always the top 3 (coverage
0.84). We report this as it is rather than tune it away.
