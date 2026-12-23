"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CircleHelp, ExternalLink, FileText, Landmark, Sprout, ThermometerSun, TriangleAlert, Tractor, XCircle } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import type { CropRecommendation, Irrigation, Scheme, SchemeProfile, Season } from "@/core/farm-cycle-types";
import type { MessageKey } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { inr, PageHeader } from "./page-header";
import { stateFromRegion, useCatalog } from "./queries";

function CropCard({ c, acres }: { c: CropRecommendation; acres: number }) {
  const { t, n, lang } = useI18n();
  const qc = useQueryClient();
  const track = useMutation({
    mutationFn: () => farmCycleApi.addPlan(c.key, new Date().toISOString().slice(0, 10), acres),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  const e = c.economics;
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-xl font-medium">{lang === "hi" && c.name_hi ? `${c.name_hi} · ${c.name}` : c.name}</h3>
          <p className="text-sm text-ink-3">{n(t("plan.days", { n: c.duration_days }))} · {c.water} water</p>
        </div>
        <div className="text-right">
          <p className="text-xs font-bold text-ink-3 uppercase">{t("plan.score")}</p>
          <p className="font-display text-2xl text-leaf">{n(String(c.score))}</p>
        </div>
      </div>
      <div className="mt-3 h-2 rounded-full bg-paper-2"><div className="h-2 rounded-full bg-leaf" style={{ width: `${Math.min(100, c.score)}%` }} /></div>
      <div className="mt-4 rounded-xl bg-leaf-50 p-3">
        <p className="text-xs font-bold text-leaf uppercase">{t("plan.net")}</p>
        <p className="font-display text-2xl text-ink">{n(`${inr(e.net_total_low)} – ${inr(e.net_total_high)}`)}</p>
        <p className="text-xs text-ink-2">{n(`${inr(e.net_per_acre)} ${t("plan.perAcre")}`)} · {e.yield_qtl_acre} qtl × {inr(e.price_qtl)} ({e.price_basis}) − {inr(e.cost_per_acre)}</p>
      </div>
      <p className="mt-3 text-xs font-bold text-ink-3 uppercase">{t("plan.why")}</p>
      <ul className="mt-1 space-y-0.5 text-sm text-ink-2">{c.reasons.map((r) => <li key={r}>• {r}</li>)}</ul>
      {!!c.risks.length && (
        <div className="mt-3 flex gap-2 rounded-xl bg-amber-50 p-3 text-sm text-ink-2"><TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber" />
          <div><span className="font-bold">{t("plan.risks")}: </span>{c.risks.join("; ")}</div></div>
      )}
      <Button size="sm" variant={track.isSuccess ? "soft" : "outline"} className="mt-4" onClick={() => track.mutate()} loading={track.isPending} disabled={track.isSuccess}>
        {track.isSuccess ? <><CheckCircle2 /> {t("plan.tracked")}</> : <><Sprout /> {t("plan.track")}</>}
      </Button>
    </Card>
  );
}

function CropPlanner() {
  const { t, n } = useI18n();
  const { farmer } = useSession();
  const catalog = useCatalog();
  const [state, setState] = useState<string>("");
  const [season, setSeason] = useState<Season | "">("");
  const [irrigation, setIrrigation] = useState<Irrigation>("limited");
  const [acres, setAcres] = useState(1);
  const [storage, setStorage] = useState(false);
  const rec = useMutation({ mutationFn: farmCycleApi.recommend });
  const states = catalog.data?.states ?? [];
  const chosenState = state || stateFromRegion(farmer?.region, states) || "";

  return (
    <div className="grid gap-6 lg:grid-cols-[20rem_1fr]">
      <Card className="h-fit p-5">
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); rec.mutate({ state: chosenState || null, season: season || null, irrigation, acres, has_storage: storage }); }}>
          <div><Label>{t("plan.state")}</Label>
            <Select value={chosenState} onChange={(e) => setState(e.target.value)}><option value="">—</option>{states.map((s) => <option key={s}>{s}</option>)}</Select></div>
          <div><Label>{t("plan.season")}</Label>
            <Select value={season || catalog.data?.current_season || ""} onChange={(e) => setSeason(e.target.value as Season)}>
              {(["kharif", "rabi", "zaid"] as Season[]).map((s) => <option key={s} value={s}>{t(`season.${s}` as MessageKey)}</option>)}</Select></div>
          <div><Label>{t("plan.irrigation")}</Label>
            <Select value={irrigation} onChange={(e) => setIrrigation(e.target.value as Irrigation)}>
              {(["rainfed", "limited", "assured"] as Irrigation[]).map((s) => <option key={s} value={s}>{t(`plan.irr.${s}` as MessageKey)}</option>)}</Select></div>
          <div><Label>{t("plan.acres")}</Label><Input type="number" min={0.1} max={500} step={0.1} value={acres} onChange={(e) => setAcres(Number(e.target.value) || 1)} /></div>
          <label className="flex items-center gap-2 text-sm text-ink-2"><input type="checkbox" checked={storage} onChange={(e) => setStorage(e.target.checked)} className="size-4 accent-[var(--leaf)]" /> {t("plan.storage")}</label>
          <Button type="submit" className="w-full" loading={rec.isPending}><Tractor /> {t("plan.submit")}</Button>
        </form>
      </Card>
      <div className="space-y-4">
        {rec.isError && <ErrorState message={(rec.error as Error).message} />}
        {rec.data && (
          <>
            {rec.data.mean_temp_c != null && <p className="flex items-center gap-2 text-sm text-ink-2"><ThermometerSun className="size-4 text-ochre" /> {n(t("plan.temp", { t: rec.data.mean_temp_c }))}</p>}
            <div className="grid gap-4 xl:grid-cols-2">{rec.data.recommendations.map((c) => <CropCard key={c.key} c={c} acres={rec.data!.acres} />)}</div>
            <p className="text-xs text-ink-3">{rec.data.data_note}</p>
          </>
        )}
        {!rec.data && !rec.isPending && <Card className="flex min-h-60 items-center justify-center p-8 text-center text-ink-3"><div><Tractor className="mx-auto size-10 text-leaf" /><p className="mt-3">{t("plan.subtitle")}</p></div></Card>}
      </div>
    </div>
  );
}

