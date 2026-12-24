import type {
  AlertsResponse,
  AskResult,
  Diagnosis,
  DiagnosisEvent,
  DiagnosisInput,
  DemoPersona,
  Farmer,
  FarmerPatch,
  Health,
  HistoryItem,
  Meta,
  OtpRequestResult,
  Session,
  Stats,
  Today,
  Translation,
} from "../types";
import { apiUrl, currentToken, rawRequest, request } from "./client";

export const metaApi = {
  health: () => request<Health>("/health"),
  meta: () => request<Meta>("/meta"),
};

export const authApi = {
  requestOtp: (phone: string) =>
    request<OtpRequestResult>("/auth/otp/request", { method: "POST", json: { phone } }),
  verifyOtp: (phone: string, code: string) =>
    request<{ verification_token: string }>("/auth/otp/verify", { method: "POST", json: { phone, code } }),
  signup: (verification_token: string, name: string, pin: string) =>
    request<Session>("/auth/signup", { method: "POST", json: { verification_token, name, pin } }),
  login: (phone: string, pin: string) =>
    request<Session>("/auth/login", { method: "POST", json: { phone, pin } }),
  demoPersonas: () => request<{ enabled: boolean; personas: DemoPersona[]; pin?: string }>("/auth/demo"),
  demoLogin: (persona: string) => request<Session>("/auth/demo", { method: "POST", json: { persona } }),
};

export const farmApi = {
  me: () => request<Farmer>("/me"),
  update: (patch: FarmerPatch) => request<Farmer>("/me", { method: "PATCH", json: patch }),
  today: () => request<Today>("/today"),
  stats: () => request<Stats>("/stats"),
};

export const alertsApi = {
  list: () => request<AlertsResponse>("/alerts"),
};

export const voiceApi = {
  /** Neural speech as an MP3 blob; throws (503) when the server voice is unavailable. */
  async tts(text: string, lang: "en" | "hi", signal?: AbortSignal) {
    const res = await rawRequest("/voice/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
      signal,
    });
    return res.blob();
  },
  ask: (question: string, lang: "en" | "hi", diagnosisId?: number) =>
    request<AskResult>("/assistant/ask", { method: "POST", json: { question, lang, diagnosis_id: diagnosisId ?? null } }),
};

export const diagnosisApi = {
  list: () => request<HistoryItem[]>("/diagnoses"),
  get: (id: number) => request<Diagnosis>(`/diagnoses/${id}`),
  translation: (id: number, lang: "hi") => request<Translation>(`/diagnoses/${id}/translation?lang=${lang}`),
  imageUrl: (id: number) => `${apiUrl(`/diagnoses/${id}/image`)}?token=${encodeURIComponent(currentToken() ?? "")}`,

  /** Streams real pipeline progress (NDJSON) and calls onEvent for each stage. */
  async run(input: DiagnosisInput, onEvent: (e: DiagnosisEvent) => void, signal?: AbortSignal) {
    const form = new FormData();
    form.append("image", input.image, input.image.name ?? "photo.jpg");
    form.append("domain", input.domain);
    form.append("farmer_text", input.farmerText);
    if (input.sensor) form.append("sensor", JSON.stringify(input.sensor));
    if (input.season) form.append("season", input.season);

    const res = await rawRequest("/diagnoses", { method: "POST", body: form, signal });
    if (!res.body) throw new Error("Streaming not supported");

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let nl: number;
      while ((nl = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (line) onEvent(JSON.parse(line) as DiagnosisEvent);
      }
      if (done) break;
    }
  },
};

