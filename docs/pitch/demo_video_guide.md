# Agri-Vision demo video: shot list and voiceover script (for Clueso)

This file replaces nothing. `docs/pitch/video.md` (the earlier challenge-specific plan with slides) stays as it is.
This guide is for a **screen-recorded product demo** with an **AI voiceover added in Clueso**.

**Target length:** about 5 minutes. There are 11 scenes, and each one is short enough to re-record on its own.

> **Update for the MHTECHIN submission:** the full video is 6–7 minutes. This 5-minute demo is its centrepiece, wrapped in
> 5 short slides. See **Part 0** below.

---

## Part 0 — MHTECHIN Innovation Challenge format (read this first)

The Unstop brief asks for **five blocks, in this order**. Judges score against it, so the video follows it exactly:

1. **Energetic hook:** the core problem.
2. **Strategic context:** good innovations stall without technical expertise, cloud infrastructure and deployment
   support. MHTECHIN is the bridge to market readiness.
3. **Innovation breakdown:** problem, target users, existing limitations, our solution, unique value.
4. **Tech stack (high level):** AI / GenAI, ML, APIs, cloud, databases.
5. **Live demo, the centrepiece:** user entry → real-time AI processing → generated outputs → admin dashboard.

### 0.1 Answers to "how should I make it?"

- **Website only, or slides too?** Both. The brief asks for context, breakdown and tech stack *before* the demo, and those
  are clearer on slides. Use **5 short slides + the screen recording** (the "sandwich": slides → demo → 1 closing slide).
  The demo is the longest block (about 60% of the video).
- **Is Clueso fine?** Yes. It is made for this: it records the screen, replaces your voice with a clean AI voice,
  auto-zooms on clicks and adds captions. Record the slides inside Clueso too (present them full-screen and
  click through), so everything is one project with one voice. Before the final export, check whether your Clueso plan
  adds a watermark.
- **Own voice or AI voice?** **AI voice** for this deadline. It is faster (no rehearsing or re-takes), the pace stays
  even, and Hindi words like "Kisan Saathi" are easy to fix in the script. The one thing an AI voice loses is the
  personal touch, which also helps "Team collaboration". So, optionally, record **one 8-second line in your own voice** at the
  start of the closing slide ("We are team ___, and we built Agri-Vision") and keep everything else AI.
  The Hindi lines the farmer *speaks* in the demo are real app audio: keep them, and put the AI voice around them.
- **Length:** **6–7 minutes.** No limit is stated. Under 5 minutes undersells the demo; over 8 tires the judges.

### 0.2 The 1-hour plan

| Time | Do this |
|---|---|
| 0:00–0:10 | Check the app (the list in 0.4). |
| 0:10–0:25 | Make the 5 slides (text in 0.3; Google Slides or Canva, one plain template, large fonts). |
| 0:25–0:45 | Record: the slides (one clip), then demo scenes 2–10 from Part 2 (one clip per scene). |
| 0:45–0:55 | In Clueso: order the clips, paste the script from 0.3 + Part 3, Auto-sync, captions on. |
| 0:55–1:00 | Watch once at 1×, then export 1080p and upload to Unstop. |

### 0.3 Timeline, slides and voiceover

| # | Time | On screen | Brief block |
|---|---|---|---|
| A | 0:00–0:20 | Hook: **5 s of the app** (Saathi answering by voice in Hindi), then slide 1 | 1. Hook |
| B | 0:20–0:45 | Slide 2: why prototypes stall + MHTECHIN | 2. Strategic context |
| C | 0:45–1:30 | Slide 3: problem, users, limits, solution, unique value | 3. Innovation breakdown |
| D | 1:30–2:05 | Slide 4: tech stack | 4. Tech stack |
| E | 2:05–6:05 | Demo: Part 2, scenes 2 → 10 | 5. Live demo |
| F | 6:05–6:40 | Results band (Scene 11), then slide 5: impact, business, roadmap with MHTECHIN, team | Close |

