"use client";

/**
 * Speech in and out for the voice assistant — no LLM involved.
 *
 *  Out: the server's neural voice (edge-tts, hi-IN-SwaraNeural / en-IN-NeerjaNeural). If that fails,
 *       the device's own voice — but only one that really speaks the language: many desktops have no
 *       Hindi voice and would otherwise read Devanagari with an English voice (or stay silent).
 *  In:  the browser's Web Speech API (hi-IN / en-IN). Unsupported -> the UI falls back to typing.
 */

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

import { voiceApi } from "@/core/api/endpoints";
import type { Lang } from "@/core/i18n";

export type VoiceEngine = "neural" | "browser" | "none";

const DEVANAGARI_DIGITS = "०१२३४५६७८९";

export function useOnline() {
  return useSyncExternalStore(
    (cb) => {
      window.addEventListener("online", cb);
      window.addEventListener("offline", cb);
      return () => {
        window.removeEventListener("online", cb);
        window.removeEventListener("offline", cb);
      };
    },
    () => navigator.onLine,
    () => true,
  );
}

function browserVoice(lang: Lang): SpeechSynthesisVoice | null {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return null;
  const voices = window.speechSynthesis.getVoices();
  const want = lang === "hi" ? /^hi/i : /^en[-_]IN/i;
  return voices.find((v) => want.test(v.lang)) ?? (lang === "en" ? voices.find((v) => /^en/i.test(v.lang)) ?? null : null);
}

/** Speak with the device voice; resolves when done. False when no suitable voice exists. */
function speakWithBrowser(text: string, lang: Lang): Promise<boolean> {
  const voice = browserVoice(lang);
  if (!voice) return Promise.resolve(false);
  return new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text);
    u.voice = voice;
    u.lang = voice.lang;
    u.rate = lang === "hi" ? 0.9 : 0.95;
    // Some browsers never fire onend (long text, tab switch): cap the wait so nothing hangs.
    const cap = setTimeout(() => resolve(true), Math.max(8000, text.length * 140));
    u.onend = u.onerror = () => {
      clearTimeout(cap);
      resolve(true);
    };
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  });
}

