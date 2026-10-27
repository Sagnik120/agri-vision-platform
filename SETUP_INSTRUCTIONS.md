# Setup and Verification Instructions

### 1. Setup Instructions
First, ensure you are in the project root (`d:\Projects\SIH_Agri_Vision\agri-vision-platform`).

**Step A: Update Pip and Create a Virtual Environment**
Run the following commands in PowerShell to create an isolated environment, ensuring a clean installation without affecting your global Python setup:

```powershell
# Upgrade your global pip first (optional but recommended)
python -m pip install --upgrade pip

# Create a virtual environment named 'venv'
python -m venv venv

# Activate the virtual environment
.\venv\Scripts\Activate.ps1

# Upgrade pip inside the virtual environment
python -m pip install --upgrade pip
```

**Step B: Install the Dependencies**
With the virtual environment activated (you should see `(venv)` in your prompt), run the following command to install everything at once:

```powershell
# Install all required dependencies directly from requirements.txt
pip install -r requirements.txt
```
*(Note: If you run into any issues installing FAISS on Windows, you can optionally swap to chromadb as permitted in requirements.txt, but faiss-cpu usually installs fine via pip.)*

**Step C: Configure the Environment**
1. Copy the `.env.example` file to `.env`:
```powershell
Copy-Item .env.example .env
```
2. Open `.env` and configure your API keys. 
   - To use the real Gemini cloud fallback (Zone 2), set `GEMINI_ENABLED=true` and `GEMINI_API_KEY=your_actual_key`.
   - If you don't have a key yet and want to use the deterministic mock response for UI testing, leave `GEMINI_ENABLED=false`.

**Step D: Download Offline Vision Models**
To ensure the edge-first architecture runs smoothly offline, run the following setup scripts to download the specialized vision (Crop/Livestock) models locally:

```powershell
python setup/download_crop_model.py
python setup/download_livestock_model.py
```

---

### 2. What to Check in the Implementation

Start the API and the web app (keep the `venv` activated):

```powershell
uvicorn src.api.main:app --reload --port 8000
cd frontend; pnpm install; pnpm dev        # http://localhost:3000
```

**Voice assistant (dashboard, needs internet, Chrome/Edge):**
1. Sign up, then set your state in Settings.
2. On the Dashboard, tap **Start talking**. You should hear a greeting, today's weather and the nearby alert status, then "Hindi or English?" in both languages.
3. Say or tap **हिंदी**. The whole UI switches to Hindi. Say **फ़सल** (or **पशु**), add a photo, answer the questions (try "38.5" for temperature, or "छोड़ें" to skip), and listen to the spoken result.
4. Ask a follow-up question, or say **नहीं** to finish.
5. **Expected fallbacks:** in Firefox (no speech recognition), you can type or tap. With `TTS_ENABLED=false`, the device voice is used, or text only when the device has no Hindi voice. Going offline hides the assistant and shows a notice, while **New check** still works.

**Alerts:**
1. Run checks from two or three farmer accounts in the same state with the same disease.
2. Open **Alerts**. **Expected:** an outbreak card with case and farm counts and KB precautions. A new region shows only the seasonal watchlist.
3. In `/admin` → **Alerts**, publish an alert for that state (optionally in Hindi). **Expected:** it appears on the farmer's dashboard and Alerts page, and in the assistant's greeting.

**Local vs cloud path:** In **New check**, a confident photo shows the "On-device" badge with no network use. An uncertain or safety-critical case shows "Cloud assist" with RAG citations. With `GEMINI_ENABLED=false`, you get the deterministic mock advisor.

**Automated:** `pytest tests/api -q` (no network, no LLM calls), then `cd frontend && pnpm lint && pnpm build`.
