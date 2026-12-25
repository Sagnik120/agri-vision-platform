# Agri-Vision: voiceover script

Calm Indian-English AI voice, speed 1.0 (about 2.5 words per second). Each block shows a target length. Start each block
when its screen appears. Lines in *[brackets]* are optional: cut them if a block runs long.

---

## Section A — Opening slides (slides 1–6, ≈ 2:45)

**Slide 1 — Title (0:20)**
> A farmer near Agra sees yellow spots on his wheat. The nearest expert is hours away, most advice is in English, and the
> mandi price changes every day. We are Sagnik Chandra and Shrusti Jain, and this is Agri-Vision: one AI assistant for the
> whole farming season, voice-first and built for Hindi-speaking farmers.

**Slide 2 — Why promising prototypes stall (0:25)**
> Most agri-tech ideas never leave the laptop. Going from a working prototype to millions of farmers' phones needs three
> things: deep technical expertise, reliable cloud infrastructure, and deployment and support. That is exactly the bridge
> MHTECHIN provides. We bring a working, measured prototype; MHTECHIN brings the path to market readiness.

**Slide 3 — Innovation breakdown (0:05)**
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
> Now the live demo, in four steps: how a farmer gets in, the AI working in real time, the outputs it produces, and the
> admin dashboard. One platform for crops and for livestock: a farmer simply speaks or sends a photo, and Agri-Vision
> handles the rest.

---

## Section B — Demo video (≈ 6:30 of voice, plus your Kisan Saathi clip)

**B1 — Landing page (0:25)**
> This is Agri-Vision's home page. It explains, in Hindi or English, how the app helps through the whole season: plan
> what to sow, grow and protect crops and animals, and sell at the right mandi. It also shows our measured results, so
> anyone can see the app is tested, not just promised.

**B2 — Login (0:15)**
> A farmer signs in with a phone number and a PIN. For this demo, we tap a ready-made farmer account: Ramesh Kumar,
> who farms three acres near Agra in Uttar Pradesh. No sign-up needed.

**B3 — Dashboard (0:30)**
> Instead of an empty screen, Ramesh sees what matters today: this week's tasks for his crops, today's mandi prices for the
> crops he grows, when his animals are due for vaccination, the weather, and schemes he may qualify for. Everything is
> personalised from his farm profile.

**B4 — Lead-in to Kisan Saathi (0:12)**
> At the heart of Agri-Vision is Kisan Saathi, a voice assistant that farmers can simply talk to. Everything you hear next
> is the real, unedited conversation, in Hindi.

> *(Your Kisan Saathi clip with its original audio goes here. No voiceover over it.)*

**B5 — Opening the full report (0:20)**
> Every photo check is saved as a full report. With one tap from the chat, Ramesh opens it and sees the condition, how
> confident the model is, the other possibilities it considered, and clear next steps, in his own language.

**B6 — Check a crop (0:25)**
> Farmers can also check a crop directly from the menu. The photo first goes through a quality check: if it is blurry or
> too dark, the app asks for a better one instead of guessing. Then our fine-tuned Mixture-of-Experts model finds the
> disease and explains what to do.

**B7 — Check an animal: lumpy skin disease (0:30)**
> The same works for animals. Ramesh uploads a photo of his cow. The livestock expert identifies lumpy skin disease. Because
> this disease is notifiable and spreads fast, the app tells him to isolate the animal, call the veterinary helpline 1962,
> and report it, and it also alerts the agriculture officer's dashboard for his region.

**B8 — Plan a crop, then sow mustard (0:35)**
> Before the season, Ramesh plans what to grow. Agri-Vision checks the season, his water and land, and the weather
> forecast, scores fifteen crops on six factors, and compares today's mandi prices with its estimates. It shows the
> expected income and the risks for each crop. He chooses mustard and marks it as sown.

