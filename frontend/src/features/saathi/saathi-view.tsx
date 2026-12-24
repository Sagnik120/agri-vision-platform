"use client";

/**
 * Kisan Saathi — one assistant, two clear ways to use it:
 *
 *   Talk  — a real spoken conversation. Saathi reads every reply out in full (sentence by sentence, so
 *           long answers never time out), then listens. If it hears nothing or can't understand, it says
 *           so out loud and listens again, like a person would; after two misses it waits for a tap.
 *   Type  — a normal chat (WhatsApp-style). Nothing plays by itself; every reply has a 🔊 button and the
 *           mic in the composer types for you.
 *
 * The opening is the same in both: Saathi introduces itself, asks the language (spoken or tapped),
 * gives a one-line tour that can be skipped, then the farmer can ask anything. All understanding of
 * the actual questions (topic jumps, "repeat that", "I didn't get it", wrong photo, unsafe requests)
 * happens on the server; this screen only runs the conversation loop.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight, Camera, ExternalLink, History, ImagePlus, Keyboard, Loader2, MessageSquarePlus, Mic, Phone, SendHorizontal,
  ShieldAlert, SkipForward, Square, Volume2, X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { saathiApi } from "@/core/api/farm-cycle";
import type { SaathiReply, SaathiSource } from "@/core/farm-cycle-types";
import { parseLanguage, useListener, useSpeaker } from "@/features/voice/speech";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { ReplyCard } from "./cards";

type Lang = "en" | "hi";
type Mode = "voice" | "chat";
type Phase = "idle" | "speaking" | "listening" | "thinking" | "waiting";
interface Turn { role: "user" | "assistant"; content: string; reply?: Partial<SaathiReply>; image?: string; pending?: boolean; local?: boolean }

const T = {
  en: {
    talk: "Talk", type: "Type", talkHint: "Saathi speaks and listens", typeHint: "Chat by typing",
    listening: "Listening… speak now", speaking: "Saathi is speaking", thinking: "Thinking…", waiting: "Tap the mic to speak",
    skip: "Skip", stop: "Stop", attach: "Send a photo", photoFor: "Photo for", crop: "crop / leaf", animal: "animal",
    photoTip: "Clear photo in daylight — one leaf, or the affected part of the animal.",
    checking: "Checking the photo…", open: "Open", call: "Call", newChat: "New chat", past: "Past chats", noPast: "No past chats yet.",
    play: "Listen", micDenied: "Microphone is blocked. Allow it in the browser settings, or switch to Type.",
    noMic: "This browser can't listen. Use Chrome or Edge to talk, or type your question.",
    noVoice: "This device has no voice for this language, so I'm showing answers on screen only.",
    heardNothing: "Sorry, I didn't hear anything. Please say it again.",
    heardNothing2: "I'll wait. Tap the mic whenever you're ready, or type below.",
    start: "Start", startTalk: "Talk to Saathi", startType: "Type instead",
    placeholder: "Ask anything… e.g. where should I sell my wheat?",
    disclaimer: "Guidance only — for serious disease or any medicine dose, consult your KVK or vet.", terms: "Terms",
    tryAsking: "You can ask",
  },
  hi: {
    talk: "बोलें", type: "लिखें", talkHint: "साथी बोलेगा और सुनेगा", typeHint: "लिखकर बात करें",
    listening: "सुन रहा हूँ… अब बोलिए", speaking: "साथी बोल रहा है", thinking: "सोच रहा हूँ…", waiting: "बोलने के लिए माइक दबाएं",
    skip: "छोड़ें", stop: "रोकें", attach: "फोटो भेजें", photoFor: "फोटो किसकी", crop: "फसल / पत्ती", animal: "पशु",
    photoTip: "दिन की रोशनी में साफ़ फोटो — एक पत्ती, या पशु का खराब हिस्सा।",
    checking: "फोटो जाँच रहा हूँ…", open: "खोलें", call: "कॉल करें", newChat: "नई बातचीत", past: "पुरानी बातें", noPast: "अभी कोई पुरानी बातचीत नहीं।",
    play: "सुनें", micDenied: "माइक बंद है। ब्राउज़र सेटिंग में चालू करें, या 'लिखें' चुनें।",
    noMic: "यह ब्राउज़र सुन नहीं सकता। बोलने के लिए Chrome या Edge खोलें, या लिखकर पूछें।",
    noVoice: "इस फोन/कंप्यूटर में इस भाषा की आवाज़ नहीं है, इसलिए जवाब स्क्रीन पर दिखा रहा हूँ।",
    heardNothing: "माफ़ कीजिए, कुछ सुनाई नहीं दिया। कृपया फिर से बोलिए।",
    heardNothing2: "मैं इंतज़ार करता हूँ। जब तैयार हों, माइक दबाएं या नीचे लिखें।",
    start: "शुरू करें", startTalk: "साथी से बात करें", startType: "लिखकर पूछें",
    placeholder: "कुछ भी पूछें… जैसे: गेहूं कहाँ बेचूँ?",
    disclaimer: "सलाह जानकारी के लिए है — गंभीर रोग या दवा की मात्रा के लिए KVK / पशु-चिकित्सक से मिलें।", terms: "शर्तें",
    tryAsking: "आप पूछ सकते हैं",
  },
};

const STARTERS: Record<Lang, string[]> = {
  en: ["Which crop should I grow this season?", "Wheat price in my mandi", "Will it rain this week?",
       "Which government schemes can I get?", "My cow is not eating", "How can I earn more from my farm?"],
  hi: ["इस मौसम में कौन सी फसल उगाऊं?", "मेरी मंडी में गेहूं का भाव", "क्या इस हफ्ते बारिश होगी?",
       "मुझे कौन सी सरकारी योजनाएं मिल सकती हैं?", "मेरी गाय खाना नहीं खा रही", "खेती से कमाई कैसे बढ़ाएं?"],
};
const HELPLINES = [["Tele-MANAS", "14416"], ["Kisan Call Centre", "18001801551"], ["Emergency", "112"]];

const LANG_KEY = "agrivision.saathi.langChosen";
const MODE_KEY = "agrivision.saathi.mode";
const noop = () => () => {};
const newSessionId = () => Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, "0")).join("");

const askLang = (first: string) =>
  `Namaste${first ? ` ${first} ji` : ""}! I am Kisan Saathi, your farming companion. Which language would you like to talk in — Hindi or English?\n` +
  `नमस्ते${first ? ` ${first} जी` : ""}! मैं किसान साथी हूँ। आप हिंदी में बात करेंगे या अंग्रेज़ी में?`;
const INTRO: Record<Lang, (first: string, again: boolean) => string> = {
  en: (f, again) => `${again ? `Namaste${f ? ` ${f} ji` : ""}! I am Kisan Saathi. ` : "Great, let's talk in English. "}` +
    "I can tell you mandi prices and the weather, suggest which crop to grow, find government schemes for you, track your crops, " +
    "and check a sick crop or animal from a photo. What would you like to know?",
  hi: (f, again) => `${again ? `नमस्ते${f ? ` ${f} जी` : ""}! मैं किसान साथी हूँ। ` : "ठीक है, हिंदी में बात करते हैं। "}` +
    "मैं मंडी भाव और मौसम बता सकता हूँ, कौन सी फसल लगाएं यह सुझा सकता हूँ, आपके लिए सरकारी योजनाएं ढूंढ सकता हूँ, फसल का हिसाब रख सकता हूँ, " +
    "और फोटो से बीमार फसल या पशु की जाँच कर सकता हूँ। बताइए, क्या जानना है?",
};
const LANG_RETRY = "Sorry, I didn't catch that. Please say Hindi or English. · माफ़ कीजिए, समझ नहीं आया। हिंदी या अंग्रेज़ी बोलिए।";

/** Split a reply into sentence-sized pieces so each voice request is quick and nothing is cut off. */
function chunks(text: string): string[] {
  const parts = text.replace(/\*\*/g, "").split(/(?<=[.!?।])\s+|\n+/).map((s) => s.trim()).filter(Boolean);
  const out: string[] = [];
  for (const p of parts) {
    const last = out[out.length - 1];
    if (last && last.length + p.length < 180) out[out.length - 1] = `${last} ${p}`;
    else out.push(p);
  }
  return out;
}

