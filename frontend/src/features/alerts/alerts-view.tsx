"use client";

import { ArrowRight, BellRing, Building2, ChevronLeft, ChevronRight, CalendarRange, LifeBuoy, MapPin, Radar, ShieldAlert, ShieldCheck, Siren } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

import { EmptyState, ErrorState } from "@/components/feedback/empty-state";
import { Stagger, StaggerItem } from "@/components/motion/reveal";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { timeAgo } from "@/core/format";
import type { MessageKey } from "@/core/i18n";
import type { AlertSeverity, RegionAlert } from "@/core/types";
import { useAlerts } from "@/features/farm/queries";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

const TONE: Record<AlertSeverity, "brick" | "amber" | "leaf"> = { high: "brick", medium: "amber", low: "leaf" };
const RAIL: Record<AlertSeverity, string> = { high: "bg-brick", medium: "bg-amber", low: "bg-sage" };
const SOURCE_ICON = { admin: Building2, outbreak: Radar, season: CalendarRange } as const;

function useAlertText(a: RegionAlert) {
  const { lang, cond, text } = useI18n();
  if (a.source === "admin") {
    return {
      title: (lang === "hi" && a.title_hi) || a.title || "",
      body: (lang === "hi" && a.message_hi) || a.message || "",
    };
  }
  return { title: cond(a.condition ?? ""), body: text(a.description ?? "") };
}

export function AlertCard({ a, compact = false }: { a: RegionAlert; compact?: boolean }) {
  const { t, n, lang, text } = useI18n();
  const { title, body } = useAlertText(a);
  const Icon = SOURCE_ICON[a.source];
  return (
    <Card className="relative overflow-hidden p-5 pl-6">
      <span className={cn("absolute inset-y-0 left-0 w-1.5", RAIL[a.severity])} />
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={TONE[a.severity]}>
          {a.severity === "high" ? <Siren /> : <ShieldAlert />} {t(`alerts.severity.${a.severity}` as MessageKey)}
        </Badge>
        <Badge><Icon /> {t(a.own_farm_only ? "alerts.source.yours" : (`alerts.source.${a.source}` as MessageKey))}</Badge>
        {a.domain && <Badge>{a.domain === "crop" ? t("common.crop") : t("common.livestock")}</Badge>}
        {a.safety_critical && <Badge tone="brick">{t("alerts.critical")}</Badge>}
      </div>
      <h3 className="mt-3 font-display text-xl font-medium first-letter:uppercase">{title}</h3>
      {a.source === "outbreak" && (
        <p className="mt-1 text-sm font-semibold text-ink-2">
          {t("alerts.cases", { cases: a.cases ?? 0, farms: a.farms ?? 0, days: a.window_days ?? 14 })}
          {a.last_seen && <span className="font-medium text-ink-3"> · {t("alerts.lastSeen", { when: n(timeAgo(a.last_seen, lang)) })}</span>}
        </p>
      )}
      {body && <p className="mt-2 leading-relaxed text-ink-2">{body}</p>}

      {!compact && !!a.precautions?.length && (
        <div className="mt-4 rounded-xl bg-leaf-50 p-4">
          <p className="flex items-center gap-1.5 text-xs font-bold tracking-wide text-leaf uppercase"><ShieldCheck className="size-4" /> {t("alerts.precautions")}</p>
          <ul className="mt-2 space-y-1.5">
            {a.precautions.map((p, i) => (
              <li key={i} className="flex gap-2 text-sm leading-relaxed text-ink">
                <span className="mt-2 size-1.5 shrink-0 rounded-full bg-leaf" /> {text(p)}
              </li>
            ))}
          </ul>
        </div>
      )}
      {!compact && a.watch_for && (
        <p className="mt-3 flex gap-2 text-sm text-ink-2">
          <LifeBuoy className="mt-0.5 size-4 shrink-0 text-amber" />
          <span><span className="font-bold">{t("alerts.watchFor")}: </span>{text(a.watch_for)}</span>
        </p>
      )}
      {compact && !!a.precautions?.length && (
        <p className="mt-2 flex gap-1.5 text-sm text-leaf"><ShieldCheck className="mt-0.5 size-4 shrink-0" /> {text(a.precautions[0])}</p>
      )}
    </Card>
  );
}