**B9 — My crops: season tracking (0:30)**
> Once a crop is sown, Agri-Vision becomes his season planner. My crops shows mustard with a week-by-week plan, from
> watering and fertiliser to pest checks and harvest, with this week's tasks highlighted. He ticks tasks off as he goes,
> so nothing is missed.

**B10 — Government schemes (0:25)**
> Next, government schemes. Ramesh can search in plain Hindi or English. Agri-Vision ranks the matching schemes, shows
> whether he is likely eligible and why, and lists the documents he needs and where to apply.

**B11 — Sell at mandi (0:30)**
> When it is time to sell, he enters his crop and quantity. Agri-Vision fetches today's government price reports from
> Agmarknet, measures the road distance to each mandi, subtracts transport and market charges, and ranks the mandis by the
> money that actually reaches his hand, not just the highest price.

**B12 — Alerts (0:15)**
> Alerts brings warnings for his area in one place: pest and disease outbreaks, weather risks, and notices from the
> agriculture department, in his language.

**B13 — Farm history (0:15)**
> Farm history keeps every crop and animal check, with its photo and result, so Ramesh, or an expert he visits, can see
> what happened and when.

**B14 — Settings (0:15)**
> In Settings, he keeps his farm profile up to date: his district, land, water source, crops and animals, and his preferred
> language. Every recommendation adapts to it.

**B15 — Log out (0:05)**
> That is the farmer's side. Now, the people who support farmers.

**B16 — Admin portal (follow the menu, ≈ 1:45 in total)**

*Overview (0:15)*
> The admin portal is for agriculture officers and partners. The overview shows how many checks farmers ran, in which
> regions, and which diseases are rising.

*All checks (0:12)*
> All checks lists every diagnosis with its photo, result and confidence, so experts can review the AI's work.

*Farmers (0:10)*
> Farmers shows each registered farm, its location, crops and animals.

*Alerts (0:12)*
> From Alerts, an officer can send a warning to every farmer in a region, in English and Hindi, in seconds.

*Farm activity (0:15)*
> Farm activity shows what farmers are planning, sowing and selling, and a one-click live check of every data source:
> mandi prices, weather, Gemini and the database.

*Safety alerts (0:12)*
> Safety alerts lists every unsafe request Kisan Saathi blocked, and notifiable animal diseases like lumpy skin, for human
> review.

*Saathi analytics (0:12)*
> Saathi analytics shows what farmers ask most, how each answer was produced, and the AI usage against its budget.

*AI metrics (0:15)*
> AI metrics shows our measured results: 94.5 percent crop-disease accuracy, 100 percent of harmful requests stopped, and
> how much each improvement moved the numbers.

*System (0:10)*
> And System confirms that every model is loaded and the cloud database is connected.

**B17 — Back to the landing page (0:06)**
> Agri-Vision: one assistant, from sowing to selling.

---

## Section C — Closing slides (slides 7–9, ≈ 1:15)

**Slide 7 — Accuracy and speed (0:25)**
> Every number here is measured. Crop-disease accuracy rose from 77.3 to 94.5 percent, and livestock from 83.6 to 89.5. The
> compressed model runs in 1.3 milliseconds on a CPU, thirteen times faster and three times smaller. And lumpy-skin cases
> wrongly labelled healthy dropped from 34 to 6.

**Slide 8 — Safety and trust (0:20)**
> For trust: 100 percent of harmful requests blocked, with zero false alarms on genuine farm questions. Every Gemini answer
> cites its sources, unknown photos are escalated instead of guessed, and Saathi says "I don't know" when it doesn't.

**Slide 9 — Impact and next steps (0:30)**
> Agri-Vision means earlier disease detection, smarter crop choices and fairer prices, in the farmer's own language. It is
> free for farmers and funded by partners like FPOs, KVKs, state departments, input companies and insurers. With MHTECHIN,
> our roadmap is a pilot with one FPO, more Indian languages, an offline Android app, and a state-wide rollout. Agri-Vision:
> one assistant for the whole farming season. Thank you.
