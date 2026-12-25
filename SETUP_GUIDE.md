# Agri-Vision setup guide

This guide gets the full app running with every live feature switched on:
- photo diagnosis;
- Kisan Saathi (talk and type);
- Plan, Schemes, Grow, Sell and Livestock;
- your own fine-tuned models;
- the tests and evals that prove it works.

**Everything here is free.** No step needs a credit card:
- Gemini runs on its free tier behind a built-in budget guard.
- The data.gov.in and Open-Meteo APIs cost nothing.
- Postgres is free, both locally and on Neon's free tier.

---

## How this guide works

The work is split into three parts.

1. **Part A — You (about 20 minutes, in a web browser).**
   Create free accounts, copy a few keys, and paste them into one file called `.env`.
   Only you can do this, because it needs your logins.
2. **Part B — Claude (you just wait).**
   Every terminal command: install, check that your keys work, tests, build, browser tests, evals, starting the app.
   Each step lists its exact commands, so you can also run them yourself if you want.
3. **Part C — Reference.**
   Background details: model copying, database options, the feature tour and fixing problems.
   You only read it if something goes wrong or you're curious.

**The whole flow:**

1. Do Part A, from A0 to A8, in order. Skip the steps marked *optional* if you don't need them.
2. Send Claude the message from step A8 ("Part A done …").
3. Claude runs Part B and reports back.
4. You do the final 5-minute check in step B12.

> The app already runs with **no keys at all**: offline knowledge base, saved mandi prices, SQLite and demo accounts.
> Each key in Part A switches on one *live* feature.

---

# Part A — What you do

## A0. Open the `.env` file (1 minute)

All keys go into one file: `.env` in the main project folder (`agri-vision-platform/.env`). It already exists.

1. In your editor (Antigravity / VS Code), open the file explorer on the left.
2. Click `.env` in the top-level folder. It sits next to `README.md`, not inside `frontend/`.
   - If you can't see it, press `Cmd+P`, type `.env`, and press Enter.
3. Keep it open. Each step below tells you which line to change.

How to edit a line:
- Find the line that starts with the name (for example `GEMINI_API_KEY=`).
- Replace everything after the `=` with your value.
- Use no spaces and no quotes: `GEMINI_API_KEY=AIzaSyAbc123...` ✅ and not `GEMINI_API_KEY = "AIza..."` ❌.
- If a line doesn't exist, add it on a new line at the bottom.
- Save with `Cmd+S`.

Rules for keys:
- Paste keys **only** into `.env`. It is git-ignored, so it never goes to GitHub.
- Never paste keys into chat, code, screenshots or docs. When Claude checks your keys, it only prints "set / missing", never the key itself.
- If a key ever leaks, delete it on the website where you made it and create a new one.

## A1. Gemini API key — makes Kisan Saathi smart (10 minutes, recommended)

This is what lets Saathi:
- understand free speech, Hinglish and spelling mistakes;
- write its own answers;
- search the web;
- act as a cloud backup for unclear photos.

Without it, Saathi works only from fixed rules and the offline knowledge base.

1. Open **https://aistudio.google.com/apikey** in Chrome.
2. Sign in with your Google account.
   - The first time, accept the terms (tick the box, then **Continue**).
3. Click the blue **Create API key** button (top right of the "API keys" page).
4. A box asks for a Google Cloud project.
   - Choose **Create API key in new project**, or pick an existing project that has **no billing**.
5. The key appears. It starts with `AIza`. Click **Copy**.
   - ⚠️ If your key starts with **`AQ.`**, it is a Vertex AI / Google Cloud key, not an AI Studio key. Google rejects it
     for this app ("API key not valid … ACCESS_TOKEN_TYPE_UNSUPPORTED"). Go back to **aistudio.google.com/apikey** and
     create the key there. Don't use Vertex AI: it is billed through Google Cloud.
   - **Update (Dec 2026):** new AI Studio keys can also start with `AQ.`. If your `AQ.` key was created at
     **aistudio.google.com/apikey** and Part B's one-call Gemini check says OK, it is fine. The warning above only
     applies when the check fails with `ACCESS_TOKEN_TYPE_UNSUPPORTED`.
   - **Free-tier note:** on the free tier, Google Search grounding for `gemini-3.5-flash-lite` returns
     "quota exhausted" (429). The app then pauses web search for 1 hour and keeps answering from its own knowledge
     base. Normal Gemini answers are not affected. Admin → Data sources shows "web search paused" while this is on.