const SEVERITY_RANK: Record<AlertSeverity, number> = { high: 0, medium: 1, low: 2 };
const when = (a: RegionAlert) => a.last_seen ?? a.created_at ?? "";

/** Dashboard panel: one alert at a time (most serious, then most recent), same height as the weather card. */
export function DashboardAlerts() {
  const { t, n, lang, text, region } = useI18n();
  const q = useAlerts();
  const [index, setIndex] = useState(0);

  const list = [...(q.data?.alerts ?? [])].sort(
    (a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity] || when(b).localeCompare(when(a)),
  );
  const i = list.length ? Math.min(index, list.length - 1) : 0;
  const a = list[i];
  const s = q.data?.seasonal[0];
  const go = (d: number) => setIndex((x) => (x + d + list.length) % list.length);

  return (
    <Card className="flex h-full min-h-[26rem] flex-col p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-2 text-xs font-bold tracking-wide text-ink-3 uppercase">
            <BellRing className="size-4 text-leaf" /> {t("alerts.title")}
            {list.length > 0 && (
              <span className={cn("rounded-full px-2 py-0.5 text-[0.7rem] text-paper", q.data?.counts.high ? "bg-brick" : "bg-amber")}>{n(list.length)}</span>
            )}
          </p>
          {q.data?.region && <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-ink-2"><MapPin className="size-4 text-leaf" /> {region(q.data.region)}</p>}
        </div>
        <Link href="/alerts" className="group inline-flex shrink-0 items-center gap-1 text-sm font-bold text-leaf">
          {t("alerts.viewAll")} <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
        </Link>
      </div>

      {q.isPending ? (
        <div className="mt-6 space-y-3"><div className="skeleton h-6 w-1/2" /><div className="skeleton h-4 w-full" /><div className="skeleton h-24 w-full" /></div>
      ) : q.isError ? (
        <p className="mt-6 text-sm text-ink-3">{text((q.error as Error).message)}</p>
      ) : !a ? (
        <div className="flex flex-1 flex-col items-center justify-center text-center">
          <span className="flex size-14 items-center justify-center rounded-2xl bg-leaf-50 text-leaf"><ShieldCheck className="size-7" /></span>
          <p className="mt-4 font-semibold text-ink">{q.data?.region ? t("alerts.none") : t("alerts.noRegion")}</p>
          {s && q.data && <SeasonLine a={s} season={q.data.season} />}
        </div>
      ) : (
        <>
          <div className="relative mt-5 flex-1 overflow-hidden">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={a.id} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.25 }}>
                <AlertSummary a={a} />
                {a.last_seen && <p className="mt-2 text-xs text-ink-3">{t("alerts.lastSeen", { when: n(timeAgo(a.last_seen, lang)) })}</p>}
              </motion.div>
            </AnimatePresence>
          </div>
          {list.length > 1 && (
            <div className="mt-4 flex items-center justify-between border-t border-line pt-4">
              <button onClick={() => go(-1)} aria-label={t("alerts.prev")} className="flex size-9 items-center justify-center rounded-full border border-line bg-surface text-ink-2 hover:bg-paper-2">
                <ChevronLeft className="size-4" />
              </button>
              <div className="flex items-center gap-1.5" role="tablist" aria-label={t("alerts.title")}>
                {list.map((x, k) => (
                  <button key={x.id} role="tab" aria-selected={k === i} aria-label={`${k + 1}`} onClick={() => setIndex(k)}
                    className={cn("h-2 rounded-full transition-all", k === i ? "w-6 bg-leaf" : "w-2 bg-line-2 hover:bg-ink-3")} />
                ))}
              </div>
              <button onClick={() => go(1)} aria-label={t("alerts.next")} className="flex size-9 items-center justify-center rounded-full border border-line bg-surface text-ink-2 hover:bg-paper-2">
                <ChevronRight className="size-4" />
              </button>
            </div>
          )}
        </>
      )}
    </Card>
  );
}