function YesNo({ label, value, onChange }: { label: string; value: boolean | null; onChange: (v: boolean | null) => void }) {
  const { t } = useI18n();
  const opt = (v: boolean | null, key: MessageKey) => (
    <button type="button" onClick={() => onChange(v)}
            className={cn("rounded-lg border px-3 py-1.5 text-sm font-semibold", value === v ? "border-leaf bg-leaf-50 text-leaf" : "border-line text-ink-2")}>{t(key)}</button>
  );
  return (
    <div><p className="mb-1.5 text-sm font-semibold text-ink">{label}</p>
      <div className="flex gap-2">{opt(true, "common.yes")}{opt(false, "common.no")}{opt(null, "common.dontKnow")}</div></div>
  );
}

function SchemeCard({ s, tone }: { s: Scheme; tone: "leaf" | "amber" | "neutral" }) {
  const { t, lang } = useI18n();
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-display text-lg font-medium">{lang === "hi" && s.name_hi ? s.name_hi : s.name}</h3>
        <Badge tone={tone === "neutral" ? "neutral" : tone}>{s.category}</Badge>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-ink">{s.benefit}</p>
      <p className="mt-2 text-xs text-ink-3">{s.why_not ?? s.eligibility_text}</p>
      {tone !== "neutral" && (
        <>
          <p className="mt-3 flex items-center gap-1 text-xs font-bold text-ink-3 uppercase"><FileText className="size-3.5" /> {t("schemes.documents")}</p>
          <p className="text-sm text-ink-2">{s.documents.join(" · ")}</p>
          <p className="mt-2 text-xs font-bold text-ink-3 uppercase">{t("schemes.apply")}</p>
          <p className="text-sm text-ink-2">{s.how_to_apply}</p>
          <a href={s.url} target="_blank" rel="noreferrer noopener" className="mt-3 inline-flex items-center gap-1 text-sm font-bold text-leaf">{t("schemes.open")} <ExternalLink className="size-3.5" /></a>
        </>
      )}
    </Card>
  );
}