6. **Stay on the free tier:**
   - Do **not** click "Set up billing", "Upgrade" or "Activate".
   - A project without billing can never be charged. At the free limit it just answers "quota exceeded".
   - Check: the key's row in the list should say **Free** under "Plan" or "Tier".
7. In `.env`, set these lines (add any that are missing):
   ```
   GEMINI_ENABLED=true
   GEMINI_API_KEY=AIza...paste your key...
   GEMINI_CHAT_MODEL=gemini-2.5-flash
   ```
   - `GEMINI_ENABLED=true` is easy to forget. Without it the key is ignored.
   - `GEMINI_CHAT_MODEL=gemini-2.5-flash` is a free-tier model that supports Google Search, which Saathi uses for web answers.
8. **Leave the budget lines exactly as they are:**
   ```
   GEMINI_BUDGET_RPM=8
   GEMINI_BUDGET_RPD=150
   GEMINI_SEARCH_RPD=40
   ```
   They mean:
   - at most 8 requests a minute (the free limit is 15);
   - at most 150 requests a day;
   - at most 40 web searches a day.
   - On the free tier, `gemini-3.5-flash-lite` has no search quota: set `GEMINI_SEARCH_RPD=0` to turn web search off (answers then come from the vetted knowledge base).

   The app refuses to send more than this.
9. Optional: in AI Studio, open **Usage / Rate limits** (left menu) to see your model's free daily limit.
   - Keep `GEMINI_BUDGET_RPD` below it.
   - Once the app runs, you can see its own usage at `http://localhost:8000/api/v1/saathi/status`.
10. Save `.env`.

Privacy note: Google may use free-tier prompts to improve its products. Agri-Vision removes phone numbers, emails
and ID numbers before anything is sent. Still, don't type personal data into the chat.

## A2. data.gov.in API key — live mandi prices (10 minutes, recommended)

This gives live government (Agmarknet) prices in **Sell at mandi** and in Saathi.

Without your own key, the app still shows **live** prices: it uses the public sample key that data.gov.in publishes in its
own API docs. That key returns only 10 rows per request (the app fetches 5 pages in parallel, so up to 50 mandi reports)
and is shared by everyone, so it is sometimes rate-limited. When that happens, the app uses its 6-hour cache, then the
saved snapshot, labelled "Saved prices from … (not live)". Your own free key removes both limits.

1. Open **https://data.gov.in** in Chrome.
2. Click **Login / Register** (top right) → **Register**.
3. Sign up with your email or mobile number, and enter the OTP you receive.
4. Log in. Click your **name** (top right) → **My Account**.
5. Your **API key** is shown on that page.
   - If the box is empty, click **Generate** (some layouts call it "Generate API key").
   - **Can't find it?** The **APIs** page (the one that lists 162,000+ datasets) does *not* show your key.
     Your name in the top bar (e.g. "SAGNIKCHANDR… / Portal User") has a small **▼ arrow** next to it.
     Click that arrow (or the name) → **My Account**. Scroll down on that page to the **API Key** section.
   - Another place to look: the **DASHBOARD** link next to your name, then the profile/account tab.
   - Some layouts hide the key behind a **Show** (eye) icon or a **Regenerate / Generate API Key** button. Click it.
   - Still stuck? Open any dataset → **API** tab; the sample request URL contains `api-key=...`.
     That value is your key.
6. Click the copy icon, or select the key and press `Cmd+C`. It's a long string of letters and numbers.
7. In `.env`, set:
   ```
   DATA_GOV_IN_API_KEY=paste your key here
   ```
8. Save `.env`.

The government API is sometimes slow or down for a few minutes. The app then falls back to the saved snapshot
automatically, so nothing breaks.

## A3. Switches that need no account (2 minutes, recommended)

These are just edits in `.env`.

1. **Demo login buttons.** One-tap "Try a demo farmer" and "demo admin" on the login page.
   - Your `.env` currently does **not** have this line. Add it:
   ```
   AGRIVISION_DEMO_LOGIN=true
   ```
2. **Weather in photo-check advice.**
   - The Weather card and Saathi's weather answers already work without a key (they use Open-Meteo, which is free).
   - This switch also adds the local weather to the advice after a photo check (for example "rain expected, delay spraying"):
   ```
   WEATHER_ENABLED=true
   ```
3. **Your own admin password.** The default `agrivision-admin` is written in this public repo.
   - Change it before you show the app to anyone online:
   ```
   ADMIN_PASSWORD=pick-a-strong-password
   ```
