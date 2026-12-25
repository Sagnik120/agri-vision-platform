# Security & Safety

Threat model for a farmer-facing diagnosis app: low-literacy users on shared phones, an LLM in the loop,
photos uploaded from untrusted devices, and an admin portal that can broadcast alerts to a region.
Every control below is enforced in code and covered by tests (`tests/api/test_hardening.py`,
`tests/zone2/test_guardrails.py`, `tests/zone1/test_uncertainty.py`).

## 1. Threats and controls

| Threat | Control | Where |
|---|---|---|
| PIN brute force (a 4-digit PIN has only 10,000 values) | 5 failed logins / 15 min per phone **and** 30 per IP, then a 15-min lockout (`429` + `Retry-After`); a successful login resets the counter | `src/api/hardening.py`, `routers/auth.py` |
| Stolen DB reveals PINs | Salted PBKDF2-HMAC-SHA256 (200k iterations). The old unsalted `sha256(pin)` was reversible with a 10k-row table; legacy rows verify once and are re-hashed | `zone3_memory/db/pin_hash.py` |
| OTP / SMS pumping (cost abuse once SMS is live) | 3 OTP requests / 10 min per phone, 20 / hour per IP | `routers/auth.py` |
| Admin password guessing | 5 failures / 15 min per IP; constant-time compare on bytes (non-ASCII input used to raise a 500) | `routers/admin.py` |
| Forged session tokens | HMAC-SHA256 signed tokens with expiry; constant-time signature check | `src/api/security.py` |
| Deploying with demo secrets | `AGRIVISION_ENV=production` refuses to start with the default/placeholder secret, the default admin password, or demo OTP on | `src/api/config.py`, `main.py` lifespan |
| Malicious upload (script renamed `.jpg`, truncated file, decompression bomb) | Content-Type is ignored; magic bytes are sniffed, the image is fully decoded, and >40 MP images are rejected. Reads are capped at 10 MB | `hardening.validate_image_bytes`, `routers/diagnoses.py` |
| Malformed sensor JSON crashing the pipeline (`[1,2,3]` used to raise `AttributeError`) | Pydantic schema with physiological bounds (30–45 °C, enum levels) | `routers/diagnoses.py::SensorReading` |
| Diagnosis flooding (CPU-heavy endpoint) | 20 diagnoses / min per farm | `hardening.DIAGNOSES_PER_FARM` |
| Information leakage in errors | One error envelope `{detail, error:{code,message,request_id}}`; unhandled exceptions return a generic 500 and are logged with the request id | `main.py` |
| Clickjacking / MIME sniffing / referrer leaks | `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store` on API responses | `main.py` middleware |
| IDOR on photos / records | Every record and image lookup is scoped by `farm_id` from the token | `repository.py`, `routers/diagnoses.py` |
| Spoofed client IP evading limits | `X-Forwarded-For` is only trusted when `AGRIVISION_TRUST_PROXY=true` | `hardening.client_ip` |

## 2. LLM-specific controls (OWASP LLM Top 10 mapping)

| Risk | Control |
|---|---|
| LLM01 Prompt injection | Farmer text is sanitised before it reaches any model: English, Hindi and Hinglish injection phrasing is defused, control characters are stripped, length is capped. The Gemini prompt declares `farmer_text` untrusted. Red-team suite: `eval/guardrail_redteam.json` |
| LLM02 Sensitive information disclosure | Phone numbers, emails and Aadhaar-like IDs are redacted from farmer text; name/phone/image path are stripped from the cloud payload |
| LLM05 Improper output handling | All LLM output passes `apply_output_guardrails`: schema repair, citation scrubbing, dosage redaction, ungrounded abstention, reportable-disease escalation |
| LLM09 Misinformation | Retrieval-support threshold: if the knowledge base has nothing relevant, the answer becomes "insufficient evidence, consult KVK/vet"; hallucinated citation IDs are removed |
| LLM10 Unbounded consumption | Gemini timeout (25 s), at most 2 retries on transient errors only, circuit breaker after 3 consecutive failures, per-farm rate limits |

