# Kisan Mitra — Voice Assistant & Regional Alerts

The farmer's dashboard opens on **Kisan Mitra**, a voice assistant that walks the farmer through a check
from greeting to advice. The same data powers a new **Alerts** page (and a dashboard panel) showing disease
outbreaks near the farmer, notices from the agriculture office, and seasonal precautions.

## 1. What the farmer experiences

| Step | Assistant does | Farmer can answer by |
|---|---|---|
| 1. Namaste | Says "Namaste {name}" in Hindi and English | — |
| 2. Language | Asks "Hindi or English?" in **both** languages, then switches the whole app to the farmer's choice | voice, tap (हिंदी / English), typing |
| 2b. Today | In the chosen language: date, current season and location, today's weather plus one farming tip, the most important nearby alert with a precaution (or "no outbreaks" plus a seasonal watch) | — |
| 3. Task | "Crop or livestock?" | voice ("गाय", "फ़सल", "tomato"…), tap, typing |
| 4. Photo | Asks for a photo (camera opens on phones) | camera / file upload |
| 5. Sensor (livestock only) | Temperature (°C or °F, digits or Hindi words), activity, feed intake | voice, tap (सामान्य / कम / बहुत कम), typing, "skip" |
| 6. Symptoms | "Tell me what you see" (optional) | voice or typing, "skip" |
| 7. Analysis | Runs the **same** pipeline as *New check* (Zone 1 → gate → optional cloud), with the live timeline | — |
| 8. Result | Speaks condition, confidence, whether it ran offline or in the cloud, summary, top actions and any expert warning. Shows a result card that links to the full report. | — |
| 9. Follow-up | "Any questions?" Answers come from the online advisor (Gemini, if configured) or from the offline knowledge base. | voice or typing; "no" ends |

A rejected photo (blurry/dark) loops back to step 4. **Start over**, **mute** and **Skip** (stop talking until the next question; the text stays on screen) are always
available, and so are typing and the tap choices. If the browser can't hear the farmer ("didn't catch that", no
microphone, or permission denied), the assistant asks them to tap or type instead.

**Classic view:** a "Use without assistant" pill on the dashboard hides the assistant. The choice is remembered
on the device. Every page (New check, History, Alerts, Settings) works the same as before.

## 2. Why the assistant is online-only

Good Hindi speech needs network models: browser speech recognition sends audio to Google, and the neural voice
uses Microsoft Edge's speech service. When the device is offline, the dashboard shows a short note and the farmer
uses the normal app, which keeps the offline diagnosis. Diagnosis itself still runs on the device when the model
is confident, even when the assistant starts it.

## 3. Speech and language stack (all free, with no keys, accounts or payment details)

| Concern | Choice | Fallback |
|---|---|---|
| Speech-to-text | Browser **Web Speech API** (`hi-IN` / `en-IN`), with interim transcript shown live | Typing or tap choices |
| Text-to-speech | **edge-tts** on the API server (`hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`). MP3s are cached in `results/tts_cache/`. | A device voice that *really* speaks the language. If there is none, the assistant shows text only and never reads Hindi with an English voice. |
| Understanding replies | Deterministic bilingual keyword matching (`frontend/src/features/voice/speech.ts`) | Re-ask, then tap or type |
| Assistant sentences | Hand-written English and Hindi strings (`va.*` in `en.ts` / `hi.ts`) | — |
| Condition names and KB precautions | Existing hand-written Hindi dictionary (`content-hi.ts`) | English |
| Cloud advice in Hindi | IndicTrans2 (existing `/diagnoses/{id}/translation`) | Says "details are on screen in English" |
| Follow-up answer in Hindi | The LLM answers in English, then IndicTrans2 translates | English answer |

**The LLM never handles speech, transcription or translation.** It is used only to answer a free-form follow-up
question, with RAG snippets as context, and the answer runs through a dose filter. Without Gemini configured, the
answer comes from the best-matching knowledge-base document (description plus two actions), so the feature works
at zero cost.

### Why the old Hindi "Listen" button didn't work
`result-view.tsx` used only `window.speechSynthesis` with `lang="hi-IN"`. Most desktop browsers (Firefox, Chrome
on many Linux and Windows setups) have **no Hindi voice installed**. The browser then stayed silent or read the
Devanagari with an English voice. The button now uses the same speaker as the assistant: the server's neural voice
first, then only a matching device voice.

### Hindi-handling practices adopted from `hindi_audio_and_text_guide.md`
- Edge-TTS neural voices with a slightly slower rate for Hindi (§2.1, §2.3).
- Script detection by Devanagari share > 15 % (§3.1), in `voice.detect_lang`.
- Sentence splitting on the danda `।` / `॥` (§3.4), now also in `translation._sentences`.
- Devanagari digits on screen and ASCII digits sent to the voice (§6.2); spoken numbers parsed from both.
- Markdown and citation tags removed before speaking (§4.3).
- `ensure_ascii=False` for streamed JSON (§4.2), which was already in place.
- Noto Sans Devanagari is already the UI font, so there are no tofu boxes (§5).

