"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowDownRight, ArrowUpRight, Bot, CheckCircle2, Gauge, MessagesSquare, ShieldAlert, Terminal } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/card";
import { cn } from "@/lib/utils";

import { adminApi, type AiMetric, useAiMetrics, useAssistantAnalytics, useSafety } from "./api";

function Header({ icon: Icon, title, body, action }: { icon: typeof Gauge; title: string; body: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="flex items-center gap-2 text-xs font-bold tracking-wide text-leaf uppercase"><Icon className="size-4" /> Admin</p>
        <h1 className="mt-1 text-3xl font-medium sm:text-4xl">{title}</h1>
        <p className="mt-1 max-w-2xl text-ink-2">{body}</p>
      </div>
      {action}
    </div>
  );
}

function Days({ value, onChange }: { value: number; onChange: (d: number) => void }) {
  return (
    <div className="inline-flex rounded-xl border border-line bg-surface p-1">
      {[7, 30, 90].map((d) => (
        <button key={d} onClick={() => onChange(d)} className={cn("rounded-lg px-3 py-1.5 text-sm font-bold", value === d ? "bg-leaf text-paper" : "text-ink-2")}>{d}d</button>
      ))}
    </div>
  );
}

const fmt = (v: number, unit: string) => (unit === "%" ? `${v}%` : unit ? `${v} ${unit}` : String(v));

function MetricCard({ m }: { m: AiMetric }) {
  const [open, setOpen] = useState(false);
  const delta = m.baseline == null ? null : +(m.value - m.baseline).toFixed(2);
  const good = delta == null ? null : m.better === "higher" ? delta >= 0 : delta <= 0;
  return (
    <Card className="flex flex-col p-4">
      <p className="text-sm font-semibold text-ink-2">{m.label}</p>
      <p className="mt-1 font-display text-3xl text-ink">{fmt(m.value, m.unit)}</p>
      {delta != null && (
        <p className={cn("mt-1 inline-flex items-center gap-1 text-xs font-bold", good ? "text-leaf" : "text-brick")}>
          {delta >= 0 ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}
          from {fmt(m.baseline!, m.unit)} ({delta > 0 ? "+" : ""}{fmt(delta, m.unit)})
        </p>
      )}
      {m.note && <p className="mt-2 text-xs text-ink-3">{m.note}</p>}
      <button onClick={() => setOpen((o) => !o)} className="mt-auto pt-3 text-left text-xs font-bold text-leaf">{open ? "Hide source" : "Source & reproduce"}</button>
      {open && (
        <div className="mt-2 space-y-1 rounded-lg bg-paper-2 p-2 text-xs">
          <p className="break-all text-ink-2">{m.source}</p>
          {m.command && <p className="flex items-start gap-1.5 font-mono break-all text-ink"><Terminal className="mt-0.5 size-3 shrink-0" />{m.command}</p>}
        </div>
      )}
    </Card>
  );
}

export function AiMetricsView() {
  const q = useAiMetrics();
  return (
    <div>
      <Header icon={Gauge} title="AI quality & evidence" body="Every number comes from a committed eval or benchmark file. Before → after deltas changed one thing at a time." />
      {q.isPending ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36" />)}</div>
        : q.isError ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} />
        : (
          <div className="space-y-8">
            {q.data.groups.map((g) => (
              <section key={g}>
                <h2 className="mb-3 text-lg font-semibold">{g}</h2>
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  {q.data.metrics.filter((m) => m.group === g).map((m) => <MetricCard key={m.label} m={m} />)}
                </div>
              </section>
            ))}
            <p className="text-xs text-ink-3">Generated {q.data.generated_at.slice(0, 19).replace("T", " ")} · regenerate with <code>python eval/summarize_metrics.py</code></p>
          </div>
        )}
    </div>
  );
}

const SEV = { high: "brick", medium: "amber", low: "neutral" } as const;

