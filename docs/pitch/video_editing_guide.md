# Agri-Vision final video: editing plan and full voiceover

For: the MHTECHIN submission video, built from **your 11-minute demo recording** and **AgriVision_Demo_Slides_v3.pptx**
(9 slides). It adds to `demo_video_guide.md` (how to record) and doesn't replace it.

**Target length: about 10 minutes.**
- Slides before the demo: 2:45.
- Demo: 6:15.
- Results and close: 1:15.

The demo stays the biggest block, and nothing you built gets dropped. Each part is shown once, clearly, without waiting time.

---

## Part 1 — The two questions first

### 1.1 Slides: record them, or just upload them?

You don't need to screen-record the slides. Turn the deck into a video file instead. It is sharper and quicker:

1. Open the `.pptx` in PowerPoint or Keynote. Google Slides can't export video: download it as `.pptx` first.
2. Remove slide transitions, or keep them short (0.3 s).
3. Export as a movie:
   - **PowerPoint (Mac):** File → Export → **MP4**, 1080p, "Seconds spent on each slide" = 20.
   - **Keynote:** File → Export To → **Movie**, 1080p, "Go to next slide after" = 20 s.
4. You get `slides.mp4`. In the editor, you stretch or trim each slide to match its voiceover (Part 3 gives the target
   length for each slide).

If your Clueso plan can import a PowerPoint/PDF directly and time each slide to the script, you can use that instead.
The result is the same.

### 1.2 Mixed audio: AI voice in most places, your real voice + Saathi in the Saathi parts

The simplest, safest method works the same in any tool:

**Use Clueso only to make the narrated pieces. Join everything in a free timeline editor (iMovie on Mac, or CapCut
desktop).** In the timeline, each clip keeps its own sound:

| Clip type | Sound on that clip |
|---|---|
| Slides | AI voice (from Clueso) |
| Narrated demo parts (dashboard, plan, schemes, sell, admin) | AI voice (from Clueso), original audio muted |
| **Saathi conversation parts** | **original recording audio** (you + Saathi), no AI voice |
| Short "lead-in" before each Saathi part | AI voice, 1 sentence, then it goes quiet |

Why this way: Clueso is built to put one voice over a whole recording. If you put the Saathi parts through Clueso, it
may replace or duck your real conversation. Keeping those clips out of Clueso means the real audio can't be lost.

**Rules for the Saathi clips:**
- Add **English subtitles** for every Hindi line, yours and Saathi's. Most judges may not understand Hindi, and this is
  the part where you prove the Hindi voice works. (Part 4 lists the lines.)
- Add a small top-left label on each one: **"Real, unedited audio · Hindi voice"**. Judges then know it isn't the AI narrator.
- Leave 0.5 s of silence between the AI lead-in and your real audio, so the voices don't overlap.
- If your recorded voice is quieter than the AI voice, raise the clip volume (iMovie: the volume slider on the clip;
  CapCut: Audio → Volume) until both sound about the same.

---

## Part 2 — How to cut 11 minutes of demo down to about 6:15 (without dropping features)

Most of the 11 minutes is waiting, typing, mouse travel and repeats, not features. Cut these, in this order:

1. **Waiting:** loading spinners, Saathi "thinking", search progress. Speed these up to **4×**, or cut them so only the first
   second and the result remain. Exception: let the **search progress steps** on Plan and Sell play at 2×; they show the AI
   working.
2. **Typing:** speed up to 3–4× (or show the first 2 letters, cut, then show the finished text).
3. **Mouse travel and scrolling:** speed up to 2×. Scroll pages faster than you'd read them.
4. **Repeats and mistakes:** keep only the best take of each step.
5. **Saathi speaking long answers:** keep the first sentence at normal speed, then cut to the next question. The answer text
   stays on screen, so viewers see it was complete. Add a 0.3 s cross-fade at each cut.

**Never speed up:** your voice and Saathi's voice (it sounds unnatural). Cut those instead.

### Demo cut list (targets)

The scene names match your recording plan in `demo_video_guide.md`. Each row gets a **step title card** or on-screen
label (see 2.1), so a first-time viewer always knows where they are.

