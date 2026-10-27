# 🌾 Unified AI Agri-Vision Platform

<div align="center">
  <img src="https://img.shields.io/badge/SIH-2026-blue?style=for-the-badge" alt="SIH 2026" />
  <img src="https://img.shields.io/badge/Python-3.14-green?style=for-the-badge&logo=python" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch-Edge_AI-EE4C2C?style=for-the-badge&logo=pytorch" alt="PyTorch" />
  <img src="https://img.shields.io/badge/Next.js-Web_App-000000?style=for-the-badge&logo=nextdotjs" alt="Next.js" />
  <img src="https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Gemini-Pro_Vision-8E75B2?style=for-the-badge&logo=google" alt="Gemini" />
</div>

<br>

**A multimodal, offline-first agricultural assistant providing specialist-grade crop disease identification and livestock health monitoring for rural farmers.**

---

## 🎯 Problem Statement
In rural agricultural regions, farmers face a critical fragmentation problem. They lack easy, unified access to both veterinary specialists for their livestock and agronomists for their crops. Existing digital solutions are highly fragmented (requiring separate apps for different domains), depend heavily on high-speed internet, and are often built entirely in English—alienating marginal farmers with lower literacy levels.

## 🔬 Analysis & Approach
We analyzed the target demographic (rural small-holding farmers) and identified three critical barriers to adoption:
1. **Connectivity:** Network conditions are poor; a cloud-only app will fail when needed most.
2. **Literacy & Language:** Text-heavy English interfaces exclude the majority of our users.
3. **App Fatigue:** Farmers will not download and manage multiple different apps for different farm problems.

## 💡 Proposed Solution
We built a **Single Unified Application** that solves all three problems:
- **One Farm, One App:** A unified interface for both Crop and Livestock health. After an image quality check, a domain router detects whether the photo shows a crop or an animal, and a learned Mixture-of-Experts (MoE) gate sends it to fine-tuned specialists (two per domain: row crops / perennial crops; lumpy skin disease / foot-and-mouth disease).
- **Offline-First:** The platform relies on lightweight fine-tuned MobileNetV3 experts (ONNX) running directly on the edge device. If the AI is highly confident, it provides an instant offline diagnosis without ever needing internet access.
- **Bilingual & Simple:** The entire UI is fully translated (English / Hindi) with a photo-first flow. The farmer's typed symptom description is fused with the visual evidence (and simulated livestock sensor readings) to make a more accurate diagnosis.
- **Kisan Mitra voice assistant:** The farmer's home screen greets them by name, reads today's weather and any disease alerts nearby, asks "Hindi or English?", then guides the whole check by voice. It asks for crop or livestock, a photo, livestock sensor readings and symptoms, runs the diagnosis, and speaks the result. It also answers follow-up questions. Free speech stack: browser speech recognition plus Edge neural voices (`hi-IN-SwaraNeural`), with typing and tap fallbacks and a one-tap classic view. It is online-only by design. See [docs/voice_assistant.md](docs/voice_assistant.md).
- **Regional disease alerts:** Outbreaks reported by nearby farms (anonymous), notices published by the agriculture office from the admin portal, and seasonal watchlists. Each one comes with precautions from the verified offline knowledge base.
- **Cloud Escalation (RAG + fine-tuned Qwen, Gemini fallback):** If the edge models are uncertain, the case is safety-critical, or the evidence conflicts, the system escalates to the cloud. Retrieval-Augmented Generation (RAG) fetches citation-tagged documents from a verified agricultural knowledge base; a LoRA-fine-tuned Qwen2.5 model writes the structured advisory using that knowledge plus the farm's own history, region, season and weather. Google Gemini is the fallback if the Qwen service is unavailable. Every advisory is checked by a validator (schema, no drug dosages, citations must exist).

---

## 🏗️ Proposed Architecture

![Architecture Diagram](architecture_diagram.png)

*Our 3-Zone Architecture ensures rapid response times while maintaining fallback capabilities for complex anomalies.*

1. **Zone 1 (Edge AI):** Image quality check, crop/livestock domain router, learned MoE gate with fine-tuned MobileNetV3 experts, multimodal fusion (text and sensor evidence), the confidence and safety gate, and the offline advisory with season/region guidance. Runs entirely on the local device.
2. **Zone 2 (Cloud Assist):** Triggered when Zone 1 is not confident enough (below 75%), the case is safety-critical, or evidence conflicts. Personal data is stripped, then RAG, the fine-tuned Qwen advisor (Gemini as fallback) and a citation validator produce the advisory.
3. **Zone 3 (Private Farm Memory):** A local SQLite database that acts as a continuous health record. Past cases are passed to the cloud advisor as citable history so advice reflects trends season-over-season. Records stay private to each farm.

---