## 4. Why not LiveKit?

[LiveKit](https://livekit.io) is an open-source WebRTC media server plus an "Agents" framework for real-time,
interruptible voice bots. That's the kind of thing the hackathon business-website project used. We evaluated it and
decided not to use it for now:

- The server itself is free (self-hosted, Apache-2.0), but a LiveKit **voice agent** still needs separate STT,
  TTS and LLM providers. The plugins that support Hindi well (Deepgram, ElevenLabs, OpenAI, Sarvam…) are paid or
  need an account with billing. LiveKit Cloud also needs an account.
- It adds a media server, an agent worker process and TURN/networking to the deployment, which is heavy for a
  rural, low-bandwidth target.
- Our flow is **turn-based and guided** (question → answer → photo), not open-ended full-duplex conversation, so
  WebRTC streaming brings little benefit.

The speech layer is isolated in `features/voice/speech.ts` (`useSpeaker`, `useListener`) and
`src/api/voice.py`. If real-time barge-in is ever needed, a LiveKit transport can replace those two hooks
without touching the conversation logic.

## 5. Regional alerts

`GET /api/v1/alerts` (farmer token) merges three sources, ranked by severity:

1. **admin**: notices published in the admin portal (**Admin → Alerts**). They can target one region or all,
   crop or livestock, and have an optional hand-written Hindi title and message plus an expiry date. The admin page
   also suggests drafts from the existing "outbreak watch" (3+ cases of one disease in one region within 7 days).
2. **outbreak**: non-healthy diagnoses from **all farms in the farmer's state** over the last 14 days, grouped by
   disease. Severity is **high** for 3+ farms, or 2+ farms with a safety-critical disease. It is **medium** for
   2 farms or 3+ recent cases, otherwise **low**. Repeated photos from one farm never count as an outbreak. Counts
   are anonymous.
3. **season**: a fixed kharif / rabi / zaid watchlist, so a new region still gets useful precautions.

Precautions ("what to do", "when to get help") come from the offline KB (`local_advisories.json`), never from an
LLM, so the Hindi dictionary covers them.

UI: the **Alerts** page (sidebar and mobile tab bar), a dashboard panel with the top two alerts, and the
assistant's greeting.

## 6. API added

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/api/v1/alerts` | farmer | Alerts and seasonal watch for the farmer's region |
| POST | `/api/v1/voice/tts` | farmer | `{text, lang}` → `audio/mpeg`. **503** tells the client to use the device voice. |
| GET | `/api/v1/voice/status` | public | `{tts, voices, translation, llm}` |
| POST | `/api/v1/assistant/ask` | farmer | `{question, lang, diagnosis_id?}` → `{answer, lang, backend, sources, translated}` |
| GET/POST/DELETE | `/api/v1/admin/alerts[/{id}]` | admin | Manage broadcast alerts |

`/api/v1/meta` now also returns `neural_voice`. New table: `region_alerts` (see `schema.sql`; it is created
automatically on startup).

Environment variables (see `.env.example`): `TTS_ENABLED` (default `true`), `TTS_VOICE_HI`, `TTS_VOICE_EN`.

## 7. Browser requirements
- Speech recognition: Chrome, Edge or Android Chrome. Safari support varies, and Firefox has none, so those
  browsers use typing.
- The microphone needs a **secure context**: `http://localhost` or HTTPS (for example, the `demo.sh` Cloudflare
  tunnel). Opening the site over a plain-HTTP LAN IP disables the mic, but typing still works.
- Audio playback needs a user gesture, which is why the assistant starts with a **Start talking** tap.

## 8. Tests
- `tests/api/test_assistant_alerts.py` (15 tests) covers outbreak clustering and severity, region isolation,
  healthy exclusion, the seasonal list, admin broadcast create/target/delete/auth/validation, the TTS voice choice,
  caching and 503 fallback, language detection, KB answers, the dose filter, translation and no-translator paths,
  LLM failure fallback, and the `/assistant/ask` and `/meta` endpoints. Edge-TTS, retrieval, translation and the
  LLM are all faked, so there are no network calls and no costs.
- Frontend: `tsc`, `eslint` and `next build` pass. The bilingual reply parsers were checked against 30 cases
  (Hindi and English, Devanagari digits, Hindi number words, Fahrenheit, "no" vs "now").

## 9. December 2026 update

- **Hindi without IndicTrans2:** when the local translator is off or not downloaded (`TRANSLATION_ENABLED=false`),
  Gemini answers directly in Hindi, and photo results are translated with one budget-guarded Gemini call. With no Gemini
  either, the hand-translated knowledge-base text is used.
- **Fixed opening:** each conversation starts with Namaste and the language question ("Hindi or English?"), then the
  capabilities intro in the chosen language.