function SchemeFinder() {
  const { t } = useI18n();
  const [p, setP] = useState<SchemeProfile>({ owns_land: null, land_acres: null, age: null, has_livestock: null, income_tax_payer: null, govt_employee: null, grows_crops: true, irrigation: null });
  const m = useMutation({ mutationFn: farmCycleApi.schemes });
  const set = (k: keyof SchemeProfile) => (v: unknown) => setP((x) => ({ ...x, [k]: v }));
  return (
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
      <Card className="h-fit p-5">
        <p className="mb-4 text-sm text-ink-2">{t("schemes.subtitle")}</p>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); m.mutate(p); }}>
          <YesNo label={t("schemes.ownsLand")} value={p.owns_land ?? null} onChange={set("owns_land")} />
          <div className="grid grid-cols-2 gap-3">
            <div><Label>{t("schemes.land")}</Label><Input type="number" min={0} step={0.1} value={p.land_acres ?? ""} onChange={(e) => set("land_acres")(e.target.value === "" ? null : Number(e.target.value))} /></div>
            <div><Label>{t("schemes.age")}</Label><Input type="number" min={10} max={110} value={p.age ?? ""} onChange={(e) => set("age")(e.target.value === "" ? null : Number(e.target.value))} /></div>
          </div>
          <YesNo label={t("schemes.livestock")} value={p.has_livestock ?? null} onChange={set("has_livestock")} />
          <YesNo label={t("schemes.taxpayer")} value={p.income_tax_payer ?? null} onChange={set("income_tax_payer")} />
          <YesNo label={t("schemes.govt")} value={p.govt_employee ?? null} onChange={set("govt_employee")} />
          <div><Label>{t("plan.irrigation")}</Label>
            <Select value={p.irrigation ?? ""} onChange={(e) => set("irrigation")(e.target.value || null)}><option value="">—</option>
              {(["rainfed", "limited", "assured"] as Irrigation[]).map((s) => <option key={s} value={s}>{t(`plan.irr.${s}` as MessageKey)}</option>)}</Select></div>
          <Button type="submit" className="w-full" loading={m.isPending}><Landmark /> {t("schemes.submit")}</Button>
        </form>
      </Card>
      <div className="space-y-6">
        {m.isError && <ErrorState message={(m.error as Error).message} />}
        {m.data && (
          <>
            {([["eligible", CheckCircle2, "leaf"], ["maybe", CircleHelp, "amber"], ["not_eligible", XCircle, "neutral"]] as const).map(([k, Icon, tone]) =>
              m.data![k].length ? (
                <section key={k}>
                  <h2 className="mb-3 flex items-center gap-2 text-xl font-medium"><Icon className={cn("size-5", tone === "leaf" ? "text-leaf" : tone === "amber" ? "text-amber" : "text-ink-3")} />
                    {t(k === "eligible" ? "schemes.eligible" : k === "maybe" ? "schemes.maybe" : "schemes.notEligible")} ({m.data![k].length})</h2>
                  <div className="grid gap-4 xl:grid-cols-2">{m.data![k].map((s) => <SchemeCard key={s.id} s={s} tone={tone} />)}</div>
                </section>
              ) : null)}
            <p className="text-xs text-ink-3">{m.data.note}</p>
          </>
        )}
      </div>
    </div>
  );
}

export function PlanView() {
  const { t } = useI18n();
  const [tab, setTab] = useState<"grow" | "schemes">("grow");
  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={Tractor} title={t("plan.title")} subtitle={t("plan.subtitle")} />
      <div className="mb-6 inline-flex rounded-xl border border-line bg-surface p-1">
        {(["grow", "schemes"] as const).map((k) => (
          <button key={k} onClick={() => setTab(k)} className={cn("rounded-lg px-4 py-2 text-sm font-bold", tab === k ? "bg-leaf text-paper" : "text-ink-2")}>
            {t(k === "grow" ? "plan.tabGrow" : "plan.tabSchemes")}
          </button>
        ))}
      </div>
      {tab === "grow" ? <CropPlanner /> : <SchemeFinder />}
    </div>
  );
}
