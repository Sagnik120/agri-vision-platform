# Local Setup and Cloudflare Deployment Guide

This guide provides step-by-step instructions to set up Ollama for local Qwen inference and expose your platform to the internet using an accountless Cloudflare tunnel. The logs for the deployment will be saved to the `results` folder.

## Prerequisites
- You already have the Crop and Livestock models available locally.
- Ensure you have the `results` directory created in your project root to store logs. (e.g., `mkdir results\deployment` in PowerShell).

---

## Step 1: Install and Run Ollama (Local LLM Inference)

Ollama allows you to run large language models locally on your machine with minimal setup.

1. **Download Ollama:**
   - Go to [ollama.com/download](https://ollama.com/download) and download the Windows installer.
   - Install the application and make sure the Ollama background service is running (you should see the Ollama icon in your system tray).

2. **Download and Run Qwen:**
   - Open a new PowerShell window and run the following command to download and start the Qwen 1.5B model:
     ```powershell
     ollama run qwen2.5:1.5b
     ```
   - *Note: This will download the model. Once you see the `>>>` prompt, you can type `/bye` to exit. The Ollama server will keep running in the background on `http://localhost:11434`.*

3. **Configure the App Environment:**
   - Open your `.env` file and ensure it points to your local Ollama server. Update or add these variables:
     ```env
     ADVISORY_BACKEND=local_llm
     LOCAL_LLM_URL=http://localhost:11434/v1
     LOCAL_LLM_MODEL=qwen2.5:1.5b
     ```

---

## Step 2: Start the API and the Web App

> The product UI is now the Next.js web app + FastAPI backend (the Streamlit shell is legacy).
> On macOS/Linux, `./demo.sh` does Steps 2–3 in one command.

1. In the project root, activate the virtual environment and start the API:
   ```powershell
   .\venv\Scripts\Activate
   mkdir -Force results\deployment
   uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > results\deployment\api.log 2>&1
   ```
2. In a second window, build and start the web app:
   ```powershell
   cd frontend
   pnpm install
   pnpm build
   pnpm start -p 3000
   ```
   The site runs on `http://localhost:3000`. The API runs on `http://localhost:8000`.

## Step 3: Expose to the Internet via Cloudflare (Accountless)

We will use Cloudflare Tunnel in Quick/Accountless mode to expose the website and the API (two tunnels). HTTPS is also what lets the browser use the microphone for the voice assistant.

1. **Download Cloudflared (Windows):**
   - Download the `cloudflared.exe` executable for Windows from the [official Cloudflare releases page](https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe).
   - Move the downloaded `cloudflared-windows-amd64.exe` to your project root folder and rename it to `cloudflared.exe`.

2. **Run the Tunnel:**
   - Open a **new** PowerShell window in your project root.
   - Run the following command to create the tunnel and save the logs (which contain your public URL) to the results folder:
     ```powershell
     .\cloudflared.exe tunnel --url http://localhost:8000 > results\deployment\cloudflare-api.log 2>&1
     ```
   - In another window, start a second tunnel for the website. Rebuild the web app first with `NEXT_PUBLIC_API_URL` set to the API tunnel URL:
     ```powershell
     .\cloudflared.exe tunnel --url http://localhost:3000 > results\deployment\cloudflare.log 2>&1
     ```

3. **Get Your Public URL:**
   - Since the tunnel process is running in the background and logging to a file, you need to read the log file to find your public `.trycloudflare.com` link.
   - Open another PowerShell window and run:
     ```powershell
     Select-String -Path "results\deployment\cloudflare.log" -Pattern "trycloudflare.com"
     ```
   - You will see an output containing a URL that looks like `https://<random-words>.trycloudflare.com`. 
   - **This is your public deployment link!** You can share this link with anyone, and it will serve your local web app.

---

## Shutdown Instructions
When you are done testing/demoing:
1. Go to the PowerShell window running `cloudflared.exe` and press `Ctrl+C` to stop the tunnel.
2. Press `Ctrl+C` in the windows running `uvicorn` and `pnpm start`.
3. You can quit Ollama from the Windows system tray.