4. **Session secret.** Leave `AGRIVISION_API_SECRET` as it is. Claude generates a random one in step B2.
5. Keep `AGRIVISION_ENV=development` on your laptop.
6. Save `.env`.

## A4. Hugging Face token — offline Hindi translation (optional, 5 minutes)

> **You can skip A4 (December 2026).** With a Gemini key, Hindi works without this model: Gemini writes Hindi answers,
> and photo results are translated with one Gemini call. To skip it, set `TRANSLATION_ENABLED=false` in `.env`, so the app
> doesn't try the gated download.

**Needed for full Hindi.** The translation model (`ai4bharat/indictrans2-en-indic-dist-200M`) is gated on Hugging Face
and is **not** downloaded on this laptop yet. (An earlier version of this guide wrongly said it was.)

Without it, Hindi tool replies still work; only long knowledge-base text stays in English.

1. Open **https://huggingface.co/join** and create a free account (or log in).
2. Open **https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M**.
   - If the page shows a licence box, click **Agree and access repository**.
   - ⚠️ The token alone is not enough: if you skip this click, the app logs `403 … not in the authorized list`.
     Be logged in with the **same account** that made the token, click the button, and wait for access to be granted.
   - Until then, Saathi translates Hindi photo results with one Gemini call (inside the free-tier budget).
3. Open **https://huggingface.co/settings/tokens** → **Create new token**.
4. Choose token type **Read**, give it any name (for example `agrivision`), and click **Create token**.
5. Copy the token. It starts with `hf_`.
6. In `.env`, set:
   ```
   HUGGINGFACE_TOKEN=hf_...paste...
   ```
7. Save `.env`.

## A5. Neon — free cloud Postgres (optional, 5 minutes)

Skip this unless you want a hosted database. By default the app uses a local SQLite file, which needs no setup.
Local Postgres options are in C7.

1. Open **https://neon.tech** → **Sign up**. GitHub or Google login works.
2. Click **Create project**.
   - Name it anything.
   - For region, pick the one closest to you (for example **Asia Pacific (Singapore)**).
3. On the project dashboard, click **Connect**.
4. Copy the **connection string**. It looks like this:
   `postgresql://user:pass@ep-xxx.aws.neon.tech/neondb?sslmode=require`
5. In `.env`, set:
   ```
   DATABASE_URL=postgresql://...paste...?sslmode=require
   ```
   Keep `DB_POOL=true`: connection pooling is what makes Postgres faster than SQLite here (see `bench/results/db_engines.md`).
6. Save `.env`. Tables are created automatically the first time the app starts.

Supabase works the same way: **Project settings** → **Database** → **Connection string (URI)**.

## A6. Your fine-tuned models from the GPU server (recommended, 10 minutes)

Without them, the app uses public Hugging Face models. With them, you get your own MoE experts and your real metrics.

Only you have access to the GPU server, so choose one option:

1. **Let Claude copy them.** In the A8 message, add the server login (for example `m25cse030@<gpu-host>`) and
   any jump host. Claude runs the `rsync` commands from C3.
   - If the server asks for a password or OTP, you type it in the terminal when asked.
2. **Copy them yourself** with the commands in **C3a**.

## A7. GitHub secret for CI (optional, 2 minutes)

Only needed if you want GitHub Actions to run the Gemini evals. The default CI needs no secrets.

1. Open your repository on **github.com** → **Settings** (top tab).
2. In the left menu: **Secrets and variables** → **Actions**.
3. Click **New repository secret**.
4. Name it `GEMINI_API_KEY`, paste your key, and click **Add secret**.

## A8. Tell Claude you're done

Copy this message, delete the lines you skipped, and send it:

```
Part A done.
- A1 Gemini key: added
- A2 data.gov.in key: added
- A3 demo login / weather / admin password: added
- A4 Hugging Face token: skipped
- A5 Neon: skipped
- A6 models: please copy from m25cse030@<gpu-host>   (or: copied myself / skip)
Run Part B.
```

That's all for you until the final check (B12).

---

# Part B — What Claude runs (you can run these yourself too)

All commands run from the project folder (`agri-vision-platform/`) unless a step says `cd frontend`.

Safety rules Claude follows:
- No git commands.
- Tests and the browser tests always run with Gemini **off**.
- Only steps B4 (2 calls), B9 (about 20 calls, alone, at most once a day) and B10 (2 or 3 calls) use Gemini.
- Never two Gemini jobs at the same time.
- Always under 10 requests a minute.

## B1. Check `.env` without showing the keys

