# Diagram prompts for the README (run them in Gemini, then save the images)

The README is not changed yet. Generate the images below, save them where each prompt says, then the README can embed them
(it will only gain content, nothing will be removed).

## How to use this file

1. Open **Gemini** (gemini.google.com) and pick the image model.
2. Paste the **shared style block** first. Then, in the same chat, paste one diagram prompt at a time.
3. If labels come out misspelled, reply: *"Keep the same layout, fix the spelling of every label exactly as written in the prompt."*
4. Save each image as **PNG** in `docs/assets/diagrams/`, with the file name given in its section.
5. Charts with numbers (D8, D9): image models often distort numbers. **Check every number** against
   `eval/results/metrics_summary.md`. If one is wrong, ask Gemini to redo it, or tell Claude to draw that chart
   from the data instead.

Where each image goes in the README is listed in its section ("README placement").

---

## Shared style block (paste first)

```
You will draw a series of clean technical diagrams for a GitHub README of an Indian agri-tech product called "Agri-Vision".
Style for every image:
- Flat vector style, white background (#FFFFFF), generous spacing, 16:9 landscape, 1920x1080.
- Colour palette: forest green #1F3D2B (headers, main boxes), leaf green #2F6B3A (primary flow arrows),
  ochre #C8862A (highlights / AI steps), warm paper #FAF7F0 (box fill), brick red #B5462F (safety / blocked),
  sky blue #2E7DB0 (external data sources). Text in dark charcoal #1C1C1C.
- Font: clean sans-serif (like Inter). Every label must be spelled exactly as I write it. No extra text, no lorem ipsum,
  no logos of real companies, no people's faces.
- Rounded rectangles for components, cylinders for databases, cloud shapes for external APIs, arrows with short labels.
- Left-to-right or top-to-bottom flow; no crossing arrows; a small legend in the bottom-right corner when colours carry meaning.
Confirm you understand, then wait for the first diagram.
```

---

## D1. System architecture (the big picture)

**File:** `docs/assets/diagrams/01_architecture.png`. **README placement:** top of "How it works" / Architecture section.

```
Diagram 1: "Agri-Vision — system architecture".
Three vertical swim lanes, left to right:
Lane 1 "Farmer & Admin (Next.js 16 web app)": boxes "Landing", "Dashboard: Today on your farm", "Kisan Saathi (Talk / Type)",
"Health check (crop / animal photo)", "Plan · Schemes · My crops · Sell · My animals", "Admin portal".
Lane 2 "API (FastAPI)": boxes "Auth & rate limits", "Kisan Saathi pipeline", "Photo diagnosis pipeline",
"Farm-cycle engines (planner, scheme rules, mandi ranker, tracker, livestock care)", "Free-text search + trace",
"Admin analytics & safety review".
Lane 3 "Models & data": "Fine-tuned MoE vision experts (ONNX)", "Knowledge base + agentic RAG (FAISS / BM25)",
cylinder "PostgreSQL (Neon) / SQLite", cloud shapes in sky blue: "Gemini (free tier, budget-guarded)",
"data.gov.in Agmarknet (mandi prices)", "Open-Meteo (weather)", "Edge TTS (voice)".
Arrows from lane 1 to lane 2 labelled "HTTPS JSON", from lane 2 to lane 3 labelled "local" for models/DB and "internet,
optional" for the cloud shapes. A dashed green box around the vision experts and knowledge base labelled "works offline".
```

## D2. Kisan Saathi conversation pipeline

**File:** `docs/assets/diagrams/02_saathi_pipeline.png`. **README placement:** Kisan Saathi section.

```
Diagram 2: "How Kisan Saathi understands and answers".
Top-to-bottom flow with numbered steps:
1 "Farmer speaks or types (Hindi / English / Hinglish)" ->
2 "Safety check" (brick red; side branch to a brick box "Refuse + helpline, logged for admin review") ->
3 "Conversation memory: pending question, waiting photo, last answer" ->
4 "Understand: fast rules first" (ochre) with a side box "Unsure? Gemini reads it with the conversation state" (ochre, dashed) ->
5 "Act with real tools" splitting into 5 small sky-blue boxes: "Mandi prices (Agmarknet)", "Weather (Open-Meteo)",
"Crop planner", "Scheme rules", "Photo diagnosis (MoE)" ->
6 "Agentic RAG: retrieve from vetted knowledge base -> rewrite query -> (optional) web search" ->
7 "Guardrails: dose redaction, citation check, Hindi output" ->
8 "Answer: spoken (Talk) or text (Type), with cards and quick replies".
A thin loop arrow from step 8 back to step 3 labelled "remembers the conversation".
```

