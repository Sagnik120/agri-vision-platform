"use client";

import { useMutation } from "@tanstack/react-query";
import { HandCoins, Lightbulb, MapPin, Trophy } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback/empty-state";
import { Button } from "@/components/ui/button";
import { Badge, Card } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { inr, PageHeader } from "./page-header";
import { stateFromRegion, useCatalog } from "./queries";

export function SellView() {
  const { t, n, lang } = useI18n();
  const { farmer } = useSession();
  const catalog = useCatalog();
  const [crop, setCrop] = useState("wheat");
  const [state, setState] = useState("");
  const [qty, setQty] = useState(10);
  const [transport, setTransport] = useState(1);
  const m = useMutation({ mutationFn: () => farmCycleApi.market(crop, chosenState || null, qty, transport) });
  const states = catalog.data?.states ?? [];
  const chosenState = state || stateFromRegion(farmer?.region, states) || "";
  const r = m.data;

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={HandCoins} title={t("sell.title")} subtitle={t("sell.subtitle")} />
      <Card className="p-5">
        <form className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end" onSubmit={(e) => { e.preventDefault(); m.mutate(); }}>
          <div><Label>{t("sell.crop")}</Label>
            <Select value={crop} onChange={(e) => setCrop(e.target.value)}>
              {(catalog.data?.crops ?? []).filter((c) => c.has_market).map((c) => <option key={c.key} value={c.key}>{lang === "hi" && c.name_hi ? c.name_hi : c.name}</option>)}
            </Select></div>
          <div><Label>{t("sell.state")}</Label>
            <Select value={chosenState} onChange={(e) => setState(e.target.value)}><option value="">—</option>{states.map((s) => <option key={s}>{s}</option>)}</Select></div>
          <div><Label>{t("sell.qty")}</Label><Input type="number" min={1} value={qty} onChange={(e) => setQty(Number(e.target.value) || 1)} /></div>
          <div><Label>{t("sell.transport")}</Label><Input type="number" min={0} step={0.1} value={transport} onChange={(e) => setTransport(Number(e.target.value) || 0)} /></div>
          <Button type="submit" loading={m.isPending}><HandCoins /> {t("sell.submit")}</Button>
        </form>
      </Card>

      {m.isError && <div className="mt-4"><ErrorState message={(m.error as Error).message} /></div>}
      {r && (
        <div className="mt-6 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={r.data.source === "snapshot" ? "amber" : "leaf"}>
              {r.data.source === "snapshot" ? t("sell.snapshot", { date: r.data.snapshot_date ?? "" }) : t("sell.live")}
            </Badge>
            {r.summary.count > 0 && <Badge>{n(t("sell.range", { min: Math.round(r.summary.min!).toLocaleString("en-IN"), max: Math.round(r.summary.max!).toLocaleString("en-IN"), n: r.summary.count }))}</Badge>}
            {r.msp && <Badge tone="ink">{t("sell.msp")} {n(inr(r.msp))} · {r.msp_basis}</Badge>}
          </div>
          {!r.markets.length ? <Card className="p-6 text-ink-2">{t("sell.none")}</Card> : (
            <>
              {r.best && (
                <Card className="border-leaf-100 bg-leaf-50 p-5">
                  <p className="flex items-center gap-2 text-xs font-bold tracking-wide text-leaf uppercase"><Trophy className="size-4" /> {t("sell.best")}</p>
                  <div className="mt-2 flex flex-wrap items-end justify-between gap-4">
                    <div>
                      <h2 className="font-display text-3xl font-medium">{r.best.market}</h2>
                      <p className="flex items-center gap-1 text-sm text-ink-2"><MapPin className="size-4" /> {r.best.district}{r.best.distance_km != null && ` · ~${n(String(r.best.distance_km))} km`}</p>
                    </div>
                    <div className="text-right">
                      <p className="font-display text-3xl text-leaf">{n(inr(r.best.net_per_qtl))}</p>
                      <p className="text-sm text-ink-2">{t("sell.inHand")} · {n(t("sell.total", { q: r.quantity_qtl }))}: {n(inr(r.best.net_total))}</p>
                    </div>
                  </div>
                  {r.insight && <p className="mt-3 flex gap-2 text-sm text-ink"><Lightbulb className="mt-0.5 size-4 shrink-0 text-ochre" /> {r.insight}</p>}
                  {r.msp_tip && <p className="mt-2 text-sm text-brick">{r.msp_tip}</p>}
                </Card>
              )}
              <Card className="overflow-x-auto p-0">
                <table className="w-full text-sm">
                  <thead className="bg-paper-2 text-left text-xs text-ink-3 uppercase">
                    <tr><th className="px-4 py-3">{t("sell.market")}</th><th className="px-4 py-3 text-right">{t("sell.modal")}</th>
                      <th className="px-4 py-3 text-right">{t("sell.distance")}</th><th className="px-4 py-3 text-right">{t("sell.net")}</th></tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {r.markets.map((mk) => (
                      <tr key={`${mk.market}-${mk.district}`} className={mk === r.markets[0] ? "bg-leaf-50/50" : ""}>
                        <td className="px-4 py-3"><p className="font-semibold">{mk.market}</p><p className="text-xs text-ink-3">{mk.district} · {mk.arrival_date}</p></td>
                        <td className="px-4 py-3 text-right">{n(inr(mk.modal_price))}{mk.below_msp && <Badge tone="brick" className="ml-2">{t("sell.belowMsp")}</Badge>}</td>
                        <td className="px-4 py-3 text-right text-ink-2">{mk.distance_km != null ? n(`${mk.distance_km} km`) : "—"}</td>
                        <td className="px-4 py-3 text-right font-bold text-leaf">{n(inr(mk.net_per_qtl))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
              <p className="text-xs text-ink-3">
                {r.data.provider} · transport ₹{r.assumptions.transport_rs_per_qtl_km}/qtl/km × road factor {r.assumptions.road_factor} · market charges {r.assumptions.market_charges_pct}%
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