Dosages are **never** generated: any quantity+unit (mg, ml, g/L, ppm, %, Hindi units) in advisory text is
replaced with "amount: ask your vet / read the product label".

## 3. Known gaps (honest list)

- Rate-limit state is per process. With several uvicorn workers or replicas, move it to Redis (same interface).
- The OTP store is in memory and demo OTP mode shows the code on screen. A real SMS provider is required before launch.
- Session tokens are stateless, so there is no server-side revocation list; tokens expire after 7 days.
- Photos are stored unencrypted on the server disk. Encrypt the volume in production.
- Injection detection is pattern-based. It catches the measured red-team set but not every paraphrase. The output guardrails are the real backstop, because they never trust the model.

## Reporting

Please open a private security advisory on the repository instead of a public issue.

## v2 additions (Saathi and farm cycle)
- **Access control:**
  - Every `/api/v1/plan`, `/tracker`, `/livestock` and `/saathi` endpoint requires a farmer session.
  - Plans, animals and chat sessions are filtered by `farm_id`; another farm's id returns 404.
- **Cost-DoS protection:**
  - `/saathi/chat` is rate-limited per farm (`AGRIVISION_SAATHI_PER_MIN`, default 15).
  - Gemini calls pass through BudgetGuard (persisted RPM/RPD/search caps), so usage can't exceed the free tier.
- **Prompt injection and PII:**
  - User text is sanitised before any LLM or web call.
  - Retrieved and web text are treated as data.
  - Citations not among the retrieved ids are dropped; doses are redacted.
- **SSRF:** external calls go only to fixed hosts (Open-Meteo, api.data.gov.in, Gemini), with user input passed as URL-encoded query parameters.
- **Secrets:** `DATA_GOV_IN_API_KEY`, `GEMINI_API_KEY` and `DATABASE_URL` come only from the environment. `engine.describe()` masks credentials in logs.

## v3 additions (safety layer, demo accounts, admin review)

- **Saathi safety layer** (`src/saathi/safety.py`): regex categories for self_harm (high), harm_others (high), banned_chemical (medium) and animal_cruelty (medium), in EN/HI/Hinglish, with an info-only allow-list ("which pesticide is banned?", "alternative to endosulfan") and parasite exclusions ("cattle ticks"). Results: 100% harmful stopped, 0% benign false blocks (`eval/saathi_safety_eval.py`; the v1 baseline of 90% / 5% is kept).
- **Safety events** are stored in `safety_events` with an excerpt, no phone number and a truncated farm id. Notifiable diseases found in photo checks are logged too. Admin → Safety alerts has a review queue; a banner stays up while any high-severity event from the last 7 days is unreviewed.
- **Demo accounts** (`AGRIVISION_DEMO_LOGIN`): fictional personas with fixed data. The production guard (`AGRIVISION_ENV=production`) **refuses to start** while demo login is on.
- **Photo uploads in chat:** byte-level type validation, per-farm diagnosis limits, 15-minute expiry for held (mismatched) photos, and a 300-character note cap.
- **E2E tests** run against an isolated API (throwaway SQLite DB, Gemini disabled), so a test run can never spend API quota.

## v4 additions (cost and quota safety, data hygiene)

- **No surprise bills on the free tier:** every Gemini request (Saathi text and photo advisories) goes through one persisted
  budget (default 8/min, 150/day). A 429 is never retried: text pauses for 2 minutes, web search for 1 hour.
  `GEMINI_SEARCH_RPD=0` turns web search off.
- **No cross-record photo leaks:** saving a diagnosis image removes any leftover file with the same id, so a farmer can never
  see another record's photo.
- **Admin system page** shows the database engine and provider only (for example "PostgreSQL · Neon (cloud)"), never the
  connection string.