export function SafetyView() {
  const [days, setDays] = useState(30);
  const [onlyOpen, setOnlyOpen] = useState(false);
  const q = useSafety(days);
  const qc = useQueryClient();
  const review = useMutation({ mutationFn: adminApi.reviewSafety, onSuccess: () => qc.invalidateQueries({ queryKey: ["admin", "safety"] }) });
  const events = (q.data?.events ?? []).filter((e) => !onlyOpen || !e.reviewed);
  return (
    <div>
      <Header icon={ShieldAlert} title="Safety alerts" body="Messages Saathi refused (self-harm, harm to others, banned chemicals, animal cruelty) and notifiable animal diseases found in photo checks."
              action={<Days value={days} onChange={setDays} />} />
      {q.isPending ? <Skeleton className="h-64" /> : q.isError ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card className={cn("p-4", q.data.open_high > 0 && "border-brick bg-brick-50")}><p className="text-sm text-ink-2">Open high-severity (7d)</p><p className="font-display text-3xl">{q.data.open_high}</p></Card>
            <Card className="p-4"><p className="text-sm text-ink-2">Events ({days}d)</p><p className="font-display text-3xl">{q.data.total}</p></Card>
            <Card className="p-4"><p className="mb-1 text-sm text-ink-2">By category</p>
              {Object.entries(q.data.by_category).map(([k, v]) => <p key={k} className="flex justify-between text-sm"><span>{k.replace(/_/g, " ")}</span><b>{v}</b></p>)}
              {!Object.keys(q.data.by_category).length && <p className="text-sm text-ink-3">—</p>}</Card>
            <Card className="p-4"><p className="mb-1 text-sm text-ink-2">Notifiable disease by region</p>
              {Object.entries(q.data.notifiable_by_region).map(([k, v]) => <p key={k} className="flex justify-between text-sm"><span>{k}</span><b>{v}</b></p>)}
              {!Object.keys(q.data.notifiable_by_region).length && <p className="text-sm text-ink-3">None</p>}</Card>
          </div>
          <label className="flex items-center gap-2 text-sm font-semibold"><input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} className="size-4 accent-[var(--leaf)]" /> Only unreviewed</label>
          <Card className="overflow-x-auto p-0">
            <table className="w-full text-sm">
              <thead className="bg-paper-2 text-left text-xs text-ink-3 uppercase">
                <tr><th className="px-4 py-3">When</th><th className="px-4 py-3">Category</th><th className="px-4 py-3">Excerpt</th><th className="px-4 py-3">Farm / region</th><th className="px-4 py-3 text-right">Status</th></tr>
              </thead>
              <tbody className="divide-y divide-line">
                {events.map((e) => (
                  <tr key={e.event_id} className={cn(!e.reviewed && e.severity === "high" && "bg-brick-50/50")}>
                    <td className="px-4 py-3 whitespace-nowrap text-ink-2">{e.created_at.slice(0, 16).replace("T", " ")}</td>
                    <td className="px-4 py-3"><Badge tone={SEV[e.severity]}>{e.category.replace(/_/g, " ")}</Badge><p className="mt-1 text-xs text-ink-3">{e.source} · {e.action}</p></td>
                    <td className="max-w-xs px-4 py-3 text-ink-2"><span className="line-clamp-2">{e.excerpt ?? "—"}</span></td>
                    <td className="px-4 py-3 text-xs text-ink-2">{e.farm_id ?? "—"}<br />{e.region ?? ""}</td>
                    <td className="px-4 py-3 text-right">
                      {e.reviewed ? <span className="inline-flex items-center gap-1 text-xs font-bold text-leaf"><CheckCircle2 className="size-3.5" /> Reviewed</span>
                        : <Button size="sm" variant="outline" onClick={() => review.mutate(e.event_id)} loading={review.isPending && review.variables === e.event_id}>Mark reviewed</Button>}
                    </td>
                  </tr>
                ))}
                {!events.length && <tr><td colSpan={5} className="px-4 py-8 text-center text-ink-3">No safety events in this period.</td></tr>}
              </tbody>
            </table>
          </Card>
        </div>
      )}
    </div>
  );
}

function Bars({ data, total }: { data: Record<string, number>; total?: number }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = total ?? Math.max(1, ...entries.map(([, v]) => v));
  if (!entries.length) return <p className="text-sm text-ink-3">No data yet.</p>;
  return (
    <ul className="space-y-2">
      {entries.map(([k, v]) => (
        <li key={k}>
          <div className="flex justify-between text-sm"><span className="truncate">{k.replace(/_/g, " ")}</span><b>{v}</b></div>
          <div className="mt-0.5 h-2 rounded-full bg-paper-2"><div className="h-2 rounded-full bg-leaf" style={{ width: `${(v / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

export function AssistantView() {
  const [days, setDays] = useState(30);
  const q = useAssistantAnalytics(days);
  const pct = (v: number | null) => (v == null ? "—" : `${Math.round(v * 100)}%`);
  return (
    <div>
      <Header icon={Bot} title="Kisan Saathi analytics" body="What farmers ask, how each reply was produced, and how much of the free Gemini budget is used."
              action={<Days value={days} onChange={setDays} />} />
      {q.isPending ? <Skeleton className="h-64" /> : q.isError ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} /> : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[["Replies", q.data.replies], ["Conversations", q.data.conversations], ["Farmers", q.data.farmers], ["Photo checks in chat", q.data.photo_checks],
              ["Safety blocks", q.data.safety_blocks], ["Abstain rate", pct(q.data.abstain_rate)], ["Web-grounded", pct(q.data.web_rate)],
              ["Gemini today", `${q.data.gemini.budget.used_today}/${q.data.gemini.budget.rpd}`]].map(([k, v]) => (
              <Card key={k as string} className="p-4"><p className="text-sm text-ink-2">{k}</p><p className="font-display text-3xl">{v}</p></Card>
            ))}
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5"><h2 className="mb-3 flex items-center gap-2 font-semibold"><MessagesSquare className="size-4 text-leaf" /> Topics asked</h2><Bars data={q.data.intents} /></Card>
            <Card className="p-5"><h2 className="mb-3 font-semibold">Answered by</h2><Bars data={q.data.answered_by} /></Card>
            <Card className="p-5"><h2 className="mb-3 font-semibold">Understood by</h2><Bars data={q.data.understood_by} />
              <p className="mt-3 text-xs text-ink-3">Rules first; Gemini only when rules cannot place the message (budget-guarded).</p></Card>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-5"><h2 className="mb-3 font-semibold">Replies per day</h2><Bars data={q.data.per_day} /></Card>
            <Card className="p-5"><h2 className="mb-3 font-semibold">Feature adoption</h2>
              <p className="text-sm">Profiles with a place: <b>{q.data.adoption.profiles_with_place}/{q.data.adoption.farmers}</b></p>
              <p className="mt-3 mb-1 text-sm text-ink-2">Crops being tracked</p><Bars data={q.data.adoption.active_plans} />
              <p className="mt-3 mb-1 text-sm text-ink-2">Animals registered</p><Bars data={q.data.adoption.animals} />
            </Card>
          </div>
          <p className="text-xs text-ink-3">Gemini: {q.data.gemini.ready ? q.data.gemini.model : "not configured (offline knowledge base only)"} · search today {q.data.gemini.budget.search_today}/{q.data.gemini.budget.search_rpd}</p>
        </div>
      )}
    </div>
  );
}