/** Body of one alert inside the dashboard panel (no outer card). */
function AlertSummary({ a }: { a: RegionAlert }) {
  const { t, text } = useI18n();
  const { title, body } = useAlertText(a);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={TONE[a.severity]}>{a.severity === "high" ? <Siren /> : <ShieldAlert />} {t(`alerts.severity.${a.severity}` as MessageKey)}</Badge>
        <Badge>{t(a.own_farm_only ? "alerts.source.yours" : (`alerts.source.${a.source}` as MessageKey))}</Badge>
        {a.domain && <Badge>{a.domain === "crop" ? t("common.crop") : t("common.livestock")}</Badge>}
      </div>
      <h3 className="mt-3 font-display text-2xl font-medium first-letter:uppercase">{title}</h3>
      {a.source === "outbreak" && (
        <p className="mt-1 text-sm font-semibold text-ink-2">{t("alerts.cases", { cases: a.cases ?? 0, farms: a.farms ?? 0, days: a.window_days ?? 14 })}</p>
      )}
      {body && <p className="mt-2 line-clamp-3 text-sm leading-relaxed text-ink-2">{body}</p>}
      {!!a.precautions?.length && (
        <div className="mt-4 rounded-xl bg-leaf-50 p-3.5">
          <p className="flex items-center gap-1.5 text-xs font-bold tracking-wide text-leaf uppercase"><ShieldCheck className="size-4" /> {t("alerts.precautions")}</p>
          <p className="mt-1.5 line-clamp-3 text-sm leading-relaxed text-ink">{text(a.precautions[0])}</p>
        </div>
      )}
    </div>
  );
}

function SeasonLine({ a, season }: { a: RegionAlert; season: string }) {
  const { t, cond } = useI18n();
  return (
    <p className="mt-0.5 text-sm text-ink-3">
      {t("alerts.seasonTitle", { season: t(`season.${season}` as MessageKey) })}: {cond(a.condition ?? "")}
    </p>
  );
}

export function AlertsView() {
  const { t, region, text } = useI18n();
  const q = useAlerts();
  const d = q.data;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-medium sm:text-5xl">{t("alerts.title")}</h1>
          <p className="mt-2 max-w-2xl text-ink-2">{t("alerts.subtitle")}</p>
        </div>
        {d?.region && (
          <span className="inline-flex h-9 items-center gap-2 rounded-full border border-line bg-surface px-3.5 text-sm font-semibold text-ink-2">
            <MapPin className="size-4" /> {t("alerts.region", { region: region(d.region) })}
          </span>
        )}
      </div>

      {q.isError ? (
        <ErrorState message={text((q.error as Error).message)} onRetry={() => q.refetch()} retryLabel={t("common.retry")} />
      ) : !d ? (
        <div className="space-y-4">{[0, 1].map((i) => <div key={i} className="skeleton h-44 w-full rounded-3xl" />)}</div>
      ) : (
        <>
          {!d.region && (
            <EmptyState title={t("alerts.noRegion")} action={<Button href="/settings">{t("nav.settings")}</Button>} />
          )}
          {d.region && d.alerts.length === 0 && (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
              <Card className="flex items-center gap-4 p-6">
                <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-leaf-50 text-leaf"><ShieldCheck className="size-6" /></span>
                <p className="font-semibold text-ink">{t("alerts.none")}</p>
              </Card>
            </motion.div>
          )}
          {d.alerts.length > 0 && (
            <Stagger inView={false} className="grid gap-4 lg:grid-cols-2">
              {d.alerts.map((a) => <StaggerItem key={a.id}><AlertCard a={a} /></StaggerItem>)}
            </Stagger>
          )}

          {d.seasonal.length > 0 && (
            <section>
              <h2 className="mb-4 text-2xl font-medium">{t("alerts.seasonTitle", { season: t(`season.${d.season}` as MessageKey) })}</h2>
              <Stagger inView={false} className="grid gap-4 lg:grid-cols-2">
                {d.seasonal.map((a) => <StaggerItem key={a.id}><AlertCard a={a} /></StaggerItem>)}
              </Stagger>
            </section>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-5">
            <p className="text-xs text-ink-3">{t("alerts.privacy")}</p>
            <Button href="/diagnose">{t("alerts.checkNow")} <ArrowRight /></Button>
          </div>
        </>
      )}
    </div>
  );
}
