/** Farm-cycle (Plan / Grow / Sell / Livestock) and Kisan Saathi endpoints. */
import type {
  Catalog, CropPlan, FarmWeather, Herd, MarketResult, PlanQuery, PlanResult, SaathiMessage, SaathiReply, SaathiSession,
  SaathiStatus, SchemeProfile, SchemeResult, PlanSearchResult, SchemeSearchResult,
} from "../farm-cycle-types";
import { request } from "./client";

export const farmCycleApi = {
  catalog: () => request<Catalog>("/catalog"),
  weather: (place?: string) => request<FarmWeather>(`/weather${place ? `?place=${encodeURIComponent(place)}` : ""}`),
  recommend: (q: PlanQuery) => request<PlanResult>("/plan/recommend", { method: "POST", json: q }),
  planSearch: (q: string, base: PlanQuery) => request<PlanSearchResult>("/plan/search", { method: "POST", json: { ...base, q } }),
  schemeSearch: (q: string, p: SchemeProfile) => request<SchemeSearchResult>("/schemes/search", { method: "POST", json: { ...p, q } }),
  marketSearch: (q: string, state: string | null, quantity: number, transport: number) => {
    const s = new URLSearchParams({ q, quantity_qtl: String(quantity), transport_rs_per_qtl_km: String(transport) });
    if (state) s.set("state", state);
    return request<MarketResult>(`/market/search?${s}`);
  },
  schemes: (p: SchemeProfile) => request<SchemeResult>("/schemes/match", { method: "POST", json: p }),
  plans: () => request<{ plans: CropPlan[] }>("/tracker"),
  addPlan: (crop: string, sowing_date: string, area_acres?: number | null) =>
    request<CropPlan>("/tracker", { method: "POST", json: { crop, sowing_date, area_acres: area_acres ?? null } }),
  tickTask: (planId: number, key: string, done: boolean) =>
    request<{ ok: boolean }>(`/tracker/${planId}/tasks/${encodeURIComponent(key)}`, { method: "PUT", json: { done } }),
  setPlanStatus: (planId: number, status: "active" | "harvested" | "abandoned") =>
    request<{ ok: boolean }>(`/tracker/${planId}/status`, { method: "PUT", json: { status } }),
  market: (crop: string, state: string | null, quantity: number, transport: number) => {
    const q = new URLSearchParams({ crop, quantity_qtl: String(quantity), transport_rs_per_qtl_km: String(transport) });
    if (state) q.set("state", state);
    return request<MarketResult>(`/market/prices?${q}`);
  },
  herd: () => request<Herd>("/livestock"),
  addAnimal: (species: string, tag?: string) => request<{ animal_id: string }>("/livestock", { method: "POST", json: { species, tag: tag || null } }),
  recordCare: (animalId: string, event_type: string, event_date: string) =>
    request<{ ok: boolean }>(`/livestock/${animalId}/events`, { method: "POST", json: { event_type, event_date } }),
  removeAnimal: (animalId: string) => request<{ ok: boolean }>(`/livestock/${animalId}`, { method: "DELETE" }),
};

export const saathiApi = {
  chat: (message: string, lang: "en" | "hi", session_id?: string | null) =>
    request<SaathiReply>("/saathi/chat", { method: "POST", json: { message, lang, session_id: session_id ?? null } }),
  sessions: () => request<{ sessions: SaathiSession[] }>("/saathi/sessions"),
  session: (id: string) => request<{ session_id: string; messages: SaathiMessage[] }>(`/saathi/sessions/${id}`),
  status: () => request<SaathiStatus>("/saathi/status"),
  photo: (file: File, session_id: string, lang: "en" | "hi", expected?: "crop" | "livestock" | null, note = "") => {
    const fd = new FormData();
    fd.set("image", file);
    fd.set("session_id", session_id);
    fd.set("lang", lang);
    fd.set("expected", expected ?? "");
    fd.set("note", note);
    return request<SaathiReply>("/saathi/photo", { method: "POST", body: fd });
  },
  photoConfirm: (session_id: string, choice: "use_detected" | "cancel", lang: "en" | "hi") =>
    request<SaathiReply>("/saathi/photo/confirm", { method: "POST", json: { session_id, choice, lang } }),
};
