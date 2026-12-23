"use client";

import {
  ArrowRight, BellRing, CalendarDays, CheckCircle2, CloudOff, History, LayoutGrid, ListChecks, MapPin, Mic, ScanLine, TriangleAlert, WifiOff,
} from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/feedback/empty-state";
import { CountUp, Stagger, StaggerItem } from "@/components/motion/reveal";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { greetingKey } from "@/core/format";
import type { MessageKey } from "@/core/i18n";
import { DashboardAlerts } from "@/features/alerts/alerts-view";
import { HistoryCard, HistoryCardSkeleton } from "@/features/history/history-card";
import { useAlerts, useHistory, useMeta, useStats } from "@/features/farm/queries";
import { useOnline } from "@/features/voice/speech";
import { VoiceAssistant } from "@/features/voice/voice-assistant";
import { storage, useStoredValue } from "@/lib/storage";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { FarmCalendar } from "./farm-calendar";
import { WeatherCard } from "./weather-card";

const ASSISTANT_KEY = "agrivision.assistant";

function SectionTitle({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-3">
      <h2 className="text-2xl font-medium">{children}</h2>
      {action}
    </div>
  );
}

function ViewAll({ href }: { href: string }) {
  const { t } = useI18n();
  return (
    <Link href={href} className="group inline-flex shrink-0 items-center gap-1 text-sm font-bold text-leaf">
      {t("dash.viewAll")} <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" />
    </Link>
  );
}

/** Assistant on/off as a two-option switch, so the current mode is always obvious. */
function ModeSwitch({ assistantOn, onChange }: { assistantOn: boolean; onChange: (on: boolean) => void }) {
  const { t } = useI18n();
  const opts = [
    { on: true, icon: Mic, label: t("dash.mode.assistant") },
    { on: false, icon: LayoutGrid, label: t("dash.mode.classic") },
  ];
  return (
    <div role="radiogroup" aria-label={t("dash.mode.label")} className="inline-flex rounded-full border border-line bg-surface p-1">
      {opts.map((o) => {
        const active = o.on === assistantOn;
        return (
          <button
            key={String(o.on)}
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.on)}
            className={cn("relative inline-flex h-8 items-center gap-1.5 rounded-full px-3.5 text-sm font-semibold transition-colors", active ? "text-paper" : "text-ink-2 hover:text-ink")}
          >
            {active && <motion.span layoutId="dash-mode" className="absolute inset-0 -z-0 rounded-full bg-leaf" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
            <o.icon className="relative size-4" />
            <span className="relative">{o.label}</span>
          </button>
        );
      })}
    </div>
  );
}

function NewCheckHero() {
  const { t } = useI18n();
  return (
    <Link href="/diagnose" className="group block h-full">
      <motion.div
        whileHover={{ scale: 1.005 }}
        className="relative flex h-full min-h-64 overflow-hidden rounded-3xl bg-leaf p-7 text-paper shadow-[var(--shadow-lift)] sm:p-9"
      >
        <div className="pointer-events-none absolute inset-0 opacity-[0.1] [background-image:radial-gradient(circle,#fff_1px,transparent_1px)] [background-size:20px_20px]" />
        <div className="pointer-events-none absolute -top-20 -right-10 size-64 rounded-full bg-ochre/30 blur-3xl transition-transform duration-700 group-hover:scale-125" />
        <div className="relative flex w-full items-center justify-between gap-6">
          <div>
            <h2 className="text-3xl font-medium !text-paper sm:text-4xl">{t("dash.newCheck")}</h2>
            <p className="mt-2 max-w-md text-paper/75">{t("dash.newCheckBody")}</p>
            <span className="mt-6 inline-flex h-11 items-center gap-2 rounded-xl bg-ochre px-5 font-semibold text-ink transition-transform duration-300 group-hover:translate-x-1">
              {t("nav.diagnose")} <ArrowRight className="size-4" />
            </span>
          </div>
          <div className="relative hidden size-28 shrink-0 items-center justify-center rounded-3xl border border-paper/20 bg-paper/10 sm:flex">
            <ScanLine className="size-12 text-paper" strokeWidth={1.4} />
            <span className="absolute inset-x-4 top-4 h-0.5 animate-scan rounded-full bg-ochre shadow-[0_0_12px_var(--ochre)]" />
          </div>
        </div>
      </motion.div>
    </Link>
  );
}