| # | Step label on screen | Keep | Audio | Target |
|---|---|---|---|---|
| D1 | **1 · Farmer signs in** | Login page → tap demo farmer Ramesh | AI voice | 0:15 |
| D2 | **2 · Personal farm dashboard** | Dashboard settles, scroll tasks · prices · animals · weather | AI voice | 0:30 |
| D3 | **3 · Kisan Saathi: voice assistant** | AI lead-in → Namaste + language question → you say "हिंदी" → intro (first line) | lead-in AI, then **original** | 0:40 |
| D4 | **3 · Ask in Hindi: mandi price** | You ask the price → price card + first sentence of the answer | **original** | 0:30 |
| D5 | **3 · Topic change: weather** | You ask about rain → weather answer | **original** | 0:20 |
| D6 | **4 · Photo check inside the chat** | "मेरी गाय की जाँच करो" → leaf photo → mismatch → you reply → diagnosis → "क्या यह गंभीर है?" | lead-in AI, then **original** | 0:50 |
| D7 | **5 · Check a crop from a photo** | Upload leaf → quality check → diagnosis card (name, confidence, actions) | AI voice | 0:30 |
| D8 | **6 · Plan a crop (free-text search)** | Type query → progress steps → "How we got this" → top card | AI voice | 0:40 |
| D9 | **7 · Government schemes** | Hindi search → ranked result, eligibility badge, documents | AI voice | 0:25 |
| D10 | **8 · Sell at the best mandi** | Search → "How we got this" → best-place card + table | AI voice | 0:35 |
| D11 | **9 · Admin: overview & safety** | Admin login → Overview → Safety alerts | AI voice | 0:30 |
| D12 | **9 · Admin: Saathi analytics & AI metrics** | Analytics → AI metrics (headline tiles + before/after chart) | AI voice | 0:30 |
| D13 | **9 · Admin: live system check** | Farm activity → Run live check (all green) → System | AI voice | 0:20 |
| | | | **Demo total** | **≈ 6:15** |

If you recorded extras (Livestock page, My crops, History, Type mode): keep at most **10 s** each, inside the closest step,
narrated by one line, e.g. "Every check is saved in the farm history." If the total grows past 6:45, drop extras
before you shorten D3–D6.

### 2.1 Make it clear for a judge who has never seen the app

- **Step label** (lower-third, 3 seconds) at the start of every row above, e.g. `3 · Kisan Saathi: voice assistant`.
  Same font and position each time.
- **One zoom or highlight per step** on the thing that matters: the price card, the diagnosis card, "How we got this", the
  best-mandi card, the headline metrics. Clueso's auto-zoom does this on narrated clips; in iMovie/CapCut use "Ken Burns" /
  "Keyframe zoom" on 2–3 key moments only.
- **Narration explains *why* before *what*:** "The farmer wants to know where to sell…" then the click. The script in Part 3
  is written this way.
- **Subtitles everywhere:** burned-in captions for the AI voice too (Clueso → Captions). Many judges watch muted.
- **Hide the cursor's wandering:** speed it up (Part 2, step 3) rather than leaving it in.

---

## Part 3 — The full voiceover script (≈ 10 minutes)

Pace: a calm Indian-English voice at speed 1.0 is about 150 words per minute (2.5 words/second). Each block shows its
target length. Lines in *[brackets]* are optional: cut them if a block runs long.

### Section A — Slides 1–6 (≈ 2:45)

**Slide 1 — Title (0:20)**
> A farmer near Agra sees yellow spots on his wheat. The nearest expert is hours away, most advice is in English, and the
> mandi price changes every day. We are Sagnik Chandra and Shrusti Jain, and this is Agri-Vision: one AI assistant for the
> whole farming season, voice-first and built for Hindi-speaking farmers.

**Slide 2 — Why promising prototypes stall (0:25)**
> Most agri-tech ideas never leave the laptop. Going from a working prototype to millions of farmers' phones needs three
> things: deep technical expertise, reliable cloud infrastructure, and deployment and support. That is exactly the bridge
> MHTECHIN provides. We bring a working, measured prototype; MHTECHIN brings the path to market readiness.

**Slide 3 — Innovation breakdown, title (0:05)**
> Here is our innovation, in five pillars.

**Slide 4 — Five pillars (0:45)**
> The problem: crop and livestock diseases are caught too late, crop choices are poorly informed, and farmers are pushed into
> distress sales. Our users are small and marginal farmers who speak Hindi first, may not read easily and often have patchy
> internet, along with KVKs, FPOs and state agriculture departments. Today's apps each do one thing, mostly in English text,
> with no voice, and they guess when they are unsure. Agri-Vision is one voice assistant for the full season: it diagnoses
> crops and animals from a photo, plans crops, finds government schemes and the best mandi. Its unique value: Hindi voice
> first, on-device AI that keeps working offline, it says "I'm not sure" instead of guessing, and every metric is measured
> and reproducible.

**Slide 5 — Tech stack (0:40)**
> Under the hood, four layers. For vision, a Mixture-of-Experts model with fine-tuned crop and livestock experts, compressed
> to ONNX INT8 so it runs on ordinary CPUs, with a CLIP photo router and safety checks for photo quality and unknown images.
> For generative AI, Gemini 3.5 Flash-Lite with agentic retrieval over a vetted knowledge base, cited answers, and guardrails
> against prompt injection and unsafe doses, with a fine-tuned Qwen model as the offline fallback. Live data comes from the
> government's Agmarknet mandi prices and Open-Meteo weather, through a FastAPI backend. And it is stored and served with
> PostgreSQL on Neon, a Next.js web app, Docker, and end-to-end tests.