```bash
.venv/bin/python - <<'EOF'
from dotenv import dotenv_values
v = dotenv_values(".env")
placeholders = {"", "your_gemini_api_key_here", "your_hf_token_here", "change-me-to-32+-random-characters", "agrivision-admin"}
for k in ["GEMINI_API_KEY", "DATA_GOV_IN_API_KEY", "HUGGINGFACE_TOKEN", "DATABASE_URL", "AGRIVISION_API_SECRET", "ADMIN_PASSWORD"]:
    print(f"{k:24} {'missing / placeholder' if (v.get(k) or '').strip() in placeholders else 'set'}")
for k in ["GEMINI_ENABLED", "AGRIVISION_DEMO_LOGIN", "WEATHER_ENABLED", "GEMINI_BUDGET_RPM", "GEMINI_BUDGET_RPD", "GEMINI_SEARCH_RPD"]:
    print(f"{k:24} {v.get(k)}")
print("Gemini key starts with AIza (usual for AI Studio keys):", (v.get("GEMINI_API_KEY") or "").startswith("AIza"))
EOF
```

What a good result looks like:
- your keys show `set`;
- `GEMINI_ENABLED` is `true` (if the key doesn't start with `AIza`, step B4 shows whether it still works);
- `AGRIVISION_DEMO_LOGIN` is `true`;
- the budget is `8 / 150 / 40`.

## B2. Install dependencies and create the session secret

```bash
make setup                     # .venv + Python packages + frontend packages (pnpm install)
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the printed value into `.env` as `AGRIVISION_API_SECRET=...`, and only if it's still the placeholder.

## B3. Check the models

```bash
.venv/bin/python scripts/setup/check_real_components.py      # prints REAL vs MOCK for each component
```

If A6 was "please copy", the `rsync` commands from C3a run first.

## B4. Check that each key really works (1 or 2 Gemini calls in total)

1. **Gemini** (1 call):
   ```bash
   .venv/bin/python -c "
   from dotenv import load_dotenv; load_dotenv()
   from src.zone2_cloud.gemini import text_llm
   print('ready:', text_llm.gemini_ready(), '| model:', text_llm.chat_model())
   print('reply:', text_llm.generate_text('Reply with the single word OK.', max_tokens=5))"
   ```
   It should print `ready: True` and `reply: OK`.
2. **data.gov.in:**
   ```bash
   .venv/bin/python -c "
   from dotenv import load_dotenv; load_dotenv()
   from src.farm_cycle import market
   r = market.best_markets('wheat', 'Uttar Pradesh', None); print(r['data']['source'], '|', r['data'].get('provider'))"
   ```
   It should print `live` (or `cache`). `snapshot` means the key didn't work, or the government API is down right now.
   Without your own key it uses the public sample key (B4 shows `public sample key` in the provider), which is
   sometimes rate-limited. If so, try again a few minutes later.
3. **Weather** (no key):
   ```bash
   .venv/bin/python -c "from src.farm_cycle import weather; print(weather.forecast('Agra, Uttar Pradesh')['data_source'])"
   ```
   It should print `live` (or `cache`, which means a live result from the last few minutes).
4. **Postgres** (only if A5 was done):
   ```bash
   .venv/bin/python -c "
   from dotenv import load_dotenv; load_dotenv(); import os, psycopg
   psycopg.connect(os.environ['DATABASE_URL']).close(); print('postgres ok')"
   ```
5. Optional: refresh the saved price snapshot with `make mandi-snapshot`. It uses the data.gov.in key and is free.

## B5. Backend tests (offline, Gemini forced off)

```bash
GEMINI_ENABLED=false GEMINI_API_KEY= make test                                  # about 270 tests on SQLite
GEMINI_ENABLED=false GEMINI_API_KEY= DATABASE_URL=postgresql://... make test-pg   # the same suite on Postgres
```

On Postgres each test uses a fresh schema; nothing is dropped.

## B6. Frontend checks and production build

```bash
cd frontend
npx tsc --noEmit          # type check
npx eslint src e2e        # lint
pnpm build                # production build
cd ..
```

## B7. Browser end-to-end tests (Playwright, desktop + Pixel 7 phone)

This needs a separate test stack: Gemini off, mock vision, a throwaway database, and ports 8100 and 3100.
Your normal servers on 3000, 3001 and 8000 are not touched.

1. Terminal 1, the test API:
   ```bash
   GEMINI_API_KEY= GEMINI_ENABLED=false AGRIVISION_EXPERT_MODE=mock AGRIVISION_DEMO_LOGIN=true \
     AGRIVISION_DB_PATH=/tmp/agri-e2e.db AGRIVISION_CORS_ORIGINS=http://localhost:3100 \
     .venv/bin/python -m uvicorn src.api.main:app --port 8100
   ```
2. Terminal 2, a production build pointed at the test API:
   ```bash
   cd frontend && NEXT_PUBLIC_API_URL=http://localhost:8100 pnpm build && pnpm next start -p 3100
   ```
3. Terminal 3, the tests:
   ```bash
   cd frontend
   npx playwright install chromium   # first time only
   pnpm e2e                          # 11 flows; expected: 11 passed
   ```
4. Stop terminals 1 and 2 with `Ctrl+C`.
5. Rebuild the normal frontend afterwards, because the test build points at port 8100:
   ```bash
   cd frontend && pnpm build
   ```

## B8. Offline evals and benchmarks (no Gemini)

```bash
pip install -r requirements-eval.txt && make eval-data       # first time only: public eval images (~170 MB, free)
make eval                                                    # CV / OOD / quality / guardrails / RAG / Saathi / farm-cycle
.venv/bin/python eval/saathi_safety_eval.py                  # harmful messages stopped vs benign false blocks
.venv/bin/python eval/saathi_dialogue_eval.py                # multi-turn dialogue, dialogue layer on vs off
make bench                                                   # ONNX, model reuse, API load
DATABASE_URL=postgresql://... make bench-db                  # SQLite vs Postgres (pool off / on), 4 workers
.venv/bin/python bench/features_bench.py                     # feature latencies + cache effect
.venv/bin/python eval/search_eval.py                         # Plan / Schemes / Sell free-text search understanding
.venv/bin/python eval/summarize_metrics.py                   # refresh eval/results/metrics_summary.* (feeds Admin → AI metrics)
```

`make eval` already includes `eval/saathi_eval.py` (routing accuracy, plain vs agentic RAG, held-out split) and
`eval/farm_cycle_eval.py` (planner plausibility, scheme rules, value of best-mandi ranking).

After copying new models (A6), also re-calibrate the safety layers on **your** experts:

```bash
.venv/bin/python -m training.build_ood_bank        # unseen-crop detector
.venv/bin/python -m training.calibrate_conformal   # "could also be..." prediction sets
```

## B9. Gemini evals (about 20 calls; run alone, at most once a day)

```bash
make eval-gemini      # = eval/saathi_eval.py --gemini --n 8 --u 4
```

It measures:
- citation validity;
- faithfulness, judged by Gemini;
- Hindi-script compliance;
- web-search success rate and source quality;
- end-to-end latency.

The budget guard caps the calls, and the report prints how many it used. Results go to `eval/results/saathi_eval.md`,
section C. Then run `.venv/bin/python eval/summarize_metrics.py` again.

## B10. Start the app for you

```bash
make api      # backend  -> http://localhost:8000/docs  (the log line "Database: ..." shows SQLite or Postgres)
make web      # frontend -> http://localhost:3000
```

Then a short smoke test (2 or 3 Gemini calls):
- demo login;
- one Saathi question;
- Sell for wheat (should say "live");
- Plan.

## B11. Update the docs with the new numbers

The README results table, `eval/results/` and Admin → AI metrics are updated. Details are only ever **added**, never removed.

## B12. Your final 5-minute check (needs you: real microphone)

Automated tests can't use a real microphone, so this last check is yours.

1. Open **http://localhost:3000** in **Chrome or Edge**.
2. Click **Log in** → under "Just exploring? Try a demo farmer", tap **Ramesh Kumar**.
3. Open **Kisan Saathi** → choose **Talk**.
4. When Chrome asks to use the microphone, click **Allow**.
   - If you blocked it earlier: click the 🔒 icon left of the address bar → **Microphone** → **Allow** → reload.
5. Say "Hindi", then ask "गेहूं का भाव क्या है?". It should answer out loud and show live prices.
6. Say "मेरी गाय की जाँच करो", tap the photo button, and send a **leaf** photo.
   - It should notice the mismatch.
   - Say "फसल की जांच करो". It should run the leaf check.
7. Tell Claude anything that felt wrong.

---

# Part C — Reference

## C1. Tools needed (Claude checks these in B2)

- **Python 3.11 – 3.14.** Check with `python3 --version`. Install from https://www.python.org/downloads/ (macOS: `brew install python@3.12`).
- **Node.js 22 + pnpm.** Check with `node -v` and `pnpm -v`. Install Node from https://nodejs.org (LTS), then run `npm install -g pnpm`.
- **Git.** Check with `git --version`. Install from https://git-scm.com/downloads.
- *(optional)* **Docker Desktop.** Check with `docker --version`. Install from https://www.docker.com/products/docker-desktop/.
- *(optional)* **PostgreSQL.** Check with `psql --version`. macOS: `brew install postgresql@17`, or use Docker or Neon (C7).
- **Windows:** use **WSL2** (Ubuntu) and run every command inside the WSL terminal.

## C2. Get the code and install dependencies

```bash
cd agri-vision-platform           # the project folder
make setup                        # creates .venv, installs Python + frontend packages, copies .env.example -> .env
```

If you don't have `make`, run the same steps by hand:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd frontend && pnpm install && cd ..
cp .env.example .env
```

## C3. Fine-tuned models from the GPU server

The app runs without them: it falls back to public Hugging Face models. With them you get your own MoE experts and
your real metrics. You need only about **50 MB** of the GPU folder (`/DATA1/shrusti/agri-vision-platform/`).

**Copy these:**
- **The four expert folders** in `models_cache/moe/`: `crop_row/`, `crop_perennial/`, `livestock_fmd/` and `livestock_lsd/`, about 40 MB.
  - Each holds `model.onnx`, `meta.json`, `test_report.*`, `training_log.csv` and `split_manifest.json`.
  - They go to `models_cache/moe/<same name>/`.
  - `model.onnx` and `meta.json` are **needed to run** your experts; the other files are evidence.
- **The router files:** `models_cache/moe/crop_moe_gate.json` and `livestock_moe_gate.json` go to `models_cache/moe/`.
  - **Needed to run:** this is the MoE router that picks an expert. A few KB.
- **Your fine-tuning metrics:** `results/zone1/` (eval and MoE reports, baseline vs MoE) goes to `results/zone1/`.
  - Used for the README and the pitch. A few KB.
- **The SFT data:** `results/zone2/llm_data/` (train/val/test) goes to `results/zone2/llm_data/`.
  - Needed to score the fine-tuned Qwen. A few MB.
- **The Qwen LoRA:** `models_cache/llm/agrivision-qwen-lora/` (top-level files only) goes to the same path.
  - Only needed if you want to **rebuild** the Qwen GGUF (C3c). About 70 MB.
- **Training logs (optional):** `logs/*.log` goes to `results/train_logs/` as proof of the training runs. Small.

**Skip these:**
- ❌ `best.pt` in each expert folder: a large PyTorch training checkpoint; the app uses `model.onnx`.
- ❌ `checkpoint-14/` and `checkpoint-21/`: large optimizer state, only for resuming training.
- ❌ `hf_cache/`, `venv/`, `pip_cache/`, `tmp/` and `data/`: several GB. Base models download automatically, and datasets aren't needed to run.

### C3a. Copy with one command (macOS / Linux / WSL)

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

### C3b. Check that the models load, then re-calibrate the safety layers on your models

```bash
.venv/bin/python scripts/setup/check_real_components.py     # prints REAL vs MOCK for each component
pip install -r requirements-eval.txt && make eval-data       # public eval images (~170 MB, free)
.venv/bin/python -m training.build_ood_bank                  # unseen-crop detector, calibrated on YOUR experts
.venv/bin/python -m training.calibrate_conformal             # "could also be..." prediction sets
make eval                                                    # fresh CV / OOD numbers -> eval/results/
```

### C3c. Your fine-tuned Qwen (disease advisor)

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
2. **Rebuild the GGUF from your LoRA** (C3a copied it):
   - Run `.venv/bin/python scripts/setup/build_qwen_gguf.py`.
   - It needs about 6 GB of free disk.
   - It downloads the base Qwen2.5-1.5B and llama.cpp for free.

With `LOCAL_LLM_URL` set, Kisan Saathi sends **disease** questions to your Qwen, and everything else to Gemini or the
offline answer.

## C4. `.env` and the session secret

`make setup` copies `.env.example` to `.env`. To make a session secret:

```bash
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the output as `AGRIVISION_API_SECRET=...`. Keep `AGRIVISION_ENV=development` on your laptop.

> Never commit `.env`. It's already in `.gitignore`.

## C5. Gemini: what it's used for and the free-tier guard

Kisan Saathi uses Gemini to:
- understand messages the rules can't place, together with the conversation state;
- write answers from the retrieved sources;
- rephrase questions it couldn't find;
- search the web when the built-in knowledge has nothing.

Clear requests (for example "wheat price in Punjab") are handled by fast rules and use no Gemini at all.

**Budget guard:**
- the defaults are **8 requests a minute, 150 a day and 40 searches a day** (`GEMINI_BUDGET_RPM`, `GEMINI_BUDGET_RPD`, `GEMINI_SEARCH_RPD`), below the free limit of 15 a minute;
- all tests, browser tests and offline evals run with Gemini **off**;
- never run two Gemini evals at the same time;
- usage is visible at `GET /api/v1/saathi/status`.

## C6. data.gov.in details

- Without a key, **Sell** shows a dated snapshot of real Agmarknet prices, labelled "Saved prices from …".
- Refresh that snapshot with `make mandi-snapshot`.

## C7. Database options

- **SQLite (the default).** For a laptop demo, tests or offline use. Nothing to do: data goes to `var/farm_memory.db`.
- **Local Postgres via Docker.** Production-like local run: `docker compose up --build` starts Postgres, the API and the web app together.
- **Local Postgres via Homebrew (macOS, no Docker):**
  ```bash
  brew install postgresql@17 && brew services start postgresql@17
  createdb agrivision
  echo 'DATABASE_URL=postgresql://localhost:5432/agrivision' >> .env
  ```
- **Neon (free cloud Postgres):** see step A5.
- **Supabase:** **Project settings** → **Database** → **Connection string (URI)**.

With any Postgres, keep `DB_POOL=true` (see `bench/results/db_engines.md`).

## C8. Run the app and tour every feature

```bash
make api      # backend  -> http://localhost:8000/docs  (log line "Database: ..." shows the engine in use)
make web      # frontend -> http://localhost:3000
```

### Demo accounts and the newer features (no sign-up)

Demo login is on in development when `AGRIVISION_DEMO_LOGIN=true`. The production guard refuses to start with it on.

1. Open `http://localhost:3000/login`.
   - Under the normal phone + PIN form, under **"Just exploring? Try a demo farmer"**, tap **Ramesh Kumar** (Agra, English) or **Sunita Devi** (Nashik, Hindi).
   - The **Admin** tab shows the demo admin instead.
2. **Dashboard → "Today on your farm".** Shown before you ask:
   - this week's tasks;
   - prices for your own crops;
   - animal care that's due;
   - crop ideas and likely schemes.
3. **Kisan Saathi:** pick **Talk** (it speaks and listens) or **Type** (chat).
   - It introduces itself, asks the language, gives a tour you can skip, then answers anything.
   - Try "wheat price" → "will it rain?" → "repeat that" → "I didn't understand".
   - Try "I want to check my cow", then send a **leaf** photo. It stops and asks. Answer by tapping **or** by typing/saying "check the crop", and it runs the check.
   - Try an unsafe request. It is refused, and the event appears under Admin → Safety alerts.
4. **Menu:** Check a crop · Check an animal · Plan a crop · Govt schemes · My crops · Sell at mandi · My animals.
   - Plan, Schemes and Sell are prefilled from **Settings → My farm**.
   - Sell takes `?crop=potato`.
5. **Search on Plan, Govt schemes and Sell:** type a question the way a farmer would. For example:
   - "kam paani wali fasal 2 acre"
   - "गाय का टीका"
   - "onion price in Maharashtra, 40 quintal"

   The page shows what it understood, the steps it ran (with timings and data sources) under **How we got this**, and
   ranked results. With no query, it shows suggestions for your farm.
6. **Admin** (login → Admin tab → *Admin portal (demo)*):
   - **AI metrics:** every number with its source and command.
   - **Safety alerts:** a review queue, with a banner while high-severity items are open.
   - **Saathi analytics:** topics, answer sources and the Gemini budget.
   - **Farm activity:** crop plans, animals and farm profiles, plus a **Run live check** button that tests data.gov.in
     and Open-Meteo and shows the Gemini budget (it never calls Gemini).

### Classic feature tour (sign-up flow)

1. **Sign up.** The demo OTP is shown on screen.
2. **Settings:** set your location as **village or district, then state**, for example `Agra, Uttar Pradesh`.
   Weather, mandi distances and regional alerts all use it.
3. **Kisan Saathi:** try
   - "Which crop should I grow this season?"
   - "aloo ka bhav"
   - "क्या इस हफ्ते बारिश होगी?"
   - "How can I increase my income?"
   - "How to grow dragon fruit?" Offline it says it isn't sure. With Gemini it searches the web and shows source links.

   In older versions, **"How I found this"** under an answer showed each retrieve, rewrite and web-search step.
   The farmer view now hides it; the same data is in Admin → Saathi analytics.
4. **Plan a crop:** pick state, season, water and land size to get ranked crops, each with its reasons, an income range and risks.
   Then click **I sowed this — track it**.
5. **Govt schemes:** answer a few questions to get eligible / maybe / not-for-you lists, with documents and official links.
6. **My crops (Grow):** your tracked crop shows:
   - the current stage;
   - a "to do now" checklist;
   - this week's weather advice (spray window, irrigation, heavy rain, frost, blight risk).
7. **Sell at mandi:** pick a crop and state. Mandi prices are ranked by **money in hand after transport**, with an MSP comparison.
8. **My animals:** add a cow or goat to get vaccination and deworming reminders. Tap **Done today** to record one.
9. **Health check:** upload a leaf photo, then a food photo. The food photo is refused.

## C9. All test, eval and benchmark commands in one place

This is the same as B5–B9:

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
.venv/bin/python eval/search_eval.py            # free-text search: query understanding + scheme ranking (offline)
.venv/bin/python eval/summarize_metrics.py      # refresh eval/results/metrics_summary.* (feeds Admin → AI metrics)
make eval-gemini                                # live Gemini evals, ~20 calls, free tier, run alone (B9)
cd frontend && pnpm e2e                         # browser tests; needs the stack from B7
```

## C10. Fixing common problems

- **"Cannot reach the Agri-Vision server" in the web app.**
  - Start `make api`.
  - Check `NEXT_PUBLIC_API_URL` (the default is `http://localhost:8000`).
  - If you just ran B7, rebuild the frontend (`cd frontend && pnpm build`); the test build points at port 8100.
- **Saathi always says "Offline mode", or doesn't understand free speech.**
  - Set `GEMINI_ENABLED=true` and the key in `.env`, then restart `make api`.
- **Saathi says "web search unavailable".** Either:
  - the daily free budget is used up (see `/api/v1/saathi/status`); or
  - the model has no Search grounding: set `GEMINI_CHAT_MODEL=gemini-2.5-flash`.
- **Weather or distances are missing.**
  - Set the location in Settings as `District, State`.
  - Check your internet connection (Open-Meteo is free).
- **Gemini: "API key not valid" or `ACCESS_TOKEN_TYPE_UNSUPPORTED`.**
  - The key is not an AI Studio key. Keys starting with `AQ.` are Vertex AI keys. Create one at aistudio.google.com/apikey (it starts with `AIza`).
  - Note: AI Studio keys created recently can also start with `AQ.` and work. Only act on this if the error appears.
- **Models copied into `data/` instead of `models_cache/`.**
  - The app looks in `models_cache/moe/` (and `models_cache/llm/` for the Qwen LoRA). Move the folders there; no `.env` change is needed.
  - `data/` is only for eval images (`data/eval/`).
- **Don't `source .env` in a shell.** The Neon `DATABASE_URL` contains `&`, which breaks shell parsing. The app reads `.env` with python-dotenv, which is fine.
- **Sell shows "Saved prices (not live)".**
  - The shared public sample key is rate-limited right now (it recovers in a few minutes), or there is no network.
  - Add `DATA_GOV_IN_API_KEY`.
  - The government API is sometimes slow, so try again.
- **No demo buttons on the login page.**
  - Add `AGRIVISION_DEMO_LOGIN=true` to `.env` and restart `make api`.
- **`sorry, too many clients` (Postgres).**
  - Lower `DB_POOL_MAX` or the number of uvicorn workers. Neon's free tier has a connection limit.
- **`Refusing to start in production`.** You set `AGRIVISION_ENV=production`. Then:
  - change `AGRIVISION_API_SECRET` and `ADMIN_PASSWORD`;
  - set `AGRIVISION_DEMO_OTP=false`;
  - turn off `AGRIVISION_DEMO_LOGIN`.
- **The fine-tuned experts aren't used.**
  - Check that `models_cache/moe/<expert>/model.onnx` and `*_moe_gate.json` exist.
  - Run `scripts/setup/check_real_components.py`.
- **Microphone doesn't work in Talk mode.**
  - Use Chrome or Edge.
  - Click 🔒 in the address bar → **Microphone** → **Allow**, then reload.
  - Firefox doesn't support speech recognition, and Safari's support is limited: use **Type** mode there.