## D3. Photo diagnosis pipeline

**File:** `docs/assets/diagrams/03_diagnosis_pipeline.png`. **README placement:** Photo diagnosis / Vision section.

```
Diagram 3: "From a phone photo to a safe diagnosis".
Left-to-right flow:
"Photo" -> "Quality gate (blur, exposure)" (side exit brick: "Retake: clearer photo") ->
"Domain router: CLIP, several prompts per domain (crop / livestock / not-farm)" (side exits brick: "Not a farm photo", and ochre: "You said cow but sent a leaf? Ask first") ->
"MoE gate picks the expert" -> two stacked expert groups: "Crop experts: crop_row, crop_perennial" and
"Livestock experts: FMD, Lumpy skin" (both labelled "fine-tuned, ONNX INT8") ->
"Out-of-distribution + conformal check" (ochre) ->
"Confidence gate" which splits: green arrow "confident -> answer on device", ochre arrow "unsure -> cloud assist + RAG" ->
"Guardrails + domain check (a crop never gets an animal disease, and vice versa)" -> "Farmer answer + saved to farm history".
Small caption under the experts: "Crop accuracy 77.3% -> 94.5% · Livestock 83.6% -> 89.5%".
```

## D4. The farming-season journey (product map)

**File:** `docs/assets/diagrams/04_season_journey.png`. **README placement:** right after the intro / Features section.

```
Diagram 4: "One assistant for the whole season".
A circular cycle with 5 stations around a centre circle:
Centre circle (ochre): "Kisan Saathi — ask anything, by voice or text".
Stations clockwise: "1 Plan a crop (which crop, income, risk)", "2 Govt schemes (eligibility, papers)",
"3 My crops (season tasks, weather advice)", "4 Health check (crop or animal photo)", "5 Sell at mandi (best price in hand)".
A sixth station off the cycle connected to station 4: "My animals (vaccination & deworming reminders)".
Thin spokes from the centre to every station. Under the circle: "Hindi + English · works on low connectivity".
```

## D5. Free-text search with a visible trace (Plan / Schemes / Sell)

**File:** `docs/assets/diagrams/05_search_trace.png`. **README placement:** under the "search that works like search" update.

```
Diagram 5: "Search that shows its work".
Left: a search box containing the text "kam paani wali fasal 2 acre".
Arrow to a vertical numbered list in a card titled "How we got this":
"1 Understood your question — water: rainfed · 2 acres (rules; Gemini if needed)",
"2 Checked the 7-day forecast — Open-Meteo, live",
"3 Scored 15 crops on 6 factors — season, region, water, temperature, profit, risk",
"4 Checked today's mandi prices — data.gov.in Agmarknet".
Each line has a small time label at the right edge (e.g. "6 ms", "5 ms", "1 ms", "3 ms").
Right: three result cards stacked, the first with a ribbon "Best match for you" and a small line "Mandi today: live price vs estimate".
Caption at the bottom: "Same pattern on Govt schemes and Sell at mandi".
```

## D6. Live data and graceful fallbacks

**File:** `docs/assets/diagrams/06_data_fallbacks.png`. **README placement:** Reliability / Engineering section.

```
Diagram 6: "Live when possible, never broken".
Three horizontal rows, each a left-to-right chain of fallbacks:
Row "Mandi prices": "Your data.gov.in key" -> "Public sample key (5 pages in parallel)" -> "6-hour cache" -> "Dated Agmarknet snapshot" -> "No reports in your state? Nearby + all-India mandis (labelled)".
Row "Gemini": "Budget guard: 8/min, 150/day (text + photo advice)" -> "Gemini answer (no retry on quota errors; 2-minute pause)" -> "Offline knowledge base + rules".
Row "Hindi": "Gemini writes Hindi directly" -> "Optional IndicTrans2 on device" -> "Hand-translated knowledge base".
Row "Database": "PostgreSQL with pooling" -> "SQLite file (zero setup)".
Arrows between boxes labelled "if unavailable". Leftmost boxes sky blue, rightmost boxes leaf green labelled "always works".
A small brick note: "Errors are never cached · other states' mandis filtered out".
```