**Slide 6 — Live demo overview (0:25)**
> Now the live demo, in four parts: how a farmer gets in, the AI working in real time, the outputs it produces, and the admin
> dashboard. One platform, for crops and for livestock: a farmer simply speaks or sends a photo, and Agri-Vision handles the
> rest. Let's meet Ramesh, who farms three acres near Agra.

*(Optional slide fix: on slide 6, replace "SCENES 2–3 / 4–7 / 6–9 / 10" with "STEP 1 / 2 / 3 / 4". Judges don't know the
scene numbers.)*

### Section B — Demo (≈ 6:15)

**D1 — Farmer signs in (0:15)**
> A farmer can sign up with a phone number and PIN. For this demo, we tap a ready-made farmer account, Ramesh Kumar from
> Uttar Pradesh. No sign-up needed.

**D2 — Dashboard (0:30)**
> Instead of an empty screen, Ramesh sees what matters today: this week's tasks for his crops, today's mandi prices for the
> crops he grows, when his animals are due for vaccination, the weather, and schemes he may qualify for. All of it is
> personalised from his farm profile.

**D3 — Kisan Saathi lead-in (AI voice, then the original audio plays) (0:06 of voice)**
> This is Kisan Saathi, the voice assistant. Everything you hear next is the real, unedited conversation, in Hindi.

*(Original audio: Namaste → language question → "हिंदी" → intro. Subtitles on.)*

**D4 / D5 — no AI voice** (original audio: price question and answer, then the weather question and answer).
If you want one bridging line between D4 and D5 (put it over 1 s of silence, not over speech):
> He changes the topic, and Saathi follows.

**D6 — Photo check lead-in (0:08 of voice)**
> Now he asks Saathi to check his cow, but sends a photo of a leaf by mistake. Watch what happens.

*(Original audio: mismatch → his reply → diagnosis → "क्या यह गंभीर है?". Subtitles on.)*
After the clip ends, one AI line (0:06):
> Saathi caught the mismatch before diagnosing, understood a spoken reply instead of a button, and answered the follow-up
> about that exact result.

**D7 — Check a crop (0:30)**
> Farmers can also check a crop directly. The photo first goes through a quality check: if it is blurry or dark, the app asks
> for a better one instead of guessing. Then our fine-tuned Mixture-of-Experts model identifies the disease, here tomato late
> blight, with its confidence and clear next steps. *[Unknown crops are sent to the cloud expert, not guessed.]*

**D8 — Plan a crop (0:40)**
> Planning works like a search. Ramesh types the way he speaks: a low-water crop for two acres. Agri-Vision understands the
> season, water and land size, checks the seven-day forecast, scores fifteen crops on six factors, and compares today's live
> mandi prices with its estimates. "How we got this" shows every step, its data source and how long it took. Nothing is a
> black box.

**D9 — Government schemes (0:25)**
> Schemes too. A search in Hindi for cattle vaccination finds the right national programme, shows whether Ramesh is likely
> eligible and why, and lists the documents and where to apply.

**D10 — Sell at the best mandi (0:35)**
> When it is time to sell, he searches for prices for his crop and quantity. Agri-Vision fetches today's government price
> reports from Agmarknet, measures the road distance to each mandi, subtracts transport and market charges, and ranks the
> mandis by the money that actually reaches his hand, not just the highest price.

**D11 — Admin: overview and safety (0:30)**
> Agri-Vision also serves the people who support farmers. In the admin portal, an agriculture officer sees checks by region
> and disease trends. Every unsafe request Saathi blocked, like a question about a banned pesticide, lands here for review.

**D12 — Admin: analytics and AI metrics (0:30)**
> They can see what farmers are asking and how each answer was produced, and the AI usage against its free-tier budget. The
> AI metrics page shows our measured results: 94.5% crop-disease accuracy, 100% of harmful requests stopped, and how much
> each change improved the system.

**D13 — Admin: live system check (0:20)**
> And one click runs a live check of every data source: government mandi prices, weather, Gemini and the cloud database.
> All green.

### Section C — Slides 7–9 (≈ 1:15)

**Slide 7 — Accuracy and speed (0:25)**
> Every number here is measured. Crop-disease accuracy rose from 77.3 to 94.5 percent, and livestock from 83.6 to 89.5. The
> compressed model runs in 1.3 milliseconds on a CPU, thirteen times faster and three times smaller. And lumpy-skin cases
> wrongly labelled healthy dropped from 34 to 6.