/** Text for the voice: digits back to ASCII (TTS reads them better), no emoji / markdown. */
export function speakable(text: string) {
  return text
    .replace(/[०-९]/g, (d) => String(DEVANAGARI_DIGITS.indexOf(d)))
    .replace(/[\p{Extended_Pictographic}*#_`]/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function useSpeaker() {
  const [speaking, setSpeaking] = useState(false);
  const [engine, setEngine] = useState<VoiceEngine>("neural");
  const [muted, setMuted] = useState(false);
  const audio = useRef<HTMLAudioElement | null>(null);
  const abort = useRef<AbortController | null>(null);
  const neuralFailed = useRef(false);
  const token = useRef(0);
  // Resolves whatever is playing right now. Pausing audio fires no "ended" event, so without this
  // a stopped sentence would leave the conversation waiting forever.
  const finish = useRef<(() => void) | null>(null);

  const stop = useCallback(() => {
    token.current++;
    finish.current?.();
    finish.current = null;
    abort.current?.abort();
    audio.current?.pause();
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, []);

  useEffect(() => stop, [stop]);

  const playBlob = (blob: Blob, my: number) =>
    new Promise<void>((resolve) => {
      const url = URL.createObjectURL(blob);
      const el = audio.current ?? (audio.current = new Audio());
      let cap: ReturnType<typeof setTimeout> | undefined;
      const done = () => {
        clearTimeout(cap);
        if (finish.current === done) finish.current = null;
        URL.revokeObjectURL(url);
        el.onended = el.onerror = el.onloadedmetadata = null;
        resolve();
      };
      finish.current = done;
      // Never wait forever on a stalled stream: clip length + a margin (60 s until it is known).
      cap = setTimeout(done, 60_000);
      el.onloadedmetadata = () => {
        if (!Number.isFinite(el.duration)) return;
        clearTimeout(cap);
        cap = setTimeout(done, el.duration * 1000 + 3000);
      };
      el.src = url;
      el.onended = el.onerror = done;
      el.play().catch(done); // autoplay blocked -> don't hang the conversation
      if (my !== token.current) done();
    });

  /** Speak `text` in `lang`. Always resolves (even when muted or no voice exists). */
  const speak = useCallback(
    async (text: string, lang: Lang) => {
      const clean = speakable(text);
      if (!clean || muted) return;
      stop();
      const my = ++token.current;
      setSpeaking(true);
      try {
        if (!neuralFailed.current) {
          const ctrl = (abort.current = new AbortController());
          let timedOut = false;
          // A hung voice request used to leave the assistant on "speaking…" forever.
          const timer = setTimeout(() => {
            timedOut = true;
            ctrl.abort();
          }, 15_000);
          try {
            const blob = await voiceApi.tts(clean, lang, ctrl.signal);
            clearTimeout(timer);
            if (my !== token.current) return;
            setEngine("neural");
            await playBlob(blob, my);
            return;
          } catch (e) {
            clearTimeout(timer);
            if (my !== token.current) return;
            if ((e as Error).name === "AbortError" && !timedOut) return; // stopped by the farmer
            if (!timedOut) neuralFailed.current = true; // don't retry the server for every sentence
          }
        }
        const ok = await new Promise<boolean>((resolve) => {
          finish.current = () => resolve(true);
          void speakWithBrowser(clean, lang).then(resolve);
        });
        if (my === token.current) setEngine(ok ? "browser" : "none");
      } finally {
        if (my === token.current) setSpeaking(false);
      }
    },
    [muted, stop],
  );

  const toggleMute = useCallback(() => {
    stop();
    setMuted((m) => !m);
  }, [stop]);

  return { speak, stop, speaking, engine, muted, toggleMute };
}

// ---------------------------------------------------------------------------
// Speech recognition (browser)
// ---------------------------------------------------------------------------

interface RecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  start(): void;
  abort(): void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
}

function recognitionCtor(): (new () => RecognitionLike) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: new () => RecognitionLike; webkitSpeechRecognition?: new () => RecognitionLike };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export type ListenOutcome = { text: string } | { error: "no-speech" | "denied" | "unsupported" | "aborted" | "failed" };

export function useListener() {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const rec = useRef<RecognitionLike | null>(null);
  const supported = useSyncExternalStore(() => () => {}, () => recognitionCtor() !== null, () => false);

  const stop = useCallback(() => {
    rec.current?.abort();
    rec.current = null;
    setListening(false);
  }, []);

  useEffect(() => stop, [stop]);

  const listen = useCallback(
    (lang: Lang) =>
      new Promise<ListenOutcome>((resolve) => {
        const Ctor = recognitionCtor();
        if (!Ctor) return resolve({ error: "unsupported" });
        rec.current?.abort();
        const r = new Ctor();
        rec.current = r;
        r.lang = lang === "hi" ? "hi-IN" : "en-IN";
        r.interimResults = true;
        r.maxAlternatives = 1;
        r.continuous = false;
        let finalText = "";
        let outcome: ListenOutcome | null = null;
        r.onresult = (e) => {
          let live = "";
          for (let i = 0; i < e.results.length; i++) {
            const res = e.results[i];
            if (res.isFinal) finalText += res[0].transcript;
            else live += res[0].transcript;
          }
          setInterim(finalText + live);
        };
        r.onerror = (e) => {
          outcome = {
            error: e.error === "no-speech" ? "no-speech"
              : e.error === "not-allowed" || e.error === "service-not-allowed" ? "denied"
              : e.error === "aborted" ? "aborted" : "failed",
          };
        };
        r.onend = () => {
          if (rec.current === r) rec.current = null;
          setListening(false);
          setInterim("");
          const text = finalText.trim();
          resolve(text ? { text } : (outcome ?? { error: "no-speech" }));
        };
        setInterim("");
        setListening(true);
        try {
          r.start();
        } catch {
          setListening(false);
          resolve({ error: "failed" });
        }
      }),
    [],
  );

  return { supported, listening, interim, listen, stop };
}

// ---------------------------------------------------------------------------
// Understanding answers — simple bilingual keyword matching, deliberately no LLM
// ---------------------------------------------------------------------------

const norm = (s: string) => s.toLowerCase().normalize("NFC").replace(/[।.,!?]/g, " ").replace(/\s+/g, " ").trim();
/** Word match. Prefix mode (default) lets "पौध" match "पौधा"; whole mode stops "no" matching "now". */
const has = (s: string, words: string[], whole = false) =>
  words.some((w) => new RegExp(`(^|[^\\p{L}\\p{M}])${w}${whole ? "(?=$|[^\\p{L}\\p{M}])" : ""}`, "u").test(s));

export function parseLanguage(input: string): Lang | null {
  const s = norm(input);
  if (has(s, ["hindi", "हिंदी", "हिन्दी", "हिंदी में", "hindi me"])) return "hi";
  if (has(s, ["english", "angrezi", "अंग्रेज़ी", "अंग्रेजी", "इंग्लिश", "इंग्लिश में"])) return "en";
  return null;
}

export function parseDomain(input: string): "crop" | "livestock" | null {
  const s = norm(input);
  const livestock = ["livestock", "animal", "cattle", "cow", "buffalo", "goat", "sheep", "pashu", "janwar", "gaay", "gai", "bhains",
    "पशु", "जानवर", "मवेशी", "गाय", "भैंस", "बकरी", "भेड़", "बैल", "बछड़", "मुर्गी"];
  const crop = ["crop", "plant", "leaf", "leaves", "field", "farm", "fasal", "paudha", "patti", "kheti", "tomato", "potato", "wheat", "rice", "maize",
    "फसल", "फ़सल", "पौध", "पत्ती", "पत्ते", "खेत", "खेती", "टमाटर", "आलू", "गेहूं", "गेहूँ", "धान", "मक्का"];
  const l = has(s, livestock);
  const c = has(s, crop);
  return l && !c ? "livestock" : c && !l ? "crop" : null;
}

export function parseYesNo(input: string): boolean | null {
  const s = norm(input);
  if (has(s, ["no", "nahi", "nahin", "nope", "done", "finish", "bas", "नहीं", "नही", "ना", "बस", "खत्म"], true)) return false;
  if (has(s, ["yes", "haan", "han", "ha", "ji", "sure", "ok", "okay", "हाँ", "हां", "जी", "ठीक"], true)) return true;
  return null;
}

export function isSkip(input: string) {
  const s = norm(input);
  // Stems (छोड़ -> छोड़ें / छोड़ दो) match as prefixes; short words like "no" must match whole.
  return has(s, ["skip", "chhod", "chod", "pata nahi", "don't know", "dont know", "छोड़", "छोड", "पता नहीं", "नहीं पता", "मालूम नहीं"])
    || has(s, ["no", "nahi", "नहीं"], true);
}

export function parseLevel(input: string): "normal" | "low" | "very_low" | null {
  const s = norm(input);
  if (has(s, ["very low", "bahut kam", "bilkul", "not at all", "बहुत कम", "बिल्कुल"])) return "very_low";
  if (has(s, ["low", "less", "kam", "thoda", "कम", "थोड़ा"])) return "low";
  if (has(s, ["normal", "fine", "good", "theek", "thik", "samanya", "सामान्य", "ठीक", "अच्छा", "नॉर्मल"])) return "normal";
  return null;
}

const HINDI_UNITS: Record<string, number> = {
  "पैंतीस": 35, "छत्तीस": 36, "सैंतीस": 37, "अड़तीस": 38, "उनतालीस": 39, "चालीस": 40, "इकतालीस": 41, "बयालीस": 42, "तैंतालीस": 43,
};

/** "38.5", "३८.५", "38 point 5", "अड़तीस दशमलव पाँच" -> 38.5 */
export function parseTemperature(input: string): number | null {
  let s = input.replace(/[०-९]/g, (d) => String(DEVANAGARI_DIGITS.indexOf(d))).toLowerCase();
  s = s.replace(/\s*(point|दशमलव|पॉइंट)\s*/g, ".").replace(/,/g, ".");
  for (const [w, v] of Object.entries(HINDI_UNITS)) s = s.replace(w, String(v));
  s = s.replace(/\.\s*(पाँच|पांच|five)/g, ".5");
  const m = /(\d{2,3}(?:\.\d)?)/.exec(s);
  if (!m) return null;
  let v = parseFloat(m[1]);
  if (v >= 95 && v <= 110) v = +(((v - 32) * 5) / 9).toFixed(1); // said in Fahrenheit
  return v >= 35 && v <= 43 ? v : null;
}
