"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight, Beef, BookOpen, Camera, Keyboard, Mic, MicOff, RotateCcw, Send, Sparkles, Sprout, Square, Volume2, VolumeX,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ConfidenceRing } from "@/components/feedback/confidence-ring";
import { Badge, Card } from "@/components/ui/card";
import { alertsApi, diagnosisApi, voiceApi } from "@/core/api/endpoints";
import { greetingKey } from "@/core/format";
import { type Lang, type MessageKey, localizeDigits, translate } from "@/core/i18n";
import { REGION_HI, conditionHi, sentenceHi } from "@/core/i18n/content-hi";
import type { AlertsResponse, Diagnosis, Domain, SensorLevel, SensorReading } from "@/core/types";
import { describe, fetchForecast, usePlace } from "@/features/dashboard/weather-card";
import { PipelineTimeline } from "@/features/diagnosis/pipeline-timeline";
import { useDiagnosisRun, type RunState } from "@/features/diagnosis/use-diagnosis-run";
import { queryKeys } from "@/features/farm/queries";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import {
  isSkip, parseDomain, parseLanguage, parseLevel, parseTemperature, parseYesNo, useListener, useSpeaker,
} from "./speech";

type Who = "bot" | "you";
interface Bubble { id: number; who: Who; text: string; note?: string; image?: string }
interface Choice { label: string; value: string; icon?: typeof Sprout }
type Reply = { kind: "text"; text: string } | { kind: "photo"; file: File };
interface Ask { choices?: Choice[]; photo?: boolean; listenLang: Lang; freeText?: boolean }

class Cancelled extends Error {}

/** Condition / KB sentence / region in the conversation language (hand-written dictionary, no LLM). */
const condIn = (lang: Lang, c: string) => (lang === "hi" ? (conditionHi(c) ?? c) : c);
const textIn = (lang: Lang, s: string) => (lang === "hi" ? (sentenceHi(s) ?? s) : s);
const regionIn = (lang: Lang, r: string) => (lang === "hi" ? (REGION_HI[r] ?? r) : r);

function Orb({ mode }: { mode: "idle" | "speaking" | "listening" | "thinking" }) {
  return (
    <div className="relative flex size-14 shrink-0 items-center justify-center">
      <motion.span
        className={cn("absolute inset-0 rounded-full", mode === "listening" ? "bg-brick/30" : "bg-ochre/35")}
        animate={mode === "idle" ? { scale: 1, opacity: 0.4 } : { scale: [1, 1.35, 1], opacity: [0.6, 0.15, 0.6] }}
        transition={{ duration: mode === "thinking" ? 2.2 : 1.2, repeat: Infinity, ease: "easeInOut" }}
      />
      <span className={cn(
        "relative flex size-11 items-center justify-center rounded-full text-paper shadow-[var(--shadow-lift)]",
        mode === "listening" ? "bg-brick" : "bg-gradient-to-br from-ochre to-leaf",
      )}>
        {mode === "listening" ? <Mic className="size-5" /> : mode === "speaking" ? (
          <span className="flex h-4 items-end gap-0.5">
            {[0, 1, 2, 3].map((i) => (
              <motion.span key={i} className="w-0.5 rounded-full bg-paper" animate={{ height: [4, 14, 6, 12, 4] }} transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.12 }} />
            ))}
          </span>
        ) : <Sparkles className="size-5" />}
      </span>
    </div>
  );
}

function ResultCard({ d, lang }: { d: Diagnosis; lang: Lang }) {
  const { t, pct } = useI18n();
  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="rounded-2xl border border-line bg-surface p-4">
      <div className="flex items-center gap-4">
        <ConfidenceRing value={d.confidence} label={t("res.confidence")} className="shrink-0 scale-75" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={d.route === "cloud" ? "ochre" : "leaf"}>{d.route === "cloud" ? t("res.cloud") : t("res.local")}</Badge>
            <Badge>{d.domain === "crop" ? t("common.crop") : t("common.livestock")}</Badge>
          </div>
          <p className="mt-1.5 font-display text-xl font-medium first-letter:uppercase">{condIn(lang, d.condition)}</p>
          <p className="text-xs text-ink-3">{pct(d.confidence)}</p>
        </div>
      </div>
      <Link href={`/history/${d.id}`} className="mt-3 inline-flex items-center gap-1 text-sm font-bold text-leaf hover:underline">
        {t("va.openResult")} <ArrowRight className="size-4" />
      </Link>
    </motion.div>
  );
}