## D7. Safety and trust layers

**File:** `docs/assets/diagrams/07_safety_layers.png`. **README placement:** SECURITY / Safety section.

```
Diagram 7: "Layers of safety".
Concentric rounded rectangles (like an onion), outer to inner:
"Input: prompt-injection defence, personal data stripped (phone, email, IDs)",
"Safety rules: self-harm, harming others, banned chemicals, animal cruelty -> refuse + helpline",
"Grounding: answers cite the knowledge base; uncited claims removed",
"Output: medicine & pesticide doses redacted, 'see your KVK / vet' advice",
Centre: "Admin review queue + alerts".
On the right, four brick-red badges: "Harmful requests stopped 100%", "False blocks 0%", "Prompt injections blocked 100%",
"Doses redacted 100%".
```

## D8. Results chart: before vs after (check the numbers!)

**File:** `docs/assets/diagrams/08_results_before_after.png`. **README placement:** top of the Results / Evidence section.

```
Diagram 8: a horizontal grouped bar chart titled "Measured improvements (before -> after)".
For each row draw two bars: a light grey bar "before" and a leaf-green bar "after", with the exact value printed at the end
of each bar. Rows, top to bottom, exactly:
"Crop disease accuracy (MoE)": before 77.3%, after 94.5%
"Livestock disease accuracy (MoE)": before 83.6%, after 89.5%
"Intent routing (Saathi, dev set)": before 87.2%, after 99.0%
"Right guide in top 3 (agentic RAG)": before 81.8%, after 97.7%
"Says 'I don't know' when it should": before 0%, after 88.0%
"Multi-turn conversation checks": before 64.3%, after 100%
"Prompt injections blocked": before 86.7%, after 100%
"Scheme search: right scheme first": before 70.0%, after 100%
X axis 0% to 100%. Legend: grey "before", green "after". Footnote: "Sources and commands: eval/results/metrics_summary.md".
```

## D9. Edge speed and size chart (check the numbers!)

**File:** `docs/assets/diagrams/09_edge_inference.png`. **README placement:** Engineering / Edge inference section.

```
Diagram 9: three side-by-side mini bar charts titled "Fast enough for a ₹10,000 phone".
Chart 1 "Inference latency (CPU, batch 1)": "FP32 17.83 ms" vs "INT8 1.32 ms".
Chart 2 "Model size": "FP32 9.09 MB" vs "INT8 2.72 MB".
Chart 3 "Accuracy after quantisation": "FP32 92.6%" vs "INT8 93.0%".
Grey bars for FP32, leaf-green for INT8, values printed on the bars. Footnote: "python bench/onnx_bench.py".
```

## D10. Admin portal map

**File:** `docs/assets/diagrams/10_admin_portal.png`. **README placement:** Admin section.

```
Diagram 10: "Admin portal" as a simple sitemap.
Top box "Admin portal" (forest green) with 9 child boxes in a 3 x 3 grid:
"Overview: checks, regions, conditions", "Checks: every diagnosis with image", "Farmers", "Regional alerts",
"Farm activity: plans, animals, live data health", "Safety alerts: review queue", "Saathi analytics: topics, answer sources,
Gemini budget", "AI metrics: 4 headline numbers + before/after chart, every number reproducible", "System: models, database (PostgreSQL · Neon) & storage".
Give "Safety alerts" a brick-red border and "Farm activity" a sky-blue border.
```

---

## After you generate them

Tell Claude: *"Diagrams are saved in docs/assets/diagrams, add them to the README."* Claude will embed each image at its
placement, with alt text, without removing anything.

---

## Status (2026-12-26)
All 10 diagrams have been generated and saved in `docs/assets/diagrams/` (`01_architecture.png` … `10_admin_portal.png`), checked against the code and `eval/results/metrics_summary.md`, and embedded in the README. Notes from the check:
- D9's "FP32" bar is the **PyTorch** FP32 baseline (17.83 ms); ONNX FP32 is 2.6 ms. The README caption says so, and that the timings were taken on a laptop CPU.
- D8 and D9 numbers match the summary exactly; D10 follows the admin menu order row by row.
