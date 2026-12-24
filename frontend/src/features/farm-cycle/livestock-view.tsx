"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Beef, CheckCircle2, Phone, Plus, Syringe, Trash2 } from "lucide-react";
import { useState } from "react";

import { EmptyState, ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card, Skeleton } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import type { Animal, Reminder } from "@/core/farm-cycle-types";
import type { MessageKey } from "@/core/i18n";
import { useI18n } from "@/providers/language-provider";

import { PageHeader } from "./page-header";
import { useHerd } from "./queries";

const TONE = { overdue: "brick", due: "amber", ok: "leaf" } as const;
const today = () => new Date().toISOString().slice(0, 10);

function ReminderRow({ animal, r }: { animal: Animal; r: Reminder }) {
  const { t, n, lang } = useI18n();
  const qc = useQueryClient();
  const done = useMutation({
    mutationFn: () => farmCycleApi.recordCare(animal.animal_id, r.key, today()),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["herd"] }),
  });
  return (
    <li className="flex flex-wrap items-center gap-3 py-2.5">
      <Syringe className="size-4 text-ink-3" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{lang === "hi" && r.title_hi ? r.title_hi : r.title}</p>
        <p className="text-xs text-ink-3">{r.note}</p>
        <p className="text-xs text-ink-2">{r.last_done ? n(t("live.last", { date: r.last_done })) : t("live.never")} · {n(t("live.nextDue", { date: r.due_date }))}</p>
      </div>
      <Badge tone={TONE[r.state]}>{t(`care.${r.state}` as MessageKey)}</Badge>
      {r.state !== "ok" && <Button size="sm" variant="soft" onClick={() => done.mutate()} loading={done.isPending}><CheckCircle2 /> {t("live.markDone")}</Button>}
    </li>
  );
}

function AnimalCard({ a }: { a: Animal }) {
  const { t } = useI18n();
  const qc = useQueryClient();
  const remove = useMutation({ mutationFn: () => farmCycleApi.removeAnimal(a.animal_id), onSuccess: () => qc.invalidateQueries({ queryKey: ["herd"] }) });
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-display text-xl font-medium">{t(`species.${a.species}` as MessageKey)}{a.tag ? ` · ${a.tag}` : ""}</h3>
        <button onClick={() => remove.mutate()} className="text-ink-3 hover:text-brick" aria-label={t("live.remove")}><Trash2 className="size-4" /></button>
      </div>
      <ul className="mt-2 divide-y divide-line">{a.reminders.map((r) => <ReminderRow key={r.key} animal={a} r={r} />)}</ul>
    </Card>
  );
}

export function LivestockView() {
  const { t, lang } = useI18n();
  const qc = useQueryClient();
  const herd = useHerd();
  const [species, setSpecies] = useState("cattle");
  const [tag, setTag] = useState("");
  const add = useMutation({
    mutationFn: () => farmCycleApi.addAnimal(species, tag),
    onSuccess: () => { setTag(""); qc.invalidateQueries({ queryKey: ["herd"] }); },
  });
  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={Beef} title={t("live.title")} subtitle={t("live.subtitle")} />
      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-4">
          {herd.isPending ? <Skeleton className="h-48" />
            : herd.isError ? <ErrorState message={(herd.error as Error).message} />
            : herd.data.animals.length ? herd.data.animals.map((a) => <AnimalCard key={a.animal_id} a={a} />)
            : <EmptyState title={t("live.empty")} body={t("live.emptyBody")} />}
          <Card className="flex flex-wrap items-center justify-between gap-3 border-ochre-100 bg-ochre-50 p-4">
            <span className="text-sm">{lang === "hi" ? "पशु बीमार लग रहा है? फोटो से जाँच करें या साथी को लक्षण बताएं।" : "Animal looks unwell? Check it with a photo, or tell Saathi the symptoms."}</span>
            <span className="flex gap-2">
              <Button size="sm" href="/check/animal">{t("nav.checkAnimal")}</Button>
              <Button size="sm" variant="outline" href="/saathi">{lang === "hi" ? "साथी से पूछें" : "Ask Saathi"}</Button>
            </span>
          </Card>
          {herd.data && <p className="text-xs text-ink-3">{herd.data.note}</p>}
        </div>
        <div className="space-y-4">
          <Card className="p-5">
            <h2 className="flex items-center gap-2 text-lg font-medium"><Plus className="size-5 text-leaf" /> {t("live.add")}</h2>
            <form className="mt-4 space-y-3" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
              <div><Label>{t("live.species")}</Label>
                <Select value={species} onChange={(e) => setSpecies(e.target.value)}>
                  {(herd.data?.species ?? ["cattle", "buffalo", "goat", "sheep", "poultry"]).map((s) => <option key={s} value={s}>{t(`species.${s}` as MessageKey)}</option>)}
                </Select></div>
              <div><Label>{t("live.tag")}</Label><Input value={tag} maxLength={40} onChange={(e) => setTag(e.target.value)} /></div>
              <Button type="submit" className="w-full" loading={add.isPending}><Plus /> {t("live.add")}</Button>
            </form>
          </Card>
          {herd.data && (
            <Card className="p-5">
              <h2 className="flex items-center gap-2 text-lg font-medium"><Phone className="size-5 text-leaf" /> {t("live.helplines")}</h2>
              <ul className="mt-3 space-y-2">
                {herd.data.helplines.map((h) => (
                  <li key={h.phone}><a href={`tel:${h.phone.replace(/-/g, "")}`} className="font-display text-xl text-leaf">{h.phone}</a><p className="text-sm text-ink-2">{h.name}</p></li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