**Slide 8 — Safety and trust (0:20)**
> For trust: 100% of harmful requests blocked, with zero false alarms on genuine farm questions. Every Gemini answer cites its
> sources, unknown photos are escalated instead of guessed, and Saathi now says "I don't know" when it doesn't.

**Slide 9 — Impact and next steps (0:30)**
> Agri-Vision means earlier disease detection, smarter crop choices and fairer prices, in the farmer's own language. It is
> free for farmers and funded by partners like FPOs, KVKs, state departments, input companies and insurers. With MHTECHIN,
> our roadmap is a pilot with one FPO, more Indian languages, an offline Android app, and a state-wide rollout. Agri-Vision:
> one assistant for the whole farming season. Thank you.

*(Optional: say the last "Thank you" lines yourselves, as a team, in your own voices. It helps the "Team collaboration"
score.)*

**Total:** about 2:45 + 6:15 + 1:15 = **10:15**.

---

## Part 4 — English subtitles for the Saathi clips

Use these if your conversation followed the recording plan. Change them to match what was actually said. Show each
subtitle for as long as the person is speaking.

| Hindi (spoken) | English subtitle |
|---|---|
| नमस्ते … मैं किसान साथी हूँ। आप हिंदी में बात करेंगे या अंग्रेज़ी में? | Namaste… I'm Kisan Saathi. Would you like to talk in Hindi or English? |
| हिंदी | Hindi |
| ठीक है, हिंदी में बात करते हैं। मैं मंडी भाव और मौसम बता सकता हूँ… | Great, let's talk in Hindi. I can tell you mandi prices and the weather… |
| गेहूं का भाव क्या है? | What is the price of wheat? |
| गेहूं के भाव … मंडियों में ₹… प्रति क्विंटल … | Wheat prices: ₹… per quintal across … mandis. Best mandi after transport: … |
| इस हफ्ते बारिश होगी? | Will it rain this week? |
| मेरी गाय की जाँच करो | Please check my cow. |
| रुकिए — आप पशु की जाँच करना चाहते थे, लेकिन यह फोटो फसल / पत्ती की लगती है… | Wait, you wanted to check your animal, but this photo looks like a crop leaf… |
| फसल की जांच करो | Check it as a crop. |
| यह … Tomato Late blight है (…% भरोसा) | This is likely tomato late blight (…% confidence). |
| क्या यह गंभीर है? | Is it serious? |

Tip: in CapCut, "Auto captions" can transcribe the Hindi; then replace each line's text with the English version above.

---

## Part 5 — Step by step: building the final video

**A. In Clueso: make the narrated pieces (about 30 min)**
1. Split your demo recording into clips at the cut-list boundaries (D1…D13). Do it in Clueso, or first in iMovie/CapCut.
   Export the narrated parts as separate files.
2. New Clueso project for **narrated demo parts** (D1, D2, D7–D13). Import those clips in order.
3. Replace the auto-script with the Part 3 blocks, one per clip. Pick the voice, speed 1.0. Turn on auto-zoom and captions.
   Export 1080p → `demo_narrated.mp4` (or one file per clip).
4. Second Clueso project for **slides**: import `slides.mp4` (or the deck), paste Sections A and C, and export
   `slides_A.mp4` (slides 1–6) and `slides_C.mp4` (slides 7–9).
5. Make the 3 short **lead-in lines** (D3, D6, and the D6 after-line). Generate them in Clueso over a few seconds of
   the matching clip, so they come out as short video clips with voice.

**B. In iMovie or CapCut: join everything (about 25 min)**
1. Timeline order:
   - `slides_A`;
   - D1, D2 (narrated);
   - D3 lead-in;
   - D3–D5 Saathi (original audio);
   - D6 lead-in;
   - D6 Saathi (original audio);
   - D6 after-line;
   - D7–D13 (narrated);
   - `slides_C`.
2. On the Saathi clips: keep the audio, add the "Real, unedited audio · Hindi voice" label, add the English subtitles.
3. Make sure the original audio is muted on the narrated clips (Clueso usually handles this).
4. Add the step labels (Part 2.1) wherever Clueso didn't add them.
5. Add background music under the AI-voice parts only, at −25 dB or lower. Turn it **off** under the Saathi clips.
6. Cross-fade 0.3 s between clips. Before the first demo clip, a 1 s fade from slide 6.
7. Export **1080p, 30 fps, MP4**.

**C. Final check (5 min)**
- Watch it once at normal speed with sound, and once on mute (do the subtitles tell the story?).
- Every number spoken also appears on the slides or in `eval/results/metrics_summary.md`.
- No phone numbers, emails, API keys or the `.env` file are visible anywhere.
- The total is about 10 minutes. If it is much longer, trim waiting time first, never the Saathi conversation.
