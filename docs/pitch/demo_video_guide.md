# Agri-Vision demo video: shot list and voiceover script (for Clueso)

This file replaces nothing. `docs/pitch/video.md` (the earlier challenge-specific plan with slides) stays as it is.
This guide is for a **screen-recorded product demo** with an **AI voiceover added in Clueso**.

**Target length:** about 5 minutes. There are 11 scenes, and each one is short enough to re-record on its own.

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
