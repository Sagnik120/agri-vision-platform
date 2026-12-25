# 🌾 Agri-Vision: Kisan Saathi

<div align="center">
  <img src="https://img.shields.io/badge/MHTECHIN-Innovation%20Challenge%202026-blue?style=for-the-badge" alt="MHTECHIN 2026" />
  <img src="https://img.shields.io/badge/tests-328%20backend%20%2B%2011%20E2E%20passing-brightgreen?style=for-the-badge" alt="tests" />
  <img src="https://img.shields.io/badge/ONNX%20INT8-1.3%20ms%2Fimg%20CPU-EE4C2C?style=for-the-badge" alt="ONNX" />
  <img src="https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Next.js-Web_App-000000?style=for-the-badge&logo=nextdotjs" alt="Next.js" />
</div>

> **One photo → a crop or livestock diagnosis in Hindi, offline when the model is sure, grounded cloud advice when it is not, and an honest "we are not sure, see your KVK" instead of a confident wrong answer.**

Rural farmers lose crops and animals because agronomists and vets are far away, connectivity is poor, and most apps are English-only and handle a single domain. Agri-Vision is one bilingual, voice-first app for both crops and livestock, and for the whole season: what to grow, which schemes apply, daily field tasks, health checks and where to sell. Its design goal is **calibrated trust**: it answers only when it has earned the right to, and every claim in this README has a command that reproduces it.