/** Minimal formatting: **bold** and line breaks; everything else is plain text (no HTML injection). */
function Rich({ text }: { text: string }) {
  return (
    <div className="leading-relaxed whitespace-pre-line text-ink">
      {text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
        part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : <span key={i}>{part}</span>)}
    </div>
  );
}

function Sources({ sources, hi }: { sources: SaathiSource[]; hi: boolean }) {
  if (!sources?.length) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5">
      <span className="text-xs font-bold text-ink-3">{hi ? "स्रोत" : "Sources"}:</span>
      {sources.map((s) =>
        s.url ? (
          <a key={s.id} href={s.url} target="_blank" rel="noreferrer noopener"
             className="inline-flex items-center gap-1 rounded-full border border-line bg-paper px-2 py-0.5 text-xs font-semibold text-leaf hover:bg-leaf-50">
            {s.title.slice(0, 40)} <ExternalLink className="size-3" />
          </a>
        ) : <span key={s.id} className="rounded-full border border-line bg-paper px-2 py-0.5 text-xs font-semibold text-ink-2">{s.title.slice(0, 40)}</span>,
      )}
    </div>
  );
}

function Bubble({ turn, last, lang, onPhotoAction, onQuick, onPlay }: {
  turn: Turn; last: boolean; lang: Lang; onPhotoAction: (c: "use_detected" | "cancel") => void; onQuick: (s: string) => void; onPlay: () => void;
}) {
  const { n } = useI18n();
  const c = T[lang];
  if (turn.role === "user") {
    return (
      <div className="ml-auto max-w-[85%]">
        {/* eslint-disable-next-line @next/next/no-img-element -- local blob preview, nothing to optimise */}
        {turn.image && <img src={turn.image} alt="" className="mb-1 ml-auto max-h-48 rounded-2xl border border-line object-cover" />}
        <div className="rounded-2xl rounded-br-md bg-leaf px-4 py-2.5 text-white">{turn.content}</div>
      </div>
    );
  }
  const r = turn.reply ?? {};
  const quick = r.quick_replies ?? r.suggestions ?? [];
  return (
    <div className="max-w-[94%] sm:max-w-[86%]">
      <Card className={cn("relative rounded-2xl rounded-bl-md p-4 pr-11", r.safety && "border-brick/30 bg-brick-50/40")}>
        <button onClick={onPlay} aria-label={c.play} title={c.play}
                className="absolute top-2.5 right-2.5 flex size-8 items-center justify-center rounded-full text-ink-3 hover:bg-paper-2 hover:text-leaf">
          <Volume2 className="size-4" />
        </button>
        {r.safety && <p className="mb-2 flex items-center gap-1.5 text-xs font-bold text-brick uppercase"><ShieldAlert className="size-3.5" /> {lang === "hi" ? "सुरक्षा" : "Safety"}</p>}
        <Rich text={n(turn.content)} />
        {r.card && <ReplyCard card={r.card} />}
        {r.safety?.category === "self_harm" && (
          <div className="mt-3 flex flex-wrap gap-2">
            {HELPLINES.map(([name, num]) => (
              <a key={num} href={`tel:${num}`} className="inline-flex items-center gap-1.5 rounded-full bg-brick px-3 py-1.5 text-sm font-bold text-white">
                <Phone className="size-3.5" /> {name} {num}
              </a>
            ))}
          </div>
        )}
        {r.action?.href && <Button href={r.action.href} size="sm" variant="soft" className="mt-3">{c.open} <ArrowRight /></Button>}
        {last && !!r.photo_actions?.length && (
          <div className="mt-3 flex flex-wrap gap-2">
            {r.photo_actions.map((a) => (
              <Button key={a.choice} size="sm" variant={a.choice === "use_detected" ? "primary" : "outline"} onClick={() => onPhotoAction(a.choice)}>{a.label}</Button>
            ))}
          </div>
        )}
        <Sources sources={r.sources ?? []} hi={lang === "hi"} />
      </Card>
      {last && !!quick.length && (
        <div className="mt-2 flex flex-wrap gap-2">
          {quick.map((s) => (
            <button key={s} onClick={() => onQuick(s)}
                    className="rounded-full border border-leaf-100 bg-surface px-3 py-1.5 text-sm font-semibold text-leaf transition-colors hover:bg-leaf-50">{s}</button>
          ))}
        </div>
      )}
    </div>
  );
}