export function VoiceAssistant() {
  const { t, lang: uiLang, setLang } = useI18n();
  const { farmer } = useSession();
  const queryClient = useQueryClient();
  const [place] = usePlace();
  const speaker = useSpeaker();
  const listener = useListener();
  const run = useDiagnosisRun();

  const [started, setStarted] = useState(false);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [ask, setAsk] = useState<Ask | null>(null);
  const [typed, setTyped] = useState("");
  const [hint, setHint] = useState<MessageKey | null>(null);
  const [thinking, setThinking] = useState(false);
  const [result, setResult] = useState<Diagnosis | null>(null);
  const [convLang, setConvLang] = useState<Lang>(uiLang);

  const session = useRef(0);
  const pending = useRef<((r: Reply) => void) | null>(null);
  const runWaiter = useRef<((s: RunState) => void) | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const nextId = useRef(0);

  // Resolve the diagnosis waiter once the streamed run finishes.
  useEffect(() => {
    if (["result", "rejected", "error"].includes(run.state.phase)) runWaiter.current?.(run.state);
  }, [run.state]);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [bubbles, ask, result, run.state.phase]);

  const add = useCallback((who: Who, text: string, extra: Partial<Bubble> = {}) => {
    setBubbles((b) => [...b, { id: nextId.current++, who, text, ...extra }]);
  }, []);

  const guard = useCallback((my: number) => {
    if (my !== session.current) throw new Cancelled();
  }, []);

  const listenOnce = useCallback(async (my: number, listenLang: Lang) => {
    if (!listener.supported || my !== session.current) return;
    const out = await listener.listen(listenLang);
    if (my !== session.current || !pending.current) return;
    if ("text" in out) {
      const r = pending.current;
      pending.current = null;
      setHint(null);
      add("you", out.text);
      r({ kind: "text", text: out.text });
    } else if (out.error === "denied") setHint("va.micDenied");
    else if (out.error !== "aborted") setHint("va.notUnderstood");
  }, [add, listener]);

  /** Wait for the farmer: voice (auto-started), a tapped choice, typed text or a photo. */
  const prompt = useCallback((my: number, a: Ask) => {
    guard(my);
    setAsk(a);
    setHint(null);
    return new Promise<Reply>((resolve, reject) => {
      pending.current = (r) => {
        setAsk(null);
        if (my !== session.current) reject(new Cancelled());
        else resolve(r);
      };
      if (!a.photo) void listenOnce(my, a.listenLang);
    });
  }, [guard, listenOnce]);

  const say = useCallback(async (my: number, text: string, l: Lang, extra: Partial<Bubble> = {}) => {
    guard(my);
    const shown = localizeDigits(text, l);
    add("bot", shown, extra);
    await speaker.speak(text, l);
    guard(my);
  }, [add, guard, speaker]);

  const answer = (r: Reply) => {
    const resolve = pending.current;
    if (!resolve) return;
    pending.current = null;
    listener.stop();
    speaker.stop();
    setHint(null);
    if (r.kind === "text") add("you", r.text);
    else add("you", t("va.photoSent"), { image: URL.createObjectURL(r.file) });
    resolve(r);
  };

  const waitForRun = () => new Promise<RunState>((resolve) => (runWaiter.current = resolve));

  const script = useCallback(async (my: number) => {
    let L: Lang = uiLang;
    const tr = (key: MessageKey, vars?: Record<string, string | number>) => translate(L, key, vars);

    // 1. Greeting, weather, alerts — in the current app language.
    const date = new Date().toLocaleDateString(L === "hi" ? "hi-IN" : "en-IN", { weekday: "long", day: "numeric", month: "long" });
    await say(my, tr("va.greet", { greeting: tr(greetingKey()), name: farmer?.name?.split(" ")[0] ?? "", date }), L);

    try {
      const f = await queryClient.fetchQuery({
        queryKey: ["weather", place.lat, place.lon], queryFn: () => fetchForecast(place.lat, place.lon), staleTime: 15 * 60_000,
      });
      const where = place.region ? regionIn(L, place.region) : tr("weather.myLocation");
      await say(my, tr("va.weather", {
        place: where, temp: Math.round(f.current.temperature_2m), sky: tr(describe(f.current.weather_code).key).toLowerCase(),
        hum: f.current.relative_humidity_2m, rain: f.daily.precipitation_probability_max[0] ?? 0,
      }), L);
    } catch (e) {
      if (e instanceof Cancelled) throw e;
      await say(my, tr("va.weatherNone"), L);
    }

    try {
      const a = await queryClient.fetchQuery<AlertsResponse>({ queryKey: queryKeys.alerts, queryFn: alertsApi.list, staleTime: 5 * 60_000 });
      const admin = a.alerts.find((x) => x.source === "admin");
      if (admin) {
        const title = L === "hi" && admin.title_hi ? admin.title_hi : admin.title ?? "";
        const msg = L === "hi" && admin.message_hi ? admin.message_hi : admin.message ?? "";
        await say(my, tr("va.alertAdmin", { title, message: msg }), L);
      }
      const outbreaks = a.alerts.filter((x) => x.source === "outbreak" && x.severity !== "low");
      if (outbreaks.length) {
        const top = outbreaks[0];
        await say(my, tr("va.alertsSome", { count: outbreaks.length, name: condIn(L, top.condition ?? "") }), L);
        if (top.precautions?.[0]) await say(my, tr("va.alertTip", { tip: textIn(L, top.precautions[0]) }), L);
      } else if (!admin) {
        await say(my, tr("va.alertsNone"), L);
        const s = a.seasonal[0];
        if (s) await say(my, tr("va.season", { season: tr(`season.${a.season}` as MessageKey), name: condIn(L, s.condition ?? "") }), L);
      }
    } catch (e) {
      if (e instanceof Cancelled) throw e;
    }

    // 2. Language — asked in both, so the farmer can answer either way.
    add("bot", `${translate("hi", "va.askLang")}\n${translate("en", "va.askLang")}`);
    await speaker.speak(translate("hi", "va.askLang"), "hi");
    guard(my);
    await speaker.speak(translate("en", "va.askLang"), "en");
    for (;;) {
      const r = await prompt(my, {
        listenLang: L, choices: [{ label: "हिंदी", value: "हिंदी" }, { label: "English", value: "English" }],
      });
      const picked = r.kind === "text" ? parseLanguage(r.text) : null;
      if (picked) {
        L = picked;
        break;
      }
      setHint("va.notUnderstood");
    }
    setConvLang(L);
    setLang(L);
    await say(my, tr("va.langSet"), L);

    // 3. Crop or livestock.
    let domain: Domain;
    for (;;) {
      await say(my, tr("va.askDomain"), L);
      const r = await prompt(my, {
        listenLang: L,
        choices: [
          { label: tr("common.crop"), value: L === "hi" ? "फ़सल" : "crop", icon: Sprout },
          { label: tr("common.livestock"), value: L === "hi" ? "पशु" : "livestock", icon: Beef },
        ],
      });
      const d = r.kind === "text" ? parseDomain(r.text) : null;
      if (d) {
        domain = d;
        break;
      }
      await say(my, tr("va.notUnderstood"), L);
    }

    // 4–6. Photo (+ sensor for livestock) -> run -> result. Loops on a rejected photo.
    let diagnosis: Diagnosis | null = null;
    while (!diagnosis) {
      await say(my, tr(domain === "crop" ? "va.askPhotoCrop" : "va.askPhotoLivestock"), L);
      let file: File | null = null;
      while (!file) {
        const r = await prompt(my, { listenLang: L, photo: true });
        if (r.kind === "photo") file = r.file;
      }
      await say(my, tr("va.photoGot"), L);

      let sensor: SensorReading | null = null;
      const notes: string[] = [];
      if (domain === "livestock") {
        let temp: number | null = null;
        await say(my, tr("va.askTemp"), L);
        for (;;) {
          const r = await prompt(my, { listenLang: L, freeText: true, choices: [{ label: tr("va.skip"), value: tr("va.skip") }] });
          if (r.kind !== "text") continue;
          temp = parseTemperature(r.text);
          if (temp !== null || isSkip(r.text)) break;
          await say(my, tr("va.tempBad"), L);
        }
        const level = async (key: MessageKey): Promise<SensorLevel> => {
          await say(my, tr(key), L);
          for (;;) {
            const r = await prompt(my, {
              listenLang: L,
              choices: (["normal", "low", "very_low"] as const).map((v) => ({ label: tr(`va.level.${v}`), value: tr(`va.level.${v}`) })),
            });
            const v = r.kind === "text" ? parseLevel(r.text) : null;
            if (v) return v;
            await say(my, tr("va.notUnderstood"), L);
          }
        };
        const activity = await level("va.askActivity");
        const feed = await level("va.askFeed");
        if (temp !== null) sensor = { temperature: temp, activity, feed_intake: feed };
        else notes.push(`Activity ${activity.replace("_", " ")}, feed intake ${feed.replace("_", " ")}`);
      }

      await say(my, tr("va.askSymptoms"), L);
      const sym = await prompt(my, { listenLang: L, freeText: true, choices: [{ label: tr("va.skip"), value: tr("va.skip") }] });
      if (sym.kind === "text" && !isSkip(sym.text)) notes.unshift(sym.text);

      await say(my, tr("va.analyzing"), L);
      setThinking(true);
      const finished = waitForRun();
      void run.start({ image: file, domain, farmerText: notes.join(". "), sensor, season: null });
      const s = await finished;
      setThinking(false);
      guard(my);

      if (s.phase === "result" && s.result) {
        diagnosis = s.result;
      } else if (s.phase === "rejected") {
        await say(my, tr("va.rejected", { reason: textIn(L, s.message ?? "") }), L);
        run.reset();
      } else {
        await say(my, tr("va.error"), L);
        run.reset();
        return; // the farmer can tap "Start over"
      }
    }

    setResult(diagnosis);
    await speakResult(my, diagnosis, L, tr);

    // 7. Follow-up questions (online LLM agent, KB fallback).
    let first = true;
    for (;;) {
      await say(my, tr(first ? "va.askFollowUp" : "va.askMore"), L);
      first = false;
      const r = await prompt(my, { listenLang: L, freeText: true, choices: [{ label: tr("va.no"), value: tr("va.no") }] });
      if (r.kind !== "text") continue;
      const yn = parseYesNo(r.text);
      if (yn === false || (r.text.trim().split(/\s+/).length <= 2 && isSkip(r.text))) break;
      if (yn === true && r.text.trim().split(/\s+/).length <= 2) continue;
      setThinking(true);
      try {
        const res = await voiceApi.ask(r.text, L, diagnosis.id);
        setThinking(false);
        await say(my, res.answer, res.lang, { note: res.backend === "gemini" ? t("va.answerLlm") : t("va.answerKb") });
      } catch (e) {
        setThinking(false);
        if (e instanceof Cancelled) throw e;
        await say(my, tr("va.askFailed"), L);
      }
    }
    await say(my, tr("va.bye"), L);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the script reads fresh values through refs/args
  }, [uiLang, farmer, place, queryClient, say, prompt, speaker, add, setLang, run, t]);

  async function speakResult(my: number, d: Diagnosis, L: Lang, tr: (k: MessageKey, v?: Record<string, string | number>) => string) {
    const conf = localizeDigits(`${Math.round(d.confidence * 100)}%`, L);
    await say(my, tr("va.resultIntro", { condition: condIn(L, d.condition), conf }), L);
    await say(my, tr(d.route === "cloud" ? "va.resultCloud" : "va.resultLocal"), L);

    let summary = textIn(L, d.summary);
    let actions = d.actions.slice(0, 3).map((a) => textIn(L, a));
    let english = false;
    if (L === "hi" && d.route === "cloud") {
      try {
        const tq = await diagnosisApi.translation(d.id, "hi");
        if (tq.available) {
          summary = tq.summary;
          actions = tq.actions.slice(0, 3);
        } else english = true;
      } catch {
        english = true;
      }
    }
    if (english) {
      await say(my, tr("va.resultEnglish"), L);
    } else {
      if (summary) await say(my, summary, L);
      if (actions.length) await say(my, tr("va.resultDo", { actions: actions.join(" ") }), L);
    }
    if (d.expert_consultation_recommended) await say(my, tr("va.resultExpert"), L);
  }

  const begin = () => {
    const my = ++session.current;
    pending.current = null;
    listener.stop();
    speaker.stop();
    run.reset();
    setBubbles([]);
    setResult(null);
    setAsk(null);
    setThinking(false);
    setHint(null);
    setStarted(true);
    script(my).catch((e) => {
      if (!(e instanceof Cancelled)) console.error(e);
    });
  };

  // Stop everything when the assistant is closed / page left.
  useEffect(() => () => {
    session.current++;
  }, []);

  const submitTyped = () => {
    const v = typed.trim();
    if (!v || !ask) return;
    setTyped("");
    answer({ kind: "text", text: v });
  };

  const mode = listener.listening ? "listening" : speaker.speaking ? "speaking" : thinking || run.state.phase === "running" ? "thinking" : "idle";
  const talkLang = convLang;

  return (
    <Card className="relative overflow-hidden p-0">
      <div className="pointer-events-none absolute -top-24 -right-16 size-72 rounded-full bg-ochre/20 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-24 -left-16 size-72 rounded-full bg-leaf/15 blur-3xl" />

      <div className="relative flex flex-wrap items-center gap-4 border-b border-line px-5 py-4 sm:px-6">
        <Orb mode={started ? mode : "idle"} />
        <div className="min-w-0 flex-1">
          <p className="text-xs font-bold tracking-wide text-ochre-700 uppercase">{t("va.tag")}</p>
          <h2 className="font-display text-2xl font-medium">{t("va.title")}</h2>
          <p className="text-xs font-semibold text-ink-3" aria-live="polite">
            {!started ? t("va.subtitle") : mode === "listening" ? t("va.listening") : mode === "speaking" ? t("va.speaking") : mode === "thinking" ? t("va.thinking") : ask ? t("va.ready") : ""}
          </p>
        </div>
        {started && (
          <div className="flex items-center gap-1.5">
            <Badge tone={speaker.engine === "neural" ? "leaf" : speaker.engine === "browser" ? "amber" : "neutral"} className="hidden sm:inline-flex">
              {t(`va.engine.${speaker.muted ? "none" : speaker.engine}` as MessageKey)}
            </Badge>
            <button onClick={speaker.toggleMute} title={speaker.muted ? t("va.unmute") : t("va.mute")} aria-label={speaker.muted ? t("va.unmute") : t("va.mute")}
              className="flex size-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-2 hover:bg-paper-2">
              {speaker.muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
            </button>
            {speaker.speaking && (
              <button onClick={speaker.stop} title={t("va.stop")} aria-label={t("va.stop")} className="flex size-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-2 hover:bg-paper-2">
                <Square className="size-3.5 fill-current" />
              </button>
            )}
            <button onClick={begin} title={t("va.restart")} aria-label={t("va.restart")} className="flex size-9 items-center justify-center rounded-lg border border-line bg-surface text-ink-2 hover:bg-paper-2">
              <RotateCcw className="size-4" />
            </button>
          </div>
        )}
      </div>

      {!started ? (
        <div className="relative flex flex-col items-center px-6 py-10 text-center">
          <motion.button
            onClick={begin}
            whileHover={{ scale: 1.04 }}
            whileTap={{ scale: 0.96 }}
            className="relative flex size-28 items-center justify-center rounded-full bg-gradient-to-br from-leaf to-leaf-700 text-paper shadow-[var(--shadow-lift)]"
            aria-label={t("va.start")}
          >
            <motion.span className="absolute inset-0 rounded-full border-2 border-ochre" animate={{ scale: [1, 1.25], opacity: [0.8, 0] }} transition={{ duration: 1.6, repeat: Infinity }} />
            <Mic className="size-11" strokeWidth={1.6} />
          </motion.button>
          <p className="mt-5 font-display text-2xl font-medium">{t("va.start")}</p>
          <p className="mt-1 max-w-md text-sm text-ink-3">{t("va.startHint")}</p>
        </div>
      ) : (
        <div className="relative">
          <div ref={scroller} className="max-h-[28rem] min-h-56 space-y-3 overflow-y-auto px-5 py-5 sm:px-6">
            <AnimatePresence initial={false}>
              {bubbles.map((b) => (
                <motion.div
                  key={b.id}
                  initial={{ opacity: 0, y: 8, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  className={cn("flex", b.who === "you" ? "justify-end" : "justify-start")}
                >
                  <div className={cn(
                    "max-w-[85%] rounded-2xl px-4 py-2.5 text-[0.95rem] leading-relaxed whitespace-pre-line",
                    b.who === "you" ? "rounded-br-md bg-leaf text-paper" : "rounded-bl-md bg-paper-2 text-ink",
                  )}>
                    {b.text}
                    {b.image && (
                      // eslint-disable-next-line @next/next/no-img-element -- local object URL
                      <img src={b.image} alt="" className="mt-2 h-28 w-40 rounded-xl object-cover" />
                    )}
                    {b.note && <span className="mt-1.5 flex items-center gap-1 text-[0.7rem] font-semibold text-ink-3"><BookOpen className="size-3" /> {b.note}</span>}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
            {run.state.phase === "running" && (
              <div className="rounded-2xl border border-line bg-surface p-4"><PipelineTimeline state={run.state} /></div>
            )}
            {result && <ResultCard d={result} lang={talkLang} />}
            {listener.listening && listener.interim && (
              <div className="flex justify-end"><div className="max-w-[85%] rounded-2xl rounded-br-md border border-dashed border-leaf/40 px-4 py-2.5 text-ink-3 italic">{listener.interim}…</div></div>
            )}
          </div>

          <AnimatePresence>
            {ask && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="space-y-3 border-t border-line bg-paper/60 px-5 py-4 sm:px-6">
                {hint && <p className="text-xs font-semibold text-amber" role="status">{t(hint)}</p>}
                {!listener.supported && !ask.photo && <p className="text-xs text-ink-3">{t("va.noMic")}</p>}

                {ask.photo ? (
                  <>
                    <input
                      ref={fileInput}
                      type="file"
                      accept="image/jpeg,image/png,image/webp"
                      capture="environment"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        e.target.value = "";
                        if (f) answer({ kind: "photo", file: f });
                      }}
                    />
                    <button onClick={() => fileInput.current?.click()} className="flex h-14 w-full items-center justify-center gap-2 rounded-2xl bg-ochre text-lg font-semibold text-ink shadow-[inset_0_1px_0_rgb(255_255_255/0.3)] hover:bg-[#d4a44f]">
                      <Camera className="size-5" /> {t("va.photoTake")}
                    </button>
                  </>
                ) : (
                  <>
                    {ask.choices && (
                      <div className="flex flex-wrap gap-2">
                        {ask.choices.map((c) => (
                          <button key={c.value} onClick={() => answer({ kind: "text", text: c.value })}
                            className="inline-flex h-11 items-center gap-2 rounded-xl border border-line-2 bg-surface px-4 font-semibold text-ink transition-colors hover:border-leaf/50 hover:bg-leaf-50 hover:text-leaf">
                            {c.icon && <c.icon className="size-4" />} {c.label}
                          </button>
                        ))}
                      </div>
                    )}
                    <form onSubmit={(e) => { e.preventDefault(); submitTyped(); }} className="flex items-center gap-2">
                      {listener.supported && (
                        <button type="button"
                          onClick={() => (listener.listening ? listener.stop() : void listenOnce(session.current, ask.listenLang))}
                          aria-label={listener.listening ? t("va.stop") : t("va.tapMic")} title={t("va.tapMic")}
                          className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl text-paper transition-colors",
                            listener.listening ? "animate-pulse bg-brick" : "bg-leaf hover:bg-leaf-700")}>
                          {listener.listening ? <MicOff className="size-5" /> : <Mic className="size-5" />}
                        </button>
                      )}
                      <div className="relative flex-1">
                        <Keyboard className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-3" />
                        <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t("va.typeHere")}
                          lang={talkLang} className="h-11 w-full rounded-xl border border-line-2 bg-surface pr-3 pl-9 text-[0.95rem] outline-none focus:border-leaf/60" />
                      </div>
                      <button type="submit" disabled={!typed.trim()} aria-label={t("va.send")}
                        className="flex size-11 shrink-0 items-center justify-center rounded-xl border border-line-2 bg-surface text-leaf disabled:opacity-40">
                        <Send className="size-4" />
                      </button>
                    </form>
                  </>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      )}
    </Card>
  );
}
