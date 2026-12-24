# Agri-Vision setup guide (first-time user)

This guide takes you from an empty laptop to the full app running: photo diagnosis, Kisan Saathi chat,
Plan / Grow / Sell / Livestock, with your own fine-tuned models, and the evals that prove it works.

**Everything here is free.** No step needs a credit card. Gemini runs on its free tier behind a built-in
budget guard. The data.gov.in and Open-Meteo APIs and Postgres (local or Neon's free tier) cost nothing.

| Step | What | Required? | Time |
|---|---|---|---|
| 1 | Install tools | yes | 15 min |
| 2 | Get the code and install dependencies | yes | 10 min |
| 3 | Copy your fine-tuned models from the GPU server | recommended | 10 min |
| 4 | Create `.env` and a secret | yes | 2 min |
| 5 | Gemini API key (Saathi answers, web search) | recommended | 5 min |
| 6 | data.gov.in API key (live mandi prices) | optional | 5 min |
| 7 | Database: SQLite, local Postgres or Neon | optional | 0–10 min |
| 8 | Run the app and try every feature | yes | 10 min |
| 9 | Run tests, evals and benchmarks | for the demo | 10–30 min |
| 10 | Fixing common problems | if needed | — |

---

## 0. Things only you can do (in a web browser)

Everything else in this guide is a command you can copy. These steps need you, signed in, on a website. All of them are **free**; none needs a credit card.

| # | Where | What to do | Needed for | Required? |
|---|---|---|---|---|
| 1 | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | Sign in → **Create API key** → paste it into `.env` as `GEMINI_API_KEY=`. Keep the project on the **free tier** (don't enable billing). | Kisan Saathi web answers, smarter understanding, Gemini evals | Optional. Without it Saathi still works offline from the built-in knowledge base |
| 2 | [data.gov.in](https://data.gov.in) → *Sign up* → *My Account* → **Generate API key** | Paste as `DATA_GOV_IN_API_KEY=` | **Live** mandi prices (otherwise a saved snapshot is shown, labelled "not live") | Optional |
| 3 | [neon.tech](https://neon.tech) (or any Postgres) | Create a free project → copy the connection string → `DATABASE_URL=postgresql://...?sslmode=require` | Hosted Postgres | Optional. SQLite is the default |
| 4 | Chrome or Edge → site settings for `localhost` | Allow the **microphone** the first time Kisan Saathi asks | Talk mode | Only to use voice |
| 5 | GitHub → repo → *Settings → Secrets and variables → Actions* | Add `GEMINI_API_KEY` only if you want CI to run Gemini evals (the default CI needs no secrets) | CI | Optional |

> **Gemini free-tier safety.** The app's budget guard defaults to **8 requests/min, 150/day, 40 searches/day** (`GEMINI_BUDGET_RPM/RPD`, `GEMINI_SEARCH_RPD`), below the free limit of 15/min. All tests, E2E and offline evals run with Gemini **off**. Never run two Gemini evals at the same time.

## 1. Install the tools

| Tool | Check it's installed | Install |
|---|---|---|
| Python 3.11 – 3.14 | `python3 --version` | https://www.python.org/downloads/ (macOS: `brew install python@3.12`) |
| Node.js 22 + pnpm | `node -v` and `pnpm -v` | https://nodejs.org (LTS), then `npm install -g pnpm` |
| Git | `git --version` | https://git-scm.com/downloads |
| *(optional)* Docker Desktop | `docker --version` | https://www.docker.com/products/docker-desktop/ |
| *(optional)* PostgreSQL | `psql --version` | macOS: `brew install postgresql@17` (or use Docker or Neon, see step 7) |

Windows: use **WSL2** (Ubuntu) and run every command inside the WSL terminal.

## 2. Get the code and install dependencies

```bash
cd agri-vision-platform           # the project folder
make setup                        # creates .venv, installs Python + frontend packages, copies .env.example -> .env
```

If you don't have `make`, run the same three steps by hand:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd frontend && pnpm install && cd ..
cp .env.example .env
```

## 3. Copy your fine-tuned models from the GPU server

The app runs without them: it falls back to public Hugging Face models. With them you get your own MoE
experts and your real metrics. You need only about **50 MB** of the GPU folder.

### What to copy, and what to skip

| On the GPU (`/DATA1/shrusti/agri-vision-platform/`) | Copy to (this repo) | Why | Size |
|---|---|---|---|
| `models_cache/moe/crop_row/` `crop_perennial/` `livestock_fmd/` `livestock_lsd/`: `model.onnx`, `meta.json`, `test_report.*`, `training_log.csv`, `split_manifest.json` | `models_cache/moe/<same name>/` | **Needed to run** your fine-tuned experts (`model.onnx` + `meta.json`); the rest is evidence | ~40 MB |
| `models_cache/moe/crop_moe_gate.json`, `livestock_moe_gate.json` | `models_cache/moe/` | **Needed to run**: the MoE router that picks an expert | KB |
| `results/zone1/` (eval + moe reports) | `results/zone1/` | Your fine-tuning metrics (baseline vs MoE) for the README and the pitch | KB |
| `results/zone2/llm_data/` | `results/zone2/llm_data/` | SFT train/val/test data: needed to score the fine-tuned Qwen | MB |
| `models_cache/llm/agrivision-qwen-lora/` (top-level files only) | `models_cache/llm/agrivision-qwen-lora/` | Only if you want to **rebuild** the Qwen GGUF (see 3c) | ~70 MB |
| `logs/*.log` | `results/train_logs/` | Optional: proof of the training runs | small |
| ❌ `best.pt` (each expert) | — | PyTorch training checkpoint; the app uses `model.onnx` | large |
| ❌ `checkpoint-14/`, `checkpoint-21/` | — | Optimizer state for resuming training only | large |
| ❌ `hf_cache/`, `venv/`, `pip_cache/`, `tmp/`, `data/` | — | Base models download automatically; datasets aren't needed to run | GBs |

### 3a. Copy with one command (macOS / Linux / WSL)

Run this on your laptop, from the repo folder. Replace `<gpu-host>` with the server address you normally `ssh` to.

```bash
GPU=m25cse030@<gpu-host>
SRC=/DATA1/shrusti/agri-vision-platform

rsync -avh --progress --exclude 'best.pt'      "$GPU:$SRC/models_cache/moe/"  models_cache/moe/
rsync -avh --progress "$GPU:$SRC/results/zone1/"                               results/zone1/
rsync -avh --progress "$GPU:$SRC/results/zone2/llm_data/"                      results/zone2/llm_data/
rsync -avh --progress --exclude 'checkpoint-*' "$GPU:$SRC/models_cache/llm/agrivision-qwen-lora/" models_cache/llm/agrivision-qwen-lora/
rsync -avh "$GPU:$SRC/logs/" results/train_logs/
```

- If the GPU is behind a jump host, add `-e "ssh -J you@jump-host"` after `rsync`.
- No `rsync` (plain Windows)? Use `scp -r`, or WinSCP, and copy the same folders.

After copying, `models_cache/moe/` should look like this:

```text
models_cache/moe/
├── crop_moe_gate.json
├── livestock_moe_gate.json
├── crop_row/        model.onnx  meta.json  test_report.json  ...
├── crop_perennial/  model.onnx  meta.json  ...
├── livestock_fmd/   model.onnx  meta.json  ...
└── livestock_lsd/   model.onnx  meta.json  ...
```

### 3b. Check that the models load, then re-calibrate the safety layers on your models

```bash
.venv/bin/python scripts/setup/check_real_components.py     # prints REAL vs MOCK for each component
pip install -r requirements-eval.txt && make eval-data       # public eval images (~170 MB, free)
.venv/bin/python -m training.build_ood_bank                  # unseen-crop detector, calibrated on YOUR experts
.venv/bin/python -m training.calibrate_conformal             # "could also be..." prediction sets
make eval                                                    # fresh CV / OOD numbers -> eval/results/
```

### 3c. Your fine-tuned Qwen (disease advisor)

There are two options. The first is the easiest.

1. **Use the published GGUF with Ollama:**
   1. Install Ollama from https://ollama.com/download.
   2. Run `ollama pull hf.co/Sagnik120/agrivision-qwen-gguf:Q8_0`.
   3. Add these lines to `.env`:
      ```
      ADVISORY_BACKEND=local_llm
      LOCAL_LLM_URL=http://localhost:11434/v1
      LOCAL_LLM_MODEL=hf.co/Sagnik120/agrivision-qwen-gguf:Q8_0
      ```
   `./demo.sh` does all of this for you.
2. **Rebuild the GGUF from your LoRA** (step 3a copied it). Run `.venv/bin/python scripts/setup/build_qwen_gguf.py`. It needs about 6 GB free disk, and it downloads the base Qwen2.5-1.5B and llama.cpp for free.

With `LOCAL_LLM_URL` set, Kisan Saathi sends **disease** questions to your Qwen, and everything else to Gemini or the offline answer.

## 4. Create `.env` and a secret

`make setup` already copied `.env.example` to `.env`. Open `.env` in any editor and generate a session secret:

```bash
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the output as `AGRIVISION_API_SECRET=...`. Keep `AGRIVISION_ENV=development` on your laptop.

> Never commit `.env`. It's already in `.gitignore`.

## 5. Gemini API key (free tier)

Kisan Saathi uses it to write answers from the retrieved sources, rephrase questions it couldn't find, and
search the web when the built-in knowledge has nothing.

1. Open **https://aistudio.google.com** and sign in with a Google account.
2. Click **Get API key** (left sidebar), then **Create API key**. Let it create a new project.
3. Copy the key, which starts with `AIza...`.
4. **Stay on the free tier:** don't click "Set up billing" or "Upgrade". A project without billing can't be charged; at the free limit it just returns "quota exceeded".
5. In `.env`:
   ```
   GEMINI_ENABLED=true
   GEMINI_API_KEY=AIza...your key...
   GEMINI_CHAT_MODEL=gemini-2.5-flash      # a free-tier model that supports Google Search grounding
   GEMINI_BUDGET_RPM=8                     # the app never sends more than this per minute
   GEMINI_BUDGET_RPD=150                   # ... or per day (keep under your model's free daily limit)
   GEMINI_SEARCH_RPD=40                    # web searches per day
   ```
6. Check the daily limits for your model on the AI Studio **Rate limits** page, and keep `GEMINI_BUDGET_RPD` below them. Usage is visible at `GET /api/v1/saathi/status`.

Free-tier prompts may be used by Google to improve its products. Agri-Vision strips phone numbers, emails
and ID numbers before anything is sent. Don't paste personal data into the chat anyway.

## 6. data.gov.in API key (live mandi prices, optional)

Without a key, **Sell** shows a dated snapshot of real Agmarknet prices, labelled "Saved prices from …".

1. Open **https://data.gov.in** and click **Login / Register** (top right). Sign up with your email or mobile number.
2. After login, open **My Account** (your name, top right). The **API key** is shown there; click **Generate** if it's empty.
3. Copy it into `.env` as `DATA_GOV_IN_API_KEY=...`.
4. Optional: refresh the offline snapshot with `make mandi-snapshot`.

## 7. Database: pick one

| Option | When to use | What to do |
|---|---|---|
| **A. SQLite (default)** | Laptop demo, tests, offline | Nothing: data goes to `var/farm_memory.db` |
| **B. Local Postgres via Docker** | Production-like local run | `docker compose up --build` starts Postgres, the API and the web app together |
| **C. Local Postgres via Homebrew** | No Docker | See below |
| **D. Neon (free cloud Postgres)** | Hosted demo | See below |

**C. Homebrew Postgres (macOS)**

```bash
brew install postgresql@17 && brew services start postgresql@17
createdb agrivision
echo 'DATABASE_URL=postgresql://localhost:5432/agrivision' >> .env
```

**D. Neon free tier**

1. Open **https://neon.tech** and sign up (GitHub or Google login works). Click **Create project** and pick the region closest to you (for example *Asia Pacific (Singapore)*).
2. On the project dashboard, click **Connect** and copy the connection string. It looks like `postgresql://user:pass@ep-xxx.aws.neon.tech/neondb?sslmode=require`.
3. Put it in `.env` as `DATABASE_URL=...`. Tables are created automatically on the first start.

Supabase works the same way: **Project settings, then Database, then Connection string (URI)**.

With any Postgres, keep `DB_POOL=true`. Connection pooling is what makes Postgres faster than SQLite here; see `bench/results/db_engines.md`.

## 8. Run the app

Open two terminals:

```bash
make api      # backend  -> http://localhost:8000/docs  (log line "Database: ..." shows the engine in use)
make web      # frontend -> http://localhost:3000
```

Then try every feature:

1. **Sign up.** The demo OTP is shown on screen.
2. **Settings:** set your location as **village or district, then state**, for example `Agra, Uttar Pradesh`. Weather, mandi distances and regional alerts all use it.
3. **Kisan Saathi** (chat icon): try
   - "Which crop should I grow this season?"
   - "aloo ka bhav"
   - "क्या इस हफ्ते बारिश होगी?"
   - "How can I increase my income?"
   - "How to grow dragon fruit?" Offline it says it isn't sure. With Gemini it searches the web and shows source links.

   Open **"How I found this"** under an answer to see each retrieve, rewrite and web-search step.
4. **Plan:**
   - **What to grow:** pick state, season, water and land size to get ranked crops, each with its reasons, an income range and risks. Then click **Start tracking**.
   - **Government schemes:** answer six questions to get eligible / maybe / not-for-you lists, with documents and official links.
5. **Grow:** your tracked crop shows the current stage, a "to do now" checklist and this week's weather advice (spray window, irrigation, heavy rain, frost, blight risk).
6. **Sell:** pick a crop and state to get mandi prices ranked by **money in hand after transport**, with an MSP comparison.
7. **Livestock:** add a cow or goat to get vaccination and deworming reminders. Tap **Done today** to record one.
8. **New check:** upload a leaf photo, then a food photo. The food photo is refused.

### 8b. Demo accounts and the new features (no sign-up)

Demo login is on by default in development (`AGRIVISION_DEMO_LOGIN=true`; the production guard refuses to start with it on).

1. Open `http://localhost:3000/login`. Under the normal phone + PIN form, under **"Just exploring? Try a demo farmer"**, tap **Ramesh Kumar** (Agra, English) or **Sunita Devi** (Nashik, Hindi). The **Admin** tab shows the demo admin instead.
2. **Dashboard → "Today on your farm":** this week's tasks, prices for your own crops, animal care due, crop ideas and likely schemes, all shown before you ask.
3. **Kisan Saathi:** pick **Talk** (it speaks and listens) or **Type** (chat). It introduces itself, asks the language, gives a skippable tour, then answers anything. Try:
   - "wheat price" → "will it rain?" → "repeat that" → "I didn't understand"
   - "I want to check my cow", then send a **leaf** photo. It stops and asks.
   - an unsafe request. It is refused, and the event appears under Admin → Safety alerts.
4. **Menu:** Check a crop · Check an animal · Plan a crop · Govt schemes · My crops · Sell at mandi · My animals. Plan, Schemes and Sell are prefilled from **Settings → My farm**, and Sell takes `?crop=potato`.
5. **Admin** (login → Admin tab → *Admin portal (demo)*): **AI metrics** (every number with source + command), **Safety alerts** (review queue, banner while high-severity items are open), **Saathi analytics** (topics, answer sources, Gemini budget).

## 9. Tests, evals and benchmarks

```bash
make test                                       # ~270 tests, offline, no paid APIs (SQLite)
DATABASE_URL=postgresql://... make test-pg      # the same suite on Postgres (fresh schema per test, nothing dropped)

.venv/bin/python eval/saathi_eval.py            # routing accuracy, plain vs agentic RAG, held-out split (offline)
.venv/bin/python eval/farm_cycle_eval.py        # planner plausibility, scheme rules, value of best-mandi ranking
make eval                                       # everything, including CV/OOD/quality/guardrails
make bench                                      # ONNX, model reuse, API load
DATABASE_URL=postgresql://... make bench-db     # SQLite vs Postgres (pool off / on), 4 workers
.venv/bin/python bench/features_bench.py        # new feature latencies + cache effect
.venv/bin/python eval/saathi_safety_eval.py     # safety layer: harmful stopped vs benign false blocks (offline)
.venv/bin/python eval/saathi_dialogue_eval.py   # multi-turn dialogue, dialogue layer on vs off (offline)
.venv/bin/python eval/summarize_metrics.py      # refresh eval/results/metrics_summary.* (feeds Admin → AI metrics)
```

**Browser end-to-end tests (Playwright).** These need an isolated stack with Gemini off and mock vision:

```bash
# terminal 1: test API on :8100 with a throwaway DB
GEMINI_API_KEY= GEMINI_ENABLED=false AGRIVISION_EXPERT_MODE=mock AGRIVISION_DEMO_LOGIN=true \
  AGRIVISION_DB_PATH=/tmp/agri-e2e.db AGRIVISION_CORS_ORIGINS=http://localhost:3100 \
  .venv/bin/python -m uvicorn src.api.main:app --port 8100
# terminal 2: production build pointed at it
cd frontend && NEXT_PUBLIC_API_URL=http://localhost:8100 pnpm build && pnpm next start -p 3100
# terminal 3
cd frontend && npx playwright install chromium   # first time only
pnpm e2e                                         # 11 flows, desktop + Pixel 7
```

### Run the Gemini evals (free tier)

Do this after step 5:

```bash
make eval-gemini      # = eval/saathi_eval.py --gemini --n 8 --u 4  (about 20 Gemini calls)
```

It measures:

- citation validity
- faithfulness, judged by Gemini
- Hindi-script compliance
- web-search success rate and source quality
- end-to-end latency

The budget guard caps the calls, and the report prints how many it used. Run it once a day at most; the
results go to `eval/results/saathi_eval.md`, section C.

## 10. Fixing common problems

| Problem | Fix |
|---|---|
| `Cannot reach the Agri-Vision server` in the web app | Start `make api`; check `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) |
| Saathi always says "Offline mode" | Set `GEMINI_ENABLED=true` and the key in `.env`, then restart `make api` |
| Saathi says "web search unavailable" | Daily free budget used (`/api/v1/saathi/status`), or the model has no Search grounding: set `GEMINI_CHAT_MODEL=gemini-2.5-flash` |
| Weather or distances missing | Set the location in Settings as `District, State`; check internet (Open-Meteo is free) |
| Sell shows "Saved prices (not live)" | Add `DATA_GOV_IN_API_KEY`; the government API is sometimes slow, so try again |
| `sorry, too many clients` (Postgres) | Lower `DB_POOL_MAX` or the number of uvicorn workers; Neon's free tier has a connection limit |
| `Refusing to start in production` | You set `AGRIVISION_ENV=production`: change `AGRIVISION_API_SECRET`, `ADMIN_PASSWORD`, set `AGRIVISION_DEMO_OTP=false` |
| Fine-tuned experts not used | Check that `models_cache/moe/<expert>/model.onnx` and `*_moe_gate.json` exist; run `scripts/setup/check_real_components.py` |