function QuickActions({ showCheck }: { showCheck: boolean }) {
  const { t, n } = useI18n();
  const alerts = useAlerts();
  const count = alerts.data?.counts.total ?? 0;
  const items = [
    ...(showCheck ? [{ href: "/diagnose", icon: ScanLine, title: t("nav.diagnose"), body: t("dash.qa.check"), tone: "bg-leaf text-paper" }] : []),
    { href: "/alerts", icon: BellRing, title: t("nav.alerts"), body: count === 1 ? t("dash.qa.alertsOne") : count ? t("dash.qa.alertsCount", { n: n(count) }) : t("dash.qa.alerts"), tone: count ? "bg-brick-50 text-brick" : "bg-ochre-50 text-ochre-700" },
    { href: "/history", icon: History, title: t("nav.history"), body: t("dash.qa.history"), tone: "bg-paper-2 text-ink-2" },
  ];
  return (
    <div className={cn("grid gap-3", showCheck ? "sm:grid-cols-3" : "sm:grid-cols-2")}>
      {items.map((it) => (
        <Link key={it.href} href={it.href} className="group">
          <Card className="flex h-full items-center gap-3.5 p-4 transition-colors group-hover:border-leaf/40">
            <span className={cn("flex size-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-300 group-hover:-rotate-6", it.tone)}>
              <it.icon className="size-5" strokeWidth={1.8} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block font-semibold text-ink">{it.title}</span>
              <span className="block text-xs leading-snug text-ink-3">{it.body}</span>
            </span>
            <ArrowRight className="size-4 shrink-0 text-ink-3 transition-transform group-hover:translate-x-0.5 group-hover:text-leaf" />
          </Card>
        </Link>
      ))}
    </div>
  );
}

/** All farm numbers in one card instead of five separate blocks. */
function FarmGlance() {
  const { t, n, lang, text } = useI18n();
  const stats = useStats();
  const s = stats.data;
  if (stats.isError) return <ErrorState message={text((stats.error as Error).message)} onRetry={() => stats.refetch()} retryLabel={t("common.retry")} />;

  const tiles: { icon: typeof ListChecks; label: MessageKey; value?: number; tone: string }[] = [
    { icon: ListChecks, label: "dash.stat.total", value: s?.total, tone: "text-ink-2 bg-paper-2" },
    { icon: CheckCircle2, label: "dash.stat.healthy", value: s?.healthy, tone: "text-leaf bg-leaf-50" },
    { icon: TriangleAlert, label: "dash.stat.attention", value: s?.needs_attention, tone: "text-brick bg-brick-50" },
    { icon: CloudOff, label: "dash.stat.offline", value: s?.offline, tone: "text-ochre-700 bg-ochre-50" },
  ];
  const cropShare = s && s.total ? (s.crop / s.total) * 100 : 50;

  return (
    <Card className="p-5 sm:p-6">
      <Stagger inView={false} className="grid grid-cols-2 gap-4 lg:grid-cols-4 lg:divide-x lg:divide-line">
        {tiles.map((tile) => (
          <StaggerItem key={tile.label} className="flex items-center gap-3 lg:px-4 lg:first:pl-0">
            <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-xl", tile.tone)}>
              <tile.icon className="size-5" strokeWidth={1.8} />
            </span>
            <div className="min-w-0">
              <p className="font-display text-3xl leading-none font-semibold text-ink tabular-nums">
                {tile.value === undefined ? <span className="skeleton inline-block h-7 w-10 align-middle" /> : <CountUp key={lang} value={tile.value} format={n} />}
              </p>
              <p className="mt-1 truncate text-xs font-medium text-ink-3">{t(tile.label)}</p>
            </div>
          </StaggerItem>
        ))}
      </Stagger>
      {s && s.total > 0 && (
        <div className="mt-5 border-t border-line pt-4">
          <div className="flex items-center justify-between text-xs font-bold">
            <span className="text-leaf">{t("common.crop")} · {n(s.crop)}</span>
            <span className="text-ochre-700">{n(s.livestock)} · {t("common.livestock")}</span>
          </div>
          <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-paper-3">
            <motion.div className="h-full bg-leaf" initial={{ width: 0 }} animate={{ width: `${cropShare}%` }} transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1], delay: 0.3 }} />
            <motion.div className="h-full bg-ochre" initial={{ width: 0 }} animate={{ width: `${100 - cropShare}%` }} transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1], delay: 0.3 }} />
          </div>
        </div>
      )}
    </Card>
  );
}

