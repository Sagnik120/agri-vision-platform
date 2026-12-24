"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CircleHelp, MessagesSquare, Trophy, ExternalLink, FileText, Landmark, Sprout, ThermometerSun, TriangleAlert, Tractor, XCircle } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import type { CropRecommendation, Irrigation, PlanQuery, Scheme, SchemeProfile, Season } from "@/core/farm-cycle-types";
import type { MessageKey } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { inr, PageHeader } from "./page-header";
import { stateFromRegion, useCatalog } from "./queries";

function CropCard({ c, acres, rank }: { c: CropRecommendation; acres: number; rank: number }) {
  const { t, n, lang } = useI18n();
  const qc = useQueryClient();
  const track = useMutation({
    mutationFn: () => farmCycleApi.addPlan(c.key, new Date().toISOString().slice(0, 10), acres),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["plans"] }),
  });
  const e = c.economics;
  return (
    <Card className={cn("p-5", rank === 0 && "border-leaf ring-2 ring-leaf/15")}>
      {rank === 0 && <p className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-leaf px-2.5 py-0.5 text-xs font-bold text-paper"><Trophy className="size-3.5" /> {lang === "hi" ? "आपके लिए सबसे अच्छी" : "Best match for you"}</p>}
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-display text-xl font-medium">{lang === "hi" && c.name_hi ? `${c.name_hi} · ${c.name}` : c.name}</h3>
          <p className="text-sm text-ink-3">{n(t("plan.days", { n: c.duration_days }))} · {c.water} water</p>
        </div>
        <div className="text-right">
          <p className="text-xs font-bold text-ink-3 uppercase">{t("plan.score")}</p>
          <p className="font-display text-2xl text-leaf">{n(String(c.score))}<span className="text-sm text-ink-3">/100</span></p>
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
      <div className="mt-4 flex flex-wrap gap-2">
        <Button size="sm" variant={track.isSuccess ? "soft" : "primary"} onClick={() => track.mutate()} loading={track.isPending} disabled={track.isSuccess}>
          {track.isSuccess ? <><CheckCircle2 /> {t("plan.tracked")}</> : <><Sprout /> {lang === "hi" ? "यह फसल बोई — ट्रैक करें" : "I sowed this — track it"}</>}
        </Button>
        {track.isSuccess && <Button size="sm" variant="outline" href="/grow">{lang === "hi" ? "मेरी फसलें देखें" : "See my crops"}</Button>}
        <Link href={`/saathi?q=${encodeURIComponent(lang === "hi" ? `${c.name_hi ?? c.name} की खेती कैसे करें?` : `How do I grow ${c.name}?`)}`}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-sm font-bold text-leaf hover:bg-leaf-50"><MessagesSquare className="size-4" /> {lang === "hi" ? "साथी से पूछें" : "Ask Saathi"}</Link>
      </div>
    </Card>
  );
}