## 🚀 Technologies & Libraries Used
- **Web app:** [Next.js 16](https://nextjs.org/) + React 19 + Tailwind (`frontend/`). It's bilingual English/Hindi, with Devanagari fonts and digits, and covers farmer and admin portals.
- **API:** [FastAPI](https://fastapi.tiangolo.com/) (`src/api/`), which streams live pipeline progress (NDJSON).
- **Computer Vision:** [PyTorch](https://pytorch.org/) & [Hugging Face Transformers](https://huggingface.co/) (fine-tuned MobileNetV3 experts, ONNX)
- **Cloud LLM & RAG:** fine-tuned Qwen2.5 (Ollama) / [Google Gemini](https://deepmind.google/technologies/gemini/) fallback, FAISS + `sentence-transformers` (lexical fallback)
- **Hindi:** IndicTrans2 (AI4Bharat) for advice translation, [edge-tts](https://github.com/rany2/edge-tts) neural voices, and the browser Web Speech API for speech input
- **Weather:** [Open-Meteo](https://open-meteo.com/) (free, no key)
- **Database:** Local SQLite (zero-configuration edge storage)

> The legacy Streamlit shell (`src/app/streamlit_app.py`) is kept for reference only. The Next.js app is the product UI.

---

## 📂 Project Structure

```text
agri-vision-platform/
├── frontend/                    # Next.js web app (farmer + admin portals)
│   └── src/
│       ├── app/                 # Routes: /dashboard /diagnose /alerts /history /settings /admin/*
│       ├── features/voice/      # Kisan Mitra voice assistant (speech.ts, voice-assistant.tsx)
│       ├── features/alerts/     # Regional alerts page + dashboard panel
│       ├── features/…           # dashboard, diagnosis, history, admin, auth
│       └── core/                # API client, types, i18n (en.ts / hi.ts / content-hi.ts)
├── src/
│   ├── api/                     # FastAPI: auth, farm, diagnoses, assistant (voice/alerts), admin
│   │   ├── voice.py             # edge-tts speech + follow-up Q&A (KB / Gemini)
│   │   ├── alerts.py            # outbreak clustering, admin broadcasts, seasonal watch
│   │   └── translation.py       # IndicTrans2 English -> Hindi
│   ├── zone1_edge/              # 🟢 OFFLINE: quality check, router, MoE experts, fusion, gate
│   ├── zone2_cloud/             # ☁️ CLOUD: RAG, Qwen / Gemini advisory, validator, weather
│   └── zone3_memory/            # 📖 SQLite farm memory (schema.sql incl. region_alerts)
├── tests/                       # pytest (zone1, zone2, zone3, api)
├── docs/                        # Architecture, voice assistant, deployment, audits
├── demo.sh                      # One-command public demo (Ollama + API + web + Cloudflare tunnels)
└── instructions/contract.md     # Frozen JSON data contract between zones
```

---

## ⚙️ Setup & Run

### 1. Backend (Python 3.11+)
```bash
git clone https://github.com/Sagnik120/agri-vision-platform.git
cd agri-vision-platform
bash setup/setup_venv.sh          # or: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
source .venv/bin/activate
cp .env.example .env              # GEMINI_ENABLED=false keeps everything free (mock cloud advisor)

# Optional: real vision models (otherwise AGRIVISION_EXPERT_MODE=mock works for demos)
python setup/download_crop_model.py
python setup/download_livestock_model.py

uvicorn src.api.main:app --reload --port 8000     # API docs: http://localhost:8000/docs
```

### 2. Web app (Node 20+, pnpm)
```bash
cd frontend
pnpm install
pnpm dev                                          # http://localhost:3000
```
The web app finds the API on port 8000 of the same host. Set `NEXT_PUBLIC_API_URL` to override it.

### 3. Public demo (one command)
```bash
./demo.sh        # Ollama (Qwen) + API + web, shared over two Cloudflare quick tunnels (HTTPS, so the mic works)
```

### 4. What to try
1. Sign up as a farmer (the demo OTP shows on screen) and set your **state** in Settings.
2. On the **Dashboard**, tap **Start talking**. Kisan Mitra greets you, reads the weather and alerts, asks for a language, and walks you through a check. Answer by voice, by tapping, or by typing.
3. Tap **Use without assistant** to switch to the classic dashboard. The **New check** page still works fully offline.
4. Open **Alerts**. As **admin** (`/admin`, default `admin` / `agrivision-admin`), publish a region alert under **Alerts**, and it appears for farmers in that state.

### 5. Tests
```bash
pytest tests/api -q          # voice assistant + alerts (no network, no LLM cost)
pytest -q                    # full suite (some zone1 tests need the vision models / OpenCV)
cd frontend && pnpm lint && pnpm build
```

---

## 🌟 Key Impact
By bringing specialist-grade diagnostics directly to low-end smartphones without requiring internet access or English fluency, this platform fundamentally democratizes agricultural extension services. It reduces livestock mortality, limits crop yield loss, and empowers marginal farmers to build a continuous, private health record of their entire farm.
