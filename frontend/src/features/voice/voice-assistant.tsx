"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight, Beef, BookOpen, Camera, Keyboard, Mic, RotateCcw, Send, SkipForward, Sparkles, Sprout, Volume2, VolumeX,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ConfidenceRing } from "@/components/feedback/confidence-ring";
import { Badge, Card } from "@/components/ui/card";
import { alertsApi, diagnosisApi, voiceApi } from "@/core/api/endpoints";
import { type Lang, type MessageKey, localizeDigits, translate } from "@/core/i18n";
import { REGION_HI, conditionHi, sentenceHi } from "@/core/i18n/content-hi";
import type { AlertsResponse, Diagnosis, Domain, SensorLevel, SensorReading } from "@/core/types";
import { describe, farmTips, fetchForecast, usePlace } from "@/features/dashboard/weather-card";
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
/** `say`: the question itself, spoken while its choices are already on screen. */
interface Ask { say?: { show: string; parts: [string, Lang][] }; choices?: Choice[]; photo?: boolean; listenLang: Lang; freeText?: boolean; hint?: MessageKey; bilingual?: boolean }

class Cancelled extends Error {}

/** Condition / KB sentence / region in the conversation language (hand-written dictionary, no LLM). */
const q1 = (text: string, l: Lang): Ask["say"] => ({ show: localizeDigits(text, l), parts: [[text, l]] });
const q2 = (hi: string, en: string): Ask["say"] => ({ show: `${hi}\n${en}`, parts: [[hi, "hi"], [en, "en"]] });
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
  const photoUrls = useRef<string[]>([]);
  // The farmer's own mic choice; it stays as they left it across questions.
  const micPaused = useRef(false);
  const [micOff, setMicOff] = useState(false);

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

  /** Show the farmer's last reply as the understood choice, in the conversation language. */
  const relabel = useCallback((text: string) => {
    setBubbles((b) => {
      const i = b.map((x) => x.who).lastIndexOf("you");
      if (i < 0 || b[i].image) return b;
      const next = [...b];
      next[i] = { ...next[i], text };
      return next;
    });
  }, []);

  const guard = useCallback((my: number) => {
    if (my !== session.current) throw new Cancelled();
  }, []);

  /**
   * Keep the mic on while a question is waiting, like a phone call: the browser ends recognition
   * after a few seconds of silence, so we quietly start it again. It stops only when the farmer
   * answers (voice, tap or typing), turns the mic off, or denies permission.
   */
  const listenOnce = useCallback(async (my: number, listenLang: Lang) => {
    if (!listener.supported || my !== session.current || micPaused.current) return;
    let failures = 0;
    while (my === session.current && pending.current && !micPaused.current) {
      const waitingFor = pending.current;
      const out = await listener.listen(listenLang);
      if (my !== session.current || pending.current !== waitingFor) return;
      if ("text" in out) {
        pending.current = null;
        setHint(null);
        add("you", out.text);
        waitingFor({ kind: "text", text: out.text });
        return;
      }
      if (out.error === "denied") {
        setHint("va.micDenied");
        micPaused.current = true;
        setMicOff(true);
        return;
      }
      if (out.error === "aborted") return; // stopped by the farmer or by an answer
      if (out.error === "failed" && ++failures >= 4) {
        setHint("va.micFailed"); // e.g. no network for speech recognition
        return;
      }
      if (out.error === "failed") await new Promise((r) => setTimeout(r, 600));
    }
  }, [add, listener]);

  const toggleMic = (listenLang: Lang) => {
    if (micPaused.current) {
      micPaused.current = false;
      setMicOff(false);
      setHint(null);
      void listenOnce(session.current, listenLang);
    } else {
      micPaused.current = true;
      setMicOff(true);
      listener.stop();
    }
  };

  /** Wait for the farmer: voice (auto-started), a tapped choice, typed text or a photo. */
  const prompt = useCallback((my: number, a: Ask) => {
    guard(my);
    setAsk(a);
    setHint(null);
    if (a.say) add("bot", a.say.show);
    if (a.hint) {
      const shown = a.bilingual
        ? `${translate("hi", a.hint)}\n${translate("en", a.hint)}`
        : localizeDigits(translate(a.listenLang, a.hint), a.listenLang);
      add("bot", shown);
    }
    return new Promise<Reply>((resolve, reject) => {
      const mine = (r: Reply) => {
        setAsk(null);
        if (my !== session.current) reject(new Cancelled());
        else resolve(r);
      };
      pending.current = mine;
      void (async () => {
        // A retry hint ("didn't understand", "temperature out of range") is shown AND spoken.
        // Listening starts only afterwards, so the mic doesn't hear the assistant's own voice.
        // The farmer can tap a choice while the question is still being spoken.
        for (const [text, l] of a.say?.parts ?? []) {
          if (pending.current !== mine) break;
          await speaker.speak(text, l);
        }
        if (a.hint && pending.current === mine) {
          if (a.bilingual) {
            await speaker.speak(translate("hi", a.hint), "hi");
            if (pending.current === mine) await speaker.speak(translate("en", a.hint), "en");
          } else {
            await speaker.speak(translate(a.listenLang, a.hint), a.listenLang);
          }
        }
        // Still waiting for this question (not answered by a tap while speaking, not restarted)?
        if (!a.photo && pending.current === mine && my === session.current) void listenOnce(my, a.listenLang);
      })();
    });
  }, [add, guard, listenOnce, speaker]);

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
    else {
      const url = URL.createObjectURL(r.file);
      photoUrls.current.push(url);
      add("you", t("va.photoSent"), { image: url });
    }
    resolve(r);
  };

  const waitForRun = () => new Promise<RunState>((resolve) => (runWaiter.current = resolve));

  const script = useCallback(async (my: number) => {
    let L: Lang = uiLang;
    const tr = (key: MessageKey, vars?: Record<string, string | number>) => translate(L, key, vars);

    const name = farmer?.name?.split(" ")[0] ?? "";

    // 1. Namaste first, in both languages, then straight to the language question.
    add("bot", `${translate("hi", "va.namaste", { name })}\n${translate("en", "va.namaste", { name })}`);
    await speaker.speak(translate("hi", "va.namaste", { name }), "hi");
    guard(my);
    await speaker.speak(translate("en", "va.namaste", { name }), "en");
    guard(my);
    let retry: MessageKey | undefined;
    for (;;) {
      const r = await prompt(my, {
        listenLang: L, hint: retry, bilingual: true,
        say: retry ? undefined : q2(translate("hi", "va.askLang"), translate("en", "va.askLang")),
        choices: [{ label: "हिंदी", value: "हिंदी" }, { label: "English", value: "English" }],
      });
      const picked = r.kind === "text" ? parseLanguage(r.text) : null;
      if (picked) {
        L = picked;
        relabel(picked === "hi" ? "हिंदी" : "English");
        break;
      }
      retry = "va.notUnderstood";
    }
    setConvLang(L);
    setLang(L);
    await say(my, tr("va.langSet"), L);

    // 2. Today's briefing in the chosen language: date, season, place, weather + tip, alerts.
    let alerts: AlertsResponse | null = null;
    try {
      alerts = await queryClient.fetchQuery<AlertsResponse>({ queryKey: queryKeys.alerts, queryFn: alertsApi.list, staleTime: 5 * 60_000 });
    } catch {
      alerts = null;
    }
    guard(my);
    const date = new Date().toLocaleDateString(L === "hi" ? "hi-IN" : "en-IN", { weekday: "long", day: "numeric", month: "long" });
    const where = place.region ? regionIn(L, place.region) : tr("va.yourArea");
    const season = alerts?.season && ["kharif", "rabi", "zaid"].includes(alerts.season) ? tr(`season.${alerts.season}` as MessageKey) : "";
    await say(my, tr(season ? "va.today" : "va.todayNoSeason", { date, place: where, season }), L);

    try {
      const f = await queryClient.fetchQuery({
        queryKey: ["weather", place.lat, place.lon], queryFn: () => fetchForecast(place.lat, place.lon), staleTime: 15 * 60_000,
      });
      await say(my, tr("va.weather", {
        place: where, temp: Math.round(f.current.temperature_2m), sky: tr(describe(f.current.weather_code).key).toLowerCase(),
        hum: f.current.relative_humidity_2m, rain: f.daily.precipitation_probability_max[0] ?? 0,
      }), L);
      const tip = farmTips(f)[0];
      if (tip) await say(my, tr("va.weatherTip", { tip: tr(tip) }), L);
    } catch (e) {
      if (e instanceof Cancelled) throw e;
      await say(my, tr("va.weatherNone"), L);
    }

    if (alerts) {
      const a = alerts;
      const admin = a.alerts.find((x) => x.source === "admin");
      if (admin) {
        const title = L === "hi" && admin.title_hi ? admin.title_hi : admin.title ?? "";
        const msg = L === "hi" && admin.message_hi ? admin.message_hi : admin.message ?? "";
        await say(my, tr("va.alertAdmin", { title, message: msg }), L);
      }
      // Alerts arrive sorted by severity, so the first outbreak is the most important one.
      const outbreaks = a.alerts.filter((x) => x.source === "outbreak");
      if (outbreaks.length) {
        const top = outbreaks[0];
        const name = condIn(L, top.condition ?? "");
        const serious = outbreaks.filter((x) => x.severity !== "low").length;
        const key: MessageKey = serious ? (serious === 1 ? "va.alertsOne" : "va.alertsSome") : "va.alertsLow";
        await say(my, tr(key, { count: serious, name }), L);
        if (top.precautions?.[0]) await say(my, tr("va.alertTip", { tip: textIn(L, top.precautions[0]) }), L);
      } else if (!admin) {
        await say(my, tr("va.alertsNone"), L);
        const sw = a.seasonal[0];
        if (sw && season) await say(my, tr("va.season", { season, name: condIn(L, sw.condition ?? "") }), L);
      }
    }

    // 3. Crop or livestock.
    let domain: Domain;
    retry = undefined;
    for (;;) {
      const r = await prompt(my, {
        listenLang: L,
        hint: retry,
        say: retry ? undefined : q1(tr("va.askDomain"), L),
        choices: [
          { label: tr("common.crop"), value: L === "hi" ? "फ़सल" : "crop", icon: Sprout },
          { label: tr("common.livestock"), value: L === "hi" ? "पशु" : "livestock", icon: Beef },
        ],
      });
      const d = r.kind === "text" ? parseDomain(r.text) : null;
      if (d) {
        domain = d;
        relabel(tr(d === "crop" ? "common.crop" : "common.livestock"));
        break;
      }
      retry = "va.notUnderstood";
    }

    // 4–6. Photo (+ sensor for livestock) -> run -> result. Loops on a rejected photo.
    let diagnosis: Diagnosis | null = null;
    while (!diagnosis) {
      let file: File | null = null;
      for (let n = 0; !file; n++) {
        const r = await prompt(my, { listenLang: L, photo: true, say: n ? undefined : q1(tr(domain === "crop" ? "va.askPhotoCrop" : "va.askPhotoLivestock"), L) });
        if (r.kind === "photo") file = r.file;
      }
      await say(my, tr("va.photoGot"), L);

      let sensor: SensorReading | null = null;
      const notes: string[] = [];
      if (domain === "livestock") {
        let temp: number | null = null;
        let tempRetry: MessageKey | undefined;
        for (let n = 0; ; n++) {
          const r = await prompt(my, { listenLang: L, freeText: true, hint: tempRetry, say: n ? undefined : q1(tr("va.askTemp"), L), choices: [{ label: tr("va.skip"), value: tr("va.skip") }] });
          if (r.kind !== "text") continue;
          temp = parseTemperature(r.text);
          if (temp !== null) {
            relabel(localizeDigits(`${temp}°C`, L));
            break;
          }
          if (isSkip(r.text)) {
            relabel(tr("va.skip"));
            break;
          }
          tempRetry = "va.tempBad";
        }
        const level = async (key: MessageKey): Promise<SensorLevel> => {
          let levelRetry: MessageKey | undefined;
          for (;;) {
            const r = await prompt(my, {
              listenLang: L,
              hint: levelRetry,
              say: levelRetry ? undefined : q1(tr(key), L),
              choices: (["normal", "low", "very_low"] as const).map((v) => ({ label: tr(`va.level.${v}`), value: tr(`va.level.${v}`) })),
            });
            const v = r.kind === "text" ? parseLevel(r.text) : null;
            if (v) {
              relabel(tr(`va.level.${v}`));
              return v;
            }
            levelRetry = "va.notUnderstood";
          }
        };
        const activity = await level("va.askActivity");
        const feed = await level("va.askFeed");
        if (temp !== null) sensor = { temperature: temp, activity, feed_intake: feed };
        else notes.push(`Activity ${activity.replace("_", " ")}, feed intake ${feed.replace("_", " ")}`);
      }

      const sym = await prompt(my, { listenLang: L, freeText: true, say: q1(tr("va.askSymptoms"), L), choices: [{ label: tr("va.skip"), value: tr("va.skip") }] });
      if (sym.kind === "text" && sym.text.trim().split(/\s+/).length <= 3 && isSkip(sym.text)) relabel(tr("va.skip"));
      else if (sym.kind === "text") notes.unshift(sym.text);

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
      const q = q1(tr(first ? "va.askFollowUp" : "va.askMore"), L);
      first = false;
      const r = await prompt(my, { listenLang: L, freeText: true, say: q, choices: [{ label: tr("va.no"), value: tr("va.no") }] });
      if (r.kind !== "text") continue;
      const yn = parseYesNo(r.text);
      if (yn === false || (r.text.trim().split(/\s+/).length <= 2 && isSkip(r.text))) {
        relabel(tr("va.no"));
        break;
      }
      if (yn === true && r.text.trim().split(/\s+/).length <= 2) continue;
      setThinking(true);
      try {
        const res = await voiceApi.ask(r.text, L, diagnosis.id);
        setThinking(false);
        const note = res.backend === "gemini" ? tr("va.answerLlm") : tr("va.answerKb");
        if (L === "hi" && res.lang !== "hi") {
          // Stay in Hindi: use the hand-written Hindi for knowledge-base sentences when every one is known;
          // otherwise say (in Hindi) that only English is available and show the English answer as text.
          const parts = (res.answer_parts ?? []).map((x) => sentenceHi(x));
          if (parts.length && parts.every(Boolean)) {
            await say(my, parts.join(" "), "hi", { note });
          } else {
            add("bot", res.answer, { note });
            await say(my, tr("va.answerEnglishOnly"), "hi");
          }
        } else {
          await say(my, res.answer, res.lang, { note });
        }
      } catch (e) {
        setThinking(false);
        if (e instanceof Cancelled) throw e;
        await say(my, tr("va.askFailed"), L);
      }
    }
    await say(my, tr("va.bye"), L);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the script reads fresh values through refs/args
  }, [uiLang, farmer, place, queryClient, say, prompt, speaker, add, relabel, setLang, run, t]);

  async function speakResult(my: number, d: Diagnosis, L: Lang, tr: (k: MessageKey, v?: Record<string, string | number>) => string) {
    const conf = localizeDigits(`${Math.round(d.confidence * 100)}%`, L);
    await say(my, tr("va.resultIntro", { condition: condIn(L, d.condition), conf }), L);
    await say(my, tr(d.route === "cloud" ? "va.resultCloud" : "va.resultLocal"), L);

    let summary = textIn(L, d.summary);
    let actions = d.actions.slice(0, 3).map((a) => textIn(L, a));
    let english = false;
    const isEnglish = (x: string) => !!x && !/[\u0900-\u097F]/.test(x);
    if (L === "hi" && [summary, ...actions].some(isEnglish)) {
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
    if (english && d.kb_advice) {
      // No machine translation: speak the verified offline advice for the same condition,
      // which has hand-written Hindi, instead of falling back to English.
      const kbSummary = textIn(L, d.kb_advice.summary ?? "");
      const kbActions = (d.kb_advice.actions ?? []).filter(Boolean).slice(0, 3).map((a) => textIn(L, a));
      if ([kbSummary, ...kbActions].filter(Boolean).every((x) => !isEnglish(x))) {
        english = false;
        summary = kbSummary;
        actions = kbActions;
        await say(my, tr("va.resultKb"), L);
      }
    }
    if (english) {
      await say(my, tr("va.resultEnglish"), L);
    } else {
      if (summary) await say(my, summary, L);
      if (actions.length) await say(my, tr("va.resultDo", { actions: actions.join(" ") }), L);
    }
    if (d.expert_consultation_recommended) await say(my, tr(d.domain === "livestock" ? "va.resultExpertLivestock" : "va.resultExpertCrop"), L);
  }

  const begin = () => {
    const my = ++session.current;
    pending.current = null;
    listener.stop();
    speaker.stop();
    run.reset();
    photoUrls.current.forEach(URL.revokeObjectURL);
    photoUrls.current = [];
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
  useEffect(() => {
    // Read the refs at cleanup time: "Start over" replaces the URL list and bumps the session.
    const sessionRef = session;
    const urlsRef = photoUrls;
    return () => {
      sessionRef.current++;
      urlsRef.current.forEach(URL.revokeObjectURL);
    };
  }, []);

  const submitTyped = () => {
    const v = typed.trim();
    if (!v || !ask) return;
    setTyped("");
    answer({ kind: "text", text: v });
  };

  // Mic shows "on" for the whole time it is waiting for the farmer (not flickering between restarts).
  const micLive = !micOff && !!ask && !ask.photo && !speaker.speaking && listener.supported;
  const mode = micLive || listener.listening ? "listening" : speaker.speaking ? "speaking" : thinking || run.state.phase === "running" ? "thinking" : "idle";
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
            <button onClick={speaker.toggleMute} title={speaker.muted ? t("va.unmute") : t("va.mute")}
              aria-label={t("va.voiceOutput")} aria-pressed={!speaker.muted}
              className={cn("flex size-9 items-center justify-center rounded-lg border transition-colors",
                speaker.muted ? "border-brick/30 bg-brick-50 text-brick" : "border-line bg-surface text-ink-2 hover:bg-paper-2")}>
              {speaker.muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
            </button>
            {speaker.speaking && (
              <button onClick={speaker.stop} title={t("va.nextHint")} aria-label={t("va.next")}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-leaf/30 bg-leaf-50 px-3 text-sm font-bold text-leaf hover:bg-leaf-100">
                <SkipForward className="size-4" /> {t("va.next")}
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
                          onClick={() => toggleMic(ask.listenLang)}
                          aria-pressed={micLive}
                          aria-label={micLive ? t("va.micStop") : t("va.tapMic")}
                          title={micLive ? t("va.micStop") : t("va.tapMic")}
                          className={cn("relative inline-flex h-11 shrink-0 items-center gap-2 rounded-full px-4 text-sm font-semibold transition-colors",
                            micLive ? "bg-brick text-paper" : "border border-leaf/40 bg-leaf-50 text-leaf hover:bg-leaf-100")}>
                          {micLive && (
                            <motion.span className="absolute inset-0 rounded-full border-2 border-brick" animate={{ scale: [1, 1.18], opacity: [0.7, 0] }} transition={{ duration: 1.1, repeat: Infinity }} />
                          )}
                          <Mic className="size-5" />
                          <span className="hidden sm:inline">{micLive ? t("va.micOn") : t("va.micOff")}</span>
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
