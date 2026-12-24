"use client";

import {
  ArrowRight, BellRing, CalendarDays, History, MapPin, ScanLine, WifiOff,
} from "lucide-react";
import Link from "next/link";

import { Card } from "@/components/ui/card";
import { greetingKey } from "@/core/format";
import type { MessageKey } from "@/core/i18n";
import { DashboardAlerts } from "@/features/alerts/alerts-view";
import { useAlerts, useHistory, useMeta } from "@/features/farm/queries";
import { useOnline } from "@/features/voice/speech";

import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { FarmCalendar } from "./farm-calendar";
import { AskSaathiBar, ProfilePrompt, TodayGrid, useToday } from "./today-panels";
import { WeatherCard } from "./weather-card";


function SectionTitle({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-3">
      <h2 className="text-2xl font-medium">{children}</h2>
      {action}
    </div>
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

export function DashboardView() {
  const { t, lang, n, region } = useI18n();
  const { farmer } = useSession();
  const history = useHistory();
  const meta = useMeta();
  const online = useOnline();
  const todayQ = useToday();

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
      </header>

      {todayQ.data && <ProfilePrompt today={todayQ.data} />}

      <section className="space-y-4">
        {!online && (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-paper-2 px-4 py-3 text-sm font-medium text-ink-2" role="status">
            <WifiOff className="size-4 shrink-0 text-ink-3" /> {t("va.offline")}
          </div>
        )}
        <AskSaathiBar />
        <QuickActions showCheck />
      </section>

      {todayQ.data ? <TodayGrid today={todayQ.data} /> : todayQ.isPending ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-48 rounded-2xl" />)}</div>
      ) : null}

      {/* Today's context: weather and nearby alerts side by side */}
      <section className="grid items-stretch gap-6 lg:grid-cols-2">
        <WeatherCard />
        <DashboardAlerts />
      </section>

      <div>
        <section>
          <SectionTitle>{t("cal.title")}</SectionTitle>
          <FarmCalendar items={history.data ?? []} loading={history.isPending} />
        </section>
      </div>
    </div>
  );
}