The demo matches the brief's four demo steps:
- **user entry:** scenes 2–3, login and dashboard;
- **real-time AI processing:** scenes 4–7, Saathi voice, photo diagnosis, crop-plan search;
- **generated outputs:** scenes 6–9, diagnosis card, ranked crops, schemes, best mandi;
- **admin dashboards:** scene 10.

**Slide 1 — Hook**
- Title: *Agri-Vision: one AI assistant for the whole farming season*
- Line: *Sow · Grow · Protect · Sell. Voice-first, in Hindi.*

> **VO A:** A farmer near Agra sees yellow spots on his wheat. The nearest expert is hours away, the advice he finds is in
> English, and the mandi price changes every day. Millions of Indian farm families take these decisions alone, every
> season. Agri-Vision changes that.

**Slide 2 — Why prototypes stall, and the bridge**
- Left: *Prototype* → Right: *Farmers at scale*. Between them, three gaps: **technical expertise**, **cloud
  infrastructure**, **deployment and support**.
- Bottom: *MHTECHIN: the bridge to market readiness*.

> **VO B:** Most agri-tech ideas never leave the demo stage. Taking an AI model from a laptop to millions of phones needs
> engineering depth, reliable cloud infrastructure, and deployment and support. That is exactly where MHTECHIN comes in.
> We have built a working, measured prototype, and MHTECHIN is the partner to take it to market.

**Slide 3 — Innovation breakdown** (five short rows)
- **Problem:** crop and animal diseases found late, poor crop choice, distress selling.
- **Users:** small and marginal farmers (Hindi-first, low literacy, patchy internet); also KVKs, FPOs and agri departments.
- **Limits today:** single-purpose apps, English text, no voice, guesses when unsure, no proof of accuracy.
- **Our solution:** one voice assistant for the full season: diagnose crops *and* animals from a photo, plan crops,
  find schemes, sell at the best mandi.
- **Unique value:** voice-first Hindi; on-device AI that also works offline; it says "I'm not sure" instead of guessing;
  every number is measured and reproducible.

> **VO C:** Our users are small farmers who speak Hindi, may not read easily, and often have weak internet. Today's apps
> each do one thing, mostly in English text, and they guess when they are unsure. Agri-Vision is one assistant for the
> whole season. It diagnoses crops and animals from a photo, plans what to sow, finds government schemes, and finds the
> best mandi to sell. It speaks Hindi, runs its vision models on the device, and when it isn't sure, it says so.

