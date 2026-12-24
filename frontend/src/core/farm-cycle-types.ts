/** Types for the farm-cycle (Plan / Grow / Sell / Livestock) and Kisan Saathi APIs. */

export type Season = "kharif" | "rabi" | "zaid";
export type Irrigation = "rainfed" | "limited" | "assured";

export interface Catalog {
  states: string[];
  current_season: Season;
  crops: { key: string; name: string; name_hi?: string; seasons: Season[]; has_market: boolean }[];
  species: string[];
}

export interface WeatherDay { date: string; tmax: number; tmin: number; rain_mm: number; rain_prob: number | null; wind_kmh: number; et0_mm: number; rh: number | null }
export interface WeatherAdvisory { kind: string; severity: "info" | "medium" | "high"; message: string; message_hi?: string; dates?: string[]; deficit_mm?: number }
export interface FarmWeather {
  available: boolean; reason?: string;
  location?: { name: string; state?: string; district?: string; lat: number; lon: number };
  days?: WeatherDay[]; advisories?: WeatherAdvisory[]; data_source?: string; provider?: string;
}

export interface CropRecommendation { live_price?: LivePrice;
  key: string; name: string; name_hi?: string; score: number; duration_days: number; water: string;
  reasons: string[]; risks: string[];
  economics: { gross_per_acre: number; cost_per_acre: number; net_per_acre: number; net_total_low: number; net_total_high: number; price_basis: string; price_qtl: number; yield_qtl_acre: number };
}
export interface PlanResult { season: Season; state: string | null; irrigation: Irrigation; acres: number; mean_temp_c: number | null; recommendations: CropRecommendation[]; data_note: string; sources: string[] }
export interface TraceStep { step: string; label: string; detail?: string; method?: string; source?: string | null; ms?: number | null }
export interface LivePrice { median: number; reports: number; source: string; date?: string | null; vs_catalog_pct: number }
export interface PlanSearchResult extends PlanResult { query: string; filters: Record<string, unknown>; understood_by: string; trace: TraceStep[]; total_ms: number; candidates: number }
export interface SchemeHit extends Scheme { status: "eligible" | "maybe" | "not_eligible"; relevance?: number; matched?: string[] }
export interface SchemeSearchResult { query: string; mode: "suggested" | "search"; results: SchemeHit[]; trace: TraceStep[]; total_ms: number; understood_by: string; note: string; reviewed: string; web: { text: string; sources: { title: string; url: string }[] } | null }
export interface PlanQuery { state?: string | null; season?: Season | null; irrigation: Irrigation; acres: number; has_storage: boolean }

export interface Scheme { id: string; name: string; name_hi?: string; category: string; benefit: string; benefit_hi?: string; eligibility_text: string; documents: string[]; how_to_apply: string; url: string; why_not?: string }
export interface SchemeResult { eligible: Scheme[]; maybe: Scheme[]; not_eligible: Scheme[]; note: string; reviewed: string }
export interface SchemeProfile { owns_land?: boolean | null; land_acres?: number | null; age?: number | null; grows_crops?: boolean | null; has_livestock?: boolean | null; income_tax_payer?: boolean | null; govt_employee?: boolean | null; irrigation?: Irrigation | null }

export interface PlanTask { key: string; day: number; title: string; title_hi?: string; detail: string; due_date: string; state: "done" | "overdue" | "due" | "later" }
export interface CropPlan { plan_id: number; crop: string; crop_name: string; crop_name_hi?: string; sowing_date: string; area_acres: number | null; status: string; day: number; duration_days: number; progress: number; stage: string; stage_hi?: string; harvest_date: string; tasks: PlanTask[]; due_now: PlanTask[] }

export interface MandiRow { state: string; district: string; market: string; variety?: string; arrival_date?: string; min_price: number; max_price: number; modal_price: number; distance_km: number | null; transport_per_qtl: number; charges_per_qtl: number; net_per_qtl: number; net_total: number; below_msp: boolean }
export interface MarketResult {
  crop: string; commodity: string; state: string | null; quantity_qtl: number; msp: number | null; msp_basis: string | null;
  origin: { name: string } | null; markets: MandiRow[]; best: MandiRow | null; nearest: MandiRow | null; insight: string | null;
  summary: { count: number; min: number | null; max: number | null; median: number | null };
  assumptions: { transport_rs_per_qtl_km: number; market_charges_pct: number; road_factor: number };
  data: { source: string; provider?: string; snapshot_date?: string; fallback_from_state?: string; retrieved_at: string; total_available?: number; key_type?: string }; msp_tip: string | null;
  trace?: TraceStep[]; query?: string; requested_state?: string | null;
}

export interface Reminder { key: string; title: string; title_hi?: string; every_days: number; note: string; last_done: string | null; due_date: string; state: "overdue" | "due" | "ok" }
export interface Animal { animal_id: string; species: string; tag: string | null; created_at: string; reminders: Reminder[]; attention: number }
export interface Herd { animals: Animal[]; species: string[]; helplines: { name: string; phone: string }[]; note: string }

export interface SaathiSource { id: string; title: string; url?: string | null; kind?: string }
export interface SaathiTraceStep { step: string; query?: string; top_doc?: string | null; ok?: boolean; top_score?: number; reason?: string | null; method?: string; sources?: number }
export interface SaathiReply {
  session_id: string; answer: string; intent: string; answered_by: string; sources: SaathiSource[];
  card: { type: "weather" | "market" | "plan" | "schemes" | "livestock" | "diagnosis"; data: unknown } | null;
  trace: SaathiTraceStep[]; latency_ms: number; suggestions: string[];
  quick_replies?: string[]; expect_photo?: "crop" | "livestock" | null; lang?: "en" | "hi"; understood_by?: string;
  action?: { type: string; href?: string; crop?: string; plan_id?: number } | null;
  safety?: { category: string; severity: string } | null;
  photo_actions?: { label: string; choice: "use_detected" | "cancel" }[]; status?: string;
  guardrails: { input: { pii_redacted: number; injection_detected: boolean }; dosage_redactions: number; citations_removed: number };
}
export interface SaathiSession { session_id: string; title: string; updated_at: string; messages: number }
export interface SaathiMessage { role: "user" | "assistant"; content: string; meta: { intent?: string; answered_by?: string; sources?: SaathiSource[]; card?: SaathiReply["card"]; quick_replies?: string[] } | null; created_at: string }
export interface SaathiStatus { gemini: boolean; local_llm: boolean; model: string; budget: { used_today: number; rpd: number; search_today: number; search_rpd: number } }
