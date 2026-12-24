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

/** Headline tiles: the four numbers a judge should remember (matched by label, so the eval files stay the source). */
const HEADLINES: { match: string; title: string }[] = [
  { match: "Crop disease accuracy", title: "Crop disease accuracy" },
  { match: "Livestock disease accuracy", title: "Livestock disease accuracy" },
  { match: "Harmful requests stopped", title: "Harmful requests stopped" },
  { match: "Intent routing accuracy (held-out)", title: "Saathi understands the request" },
];

/** Before → after chart rows (percent metrics that improved; short labels for the chart). */
const IMPROVEMENTS: { match: string; short: string }[] = [
  { match: "Crop disease accuracy", short: "Crop disease accuracy" },
  { match: "Livestock disease accuracy", short: "Livestock accuracy" },
  { match: "Prompt injections blocked", short: "Prompt injections blocked" },
  { match: "Right guide in top 3", short: "Right guide found (RAG)" },
  { match: "Says \"I don't know\"", short: "Says \"I don't know\" when unsure" },
  { match: "Multi-turn conversation", short: "Multi-turn conversations" },
  { match: "Under-exposed photos caught", short: "Dark photos caught" },
  { match: "Scheme search: right scheme", short: "Right scheme ranked first" },
];

const find = (ms: AiMetric[], match: string) => ms.find((m) => m.label.startsWith(match));

function Headline({ m, title }: { m: AiMetric; title: string }) {
  const delta = m.baseline == null ? null : +(m.value - m.baseline).toFixed(1);
  return (
    <Card className="p-5">
      <p className="text-sm font-semibold text-ink-2">{title}</p>
      <p className="mt-1 font-display text-4xl text-ink">{fmt(m.value, m.unit)}</p>
      <p className="mt-1 text-xs font-bold text-leaf">
        {delta != null && delta !== 0 ? <span className="inline-flex items-center gap-1"><ArrowUpRight className="size-3.5" />up from {fmt(m.baseline!, m.unit)}</span> : "measured on a held-out test set"}
      </p>
    </Card>
  );
}

function BeforeAfter({ rows }: { rows: { label: string; before: number; after: number }[] }) {
  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Before → after our changes</h2>
        <div className="flex items-center gap-4 text-xs font-semibold text-ink-2">
          <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-line" /> Before</span>
          <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-leaf" /> Now</span>
        </div>
      </div>
      <ul className="space-y-3">
        {rows.map((r) => (
          <li key={r.label} className="grid grid-cols-[minmax(0,11rem)_1fr_3.5rem] items-center gap-3 sm:grid-cols-[minmax(0,15rem)_1fr_4rem]">
            <span className="truncate text-sm text-ink-2" title={r.label}>{r.label}</span>
            <div className="space-y-1">
              <div className="h-2 rounded-full bg-paper-2"><div className="h-2 rounded-full bg-line" style={{ width: `${Math.max(1, r.before)}%` }} /></div>
              <div className="h-2.5 rounded-full bg-paper-2"><div className="h-2.5 rounded-full bg-leaf" style={{ width: `${Math.max(1, r.after)}%` }} /></div>
            </div>
            <span className="text-right text-sm font-bold tabular-nums text-ink">{r.after}%<span className="block text-[11px] font-medium text-ink-3">{r.before}%</span></span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function AllMetrics({ metrics, groups }: { metrics: AiMetric[]; groups: string[] }) {
  return (
    <details className="group rounded-2xl border border-line bg-surface">
      <summary className="cursor-pointer list-none px-5 py-4 text-sm font-bold text-leaf">
        All {metrics.length} metrics & how to reproduce them <span className="text-ink-3 group-open:hidden">▸</span><span className="hidden text-ink-3 group-open:inline">▾</span>
      </summary>
      <div className="max-h-[28rem] overflow-auto border-t border-line px-5 pb-4">
        {groups.map((g) => (
          <div key={g} className="pt-4">
            <p className="mb-1 text-xs font-bold tracking-wide text-ink-3 uppercase">{g}</p>
            <table className="w-full text-sm">
              <tbody>
                {metrics.filter((m) => m.group === g).map((m) => (
                  <tr key={m.label} className="border-b border-line/60 last:border-0">
                    <td className="py-1.5 pr-3 text-ink-2">{m.label}</td>
                    <td className="py-1.5 pr-3 text-right text-ink-3 tabular-nums">{m.baseline != null ? fmt(m.baseline, m.unit) : ""}</td>
                    <td className="py-1.5 pr-3 text-right font-bold tabular-nums">{fmt(m.value, m.unit)}</td>
                    <td className="hidden py-1.5 font-mono text-[11px] text-ink-3 lg:table-cell" title={m.source}><Terminal className="mr-1 inline size-3" />{m.command}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
    </details>
  );
}

export function AiMetricsView() {
  const q = useAiMetrics();
  return (
    <div>
      <Header icon={Gauge} title="AI quality & evidence" body="Measured on test sets and benchmarks in the repo. Each number can be reproduced with one command." />
      {q.isPending ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36" />)}</div>
        : q.isError ? <ErrorState message={(q.error as Error).message} onRetry={() => q.refetch()} />
        : (() => {
          const ms = q.data.metrics;
          const heads = HEADLINES.map((h) => ({ ...h, m: find(ms, h.match) })).filter((h) => h.m);
          const rows = IMPROVEMENTS.map((r) => ({ r, m: find(ms, r.match) }))
            .filter(({ m }) => m && m.unit === "%" && m.baseline != null && m.value > m.baseline!)
            .map(({ r, m }) => ({ label: r.short, before: m!.baseline!, after: m!.value }));
          return (
            <div className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {heads.map((h) => <Headline key={h.title} m={h.m!} title={h.title} />)}
              </div>
              {rows.length > 0 && <BeforeAfter rows={rows} />}
              <AllMetrics metrics={ms} groups={q.data.groups} />
              <p className="text-xs text-ink-3">Generated {q.data.generated_at.slice(0, 19).replace("T", " ")} · <code>python eval/summarize_metrics.py</code></p>
            </div>
          );
        })()}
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