/** The big round control in Talk mode: shows what Saathi is doing and is the one thing to tap. */
function VoiceOrb({ phase, lang, interim, onTap, onSkip }: { phase: Phase; lang: Lang; interim: string; onTap: () => void; onSkip: () => void }) {
  const c = T[lang];
  const label = { idle: c.waiting, waiting: c.waiting, speaking: c.speaking, listening: interim || c.listening, thinking: c.thinking }[phase];
  return (
    <div className="flex flex-col items-center gap-3 py-2">
      <div className="relative">
        {(phase === "listening" || phase === "speaking") && (
          <motion.span aria-hidden className={cn("absolute inset-0 rounded-full", phase === "listening" ? "bg-ochre/30" : "bg-leaf/25")}
                       animate={{ scale: [1, 1.45, 1], opacity: [0.7, 0, 0.7] }} transition={{ repeat: Infinity, duration: 1.6 }} />
        )}
        <button onClick={onTap} aria-label={phase === "listening" ? c.stop : c.talk}
                className={cn("relative flex size-20 items-center justify-center rounded-full text-white shadow-[var(--shadow-lift)] transition-colors",
                  phase === "listening" ? "bg-ochre" : phase === "speaking" ? "bg-leaf-700" : "bg-leaf hover:bg-leaf-700")}>
          {phase === "thinking" ? <Loader2 className="size-8 animate-spin" /> : phase === "listening" ? <Square className="size-7" /> : phase === "speaking" ? <Volume2 className="size-8" /> : <Mic className="size-8" />}
        </button>
      </div>
      <p className="min-h-6 max-w-md text-center text-sm font-semibold text-ink-2" aria-live="polite">{label}</p>
      {phase === "speaking" && (
        <button onClick={onSkip} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-4 py-1.5 text-sm font-bold text-ink-2 hover:border-leaf hover:text-leaf">
          <SkipForward className="size-4" /> {c.skip}
        </button>
      )}
    </div>
  );
}

