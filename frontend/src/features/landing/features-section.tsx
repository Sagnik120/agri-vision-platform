"use client";

import { BellRing, CloudOff, History, Languages, Mic, ShieldCheck, Siren, Sparkles } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";

import { Reveal, Stagger, StaggerItem } from "@/components/motion/reveal";
import { Badge } from "@/components/ui/card";
import type { MessageKey } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

/** A looping, scripted preview of a Kisan Mitra conversation (no real audio). */
const SCRIPT: { who: "bot" | "you"; key: MessageKey }[] = [
  { who: "bot", key: "feat.demo.1" },
  { who: "you", key: "feat.demo.2" },
  { who: "bot", key: "feat.demo.3" },
  { who: "you", key: "feat.demo.4" },
  { who: "bot", key: "feat.demo.5" },
];

function ConversationDemo() {
  const { t } = useI18n();
  const [shown, setShown] = useState(1);
  useEffect(() => {
    const id = setTimeout(() => setShown((s) => (s >= SCRIPT.length ? 1 : s + 1)), shown >= SCRIPT.length ? 3800 : 1700);
    return () => clearTimeout(id);
  }, [shown]);
  const speaking = SCRIPT[shown - 1]?.who === "bot";

  return (
    <div className="relative flex h-full flex-col rounded-2xl border border-line bg-paper p-4">
      <div className="flex items-center gap-3 border-b border-line pb-3">
        <span className="relative flex size-10 items-center justify-center">
          <motion.span
            className="absolute inset-0 rounded-full bg-ochre/35"
            animate={{ scale: speaking ? [1, 1.35, 1] : 1, opacity: speaking ? [0.6, 0.15, 0.6] : 0.4 }}
            transition={{ duration: 1.2, repeat: Infinity }}
          />
          <span className="relative flex size-8 items-center justify-center rounded-full bg-gradient-to-br from-ochre to-leaf text-paper">
            <Sparkles className="size-4" />
          </span>
        </span>
        <div>
          <p className="font-display text-lg leading-none font-medium">{t("va.title")}</p>
          <p className="mt-1 text-xs font-semibold text-ink-3">{speaking ? t("va.speaking") : t("va.listening")}</p>
        </div>
      </div>
      <div className="mt-3 flex min-h-64 flex-1 flex-col justify-end gap-2">
        <AnimatePresence initial={false}>
          {SCRIPT.slice(0, shown).map((m) => (
            <motion.div
              key={m.key}
              layout
              initial={{ opacity: 0, y: 10, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0 }}
              className={cn("flex", m.who === "you" ? "justify-end" : "justify-start")}
            >
              <span className={cn(
                "max-w-[85%] rounded-2xl px-3.5 py-2 text-sm leading-relaxed",
                m.who === "you" ? "rounded-br-md bg-leaf text-paper" : "rounded-bl-md bg-paper-2 text-ink",
              )}>
                {m.who === "you" && <Mic className="mr-1.5 inline size-3.5 align-[-2px] opacity-80" />}
                {t(m.key)}
              </span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}

function AlertPreview() {
  const { t } = useI18n();
  return (
    <div className="relative overflow-hidden rounded-2xl border border-line bg-paper p-4 pl-5">
      <span className="absolute inset-y-0 left-0 w-1.5 bg-brick" />
      <div className="flex flex-wrap gap-1.5">
        <Badge tone="brick"><Siren /> {t("alerts.severity.high")}</Badge>
        <Badge>{t("alerts.source.outbreak")}</Badge>
      </div>
      <p className="mt-2 font-display text-lg font-medium">{t("feat.alert.name")}</p>
      <p className="text-xs font-semibold text-ink-3">{t("feat.alert.meta")}</p>
      <p className="mt-2 flex gap-1.5 text-sm text-leaf"><ShieldCheck className="mt-0.5 size-4 shrink-0" /> {t("feat.alert.tip")}</p>
    </div>
  );
}

export function FeaturesSection() {
  const { t } = useI18n();
  const small = [
    { icon: CloudOff, title: t("feat.offline.title"), body: t("feat.offline.body"), tone: "bg-leaf-50 text-leaf" },
    { icon: Languages, title: t("feat.hindi.title"), body: t("feat.hindi.body"), tone: "bg-ochre-50 text-ochre-700" },
    { icon: History, title: t("feat.memory.title"), body: t("feat.memory.body"), tone: "bg-paper-2 text-ink-2" },
  ];

  return (
    <section id="features" className="scroll-mt-24 px-4 py-24 sm:px-6">
      <Reveal className="mx-auto max-w-2xl text-center">
        <p className="text-xs font-bold tracking-[0.2em] text-ochre-700 uppercase">{t("nav.features")}</p>
        <h2 className="mt-3 text-4xl leading-tight font-medium sm:text-5xl">{t("feat.title")}</h2>
        <p className="mt-4 text-lg text-ink-2">{t("feat.subtitle")}</p>
      </Reveal>

      <Stagger className="mx-auto mt-14 grid max-w-6xl gap-5 lg:grid-cols-3" stagger={0.1}>
        {/* Voice assistant: the hero feature */}
        <StaggerItem className="lg:col-span-2 lg:row-span-2">
          <article className="grid h-full gap-6 rounded-3xl border border-line bg-surface p-6 shadow-[var(--shadow-soft)] sm:p-8 md:grid-cols-[1fr_1.1fr]">
            <div className="flex flex-col">
              <span className="flex size-12 items-center justify-center rounded-xl bg-leaf text-paper"><Mic className="size-6" strokeWidth={1.7} /></span>
              <h3 className="mt-5 text-3xl font-medium">{t("feat.voice.title")}</h3>
              <p className="mt-3 leading-relaxed text-ink-2">{t("feat.voice.body")}</p>
              <ul className="mt-5 space-y-2 text-sm font-medium text-ink-2">
                {(["feat.voice.p1", "feat.voice.p2", "feat.voice.p3"] as const).map((k) => (
                  <li key={k} className="flex gap-2"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-ochre" /> {t(k)}</li>
                ))}
              </ul>
            </div>
            <ConversationDemo />
          </article>
        </StaggerItem>

        {/* Regional alerts */}
        <StaggerItem className="lg:row-span-2">
          <article className="flex h-full flex-col rounded-3xl border border-line bg-surface p-6 shadow-[var(--shadow-soft)] sm:p-8">
            <span className="flex size-12 items-center justify-center rounded-xl bg-brick-50 text-brick"><BellRing className="size-6" strokeWidth={1.7} /></span>
            <h3 className="mt-5 text-2xl font-medium">{t("feat.alerts.title")}</h3>
            <p className="mt-3 leading-relaxed text-ink-2">{t("feat.alerts.body")}</p>
            <div className="mt-auto pt-6"><AlertPreview /></div>
          </article>
        </StaggerItem>

        {small.map((f) => (
          <StaggerItem key={f.title}>
            <article className="flex h-full gap-4 rounded-3xl border border-line bg-surface p-6 shadow-[var(--shadow-soft)]">
              <span className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl", f.tone)}><f.icon className="size-5" strokeWidth={1.8} /></span>
              <div>
                <h3 className="text-xl font-medium">{f.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-ink-2">{f.body}</p>
              </div>
            </article>
          </StaggerItem>
        ))}
      </Stagger>
    </section>
  );
}