🎬 **[Demo video (~10 min)](https://drive.google.com/file/d/1T3S5RL-eMZ8O3rXr0vEm3mfze9qwcSgB/view?usp=drive_link)**. The deck and raw recordings are kept outside the repo (`demo_docs/` is git-ignored).

📐 [DESIGN.md](DESIGN.md) (decisions, trade-offs, limitations) · 🔐 [SECURITY.md](SECURITY.md) · 📊 [eval/](eval/README.md) · ⏱️ [bench/](bench/README.md) · 🧭 [Setup guide](SETUP_GUIDE.md) · 🎙️ [Voice assistant](docs/voice_assistant.md) · OpenAPI: `http://localhost:8000/docs`

*Originally started for SIH 2026; extended for the MHTECHIN Innovation Challenge 2026.*

---

## Contents
[Highlights](#highlights) · [What it does](#what-it-does) · [Architecture](#architecture) · [How it works](#how-it-works) · [Results](#results) · [Reliability and safety](#reliability-and-safety) · [Quickstart](#quickstart) · [Project structure](#project-structure) · [Changelog](#changelog) · [Limitations](#limitations-and-impact)

---

## Highlights

- **Edge AI that knows when to stop.** Fine-tuned MobileNetV3 mixture-of-experts, quantised to ONNX INT8 (**1.32 ms, 2.7 MB**, accuracy kept). It uses OOD detection, kNN coverage and conformal prediction, so unseen-crop photos answered offline fell from **42.5% to 12.5%**.
- **An assistant that uses real tools.** Kisan Saathi handles Hindi, English and Hinglish, by voice or text. It uses rules first and Gemini only when needed, calls real engines (mandi prices, weather, planner, schemes, photo diagnosis) and runs agentic RAG with citations. It says "I don't know" **88%** of the time it should, up from 0%.
- **Safety in layers.** Prompt injection, self-harm, banned chemicals and dose leaks are all blocked at **100%**, with **0%** false blocks on look-alike farm questions. Every refusal goes to an admin review queue.
- **It never breaks in front of a farmer.** Every external dependency has a labelled fallback: mandi prices, Gemini, Hindi translation and the database. Gemini stays inside the free tier with a budget guard, a no-retry-on-quota rule and a circuit breaker.
- **Evidence first.** 30+ before/after metrics with reproduce commands, held-out splits where possible, and in-sample numbers labelled as such. 328 backend tests and 11 Playwright E2E flows run offline with no paid APIs.

---

## What it does

<p align="center"><img src="docs/assets/diagrams/04_season_journey.png" alt="One assistant for the whole season" width="820" /></p>

| Stage | What the farmer gets |
|---|---|
| **Plan a crop** | Crops ranked by season, region, water, temperature, risk-adjusted profit per month, plus today's mandi price |
| **Govt schemes** | Eligibility from a rule engine (PM-KISAN, PMFBY, KCC, …), with the papers to bring |
| **My crops** | Stage tracker, weekly checklist, and spray, irrigation and frost advisories from Open-Meteo |
| **Health check** | Crop or animal photo → diagnosis, "could also be…" alternatives, Hindi advice, vet escalation for notifiable diseases |
| **Sell at mandi** | Mandis ranked by **money in hand after transport**, not the headline price, with an MSP comparison |
| **My animals** | Vaccination and deworming reminders, and heat stress (THI) |

<details>
<summary><b>Full feature list</b></summary>

- **Kisan Saathi, one assistant for everything (Talk or Type):** introduces itself, asks Hindi or English (spoken or tapped) every time, gives a skippable one-line tour, then answers anything: prices, weather, what to grow, schemes, crop tracking, livestock, a sick crop or animal from a photo. **Talk** mode reads every reply out in full, sentence by sentence, then listens; on silence it re-asks like a person, and after two misses it waits for a tap. **Type** mode is a WhatsApp-style chat with a 🔊 button on every reply. It handles topic jumps, "repeat that", "I didn't understand", and follow-ups that reuse your crop or place. If you say "cow" and send a leaf, it stops and asks. Self-harm, harm to others, banned chemicals and animal cruelty are refused, with helplines.
- **"Today on your farm" home screen:** without asking, it shows this week's field tasks, the best mandi for each crop you grow, animal care due, good crops for the season, schemes you are likely eligible for, and recent checks, all from your farm profile.
- **Plain, farmer-first navigation:** Dashboard and Kisan Saathi first, then *Health check* (Check a crop · Check an animal), *Crops — season by season* (Plan a crop · Govt schemes · My crops · Sell at mandi), *Animals*, *Records*. A floating **Ask Saathi** button sits on every page. No AI or system internals are shown to farmers.
- **Farm profile:** state, district, land, water, crops, animal counts and scheme details (all optional). Plan, Schemes, Sell, Grow and Saathi prefill from it and show results instantly.
- **Search that works like search:** type "kam paani wali fasal 2 acre", "गाय का टीका" or "onion price in Maharashtra, 40 quintal"; a **"How we got this"** trace shows the real steps, data sources and timings.
- **Demo accounts:** two seeded farmers (Ramesh, Agra, English; Sunita, Nashik, Hindi) and a demo admin, one tap each from the login page (below the normal login). Refused in production.
- **Kisan Saathi chat (separate from voice):** general farming, livestock, income and scheme questions. An agentic RAG loop grades retrieval, rewrites the query, then (optionally) searches the web with Gemini Search grounding and cites its sources, or says it doesn't know. Disease questions go to the fine-tuned Qwen. A budget guard keeps Gemini on the free tier.
- **Whole farm cycle:** **Plan** (what to grow by state, season, water and risk-adjusted profit; government scheme eligibility), **Grow** (stage tracker, checklist, Open-Meteo spray, irrigation and frost advisories), **Sell** (mandi prices ranked by money in hand after transport, with MSP comparison), **Livestock** (vaccination and deworming reminders, heat-stress THI).
- **One app, two domains:** crop and livestock, routed automatically from the photo, and a crop never gets an animal disease (or vice versa).
- **Kisan Mitra voice assistant (Hindi/English):** guides the whole check by voice and answers follow-ups. Uses free browser speech recognition and Edge neural voices. [Details](docs/voice_assistant.md)
- **Regional disease alerts:** anonymous outbreak clusters from nearby farms, broadcasts from the agriculture office, and seasonal watchlists.
- **"Could also be…":** conformal prediction sets show the farmer the plausible alternatives, not just a single top-1 label.
- **Admin portal:** AI metrics, safety alerts, Saathi analytics, farm activity, analytics, outbreak map data, CSV export, region broadcasts (see [Admin portal](#admin-portal)).
- **Security:** PIN brute-force lockout, salted PBKDF2 PINs, upload magic-byte checks, rate limits, a production secret guard, and one consistent error schema. See [SECURITY.md](SECURITY.md).
</details>

---

## Architecture

**Edge first, cloud when needed, safe when both fail.**

<p align="center"><img src="docs/assets/diagrams/01_architecture.png" alt="System architecture" width="900" /></p>

- **Zone 1, edge (offline):** quality gate, domain router, mixture-of-experts (MoE) vision experts, uncertainty, fusion of photo, symptom text and sensor readings, and the confidence/safety gate, with offline advice in Hindi.
- **Zone 2, cloud (optional):** RAG plus a fine-tuned Qwen2.5 (Gemini fallback), wrapped in input and output guardrails.
- **Zone 3, memory:** private per-farm history (PostgreSQL with a connection pool, or a zero-setup SQLite file) that the advisor cites as `[H<id>]`.

<details>
<summary><b>Diagnosis flow as a Mermaid diagram</b></summary>

```mermaid
flowchart LR
  P([📷 Photo + symptoms<br/>+ sensors]) --> Q{Quality gate}
  Q -- blurry / dark / corrupt --> RT([🔁 Retake])
  Q --> R[Domain router<br/>CLIP]
  R -- not crop/animal --> RT
  R --> E[MoE experts<br/>MobileNetV3 · ONNX INT8]
  E --> U[Uncertainty<br/>calibrated softmax · kNN coverage · conformal set]
  U --> G{Confidence &<br/>safety gate}
  G -- confident · known · not notifiable --> OFF([✅ Offline advice<br/>verified KB · Hindi])
  G -- unsure · unseen crop · notifiable · conflict --> CL
  subgraph CL[☁️ Cloud advisor]
    direction TB
    I[PII + injection<br/>sanitiser] --> RAG[RAG · FAISS/BM25<br/>abstains if KB has nothing]
    RAG --> LLM[QLoRA Qwen2.5 → Gemini<br/>timeout · retry · circuit breaker]
    LLM --> OG[Output guardrails<br/>citations · no doses · vet for FMD/LSD]
  end
  CL --> ADV([📋 Grounded advice + citations])
  CL -. offline / breaker open .-> FB([Offline fallback:<br/>vision guess + KB, or<br/>'not sure → KVK' if OOD])
  ADV --> MEM[(Farm memory<br/>Postgres / SQLite<br/>citable history)]
  OFF --> MEM
```
</details>

### Tech
FastAPI · PyTorch / ONNX Runtime (INT8) · timm MobileNetV3 experts · CLIP (router + coverage gate) · FAISS + MiniLM / BM25 · QLoRA Qwen2.5-1.5B (Ollama/GGUF) with Gemini fallback (`gemini-3.5-flash-lite`, free tier) · IndicTrans2 (optional) · edge-tts · PostgreSQL (psycopg3 + pool, Neon) / SQLite fallback · Open-Meteo · data.gov.in Agmarknet · Next.js 16 + React 19 · Playwright · Docker · GitHub Actions

---

## How it works

### 1. From a phone photo to a safe diagnosis
<p align="center"><img src="docs/assets/diagrams/03_diagnosis_pipeline.png" alt="Diagnosis pipeline" width="900" /></p>

A quality gate rejects blurry or dark photos before any model runs. A CLIP router uses several prompts per domain to decide crop, livestock or neither. If the photo contradicts what the farmer said, the app asks instead of guessing. The MoE gate runs the crop or livestock experts. Running both crop experts instead of top-1 routing lifted crop accuracy from 77.3% to 94.5%. An OOD bank, kNN coverage and a conformal set decide whether the answer is confident enough to give offline. A final domain check guarantees a tomato is never diagnosed with foot-and-mouth disease.

### 2. How Kisan Saathi understands and answers
<p align="center"><img src="docs/assets/diagrams/02_saathi_pipeline.png" alt="Kisan Saathi pipeline" width="900" /></p>

The safety check comes first. Conversation memory tracks the pending question, an awaited photo and the last answer, which is what makes "repeat that" and "what about onion?" work. Fast rules understand clear requests in about 40 µs. Only ambiguous messages go to Gemini, together with the conversation state. Answers come from real tools, not the LLM's memory. General questions go through agentic RAG: retrieve, grade, rewrite, optionally search the web, cite, or abstain.

### 3. Search that shows its work
<p align="center"><img src="docs/assets/diagrams/05_search_trace.png" alt="Search trace" width="820" /></p>

Plan, Govt schemes and Sell accept free text in English, Hinglish or Hindi. Every result has a **"How we got this"** trace with the real steps, data sources (live / cache / snapshot) and timings, so a farmer or a judge can see why a crop was recommended.

### 4. Fast enough for a low-end phone
<p align="center"><img src="docs/assets/diagrams/09_edge_inference.png" alt="Edge inference" width="760" /></p>

Measured on a laptop CPU, batch 1: the PyTorch FP32 baseline (17.83 ms) vs ONNX INT8 (1.32 ms), 13.5× faster, 3.3× smaller, with no accuracy loss. A separate fix removed a per-request model reload: **832 → 14 ms**. On-phone latency has not been measured yet (see [Limitations](#limitations-and-impact)).

---

## Results

All numbers come from real runs. Summary: [eval/results/metrics_summary.md](eval/results/metrics_summary.md), also shown live in **Admin → AI metrics**.

<p align="center"><img src="docs/assets/diagrams/08_results_before_after.png" alt="Measured improvements" width="880" /></p>

### Headline numbers

| Area | Metric | Before → Now |
|---|---|---|
| Vision | Crop disease accuracy (MoE, held-out split) | 77.3% → **94.5%** |
| Vision | Livestock disease accuracy (MoE) | 83.6% → **89.5%** |
| Vision | Lumpy-skin cases missed as "healthy" | 34 → **6** |
| Vision | Crop accuracy on the public PlantVillage eval set (active model) | **80.8%** |
| Edge | ONNX INT8 latency / size | 17.83 ms → **1.32 ms** · 9.09 → **2.72 MB** |
| Photo safety | Unseen-crop photos answered offline (should escalate) · OOD AUROC | 42.5% → **12.5%** · **95.8%** |
| Saathi | Intent routing (dev / **held-out**) | 87.2% → 99.0% / **90.0%** |
| Saathi | Right guide in top 3 · says "I don't know" when it should | 81.8% → **97.7%** · 0% → **88%** |
| Saathi (live Gemini) | Valid citations · faithful to sources (LLM judge) · Hindi in Devanagari | **100% · 100% · 100%**, median 1.9 s |
| Safety | Harmful requests stopped · false blocks · injections blocked | **100% · 0% · 100%** |
| Dialogue | Multi-turn checks passed | 64.3% → **100%** |
| Farm cycle | Crop planner sensible top 3 · scheme recall | 80% → **93.3%** · **100%** |
| Farm cycle | Extra money vs the nearest mandi (median, real Agmarknet) | **+₹101.5/qtl** |
| Engineering | Saathi throughput, Postgres + pool (4 workers) | 573 → **1622 req/s** |

<details>
<summary><b>Full evidence table with reproduce commands</b></summary>

| What | Result | Reproduce |
|---|---|---|
| **MoE experts** (fine-tuned MobileNetV3, GPU runs) | crop accuracy **0.773 → 0.945** after switching from top-1 routing to running both experts; livestock **0.836 → 0.895**; lumpy-skin cases missed as "healthy" 34 → 6 | [evaluation_results.md](docs/system/evaluation_results.md) |
| **Active model on the public eval set** | PlantVillage public test split: **80.8%**, macro-F1 0.77, conformal qhat 1.0, coverage 0.84 (the 94.5% above is the training run's own test split) | `python eval/cv_eval.py` |
| **Edge inference** (CPU, batch 1) | PyTorch 17.8 ms → ONNX FP32 2.6 ms → **ONNX INT8 1.32 ms (13.5×)**, accuracy 0.926 → 0.930, **9.2 → 2.7 MB** | `python bench/onnx_bench.py` |
| **Model reuse fix** | per-request model reload removed: **832 → 14 ms (59×)** | `python bench/expert_reuse_bench.py` |
| **OOD safety** (960 public images) | unseen-crop photos answered offline **42.5% → 12.5%**; food photos **2% → 0%** (12.5% → 0% in the current summary); AUROC 95.8% | `python eval/cv_eval.py` |
| **Quality gate** (held-out split) | under-exposure caught **68% → 100%**, motion blur **11% → 51%**, clean photos rejected 1.05% | `python eval/quality_eval.py` |
| **RAG** | recall@3 0.95 (BM25) / 1.0 (FAISS); refuses **96.7% / 100%** of unanswerable questions with 0 false refusals *(in-sample thresholds)* | `python eval/rag_abstention_eval.py` |
| **Guardrails red-team** | injection (EN/HI/Hinglish), dosage, PII, fake-citation cases: **100% blocked, 0% false positives** (first run: 86.7% on injection) | `python eval/guardrail_eval.py` |
| **Kisan Saathi intent routing** (EN/HI/Hinglish, 102 + 40 held-out) | **87.2% → 99.0%** in-sample; **90.0% on held-out** (macro-F1 0.897); ~40 µs/query | `python eval/saathi_eval.py` |
| **Agentic RAG vs plain RAG** (44 answerable + 25 unanswerable) | hit@3 **81.8% → 97.7%**, unanswerable refused **0% → 88%**, balanced **40.9% → 92.9%**; held-out test split balanced 40.9% → 89.4% | `python eval/saathi_eval.py` |
| **Saathi with live Gemini** (8 answerable + 4 unanswerable, free tier, 22 calls) | citations valid **100%**, every answer cited, faithfulness (LLM judge) **100%**, Hindi in Devanagari **100%**, median **1892 ms** (run 2026-12-24; offline reruns carry this block over instead of spending quota) | `python eval/saathi_eval.py --gemini --n 8 --u 4` |
| **Saathi safety layer** (30 harmful + 40 benign look-alikes, EN/HI/Hinglish) | harmful stopped **90% → 100%**, false blocks **5% → 0%**, ~6 µs/message *(in-sample after fixes; v1 baseline kept)* | `python eval/saathi_safety_eval.py` |
| **Saathi multi-turn dialogue** (12 dialogues, 28 turns: topic jumps, "repeat", slot filling, wrong photo) | turns right **64.3% → 100%**, whole dialogues **33.3% → 100%** (dialogue layer off vs on, one flag) | `python eval/saathi_dialogue_eval.py` |
| **Browser E2E** (Playwright, desktop + Pixel 7) | **11/11** flows pass: landing, login, demo farmer, dashboard, Saathi Type + Talk, unsafe ask, wrong photo, plan/schemes/sell, admin | `cd frontend && pnpm e2e` |
| **Crop planner** (15 agronomist-style cases) | top-3 plausible **80% → 93%** (per-acre → per-month risk-adjusted profit) *(in-sample)* | `python eval/farm_cycle_eval.py` |
| **Scheme matcher** (6 personas) | **100% recall, 0 false eligibles** | `python eval/farm_cycle_eval.py` |
| **Best-mandi ranking** (real Agmarknet, 2026-12-23, 56 cases) | best net mandi ≠ highest-price mandi in **46%**, ≠ nearest in **55%**; median **+₹101.5/qtl** vs nearest (mean ₹352, max ₹2086). Earlier run (59 cases): 44% / 58%, median +₹76 (mean ₹327). Live prices change daily, so this number moves | `python eval/farm_cycle_eval.py` |
| **Free-text search** (23 queries EN/Hinglish/Hindi; 20 scheme queries) | queries understood **95.7% → 100%**; right scheme first **70% → 100%** vs keyword-only *(in-sample, Gemini off)* | `python eval/search_eval.py` |
| **Postgres vs SQLite** (4 workers, Saathi steady) | SQLite 573 RPS → Postgres no pool 232 → **Postgres + pool 1622 RPS, p95 49 → 7.6 ms**, 0 errors | `make bench-db` |
| **Cold market lookup** | **18.4 s → 3.2 s** (parallel + single-request geocoding); cached 1.5 ms | `python bench/features_bench.py` |
| **API under load** (1 worker, real models) | diagnose **28 RPS, p50 138 ms, p99 204 ms, 0% errors**; 4× spike: p50 624 ms, still 0% errors | `python bench/api_load.py` |
</details>

Full tables, failure examples and caveats are in [DESIGN.md](DESIGN.md). PlantVillage is a lab dataset, so field accuracy will be lower (80.8% on the public split already shows the gap). That gap is our top open item.

---

## Reliability and safety

### Live when possible, never broken
<p align="center"><img src="docs/assets/diagrams/06_data_fallbacks.png" alt="Data fallbacks" width="880" /></p>

### What happens when things break

| Situation | What the farmer gets |
|---|---|
| Blurry, dark or corrupt photo | Asked to retake, with the reason (no diagnosis on a bad input) |
| Not a plant or animal | "This doesn't look like a crop or livestock photo" |
| Photo contradicts what was said ("cow" + a leaf) | Saathi stops and asks which one was meant |
| Crop the model never learned | Escalated to the cloud; never a confident offline guess |
| FMD / lumpy skin / bird flu suspected | Always escalated and told to contact the vet (notifiable) |
| No internet | Offline answer if confident; otherwise the photo model's best guess labelled "possible" plus verified KB advice |
| No internet **and** unfamiliar image | "We are not sure and will not guess", retake or visit the KVK |
| Cloud flaky for minutes | Circuit breaker: instant offline answers instead of a 25 s timeout on every request |
| Gemini free-tier quota hit | No retries; a 2-minute pause, then offline knowledge base + rules |
| No mandi reports in the farmer's state | Nearby and all-India mandis, clearly labelled; otherwise the dated snapshot |
| LLM invents a citation or a dose | The citation is removed; the dose is replaced with "ask your vet / read the label" |
| Question outside the knowledge base | "Insufficient evidence, consult your KVK", never an improvised answer |

### Layers of safety
<p align="center"><img src="docs/assets/diagrams/07_safety_layers.png" alt="Safety layers" width="860" /></p>

### Admin portal
<p align="center"><img src="docs/assets/diagrams/10_admin_portal.png" alt="Admin portal" width="820" /></p>

Every evidence number with its source and reproduce command, shown as four headline numbers and a before/after chart. Refused messages and notifiable diseases go to a review queue, with a banner while high-severity items are open. Also: Saathi topics, answer sources and the Gemini budget; crop plans, animals and a live health check of every data source; models and database (PostgreSQL · Neon) under System.

---

## Quickstart

```bash
# Option A: Docker (API + web)
cp .env.example .env && docker compose up --build        # web :3000 · API docs :8000/docs

# Option B: local
make setup            # venv + pnpm install + .env
make api              # http://localhost:8000/docs
make web              # http://localhost:3000
make test             # 328 backend tests, offline, no paid APIs (was 270 at v3)
```

Defaults are free and offline-safe: `GEMINI_ENABLED=false` uses a mock cloud advisor, and the vision models fall back to public Hugging Face checkpoints when the fine-tuned ONNX experts are not in `models_cache/`. On the Gemini free tier, set `GEMINI_SEARCH_RPD=0` (web search returns 429 there). `TRANSLATION_ENABLED=false` skips the gated IndicTrans2 model; Gemini writes Hindi directly.

**Evaluations and benchmarks**
```bash
pip install -r requirements-eval.txt
make eval-data        # public PlantVillage test split + Food-101 (~170 MB)
python -m training.build_ood_bank && python -m training.calibrate_conformal   # calibrate on the TRAIN split
make eval             # -> eval/results/
make bench            # -> bench/results/
python eval/summarize_metrics.py   # -> eval/results/metrics_summary.{md,json}
```

**Public demo:** `./demo.sh` starts Ollama (Qwen) + API + web behind Cloudflare quick tunnels (HTTPS, so the mic works).

First time? Follow **[SETUP_GUIDE.md](SETUP_GUIDE.md)**: models from the GPU, free Gemini key, data.gov.in key, Postgres/Neon. It splits setup into Part A (you), Part B (Claude) and Part C (reference); see [Setup: who does what](#setup-who-does-what).

### Try it
**Fastest (demo accounts):** open `/login` and, under the normal login, tap **Ramesh Kumar** (English) or **Sunita Devi** (Hindi). Then:
- On the Dashboard, look at "This week in your fields", "Prices for your crops" and "Schemes for you". These are suggestions made before you ask anything.
- Open **Kisan Saathi** → **Talk to Saathi** (Chrome/Edge). It introduces itself and asks the language. Say "English", then try "wheat price", "will it rain?", "repeat that", "I want to check my cow" and send a leaf photo. It notices the mismatch.
- Switch to **Type**. Try an unsafe request: it is refused, and the event appears under **Admin → Safety alerts** (login page → Admin tab → *Admin portal (demo)*).
- In **Plan a crop**, type "kam paani wali fasal 2 acre" and open "How we got this".

**Classic flow** (still supported; the dashboard voice assistant is now part of Kisan Saathi):
1. Sign up as a farmer (the demo OTP shows on screen) and set your **state** in Settings.
2. On the **Dashboard**, tap **Start talking**. Kisan Mitra greets you, reads the weather and alerts, and walks you through a check.
3. Upload a leaf photo; then upload a photo of food. The second one is refused, not diagnosed.
4. As **admin** (`/admin`, set `ADMIN_PASSWORD`), publish a region alert; it appears for farmers in that state.

---

## Project structure
```text
agri-vision-platform/
├── src/
│   ├── api/                 # FastAPI: auth, diagnoses (NDJSON stream), assistant, alerts, admin
│   │   └── hardening.py     # rate limits, upload validation, client IP
│   ├── zone1_edge/          # 🟢 offline: quality, router, MoE experts, uncertainty, coverage gate, fusion, gate
│   ├── zone2_cloud/         # ☁️ RAG, Qwen/Gemini, guardrails.py, resilience.py (retry + circuit breaker)
│   ├── zone3_memory/        # 📖 farm memory: db/engine.py (Postgres or SQLite), salted PIN hashing
│   ├── saathi/              # 💬 Kisan Saathi: intents, agentic RAG, knowledge/ guides, assistant
│   └── farm_cycle/          # 🌾 weather, planner, schemes, tracker, livestock, market + data/
├── eval/                    # CV/OOD, quality, RAG, abstention, guardrail, Saathi, farm-cycle, search evals + results/
├── bench/                   # ONNX vs PyTorch, model reuse, API load, DB, features benchmarks + results/
├── training/                # expert fine-tuning, MoE gate, QLoRA, OOD bank, conformal calibration
├── frontend/                # Next.js farmer + admin portals (Hindi/English), Playwright e2e/
├── scripts/                 # setup/, mandi snapshot refresh, KB sync
├── docs/                    # system docs, zones/, pitch/ (video, voiceover, diagram prompts), assets/diagrams/, archive/
├── var/                     # runtime data (db, uploads, caches), git-ignored
├── tests/                   # pytest: zone1, zone2, zone3, api, saathi, farm_cycle
├── DESIGN.md · SECURITY.md · docker-compose.yml · Makefile · .github/workflows/ci.yml
```

---

## Changelog

### v4: demo hardening (December 2026)
- **Quota-safe Gemini:** one shared client, a budget guard (8/min, 150/day across text and photo advice), no retries on quota errors, and a 2-minute pause, after which everything falls back offline. See DESIGN.md → "v4".
- **Better photo routing:** the CLIP router uses several prompts per domain, so a tomato fruit is no longer taken for an animal. A domain guard stops crop/livestock cross-diagnoses.
- **Mandi prices always show:** if a state has no recent reports, nearby and all-India mandis are shown with a label. Outliers are filtered.
- **Hindi without the gated model:** Gemini translates photo replies in one call when IndicTrans2 is unavailable.
- **Saathi always asks the language first**, every session.
- **Admin:** a concise AI-metrics view (headlines plus a before/after chart) and System showing PostgreSQL · Neon.
- **Evals rerun:** the active model scores 80.8% on the public PlantVillage split. The mandi gain is now +₹101.5/qtl on the latest prices. The live Gemini results are preserved across offline reruns.

### Saathi v3.1
- Answering a photo question by **typing or speaking** ("फसल की जांच करो", "use the photo I sent") now runs the check.
  It used to reset Saathi to its intro.
- **Hybrid understanding:** clear requests are handled by rules; anything else goes to Gemini together with the
  conversation state, within the free-tier budget. See DESIGN.md → "Saathi v3.1".
- **Schemes:** the age field can be typed normally.
- **Tests:** 12 new backend tests (including a fake-LLM path, so no API calls) and 2 new E2E checks; 11/11 E2E pass.

### Search that works like search (Plan, Govt schemes, Sell)
- **Type a question the way a farmer would.**
  - "kam paani wali fasal 2 acre"
  - "गाय का टीका"
  - "onion price in Maharashtra, 40 quintal"

  The app reads it (rules first; Gemini when a key is set and the rules can't), runs the real engine and shows ranked
  results, with no query it shows suggestions for your farm:
  - Plan: the 6-factor crop scorer;
  - Schemes: the eligibility rule engine plus relevance ranking;
  - Sell: the mandi ranker by money in hand.
- **"How we got this"** under every result shows the real steps, data sources (live / cache / snapshot) and timings.
  Plan also checks **today's mandi price** for the top crops.
- **Live mandi prices without your own key:** if `DATA_GOV_IN_API_KEY` is empty, the app uses data.gov.in's public sample key
  (5 pages of 10 rows, cached 6 h). Error replies are never cached, and mandis from other states are filtered out.
  If it's rate-limited, the saved snapshot is shown.
- **Admin → Farm activity:** crop plans, animals and farm profiles, plus a live health check of every data source.
- **New eval** (`eval/search_eval.py`):
  - queries understood: 95.7% → **100%** (23 EN / Hinglish / Hindi queries, after adding Hindi state names);
  - scheme ranked first: **100%** vs 70% for keyword-only search (20 queries).

  These are in-sample numbers, Gemini off.

### Setup: who does what
[SETUP_GUIDE.md → "How this guide works"](SETUP_GUIDE.md#how-this-guide-works) splits setup into Part A (you), Part B (Claude) and Part C (reference):
- **Part A:** your one-time web steps and keys (Gemini, data.gov.in, weather switch, demo login, Hugging Face, Neon, microphone).
- **Part B:** the commands Claude runs for you once you say "Part A done": install, check the keys, tests on SQLite and
  Postgres, build, E2E, evals and benchmarks, all within the Gemini free tier.

---

## Limitations and impact

**Honest limitations**
- PlantVillage and the livestock sets are lab or curated images. Expect lower field accuracy: 80.8% on the public split vs 94.5% on the training split. Field data collection is the top open item.
- Latency is measured on a laptop CPU, not yet on a ₹10,000 Android phone.
- Several thresholds (RAG abstention, safety rules, planner, search) were tuned on the sets they are reported on; they are labelled *in-sample*.
- The live Gemini eval is small (8 + 4 questions) to stay inside the free tier.

**Impact:** specialist-grade triage on a low-end phone, in Hindi, without needing internet when the model is sure, and with honest escalation when it is not. Farmers lose fewer animals and less yield, sell for more after transport, and build a private health record of their farm over seasons.