export function SaathiView() {
  const { lang, setLang } = useI18n();
  const { farmer } = useSession();
  const qc = useQueryClient();
  const first = (farmer?.name ?? "").split(" ")[0];

  const storedMode = useSyncExternalStore(noop, () => (window.localStorage.getItem(MODE_KEY) as Mode | null) ?? "voice", () => "voice" as Mode);
  const [modeNow, setModeNow] = useState<Mode | null>(null);
  const mode: Mode = modeNow ?? storedMode;
  const langChosenBefore = useSyncExternalStore(noop, () => !!window.localStorage.getItem(LANG_KEY), () => false);

  const [started, setStarted] = useState(false);
  const [awaitingLang, setAwaitingLang] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const [showPast, setShowPast] = useState(false);
  const [expectPhoto, setExpectPhoto] = useState<"crop" | "livestock" | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [notice, setNotice] = useState<string | null>(null);
  const [input, setInputState] = useState<string | null>(null);
  const urlQ = useSyncExternalStore(noop, () => new URLSearchParams(window.location.search).get("q") ?? "", () => "");
  const inputValue = input ?? urlQ.slice(0, 500);

  const endRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const modeRef = useRef<Mode>(mode);
  const runRef = useRef(0); // bumps on every interruption so stale async loops stop
  const missesRef = useRef(0);
  const listener = useListener();
  const speaker = useSpeaker();
  const sessions = useQuery({ queryKey: ["saathi-sessions"], queryFn: saathiApi.sessions, enabled: showPast });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, phase]);

  const c = T[lang];
  const sid = () => {
    if (session) return session;
    const s = newSessionId();
    setSession(s);
    return s;
  };
  const push = (...ts: Turn[]) => setTurns((xs) => [...xs.filter((x) => !x.pending), ...ts]);

  // ---------------------------------------------------------------- voice loop
  const interrupt = () => {
    runRef.current++;
    speaker.stop();
    listener.stop();
  };

  /** Speak the whole text, piece by piece. Returns false if interrupted. */
  const say = async (text: string, l: Lang) => {
    const my = runRef.current;
    setPhase("speaking");
    for (const part of chunks(text)) {
      if (my !== runRef.current) return false;
      // Mixed replies (the bilingual opening) are read by the voice that matches each piece.
      await speaker.speak(part, /[\u0900-\u097F]/.test(part) ? "hi" : l);
    }
    if (speaker.engine === "none") setNotice(T[l].noVoice);
    return my === runRef.current;
  };

  /** Listen once; handle silence like a person would. Returns the heard text or null. */
  const hear = async (l: Lang): Promise<string | null> => {
    const my = runRef.current;
    if (!listener.supported) {
      setNotice(T[l].noMic);
      setPhase("waiting");
      return null;
    }
    setPhase("listening");
    const out = await listener.listen(l);
    if (my !== runRef.current) return null;
    if ("text" in out && out.text) {
      missesRef.current = 0;
      return out.text;
    }
    const err = "error" in out ? out.error : "no-speech";
    if (err === "aborted") return null;
    if (err === "denied") {
      setNotice(T[l].micDenied);
      setPhase("waiting");
      return null;
    }
    missesRef.current++;
    if (missesRef.current >= 2) {
      missesRef.current = 0;
      push({ role: "assistant", content: T[l].heardNothing2, local: true });
      await say(T[l].heardNothing2, l);
      setPhase("waiting");
      return null;
    }
    push({ role: "assistant", content: T[l].heardNothing, local: true });
    if (!(await say(T[l].heardNothing, l))) return null;
    return hear(l);
  };

  /** After Saathi has something to say: speak it (Talk mode), then listen and continue. */
  const converse = async (text: string, l: Lang, listenAfter = true) => {
    if (modeRef.current !== "voice") {
      setPhase("idle");
      return;
    }
    if (!(await say(text, l))) return;
    if (!listenAfter) {
      setPhase("waiting");
      return;
    }
    const heard = await hear(l);
    if (heard) onHeard(heard, l);
  };

  const onHeard = (heard: string, l: Lang) => {
    if (awaitingLangRef.current) return chooseLang(heard, true);
    submit(heard, l);
  };

  // ---------------------------------------------------------------- opening
  const awaitingLangRef = useRef(false);
  const begin = (m: Mode) => {
    switchMode(m);
    setStarted(true);
    missesRef.current = 0;
    if (langChosenBefore) {
      const text = INTRO[lang](first, true);
      push({ role: "assistant", content: text, local: true, reply: { quick_replies: STARTERS[lang].slice(0, 4) } });
      void converse(text, lang);
    } else {
      const text = askLang(first);
      awaitingLangRef.current = true;
      setAwaitingLang(true);
      push({ role: "assistant", content: text, local: true, reply: { quick_replies: ["हिंदी", "English"] } });
      void converse(text, "en");
    }
  };

  const chooseLang = (answer: string, spoken = false) => {
    const l = parseLanguage(answer) ?? (/^en/i.test(answer) ? "en" : /हिं|^hi/i.test(answer) ? "hi" : null);
    if (spoken) push({ role: "user", content: answer });
    if (!l) {
      push({ role: "assistant", content: LANG_RETRY, local: true, reply: { quick_replies: ["हिंदी", "English"] } });
      void converse(LANG_RETRY, "en");
      return;
    }
    awaitingLangRef.current = false;
    setAwaitingLang(false);
    setLang(l);
    window.localStorage.setItem(LANG_KEY, "1");
    const text = INTRO[l](first, false);
    push({ role: "assistant", content: text, local: true, reply: { quick_replies: STARTERS[l].slice(0, 4) } });
    void converse(text, l);
  };

  // ---------------------------------------------------------------- server calls
  const onReply = (r: SaathiReply) => {
    const l = (r.lang ?? lang) as Lang;
    if (r.lang && r.lang !== lang) setLang(r.lang);
    setExpectPhoto(r.expect_photo ?? null);
    push({ role: "assistant", content: r.answer, reply: r });
    qc.invalidateQueries({ queryKey: ["saathi-sessions"] });
    // Waiting for a photo or a button choice: speak, but don't open the mic.
    void converse(r.answer, l, !r.expect_photo && !r.photo_actions?.length);
  };
  const onFail = (e: Error) => {
    const msg = e.message || (lang === "hi" ? "कुछ गड़बड़ हुई, फिर से कोशिश करें।" : "Something went wrong. Please try again.");
    push({ role: "assistant", content: msg, local: true });
    void converse(msg, lang, false);
  };

  const send = useMutation({ mutationFn: ({ text, l }: { text: string; l: Lang }) => saathiApi.chat(text, l, sid()), onSuccess: (r) => { setSession(r.session_id); onReply(r); }, onError: onFail });
  const photo = useMutation({
    mutationFn: (file: File) => saathiApi.photo(file, sid(), lang, expectPhoto),
    onSuccess: (r) => { if (r.status === "diagnosed") qc.invalidateQueries({ queryKey: ["history"] }); onReply(r); },
    onError: onFail,
  });
  const confirmPhoto = useMutation({ mutationFn: (choice: "use_detected" | "cancel") => saathiApi.photoConfirm(sid(), choice, lang), onSuccess: onReply, onError: onFail });
  const busy = send.isPending || photo.isPending || confirmPhoto.isPending;

  const submit = (text: string, l: Lang = lang) => {
    const msg = text.trim().slice(0, 1000);
    if (!msg || busy) return;
    if (!started) setStarted(true);
    if (awaitingLangRef.current) {
      push({ role: "user", content: msg });
      return chooseLang(msg);
    }
    if (/^📷/.test(msg) || /^(send a photo|फोटो भेजें)$/i.test(msg)) {
      fileRef.current?.click();
      return;
    }
    interrupt();
    setNotice(null);
    setPhase("thinking");
    push({ role: "user", content: msg }, { role: "assistant", content: "", pending: true });
    setInputState("");
    send.mutate({ text: msg, l });
  };

  const onFile = (f: File | undefined) => {
    if (fileRef.current) fileRef.current.value = "";
    if (!f || busy) return;
    if (f.size > 8 * 1024 * 1024) return onFail(new Error(lang === "hi" ? "फोटो बहुत बड़ी है (8 MB से कम रखें)।" : "Photo is too large (keep it under 8 MB)."));
    interrupt();
    setStarted(true);
    setPhase("thinking");
    push({ role: "user", content: `📷 ${expectPhoto === "livestock" ? c.animal : expectPhoto === "crop" ? c.crop : c.attach}`, image: URL.createObjectURL(f) },
         { role: "assistant", content: "", pending: true });
    photo.mutate(f);
  };

  // ---------------------------------------------------------------- controls
  const switchMode = (m: Mode) => {
    modeRef.current = m;
    setModeNow(m);
    window.localStorage.setItem(MODE_KEY, m);
    if (m === "chat") {
      interrupt();
      setPhase("idle");
    }
  };

  const orbTap = async () => {
    if (phase === "listening") return interrupt(), setPhase("waiting");
    if (phase === "thinking") return;
    interrupt();
    missesRef.current = 0;
    const l: Lang = awaitingLangRef.current ? "hi" : lang;
    const heard = await hear(l);
    if (heard) onHeard(heard, l);
  };

  const skip = async () => {
    interrupt();
    if (modeRef.current !== "voice") return;
    const heard = await hear(awaitingLangRef.current ? "hi" : lang);
    if (heard) onHeard(heard, lang);
  };

  const composerMic = async () => {
    if (listener.listening) return interrupt();
    interrupt();
    const out = await listener.listen(lang);
    if ("text" in out && out.text) submit(out.text);
    else if ("error" in out && out.error === "denied") setNotice(c.micDenied);
  };

  const play = (text: string) => {
    interrupt();
    void say(text, lang).then(() => setPhase(modeRef.current === "voice" ? "waiting" : "idle"));
  };

  const newChat = () => {
    interrupt();
    setTurns([]);
    setSession(null);
    setExpectPhoto(null);
    setStarted(false);
    setPhase("idle");
    setNotice(null);
  };

  const openSession = async (id: string) => {
    interrupt();
    const s = await saathiApi.session(id);
    setSession(id);
    setStarted(true);
    setTurns(s.messages.map((m) => ({
      role: m.role, content: m.content,
      reply: m.meta ? { answered_by: m.meta.answered_by, sources: m.meta.sources ?? [], intent: m.meta.intent, card: m.meta.card ?? null } : undefined,
    })));
    setShowPast(false);
    setPhase(modeRef.current === "voice" ? "waiting" : "idle");
  };

  const lastIdx = turns.length - 1;

  return (
    <div className="mx-auto flex max-w-4xl flex-col">
      {/* Header: identity + the one big choice (Talk / Type). Chat housekeeping sits apart, quietly. */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex size-11 items-center justify-center rounded-xl bg-leaf text-white"><Mic className="size-5" /></span>
          <div>
            <h1 className="text-2xl font-semibold">{lang === "hi" ? "किसान साथी" : "Kisan Saathi"}</h1>
            <p className="text-sm text-ink-3">{lang === "hi" ? "फसल, पशु, भाव, मौसम, योजनाएं — कुछ भी पूछें" : "Crops, animals, prices, weather, schemes — ask anything"}</p>
          </div>
        </div>
        <div role="radiogroup" aria-label="Mode" className="inline-flex rounded-2xl border border-line bg-surface p-1 shadow-[var(--shadow-soft)]">
          {(["voice", "chat"] as Mode[]).map((m) => (
            <button key={m} role="radio" aria-checked={mode === m} onClick={() => switchMode(m)}
                    className={cn("flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-bold transition-colors",
                      mode === m ? "bg-leaf text-paper" : "text-ink-2 hover:bg-paper-2")}>
              {m === "voice" ? <Mic className="size-4" /> : <Keyboard className="size-4" />}
              <span className="text-left leading-tight">{m === "voice" ? c.talk : c.type}
                <span className={cn("block text-[0.65rem] font-semibold", mode === m ? "text-leaf-100" : "text-ink-3")}>{m === "voice" ? c.talkHint : c.typeHint}</span>
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="mb-3 flex items-center justify-end gap-1 border-b border-line pb-3">
        <Button variant="ghost" size="sm" onClick={() => setShowPast((s) => !s)} aria-expanded={showPast}><History /> {c.past}</Button>
        <Button variant="ghost" size="sm" onClick={newChat}><MessageSquarePlus /> {c.newChat}</Button>
      </div>

      <AnimatePresence>
        {showPast && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <Card className="mb-4 max-h-64 overflow-y-auto p-2">
              {sessions.isPending && <p className="px-3 py-2 text-sm text-ink-3">…</p>}
              {(sessions.data?.sessions ?? []).map((s) => (
                <button key={s.session_id} onClick={() => openSession(s.session_id)}
                        className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-paper-2">
                  <span className="truncate font-semibold">{s.title}</span>
                  <span className="shrink-0 text-xs text-ink-3">{s.updated_at.slice(0, 10)}</span>
                </button>
              ))}
              {sessions.data && !sessions.data.sessions.length && <p className="px-3 py-2 text-sm text-ink-3">{c.noPast}</p>}
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {notice && (
        <p role="status" className="mb-3 flex items-start justify-between gap-2 rounded-xl border border-ochre-100 bg-ochre-50 px-4 py-2 text-sm text-ink-2">
          {notice}<button onClick={() => setNotice(null)} aria-label="Dismiss"><X className="size-4" /></button>
        </p>
      )}

      <div className="flex min-h-[46vh] flex-col gap-4">
        {!started && (
          <div className="rounded-3xl border border-line bg-surface p-6 text-center sm:p-10">
            <span className="mx-auto flex size-16 items-center justify-center rounded-full bg-leaf-50 text-leaf"><Mic className="size-7" /></span>
            <h2 className="mt-4 text-2xl font-semibold sm:text-3xl">{lang === "hi" ? `नमस्ते${first ? ` ${first} जी` : ""}! मैं किसान साथी हूँ।` : `Namaste${first ? ` ${first} ji` : ""}! I'm Kisan Saathi.`}</h2>
            <p className="mx-auto mt-2 max-w-lg text-ink-2">
              {lang === "hi" ? "खेती का साथी — बोलकर या लिखकर, हिंदी या अंग्रेज़ी में। फोटो भेजकर बीमार फसल या पशु की जाँच भी।"
                             : "Your farming companion — talk or type, in Hindi or English. Send a photo to check a sick crop or animal."}
            </p>
            <div className="mt-6 flex flex-col justify-center gap-3 sm:flex-row">
              <Button size="lg" onClick={() => begin("voice")}><Mic /> {c.startTalk}</Button>
              <Button size="lg" variant="outline" onClick={() => begin("chat")}><Keyboard /> {c.startType}</Button>
            </div>
            {!listener.supported && <p className="mt-3 text-xs text-ink-3">{c.noMic}</p>}
          </div>
        )}
        {turns.map((turn, i) => (
          <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex">
            {turn.pending ? (
              <p className="flex items-center gap-2 rounded-2xl border border-line bg-surface px-4 py-3 text-sm text-ink-3">
                <Loader2 className="size-4 animate-spin" /> {photo.isPending ? c.checking : c.thinking}
              </p>
            ) : (
              <Bubble turn={turn} lang={lang} last={i === lastIdx} onPlay={() => play(turn.content)}
                      onQuick={(s) => (awaitingLang ? (push({ role: "user", content: s }), chooseLang(s)) : submit(s))}
                      onPhotoAction={(ch) => { interrupt(); push({ role: "assistant", content: "", pending: true }); confirmPhoto.mutate(ch); }} />
            )}
          </motion.div>
        ))}
        <div ref={endRef} />
      </div>

      <div className="sticky bottom-24 mt-4 lg:bottom-4">
        {expectPhoto && (
          <div className="mb-2 flex items-center justify-between gap-2 rounded-xl border border-leaf-100 bg-leaf-50 px-3 py-2 text-sm text-leaf">
            <button onClick={() => fileRef.current?.click()} className="flex items-center gap-2 text-left">
              <Camera className="size-4 shrink-0" /> <span>{c.photoFor}: <b>{expectPhoto === "livestock" ? c.animal : c.crop}</b> — {c.photoTip}</span>
            </button>
            <button onClick={() => setExpectPhoto(null)} aria-label="Dismiss"><X className="size-4" /></button>
          </div>
        )}
        <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" className="hidden"
               onChange={(e) => onFile(e.target.files?.[0])} aria-label={c.attach} />

        {mode === "voice" && started ? (
          <div className="rounded-3xl border border-line bg-surface/95 p-3 shadow-[var(--shadow-lift)] backdrop-blur">
            <VoiceOrb phase={busy ? "thinking" : phase} lang={lang} interim={listener.interim} onTap={orbTap} onSkip={skip} />
            <form onSubmit={(e) => { e.preventDefault(); submit(inputValue); }} className="mt-1 flex items-center gap-1.5 border-t border-line pt-2">
              <Button type="button" variant={expectPhoto ? "soft" : "ghost"} size="icon" onClick={() => fileRef.current?.click()} aria-label={c.attach}><ImagePlus /></Button>
              <input value={inputValue} onChange={(e) => setInputState(e.target.value)} maxLength={1000} placeholder={c.placeholder} aria-label={c.placeholder}
                     className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm outline-none" />
              <Button type="submit" size="icon" variant="ghost" disabled={!inputValue.trim() || busy} aria-label="Send"><SendHorizontal /></Button>
            </form>
          </div>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); submit(inputValue); }}
                className="flex items-end gap-1.5 rounded-2xl border border-line bg-surface p-2 shadow-[var(--shadow-lift)]">
            <Button type="button" variant={expectPhoto ? "soft" : "ghost"} size="icon" onClick={() => fileRef.current?.click()} aria-label={c.attach}
                    className={cn(expectPhoto && "animate-pulse")}><ImagePlus /></Button>
            <textarea value={inputValue} onChange={(e) => setInputState(e.target.value)} rows={1} maxLength={1000}
                      onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(inputValue); } }}
                      placeholder={listener.listening ? listener.interim || c.listening : c.placeholder}
                      className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-2 py-2.5 outline-none" aria-label={c.placeholder} />
            {listener.supported && (
              <Button type="button" variant={listener.listening ? "accent" : "ghost"} size="icon" onClick={composerMic} aria-label={lang === "hi" ? "बोलकर लिखें" : "Speak to type"}>
                {listener.listening ? <Square /> : <Mic />}
              </Button>
            )}
            <Button type="submit" size="icon" disabled={!inputValue.trim() || busy} aria-label="Send"><SendHorizontal /></Button>
          </form>
        )}
        <p className="mt-1.5 text-center text-[0.7rem] text-ink-3">
          {c.disclaimer} <Link href="/terms" className="underline">{c.terms}</Link>
        </p>
      </div>
    </div>
  );
}
