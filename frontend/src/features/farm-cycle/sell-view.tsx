"use client";

import { useQuery } from "@tanstack/react-query";
import { HandCoins, Lightbulb, MapPin, Trophy } from "lucide-react";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/empty-state";
import { Badge, Card } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { farmCycleApi } from "@/core/api/farm-cycle";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

import { inr, PageHeader } from "./page-header";
import { stateFromRegion, useCatalog } from "./queries";
import { HowWeGotThis, ResultsHeading, SearchBar, SearchProgress } from "./search-ui";

const QTY = [5, 10, 25, 50, 100];

export function SellView() {
  const { t, n, lang } = useI18n();
  const hi = lang === "hi";
  const { farmer } = useSession();
  const catalog = useCatalog();
  const urlCrop = useSyncExternalStore(() => () => {}, () => new URLSearchParams(window.location.search).get("crop") ?? "", () => "");
  const marketCrops = (catalog.data?.crops ?? []).filter((c) => c.has_market);
  const mine = (farmer?.details?.crops ?? []).filter((k) => marketCrops.some((c) => c.key === k));
  const [cropSel, setCrop] = useState<string | null>(null);
  const crop = cropSel ?? (marketCrops.some((c) => c.key === urlCrop) ? urlCrop : mine[0] ?? "wheat");
  const [state, setState] = useState("");
  const [qty, setQty] = useState(10);
  const [transport, setTransport] = useState(1);
  const states = catalog.data?.states ?? [];
  const chosenState = state || stateFromRegion(farmer?.region, states) || "";
  const [query, setQuery] = useState("");
  const m = useQuery({ queryKey: ["market", query, crop, chosenState || null, qty, transport],
                       queryFn: () => query ? farmCycleApi.marketSearch(query, chosenState || null, qty, transport)
                                            : farmCycleApi.market(crop, chosenState || null, qty, transport),
                       enabled: !!catalog.data, staleTime: 30 * 60_000, retry: (n, e) => !/crop/i.test((e as Error).message) && n < 1 });
  const suggestions = hi ? ["प्याज़ का भाव महाराष्ट्र", "गेहूं 40 क्विंटल", "आलू कहाँ बेचूँ", "सरसों पंजाब"]
                         : ["onion price in Maharashtra", "wheat, 40 quintal", "where to sell potato", "mustard in Rajasthan"];
  const steps = hi ? ["आपका सवाल समझ रहे हैं", "data.gov.in (Agmarknet) से आज के भाव", "हर मंडी की दूरी नाप रहे हैं", "हाथ में आने वाली रकम से क्रम"]
                   : ["Understanding your question", "Fetching today's prices from data.gov.in (Agmarknet)", "Measuring road distance to each mandi", "Ranking by money in your hand"];
  const r = m.data;
  const name = (k: string) => { const c = marketCrops.find((x) => x.key === k); return c ? (hi && c.name_hi ? c.name_hi : c.name) : k; };
  const others = marketCrops.filter((c) => !mine.includes(c.key));

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader icon={HandCoins} title={hi ? "मंडी में कहाँ बेचें" : "Where to sell"}
                  subtitle={hi ? "आस-पास की मंडियों के आज के भाव — भाड़ा और मंडी खर्च काटकर आपके हाथ में कितना आएगा।" : "Today's prices at nearby mandis — and how much reaches your hand after transport and market charges."} />
      <div className="mb-5">
        <SearchBar label={hi ? "मंडी भाव खोजें" : "Search mandi prices"} value={query} onSubmit={setQuery} busy={m.isFetching} suggestions={suggestions}
                   placeholder={hi ? "जैसे: नासिक में प्याज़ का भाव, 40 क्विंटल" : "e.g. onion price in Maharashtra, 40 quintal"} />
      </div>
      {!query && <Card className="space-y-5 p-5">
        <div>
          <p className="mb-2 text-sm font-bold">{hi ? "1. कौन सी फसल बेचनी है?" : "1. Which crop are you selling?"}</p>
          <div className="flex flex-wrap items-center gap-2">
            {mine.map((k) => (
              <button key={k} onClick={() => setCrop(k)} className={cn("rounded-full border px-4 py-1.5 text-sm font-bold", crop === k ? "border-leaf bg-leaf text-paper" : "border-line hover:border-leaf")}>{name(k)}</button>
            ))}
            <Select aria-label={t("sell.crop")} value={mine.includes(crop) ? "" : crop} onChange={(e) => e.target.value && setCrop(e.target.value)} className="h-9 w-auto min-w-40">
              <option value="">{mine.length ? (hi ? "दूसरी फसल…" : "Other crop…") : (hi ? "फसल चुनें…" : "Choose crop…")}</option>
              {others.map((c) => <option key={c.key} value={c.key}>{name(c.key)}</option>)}
            </Select>
          </div>
          {!mine.length && <p className="mt-2 text-xs text-ink-3"><Link href="/settings#farm" className="font-bold text-leaf underline">{hi ? "अपनी फसलें प्रोफ़ाइल में जोड़ें" : "Add your crops to your profile"}</Link> {hi ? "— अगली बार एक टैप में।" : "— next time it's one tap."}</p>}
        </div>
        <div>
          <p className="mb-2 text-sm font-bold">{hi ? "2. कितना माल? (क्विंटल)" : "2. How much? (quintals)"}</p>
          <div className="flex flex-wrap gap-2">
            {QTY.map((q) => <button key={q} onClick={() => setQty(q)} className={cn("rounded-full border px-4 py-1.5 text-sm font-bold", qty === q ? "border-leaf bg-leaf text-paper" : "border-line hover:border-leaf")}>{n(String(q))}</button>)}
            <Input type="number" min={1} max={10000} aria-label={t("sell.qty")} value={qty} onChange={(e) => setQty(Math.min(10000, Math.max(1, Number(e.target.value) || 1)))} className="h-9 w-24" />
          </div>
        </div>
        <details className="text-sm">
          <summary className="cursor-pointer font-semibold text-ink-2">{hi ? "राज्य और भाड़ा बदलें" : "Change state or transport cost"}</summary>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <div><Label>{t("sell.state")}</Label>
              <Select value={chosenState} onChange={(e) => setState(e.target.value)}><option value="">—</option>{states.map((s) => <option key={s}>{s}</option>)}</Select></div>
            <div><Label>{t("sell.transport")}</Label><Input type="number" min={0} max={50} step={0.1} value={transport} onChange={(e) => setTransport(Math.max(0, Number(e.target.value) || 0))} /></div>
          </div>
        </details>
      </Card>}

      {m.isFetching && <div className="mt-6"><SearchProgress key={`${query}-${crop}`} steps={steps} /></div>}
      {m.isError && !m.isFetching && <div className="mt-4"><ErrorState message={(m.error as Error).message} onRetry={() => m.refetch()} /></div>}
      {r && !m.isFetching && !m.isError && (
        <div className="mt-6 space-y-4">
          <ResultsHeading query={r.query ?? ""} count={r.markets.length} onClear={() => setQuery("")}
                          suggestedLabel={hi ? `${name(r.crop)} — ${r.state ?? "भारत"} की मंडियां` : `${name(r.crop)} — mandis in ${r.state ?? "India"}`} />
          <div className="flex flex-wrap items-center gap-2">
            {r.data.fallback_from_state && (
              <Badge>{hi ? `${r.data.fallback_from_state} में हाल की रिपोर्ट नहीं — आस-पास और देश भर की मंडियां` : `No recent ${r.data.fallback_from_state} reports — nearby and all-India mandis`}</Badge>
            )}
            <Badge tone={r.data.source === "snapshot" ? "neutral" : "leaf"}>
              {r.data.source === "snapshot" ? t("sell.snapshot", { date: r.data.snapshot_date ?? "" }) : t("sell.live")}
            </Badge>
            {r.summary.count > 0 && <Badge>{n(t("sell.range", { min: Math.round(r.summary.min!).toLocaleString("en-IN"), max: Math.round(r.summary.max!).toLocaleString("en-IN"), n: r.summary.count }))}</Badge>}
            {r.msp && <Badge tone="ink">{t("sell.msp")} {n(inr(r.msp))} · {r.msp_basis}</Badge>}
            {r.summary.median != null && <Badge>{hi ? "बीच का भाव" : "Median"} {n(inr(r.summary.median))}</Badge>}
          </div>
          {r.trace && <HowWeGotThis trace={r.trace} defaultOpen={!!r.query} />}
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
                  <Button size="sm" variant="outline" className="mt-3" href={`/saathi?q=${encodeURIComponent(hi ? `${name(crop)} अभी बेचूँ या रुकूँ?` : `Should I sell my ${name(crop)} now or wait?`)}`}>
                    {hi ? "अभी बेचें या रुकें? साथी से पूछें" : "Sell now or wait? Ask Saathi"}
                  </Button>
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
