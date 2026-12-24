"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck, CheckCircle2, Circle, CloudSun, Plus, Sprout, Wheat } from "lucide-react";
import { useState } from "react";

import { EmptyState, ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import type { CropPlan, PlanTask, WeatherAdvisory } from "@/core/farm-cycle-types";
import type { MessageKey } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { PageHeader } from "./page-header";
import { useCatalog, useFarmWeather, usePlans } from "./queries";

const TASK_TONE = { overdue: "brick", due: "amber", later: "neutral", done: "leaf" } as const;
const ADV_TONE = { high: "border-brick bg-brick-50", medium: "border-amber bg-amber-50", info: "border-line bg-paper" } as const;

function TaskRow({ plan, task }: { plan: CropPlan; task: PlanTask }) {
  const { t, n, lang } = useI18n();
  const qc = useQueryClient();
  const tick = useMutation({
    mutationFn: (done: boolean) => farmCycleApi.tickTask(plan.plan_id, task.key, done),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  const done = task.state === "done";
  return (
    <li className="flex items-start gap-3 py-2">
      <button onClick={() => tick.mutate(!done)} aria-label={lang === "hi" && task.title_hi ? task.title_hi : task.title} className="mt-0.5 text-leaf disabled:opacity-50" disabled={tick.isPending}>
        {done ? <CheckCircle2 className="size-5" /> : <Circle className="size-5 text-ink-3" />}
      </button>
      <div className="min-w-0 flex-1">
        <p className={cn("font-semibold", done && "text-ink-3 line-through")}>{lang === "hi" && task.title_hi ? task.title_hi : task.title}</p>
        {task.detail && <p className="text-sm text-ink-2">{task.detail}</p>}
      </div>
      <div className="shrink-0 text-right">
        <Badge tone={TASK_TONE[task.state]}>{t(`task.${task.state}` as MessageKey)}</Badge>
        <p className="mt-1 text-xs text-ink-3">{n(task.due_date)}</p>
      </div>
    </li>
  );
}

function PlanCard({ plan }: { plan: CropPlan }) {
  const { t, n, lang } = useI18n();
  const qc = useQueryClient();
  const [all, setAll] = useState(false);
  const harvest = useMutation({
    mutationFn: () => farmCycleApi.setPlanStatus(plan.plan_id, "harvested"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  const tasks = all ? plan.tasks : plan.due_now;
  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-2xl font-medium">{lang === "hi" && plan.crop_name_hi ? plan.crop_name_hi : plan.crop_name}</h3>
          <p className="text-sm text-ink-2">{lang === "hi" && plan.stage_hi ? plan.stage_hi : plan.stage}{plan.area_acres ? ` · ${plan.area_acres} acre` : ""}</p>
        </div>
        <Badge tone="leaf"><Wheat /> {n(t("grow.harvest", { date: plan.harvest_date }))}</Badge>
      </div>
      <div className="mt-4">
        <div className="flex justify-between text-xs font-bold text-ink-3"><span>{n(t("grow.day", { d: Math.max(plan.day, 0), total: plan.duration_days }))}</span><span>{n(`${Math.round(plan.progress * 100)}%`)}</span></div>
        <div className="mt-1 h-2.5 rounded-full bg-paper-2"><div className="h-2.5 rounded-full bg-leaf transition-all" style={{ width: `${plan.progress * 100}%` }} /></div>
      </div>
      <div className="mt-4 flex items-center justify-between">
        <p className="text-xs font-bold tracking-wide text-ink-3 uppercase">{all ? t("grow.allTasks") : t("grow.dueNow")}</p>
        <button className="text-sm font-bold text-leaf" onClick={() => setAll((a) => !a)}>{all ? t("grow.dueNow") : t("grow.allTasks")}</button>
      </div>
      {tasks.length ? <ul className="divide-y divide-line">{tasks.map((task) => <TaskRow key={task.key} plan={plan} task={task} />)}</ul>
        : <p className="py-3 text-sm text-ink-2">{t("grow.allDone")}</p>}
      {plan.progress >= 0.8 && (
        <Button size="sm" variant="outline" className="mt-3" onClick={() => harvest.mutate()} loading={harvest.isPending}><CalendarCheck /> {t("grow.markHarvested")}</Button>
      )}
    </Card>
  );
}

function AddPlan() {
  const { t, lang } = useI18n();
  const qc = useQueryClient();
  const catalog = useCatalog();
  const { farmer } = useSession();
  const [crop, setCrop] = useState(farmer?.details?.crops?.[0] ?? "wheat");
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [acres, setAcres] = useState(farmer?.details?.acres ? String(farmer.details.acres) : "");
  const add = useMutation({
    mutationFn: () => farmCycleApi.addPlan(crop, date, acres ? Number(acres) : null),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  return (
    <Card className="p-5">
      <h2 className="flex items-center gap-2 text-lg font-medium"><Plus className="size-5 text-leaf" /> {t("grow.add")}</h2>
      <form className="mt-4 space-y-3" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <div><Label>{t("grow.crop")}</Label>
          <Select value={crop} onChange={(e) => setCrop(e.target.value)}>
            {(catalog.data?.crops ?? []).map((c) => <option key={c.key} value={c.key}>{lang === "hi" && c.name_hi ? `${c.name_hi} (${c.name})` : c.name}</option>)}
          </Select></div>
        <div><Label>{t("grow.sown")}</Label><Input type="date" value={date} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setDate(e.target.value)} required /></div>
        <div><Label>{t("grow.acres")}</Label><Input type="number" min={0.1} step={0.1} value={acres} onChange={(e) => setAcres(e.target.value)} /></div>
        {add.isError && <ErrorState message={(add.error as Error).message} />}
        <Button type="submit" className="w-full" loading={add.isPending}><Sprout /> {t("grow.add")}</Button>
      </form>
    </Card>
  );
}

function WeatherPanel() {
  const { t, n, lang } = useI18n();
  const { farmer } = useSession();
  const w = useFarmWeather(Boolean(farmer?.region));
  return (
    <Card className="p-5">
      <h2 className="flex items-center gap-2 text-lg font-medium"><CloudSun className="size-5 text-ochre" /> {t("grow.weather")}</h2>
      {!farmer?.region ? <p className="mt-3 text-sm text-ink-2">{t("grow.noRegion")}</p>
        : w.isPending ? <div className="mt-3 space-y-2"><Skeleton className="h-12" /><Skeleton className="h-12" /></div>
        : !w.data?.available ? <p className="mt-3 text-sm text-ink-2">{t("common.error")}</p>
        : (
          <>
            <p className="mt-1 text-sm text-ink-3">{w.data.location?.name}{w.data.location?.state ? `, ${w.data.location.state}` : ""} · {w.data.provider}</p>
            <div className="mt-3 grid grid-cols-7 gap-1 text-center text-xs">
              {w.data.days!.map((d) => (
                <div key={d.date} className="rounded-lg bg-paper-2 p-1.5">
                  <p className="font-bold text-ink-3">{new Date(d.date).toLocaleDateString(undefined, { weekday: "narrow" })}</p>
                  <p className="font-semibold">{n(`${Math.round(d.tmax)}°`)}</p>
                  <p className="text-ink-3">{n(`${Math.round(d.tmin)}°`)}</p>
                  {d.rain_mm >= 1 && <p className="text-leaf">{n(`${Math.round(d.rain_mm)}mm`)}</p>}
                </div>
              ))}
            </div>
            <ul className="mt-4 space-y-2">
              {w.data.advisories!.map((a: WeatherAdvisory) => (
                <li key={a.kind} className={cn("rounded-xl border-l-4 px-3 py-2 text-sm text-ink", ADV_TONE[a.severity])}>{lang === "hi" && a.message_hi ? a.message_hi : a.message}</li>
              ))}
            </ul>
          </>
        )}
    </Card>
  );
}

export function GrowView() {
  const { t } = useI18n();
  const plans = usePlans();
  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={Sprout} title={t("grow.title")} subtitle={t("grow.subtitle")} />
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-4">
          {plans.isPending ? <Skeleton className="h-64" />
            : plans.isError ? <ErrorState message={(plans.error as Error).message} />
            : plans.data.plans.length ? plans.data.plans.map((p) => <PlanCard key={p.plan_id} plan={p} />)
            : <EmptyState title={t("grow.empty")} body={t("grow.emptyBody")} action={<Button href="/plan" variant="outline">{t("nav.plan")}</Button>} />}
        </div>
        <div className="space-y-4"><AddPlan /><WeatherPanel /></div>
      </div>
    </div>
  );
}