export function DashboardView() {
  const { t, lang, n, region } = useI18n();
  const { farmer } = useSession();
  const history = useHistory();
  const meta = useMeta();
  const online = useOnline();
  // The voice assistant is the default home screen; farmers can switch to the classic view any time.
  const assistantOn = useStoredValue(ASSISTANT_KEY) === "on"; // opt-in: Kisan Saathi (/saathi) is the main assistant
  const showAssistant = assistantOn && online;

  const seasonLabel = (s: string) => (["kharif", "rabi", "zaid"].includes(s) ? t(`season.${s}` as MessageKey) : s);
  const firstName = farmer?.name?.split(" ")[0] ?? "";
  const today = new Date().toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { weekday: "long", day: "numeric", month: "long" });

  return (
    <div className="space-y-10">
      {/* Header: who / where / when, and the mode switch */}
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="text-sm font-semibold text-ink-3">{n(today)}</p>
          <h1 className="mt-1 text-4xl font-medium sm:text-5xl">
            {t(greetingKey())}, <span className="text-leaf italic">{firstName}</span>
          </h1>
          <div className="mt-3 flex flex-wrap gap-2 text-sm font-semibold text-ink-2">
            <Link href="/settings" className="inline-flex items-center gap-1.5 rounded-full bg-paper-2 px-3 py-1 transition-colors hover:text-leaf">
              <MapPin className="size-3.5" /> {farmer?.region ? region(farmer.region) : t("dash.regionUnset")}
            </Link>
            {meta.data && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-paper-2 px-3 py-1">
                <CalendarDays className="size-3.5" /> {t("dash.season")}: {seasonLabel(meta.data.current_season)}
              </span>
            )}
          </div>
        </div>
        <ModeSwitch assistantOn={assistantOn} onChange={(on) => storage.set(ASSISTANT_KEY, on ? "on" : "off")} />
      </header>

      {/* Main action: the assistant (or the New check banner) across the full width */}
      <section className="space-y-4">
        {assistantOn && !online && (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-paper-2 px-4 py-3 text-sm font-medium text-ink-2" role="status">
            <WifiOff className="size-4 shrink-0 text-ink-3" /> {t("va.offline")}
          </div>
        )}
        {showAssistant ? <VoiceAssistant /> : <NewCheckHero />}
        <QuickActions showCheck={showAssistant} />
      </section>

      {/* Today's context: weather and nearby alerts side by side */}
      <section className="grid items-stretch gap-6 lg:grid-cols-2">
        <WeatherCard />
        <DashboardAlerts />
      </section>

      <section>
        <SectionTitle>{t("dash.glance")}</SectionTitle>
        <FarmGlance />
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <section>
          <SectionTitle action={<ViewAll href="/history" />}>{t("dash.recent")}</SectionTitle>
          {history.isPending ? (
            <div className="space-y-3">{[0, 1, 2].map((i) => <HistoryCardSkeleton key={i} />)}</div>
          ) : history.data?.length ? (
            <Stagger inView={false} className="space-y-3">
              {history.data.slice(0, 3).map((item) => (
                <StaggerItem key={item.id}><HistoryCard item={item} /></StaggerItem>
              ))}
            </Stagger>
          ) : (
            <EmptyState title={t("hist.empty")} body={t("hist.emptyBody")} action={<Button href="/diagnose">{t("dash.newCheck")}</Button>} />
          )}
        </section>
        <section>
          <SectionTitle>{t("cal.title")}</SectionTitle>
          <FarmCalendar items={history.data ?? []} loading={history.isPending} />
        </section>
      </div>
    </div>
  );
}