**Slide 4 — Tech stack** (four boxes, mirroring MHTECHIN's capabilities)
- **AI / ML:** fine-tuned Mixture-of-Experts vision models (crop + livestock), quantised ONNX INT8 for edge CPUs;
  CLIP photo router; out-of-distribution and photo-quality safety checks.
- **Generative AI:** Google Gemini 3.5 Flash-Lite with agentic retrieval (RAG over a vetted knowledge base, cited
  answers), guardrails against prompt injection and unsafe doses; Qwen LoRA as the offline fallback.
- **APIs and data:** data.gov.in Agmarknet (live mandi prices), Open-Meteo (weather), FastAPI backend, browser voice.
- **Cloud and databases:** PostgreSQL on Neon (cloud), SQLite offline fallback, Next.js web app, Docker, Playwright
  end-to-end tests.

> **VO D:** Under the hood: fine-tuned Mixture-of-Experts vision models, compressed to run in milliseconds on an ordinary
> CPU. Gemini handles conversation, grounded in our own vetted knowledge base, with cited answers and safety guardrails.
> Live government mandi prices and weather come in through open APIs. A FastAPI backend and a PostgreSQL cloud database
> sit behind a Next.js web app, and it is built to scale from one village to a state.

**Demo (E):** use the **Part 2** scenes 2–10 and the **Part 3** voiceover blocks as they are. *(Scene 1, the landing
page, becomes the 5-second hook clip; Scene 11 is part of the close.)*

**Slide 5 — Impact, business, roadmap, team**
- **Impact:** earlier disease detection, better crop choice, fairer prices, in the farmer's own language.
- **Business model:** free for farmers; paid by B2B/B2G partners (FPOs, KVKs, state agri departments, input companies,
  insurers) per active farmer, plus an analytics dashboard.
- **Scalability:** stateless API, cloud Postgres, edge models (low cloud cost per farmer), budget-guarded GenAI.
- **With MHTECHIN, next:** a pilot with one FPO → more Indian languages → Android app with offline mode → state rollout.
- **Team:** *names and roles (fill in)*.

> **VO F:** Every claim you saw is measured, from 94.5% crop-disease accuracy to 100% of harmful requests stopped in
> our safety tests. Agri-Vision is free for farmers and is paid for by FPOs, extension services and agri businesses that
> need healthier crops and better data. With MHTECHIN's engineering, cloud and deployment strength, the next step is a
> pilot with one farmer producer organisation, then more languages, an offline Android app, and a state-wide rollout.
> Agri-Vision: one assistant for the whole farming season. Thank you.

*(Optional, in your own voice, over slide 5: "We are team ___ — thank you for watching.")*

### 0.4 App status for recording (checked on 2026-12-24)

- Run the app on **port 8001 (backend)** and **port 3001 (frontend)**, which you already have running. Open
  `http://localhost:3001`. Replace `3000` with `3001` in the Part 2 steps.
- **Gemini:** the new key works (a live Hindi answer in under 5 s).
  - The app counts every Gemini call, photo advisories included, and stops at **8 a minute / 150 a day**.
  - On a 429 "limit" reply it pauses Gemini text for 2 minutes and never re-sends it.
  - When Gemini is paused, Saathi still answers from its own knowledge base (shorter answers, no error on screen).
  - The daily count resets at 05:30 IST.
- **Web search is turned off** (`GEMINI_SEARCH_RPD=0`). It only returned "quota exhausted" on the free tier, so don't
  show it.
- **Hindi works without the Hugging Face model.** Gemini writes Hindi answers directly, and Hindi photo results are
  translated with one Gemini call. The HF translator is switched off (`TRANSLATION_ENABLED=false`), so there is no
  download attempt and no delay. You can skip HF completely.
- **Scene 5 (photo mismatch) is fixed and works with `demo_data/crop/diseased/1.png`.** A tomato-fruit photo used
  to be read as a cow; now it is recognised as a crop, Saathi says "this looks like a crop", and "इसी फोटो को फसल के
  रूप में जाँचो" (check this photo as a crop) runs the check.
- **Photos for the video** are ready in `demo_data/video/`:
  - `tomato_late_blight_leaf.jpg`: the model says Tomato Late blight, 99%. Use it in **Scene 5** (send it after
    "मेरी गाय की जाँच करो") and **Scene 6**.
  - `potato_late_blight_leaf.jpg`: Potato Late blight, 100%. A spare.
  - `cow_photo.jpeg`: recognised as an animal. Use it if you want a livestock check.
  - Both leaves are from the public PlantVillage set. The tomato-*fruit* photo (`demo_data/crop/diseased/1.png`) works
    too, but the model is unsure on fruit and passes it to Gemini, so the result is weaker on camera.
- **Mandi prices never dead-end.** If a state has no recent report for a crop (for example tomato or onion in Uttar
  Pradesh today), Saathi and the Sell page say so in one line and show nearby and all-India prices. For the
  smoothest take, say **"गेहूं का भाव क्या है?"** (wheat price): UP wheat has live reports and a nearby best mandi
  (Agra, about 43 km).
- **Farm history is clean.** The test records from earlier (a tomato photo labelled "foot and mouth", a cow photo
  labelled "tomato") were deleted from the database, and every record shows its own photo.
  - A new guard means a crop check can never return an animal disease, and an animal check can never return a crop disease.
- **Admin → AI metrics** is now one screen: 4 headline numbers, one before → after chart, and every other metric in
  a collapsed "All metrics" table. Open it and pause 3 seconds; don't expand the table on camera.
- **Admin → System** shows only the models in use (all green), Hindi via Gemini, and PostgreSQL · Neon (cloud).
- **Emergency switch:** if Gemini misbehaves while you record, set `GEMINI_ENABLED=false` in `.env` and restart the
  backend. Everything keeps working offline: rules, knowledge base, vision models, mandi and weather.
- **Gemini use per take:** about 10–15 requests for a full demo. Record scene by scene, and don't repeat the Saathi
  scenes more than about 4 times.

---

## Part 1 — Before you record (10 minutes, once)

1. **Restart the app** so it runs the latest code:
   - backend: `make api` (port 8000);
   - frontend: `make web` (port 3000), or your usual `pnpm dev -p 3001`.
2. **Use Chrome.** Open a fresh profile or a guest window, so you don't record bookmarks, other tabs or extensions.
   Zoom the page to **110%** (`Cmd +`), so text reads well in the video.
3. **Warm up the live data.** The first live request is slower, and the free data.gov.in sample key can be busy.
   Open each of these once before recording, so the cache is fresh:
   - Sell → **Wheat**;
   - Sell → search "onion price in Maharashtra, 40 quintal";
   - Plan → tap "low water crop for 2 acres";
   - Govt schemes → tap "cattle vaccination".
4. **Allow the microphone** for `localhost` in Chrome:
   - click 🔒 in the address bar → **Microphone** → **Allow**;
   - test it once in Kisan Saathi → **Talk**.
5. **Photos you will upload:**
   - a diseased leaf: `demo_data/crop/diseased/1.png` or `demo_data/sharp.jpg`;
   - a blurry photo: `demo_data/blurry.jpg`;
   - your own phone photos: `demo_data/Agrivision-Test-Images/`.

   Copy the ones you need to your Desktop, so the file picker is quick.
6. **Quiet the Mac.** Turn on Do Not Disturb, close Slack and Meet, and hide the Dock (`Cmd+Option+D`).
7. **Gemini budget.** A full take uses about 10–15 Gemini requests. Leave at least 1 minute between takes, and don't
   do more than about 5 full takes in a day. The app's budget guard stops at 150 a day in any case.
8. **Record at 1920×1080**, either with Clueso's recorder or with macOS (`Cmd+Shift+5` → Record Selected Portion).
   Record **without speaking**. Clueso adds the voice.

**If something goes wrong on camera:** stop, wait 2 seconds, and redo only that scene. Clueso lets you cut and join clips.

---

## Part 2 — The sequence (what to click, scene by scene)

| # | Scene | Length | What it proves |
|---|---|---|---|
| 1 | Landing page | 0:25 | The problem, and that this is a real product |
| 2 | One-tap demo login | 0:10 | Easy entry, no sign-up |
| 3 | Dashboard: "Today on your farm" | 0:25 | Proactive, personalised help |
| 4 | Kisan Saathi, Talk mode (Hindi) | 0:55 | Voice-first, Hindi, real conversation |
| 5 | Photo mismatch, answered by voice or typing | 0:30 | It understands, doesn't follow a script |
| 6 | Check a crop (photo → diagnosis) | 0:30 | Fine-tuned MoE vision models |
| 7 | Plan a crop (free-text search) | 0:30 | Real engine + live mandi check |
| 8 | Govt schemes (Hindi search) | 0:20 | Relevance + eligibility |
| 9 | Sell at mandi (live prices) | 0:25 | Live government data, money in hand |
| 10 | Admin portal | 0:40 | Safety, analytics, measured AI, live health |
| 11 | Results and close | 0:20 | Evidence |

### Scene 1 — Landing page (0:25)

- Open `http://localhost:3000`.
- Pause on the hero for 2 seconds.
- Scroll slowly through:
  1. the problem band;
  2. the **season tour** (click 2–3 tabs: Plan → Grow → Sell);
  3. the Kisan Saathi section;
  4. the **measured results** section.
- Stop on the call-to-action.

### Scene 2 — Login (0:10)

- Click **Log in**.
- Show that the normal phone + PIN form comes first.
- Under **"Just exploring? Try a demo farmer"**, tap **Ramesh Kumar**.

### Scene 3 — Dashboard (0:25)

- Let the page settle.
- Point out the **Ask Saathi** bar.
- Scroll through "Today on your farm": this week's tasks, **prices for your crops**, animal care due, crops for the season and schemes.
- Show the weather card.

### Scene 4 — Kisan Saathi, Talk mode (0:55)

1. Click **Kisan Saathi** in the menu.
2. Make sure **Talk** is selected at the top.
3. Tap **Talk to Saathi**. Saathi introduces itself and asks the language.
4. Say **"हिंदी"**. Let the short intro play (or tap **Skip** after one line).
5. Say **"गेहूं का भाव क्या है?"**. The price card appears and the answer is spoken.
6. Say **"इस हफ्ते बारिश होगी?"**. This shows the weather answer and a topic change.
7. *(Optional, 5 s)* Stay silent once, to show Saathi asking again: "मुझे कुछ सुनाई नहीं दिया…"

### Scene 5 — Photo mismatch (0:30)

1. Say or type **"मेरी गाय की जाँच करो"**.
2. Tap the photo button and send a **leaf** photo. Saathi notices that the photo shows a leaf, not an animal.
3. Instead of tapping a button, say or type **"फसल की जांच करो"**. Saathi runs the check and shows the diagnosis card.
4. Ask **"क्या यह गंभीर है?"**. It answers about that diagnosis.

### Scene 6 — Check a crop (0:30)

1. Menu → **Check a crop** → upload the diseased leaf.
2. Show the result: the disease name, the confidence and the action steps.
3. *(Optional)* Upload `blurry.jpg` to show that the app asks for a clearer photo instead of guessing.

### Scene 7 — Plan a crop (0:30)

1. Menu → **Plan a crop**. Suggestions for the farm appear immediately.
2. In the search box, type **"kam paani wali fasal 2 acre"** → **Search**.
   The progress steps play: understand → forecast → score 15 crops → today's mandi prices.
3. Open **How we got this**: the real steps with timings and sources.
4. Show the top card: **Best match**, the income range, **Mandi today** (live price vs estimate), and the reasons and risks.

### Scene 8 — Govt schemes (0:20)

- Menu → **Govt schemes**.
- Type **"गाय का टीका"** → **Search**.
- Show the ranked result, the "You're likely eligible" badge and the matched words.
- Show the documents and how to apply.

### Scene 9 — Sell at mandi (0:25)

1. Menu → **Sell at mandi**.
2. Search **"onion price in Maharashtra, 40 quintal"**.
3. Open **How we got this**: "Fetched today's prices from data.gov.in", the number of reports, the distance and the ranking.
4. Show the **Best place to sell** card (money in hand after transport) and the mandi table.

### Scene 10 — Admin portal (0:40)

1. Log out, then go to **Log in → Admin** tab → **Admin portal (demo)**.
2. **Overview:** checks, regions and conditions (5 s).
3. **Safety alerts:** blocked unsafe requests, with **Mark reviewed** (8 s).
4. **Saathi analytics:** what farmers ask, how answers were produced, and the Gemini budget (8 s).
5. **AI metrics:** click **Source & reproduce** on one card (8 s).
6. **Farm activity** → **Run live check**: data.gov.in, Open-Meteo, Gemini and the database, all green (10 s).

### Scene 11 — Close (0:20)

- Go back to the landing page's **results** section, or the README results table.
- End on the logo or the call-to-action.

---

## Part 3 — The voiceover script (paste into Clueso, one block per scene)

How to use it in Clueso:
1. Import or record the clips in scene order.
2. In **Script**, replace the auto-generated text with the block for each scene.
3. Pick a calm Indian-English voice, at **speed 1.0** (or 1.05 if a scene runs long).
4. Use **Auto-sync**, then nudge each block so it starts when its screen action starts.
5. Turn on auto-zoom for clicks in scenes 7–10, so the "How we got this" steps are readable.

The script is about 650 words, which takes about 4 min 50 s at normal pace. Optional lines are in *[brackets]*; cut them if a scene runs long.

**Scene 1 — Landing**
> Millions of Indian farm families make big decisions alone: which crop to sow, why a leaf is turning brown, whether a cow's fever is serious, and where to sell for a fair price. Expert help is far away, often in English, and needs good internet. Agri-Vision puts that help in one app, in Hindi or English, by voice or by text, for crops and for animals, across the whole season.

**Scene 2 — Login**
> Getting started takes one tap. A farmer can sign up with a phone number and PIN, or try a demo account, like Ramesh, who farms three acres near Agra.

**Scene 3 — Dashboard**
> Instead of a blank screen, Ramesh sees what matters today: this week's tasks for his wheat, today's mandi prices for his own crops, his animals' vaccination dates, crops that suit the season, and schemes he can apply for. Everything is personalised from his farm profile.

**Scene 4 — Kisan Saathi, Talk mode**
> This is Kisan Saathi, our voice assistant. It introduces itself, asks which language to use, and then simply listens. Ramesh asks for the wheat price in Hindi. Saathi fetches today's prices from the government's Agmarknet data, ranks mandis by money in hand, and speaks the answer. He changes the topic to rain, and Saathi follows naturally. *[If it doesn't hear him, it asks again, like a person would.]*

**Scene 5 — Photo mismatch**
> Now he asks Saathi to check his cow, but sends a photo of a leaf. Saathi notices the mismatch before running anything. Ramesh doesn't need to find the right button: he just says "check the crop", and Saathi understands, runs the diagnosis, and answers his follow-up about that exact result.

**Scene 6 — Check a crop**
> Under the hood, the photo goes through a quality check and then a Mixture-of-Experts vision model we fine-tuned on crop and livestock diseases. It reaches 94.5% accuracy on crop diseases, up from 77.3% before fine-tuning, and quantised edge models run in milliseconds on an ordinary laptop CPU. If the photo is blurry or the crop is unknown, it asks for a better photo instead of guessing.

**Scene 7 — Plan a crop**
> Planning works like search. Ramesh types the way he speaks: "low-water crop for two acres". Agri-Vision understands the season, water and land size, checks the seven-day forecast, scores fifteen crops on six factors, and compares today's mandi prices with our estimates. "How we got this" shows every step, its data source and how long it took. Nothing is hidden.

**Scene 8 — Govt schemes**
> Schemes too. A search in Hindi for a cow's vaccination finds the national animal disease control programme, marks whether he's likely eligible, and lists the documents and where to apply.

**Scene 9 — Sell at mandi**
> When it's time to sell, he asks for onion prices in Maharashtra for forty quintals. Agri-Vision fetches today's government price reports, measures the road distance to each mandi, subtracts transport and market charges, and ranks the mandis by the money that actually reaches his hand.

**Scene 10 — Admin portal**
> Agri-Vision also gives administrators a full picture. They can see disease trends by region and review every blocked unsafe request: Saathi stops 100% of harmful requests in our safety test set, with zero false blocks. They can see what farmers ask and the AI usage against the free-tier budget. Every AI metric is shown with its source and the command to reproduce it. A live check confirms that every data source, from government prices to weather, is working.

**Scene 11 — Close**
> Agri-Vision: one assistant for the whole farming season. It is voice-first, works in Hindi, and its results are measured. *[Built with fine-tuned vision models, agentic retrieval, and Gemini within the free tier.]* Thank you.

---

## Part 4 — Checks before you export

- Each number spoken in the voiceover also appears in `eval/results/metrics_summary.md` or the README. Don't add
  numbers that aren't there.
- No phone numbers, emails or API keys are visible. Check the `.env` file isn't open in any recorded window.
- Subtitles on (Clueso → Captions). Many viewers watch on mute.
- Export at **1080p, 30 fps**.
- Add background music at **−25 dB** or lower, so it doesn't compete with the voice.
- The first 5 seconds should already show the app (the landing hero), not a black title card.
