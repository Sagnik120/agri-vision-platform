"use client";

import { Activity, CircleCheck, CircleDashed, CircleX, PlugZap, Sprout, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/card";
import { cn } from "@/lib/utils";

import { type CountRow, type DataSource, useFarmActivity } from "./api";
import { BarList } from "./charts";

const STATUS = {
  ok: { icon: CircleCheck, cls: "text-leaf", label: "Working" },
  degraded: { icon: TriangleAlert, cls: "text-amber", label: "Fallback in use" },
  down: { icon: CircleX, cls: "text-brick", label: "Down" },
  off: { icon: CircleDashed, cls: "text-ink-3", label: "Off" },
  unknown: { icon: CircleDashed, cls: "text-ink-3", label: "Not checked" },
} as const;

function Stat({ label, value, sub }: { label: string; value: React.ReactNode; sub?: string }) {
  return (
    <Card className="p-4">
      <p className="text-sm font-semibold text-ink-2">{label}</p>
      <p className="mt-1 font-display text-3xl text-ink">{value}</p>
      {sub && <p className="mt-1 text-xs text-ink-3">{sub}</p>}
    </Card>
  );
}

function Bars({ title, rows, empty }: { title: string; rows: CountRow[]; empty: string }) {
  return (
    <Card className="p-5">
      <h2 className="mb-4 text-lg font-medium">{title}</h2>
      <BarList rows={rows.map((r) => ({ key: r.label, label: r.label, value: r.count }))} emptyLabel={empty} />
    </Card>
  );
}

function SourceRow({ s }: { s: DataSource }) {
  const st = STATUS[s.status] ?? STATUS.unknown;
  return (
    <li className="flex flex-wrap items-start gap-3 py-3">
      <st.icon className={cn("mt-0.5 size-5 shrink-0", st.cls)} />
      <div className="min-w-0 flex-1">
        <p className="font-semibold text-ink">{s.name} <span className={cn("ml-1 text-xs font-bold", st.cls)}>{st.label}</span></p>
        <p className="text-sm text-ink-2">{s.provider} · {s.config}</p>
        {s.detail && <p className="text-xs text-ink-3">{s.detail}</p>}
      </div>
      {s.ms != null && <span className="text-xs text-ink-3 tabular-nums">{s.ms} ms</span>}
    </li>
  );
}

export function FarmActivityView() {
  const [probe, setProbe] = useState(false);
  const q = useFarmActivity(probe);
  const d = q.data;
  return (
    <div>
      <div className="mb-6">
        <p className="flex items-center gap-2 text-xs font-bold tracking-wide text-leaf uppercase"><Sprout className="size-4" /> Admin</p>
        <h1 className="mt-1 text-3xl font-medium sm:text-4xl">Farm activity &amp; data</h1>
        <p className="mt-1 max-w-2xl text-ink-2">How farmers use Plan, My crops, Sell and My animals, and whether every live data source behind them is working.</p>
      </div>
      {q.isError && <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} />}
      {!d && q.isPending && <div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div>}
      {d && (
        <div className="space-y-6">
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 text-lg font-medium"><PlugZap className="size-5 text-leaf" /> Live data sources</h2>
              <Button size="sm" variant="outline" loading={q.isFetching && probe} onClick={() => (probe ? q.refetch() : setProbe(true))}>
                <Activity /> {probe ? "Check again" : "Run live check"}
              </Button>
            </div>
            <p className="mt-1 text-xs text-ink-3">The live check sends one request to each free source (data.gov.in, Open-Meteo). It never calls Gemini: its row shows today&apos;s budget use instead.</p>
            <ul className="mt-2 divide-y divide-line">{d.data_sources.map((s) => <SourceRow key={s.name} s={s} />)}</ul>
          </Card>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Farmers" value={d.farmers} sub={`${d.profiles_complete} with a complete farm profile`} />
            <Stat label="Crops being tracked" value={d.plans.active} sub={`${d.plans.total} plans · ${d.plans.harvested} harvested · ${d.plans.acres} acres`} />
            <Stat label="Season tasks done" value={d.plans.tasks_done} sub="ticked in My crops" />
            <Stat label="Animals registered" value={d.animals.total} sub={`${d.animals.care_events} vaccinations / dewormings recorded`} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Bars title="Crops farmers grow (profiles)" rows={d.crops_grown} empty="No farm profiles yet" />
            <Bars title="Crops tracked this season" rows={d.crops_tracked} empty="No crop is being tracked yet" />
            <Bars title="Animals by species" rows={d.animals.by_species} empty="No animals registered yet" />
            <Bars title="Water for irrigation" rows={d.irrigation} empty="No answers yet" />
          </div>
          {d.avg_acres != null && <p className="text-sm text-ink-3">Average farm size: {d.avg_acres} acres.</p>}
        </div>
      )}
    </div>
  );
}
