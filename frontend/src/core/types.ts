/**
 * API contract types. Mirrors src/api on the backend.
 * core/ is platform-free (no Next.js, no DOM) so the future mobile app can reuse it.
 */

export type Domain = "crop" | "livestock";
export type DomainChoice = Domain | "auto";
export type Route = "local" | "cloud";

export type Irrigation = "rainfed" | "limited" | "assured";
export interface FarmDetails {
  district: string | null;
  acres: number | null;
  irrigation: Irrigation | null;
  crops: string[];
  animals: Record<string, number>;
  owns_land: boolean | null;
  category: "general" | "obc" | "sc" | "st" | null;
  is_woman: boolean | null;
  language: "en" | "hi" | null;
}
export interface Farmer {
  farm_id: string;
  phone: string;
  name: string;
  region: string | null;
  created_at: string;
  details?: FarmDetails;
  profile_complete?: boolean;
}
export type FarmerPatch = Partial<Omit<FarmDetails, "crops" | "animals">> & { region?: string; crops?: string[]; animals?: Record<string, number> };
export interface DemoPersona { id: string; name: string; region: string; district: string; summary: string; language: "en" | "hi" }
export interface TodayTask { key: string; title: string; title_hi?: string; detail: string; due_date: string; state: string }
export interface Today {
  name: string; today: string; season: "kharif" | "rabi" | "zaid"; state: string | null; place: string | null;
  profile_complete: boolean; missing: string[];
  plans: { plan_id: number; crop: string; crop_name: string; crop_name_hi?: string; day: number; duration_days: number; progress: number;
           stage: string; stage_hi?: string; harvest_date: string; due_now: TodayTask[] }[];
  animals: number;
  animals_due: { animal_id: string; tag: string | null; species: string; key: string; title: string; title_hi?: string; state: string; due_date: string }[];
  crop_ideas: { key: string; name: string; name_hi?: string; duration_days: number; net_per_acre: number }[];
  schemes: { id: string; name: string; name_hi?: string; benefit: string; benefit_hi?: string; url: string; sure: boolean }[];
  my_crops: string[];
  recent_checks: { id: number; condition: string; domain: string; created_at: string }[];
}

export interface Session {
  token: string;
  farmer: Farmer;
}

export interface OtpRequestResult {
  sent: boolean;
  expires_in: number;
  registered: boolean;
  demo_otp: string | null;
}

export interface Health {
  status: "ok";
  expert_mode: string;
  advisory_backend: string;
  cloud_ready: boolean;
}

export interface Meta {
  regions: string[];
  seasons: string[];
  current_season: string;
  voice_enabled: boolean;
  /** Server can speak with a neural Hindi/English voice (edge-tts). */
  neural_voice?: boolean;
  demo_otp: boolean;
}

export interface Stats {
  total: number;
  crop: number;
  livestock: number;
  healthy: number;
  needs_attention: number;
  offline: number;
  cloud: number;
  last_check_at: string | null;
}

/** Values accepted by src/zone1_edge/multimodal/sensor_expert.py */
export type SensorLevel = "normal" | "low" | "very_low";

export interface SensorReading {
  temperature: number;
  activity: SensorLevel;
  feed_intake: SensorLevel;
}

export interface HistoryItem {
  id: number;
  created_at: string;
  domain: Domain;
  route: Route;
  condition: string;
  certainty: string | null;
  confidence: number;
  summary: string;
  farmer_text?: string;
  has_image: boolean;
}

export interface Prediction {
  label: string;
  confidence: number;
}

export interface Diagnosis {
  id: number;
  created_at: string;
  domain: Domain;
  route: Route;
  prediction: string | null;
  condition: string;
  certainty: string | null;
  confidence: number;
  visual_confidence: number;
  evidence_agreement?: "high" | "medium" | "low" | null;
  summary: string;
  actions: string[];
  warning: string;
  safety_note?: string;
  top_predictions: Prediction[];
  reason?: string;
  context?: { season?: string | null; region?: string | null; note?: string | null };
  quality_flag?: "ok" | "warn";
  vision_backend?: string;
  advisory_backend?: string;
  farmer_text: string;
  expert_consultation_recommended?: boolean;
  /** Cloud advisor failed or answered "unknown"; condition is the vision model's best guess. */
  cloud_fallback?: boolean;
  /** Verified offline advice for the same label (cloud results only); its sentences have Hindi. */
  kb_advice?: { summary?: string; actions?: string[]; warning?: string; safety_note?: string; context_note?: string } | null;
  citations: string[];
  citation_check?: { cited_doc_ids?: string[]; farm_history_refs?: string[]; citations_valid?: boolean };
  weather?: {
    source?: string;
    temperature_c?: number;
    relative_humidity_pct?: number;
    precipitation_last_7d_mm?: number;
  } | null;
  has_image: boolean;
  /** Zone 1 uncertainty: OOD suspicion + prediction set (calibrated conformal when available). */
  uncertainty?: {
    ood_suspect?: boolean;
    top1?: number;
    margin?: number;
    norm_entropy?: number;
    prediction_set?: { labels: string[]; size: number; calibrated: boolean; coverage_target: number | null };
  } | null;
  /** Names of the cloud-advisory guardrails that fired (e.g. "dosage_redacted:1", "ungrounded_abstain"). */
  guardrails?: string[];
  retrieval?: { supported?: boolean; top_score?: number | null; backend?: string | null; n_docs?: number };
}

/** Hindi advisory text from GET /diagnoses/{id}/translation (IndicTrans2, cached server-side). */
export type Translation =
  | { available: true; summary: string; warning: string; safety_note: string; context_note: string; actions: string[]; model: string }
  | { available: false; reason: string };

export type PipelineStage = "vision" | "gate" | "knowledge" | "cloud";

export type DiagnosisEvent =
  | { type: "stage"; stage: PipelineStage; status: "active" | "done" | "error"; domain?: Domain; prediction?: string; route?: Route; confidence?: number }
  | { type: "rejected"; reason: string }
  | { type: "error"; message: string }
  | { type: "result"; data: Diagnosis };

export interface DiagnosisInput {
  image: Blob & { name?: string };
  domain: DomainChoice;
  farmerText: string;
  sensor?: SensorReading | null;
  season?: string | null;
}

export type AlertSeverity = "low" | "medium" | "high";

/** One entry of GET /alerts. Precautions come from the offline knowledge base. */
export interface RegionAlert {
  id: string;
  source: "admin" | "outbreak" | "season";
  severity: AlertSeverity;
  domain?: Domain | null;
  region?: string | null;
  // outbreak / season
  condition?: string;
  cases?: number;
  farms?: number;
  last_seen?: string;
  window_days?: number;
  description?: string;
  precautions?: string[];
  watch_for?: string;
  safety_critical?: boolean;
  /** Outbreak built only from the viewing farmer's own checks. */
  own_farm_only?: boolean;
  // admin broadcast
  title?: string;
  message?: string;
  title_hi?: string | null;
  message_hi?: string | null;
  created_at?: string;
  expires_at?: string | null;
}

export interface AlertsResponse {
  region: string | null;
  season: string;
  generated_at: string;
  alerts: RegionAlert[];
  seasonal: RegionAlert[];
  counts: { high: number; total: number };
}

export interface AskResult {
  answer: string;
  lang: "en" | "hi";
  backend: "gemini" | "knowledge_base";
  sources: string[];
  translated: boolean;
  answer_en?: string;
  /** Knowledge-base answer as English sentences (the app swaps in hand-written Hindi when available). */
  answer_parts?: string[];
}