export function CropPlanner() {
  const { t, n, lang } = useI18n();
  const hi = lang === "hi";
  const { farmer } = useSession();
  const catalog = useCatalog();
  const d = farmer?.details;
  const states = catalog.data?.states ?? [];
  const [form, setForm] = useState<Partial<PlanQuery>>({});
  const q: PlanQuery = {
    state: form.state !== undefined ? form.state : stateFromRegion(farmer?.region, states),
    season: form.season ?? catalog.data?.current_season ?? null,
    irrigation: form.irrigation ?? d?.irrigation ?? "limited",
    acres: form.acres ?? d?.acres ?? 1,
    has_storage: form.has_storage ?? false,
  };
  const rec = useQuery({ queryKey: ["recommend", q], queryFn: () => farmCycleApi.recommend(q), enabled: !!catalog.data, staleTime: 10 * 60_000 });
  const up = (patch: Partial<PlanQuery>) => setForm((f) => ({ ...f, ...patch }));

  return (
    <div className="grid gap-6 lg:grid-cols-[19rem_1fr]">
      <Card className="h-fit p-5 lg:sticky lg:top-6">
        <p className="mb-1 text-sm font-bold">{hi ? "आपका खेत" : "Your farm"}</p>
        <p className="mb-4 text-xs text-ink-3">{d?.acres ? (hi ? "आपकी प्रोफ़ाइल से भरा। बदलें तो सुझाव तुरंत बदलेंगे।" : "Filled from your profile. Change anything — results update instantly.")
                                            : <Link href="/settings#farm" className="font-bold text-leaf underline">{hi ? "प्रोफ़ाइल भरें ताकि हर बार न भरना पड़े" : "Fill your farm profile to skip this next time"}</Link>}</p>
        <div className="space-y-4">
          <div><Label>{t("plan.state")}</Label>
            <Select value={q.state ?? ""} onChange={(e) => up({ state: e.target.value || null })}><option value="">—</option>{states.map((s) => <option key={s}>{s}</option>)}</Select></div>
          <div><Label>{t("plan.season")}</Label>
            <div className="grid grid-cols-3 gap-1.5">
              {(["kharif", "rabi", "zaid"] as Season[]).map((s) => (
                <button key={s} type="button" onClick={() => up({ season: s })}
                        className={cn("rounded-lg border px-2 py-1.5 text-sm font-semibold", q.season === s ? "border-leaf bg-leaf text-paper" : "border-line text-ink-2")}>{t(`season.${s}` as MessageKey)}</button>
              ))}
            </div>
            {catalog.data && <p className="mt-1 text-xs text-ink-3">{hi ? "अभी का मौसम: " : "Season now: "}{t(`season.${catalog.data.current_season}` as MessageKey)}</p>}</div>
          <div><Label>{t("plan.irrigation")}</Label>
            <Select value={q.irrigation} onChange={(e) => up({ irrigation: e.target.value as Irrigation })}>
              {(["rainfed", "limited", "assured"] as Irrigation[]).map((s) => <option key={s} value={s}>{t(`plan.irr.${s}` as MessageKey)}</option>)}</Select></div>
          <div><Label>{t("plan.acres")}</Label><Input type="number" min={0.1} max={500} step={0.1} value={q.acres} onChange={(e) => up({ acres: Math.min(500, Math.max(0.1, Number(e.target.value) || 1)) })} /></div>
          <label className="flex items-center gap-2 text-sm text-ink-2"><input type="checkbox" checked={q.has_storage} onChange={(e) => up({ has_storage: e.target.checked })} className="size-4 accent-[var(--leaf)]" /> {t("plan.storage")}</label>
        </div>
      </Card>
      <div className="space-y-4">
        {rec.isError && <ErrorState message={(rec.error as Error).message} onRetry={() => rec.refetch()} />}
        {rec.isPending && <div className="grid gap-4 xl:grid-cols-2">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-72 rounded-2xl" />)}</div>}
        {rec.data && (
          <>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-2">
              <span className="font-bold text-ink">{hi ? `${rec.data.recommendations.length} फसलें, कमाई के हिसाब से` : `Top ${rec.data.recommendations.length} crops, ranked for you`}</span>
              {rec.data.mean_temp_c != null && <span className="flex items-center gap-1.5"><ThermometerSun className="size-4 text-ochre" /> {n(t("plan.temp", { t: rec.data.mean_temp_c }))}</span>}
            </div>
            {rec.data.recommendations.length ? (
              <div className="grid gap-4 xl:grid-cols-2">{rec.data.recommendations.map((c, i) => <CropCard key={c.key} c={c} rank={i} acres={rec.data!.acres} />)}</div>
            ) : <Card className="p-8 text-center text-ink-2">{hi ? "इस मौसम और पानी के लिए कोई फसल नहीं मिली। मौसम या पानी बदलकर देखें।" : "No crop fits this season and water. Try another season or water level."}</Card>}
            <p className="text-xs text-ink-3">{rec.data.data_note}</p>
          </>
        )}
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

export function SchemeFinder() {
  const { t, lang } = useI18n();
  const hi = lang === "hi";
  const { farmer } = useSession();
  const d = farmer?.details;
  const animals = d ? Object.values(d.animals ?? {}).reduce((a, b) => a + b, 0) : 0;
  const [p, setP] = useState<SchemeProfile>({
    owns_land: d?.owns_land ?? null, land_acres: d?.acres ?? null, age: null,
    has_livestock: d ? animals > 0 : null, income_tax_payer: null, govt_employee: null, grows_crops: true, irrigation: d?.irrigation ?? null,
  });
  const m = useQuery({ queryKey: ["schemes", p], queryFn: () => farmCycleApi.schemes(p), staleTime: 10 * 60_000 });
  const set = (k: keyof SchemeProfile) => (v: unknown) => setP((x) => ({ ...x, [k]: v }));
  return (
    <div className="grid gap-6 lg:grid-cols-[21rem_1fr]">
      <Card className="h-fit p-5 lg:sticky lg:top-6">
        <p className="mb-1 text-sm font-bold">{hi ? "कुछ सवाल — हर जवाब से सूची साफ होती है" : "A few questions — each answer sharpens the list"}</p>
        <p className="mb-4 text-xs text-ink-3">{hi ? "पता न हो तो \"पता नहीं\" चुनें। हम \"शायद\" में दिखाएंगे।" : "Not sure? Pick \"Don't know\" — we'll show it under \"maybe\"."}</p>
        <div className="space-y-4">
          <YesNo label={t("schemes.ownsLand")} value={p.owns_land ?? null} onChange={set("owns_land")} />
          <div className="grid grid-cols-2 gap-3">
            <div><Label>{t("schemes.land")}</Label><Input type="number" min={0} step={0.1} value={p.land_acres ?? ""} onChange={(e) => set("land_acres")(e.target.value === "" ? null : Math.max(0, Number(e.target.value)))} /></div>
            <div><Label>{t("schemes.age")}</Label><Input type="number" min={10} max={110} value={p.age ?? ""} onChange={(e) => set("age")(e.target.value === "" ? null : Math.min(110, Math.max(10, Number(e.target.value))))} /></div>
          </div>
          <YesNo label={t("schemes.livestock")} value={p.has_livestock ?? null} onChange={set("has_livestock")} />
          <YesNo label={t("schemes.taxpayer")} value={p.income_tax_payer ?? null} onChange={set("income_tax_payer")} />
          <YesNo label={t("schemes.govt")} value={p.govt_employee ?? null} onChange={set("govt_employee")} />
          <div><Label>{t("plan.irrigation")}</Label>
            <Select value={p.irrigation ?? ""} onChange={(e) => set("irrigation")(e.target.value || null)}><option value="">—</option>
              {(["rainfed", "limited", "assured"] as Irrigation[]).map((s) => <option key={s} value={s}>{t(`plan.irr.${s}` as MessageKey)}</option>)}</Select></div>
        </div>
      </Card>
      <div className="space-y-6">
        {m.isError && <ErrorState message={(m.error as Error).message} onRetry={() => m.refetch()} />}
        {m.isPending && <div className="grid gap-4 xl:grid-cols-2">{[0, 1].map((i) => <div key={i} className="skeleton h-56 rounded-2xl" />)}</div>}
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
            <Card className="flex flex-wrap items-center justify-between gap-3 bg-paper-2 p-4 text-sm">
              <span>{hi ? "आवेदन में मदद चाहिए? नज़दीकी CSC केंद्र या किसान कॉल सेंटर 1800-180-1551 (मुफ्त)।" : "Need help applying? Visit your nearest CSC centre or call Kisan Call Centre 1800-180-1551 (free)."}</span>
              <a href="tel:18001801551" className="font-bold text-leaf">{hi ? "कॉल करें" : "Call now"}</a>
            </Card>
            <p className="text-xs text-ink-3">{m.data.note}</p>
          </>
        )}
      </div>
    </div>
  );
}

export function PlanView() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={Tractor} title={hi ? "कौन सी फसल लगाएं" : "Plan your next crop"}
                  subtitle={hi ? "आपके राज्य, मौसम, पानी और ज़मीन के हिसाब से — कितनी कमाई हो सकती है और क्या जोखिम है।" : "Based on your state, season, water and land — how much you could earn, and the risks to watch."} />
      <CropPlanner />
    </div>
  );
}

export function SchemesView() {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={Landmark} title={hi ? "सरकारी योजनाएं" : "Government schemes"}
                  subtitle={hi ? "किन योजनाओं के आप हकदार हैं, कौन से कागज़ चाहिए और कहाँ आवेदन करें।" : "Which schemes you can get, the papers you need, and where to apply."} />
      <SchemeFinder />
    </div>
  );
}
