"use client";

import { ArrowRight, CloudRain, Droplets, HandCoins, Landmark, ScanLine, Sprout, Stethoscope, Sun, Syringe } from "lucide-react";
import Link from "next/link";

import type { FarmWeather, Herd, MarketResult, PlanResult, Scheme } from "@/core/farm-cycle-types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

const inr = (v: number) => `₹${Math.round(v).toLocaleString("en-IN")}`;

function CardShell({ icon: Icon, title, href, cta, children }: {
  icon: typeof Sun; title: string; href?: string; cta?: string; children: React.ReactNode;
}) {
  return (
    <div className="mt-3 overflow-hidden rounded-xl border border-line bg-paper">
      <div className="flex items-center justify-between gap-2 border-b border-line bg-surface px-3 py-2">
        <span className="flex items-center gap-2 text-xs font-bold tracking-wide text-ink-3 uppercase"><Icon className="size-3.5 text-leaf" /> {title}</span>
        {href && cta && (
          <Link href={href} className="inline-flex items-center gap-1 text-xs font-bold text-leaf hover:underline">{cta} <ArrowRight className="size-3" /></Link>
        )}
      </div>
      <div className="p-3">{children}</div>
    </div>
  );
}

export function ReplyCard({ card }: { card: { type: string; data: unknown } }) {
  const { lang } = useI18n();
  const hi = lang === "hi";
  const L = (en: string, h: string) => (hi ? h : en);

  if (card.type === "weather") {
    const w = card.data as FarmWeather;
    if (!w.available) return null;
    return (
      <CardShell icon={Sun} title={L("7-day forecast", "7 दिन का मौसम")} href="/grow" cta={L("Farm tasks", "खेत के काम")}>
        <div className="grid grid-cols-7 gap-1 text-center">
          {(w.days ?? []).slice(0, 7).map((d) => (
            <div key={d.date} className="rounded-lg bg-surface px-1 py-1.5">
              <p className="text-[0.65rem] font-bold text-ink-3">{new Date(d.date).toLocaleDateString(hi ? "hi-IN" : "en-IN", { weekday: "short" })}</p>
              {d.rain_mm >= 2.5 ? <CloudRain className="mx-auto my-1 size-4 text-sky" /> : <Sun className="mx-auto my-1 size-4 text-ochre" />}
              <p className="text-xs font-bold">{Math.round(d.tmax)}°</p>
              <p className="text-[0.65rem] text-ink-3">{Math.round(d.tmin)}°</p>
            </div>
          ))}
        </div>
      </CardShell>
    );
  }
  if (card.type === "market") {
    const m = card.data as MarketResult;
    const rows = [...(m.markets ?? [])].sort((a, b) => b.net_per_qtl - a.net_per_qtl).slice(0, 3);
    if (!rows.length || rows[0].net_per_qtl === undefined) return null;
    return (
      <CardShell icon={HandCoins} title={L("Best mandis — money in hand", "सबसे अच्छी मंडियाँ — हाथ में पैसा")} href={`/sell?crop=${m.crop ?? ""}`} cta={L("All mandis", "सभी मंडियाँ")}>
        <ol className="space-y-1.5">
          {rows.map((r, i) => (
            <li key={`${r.market}-${i}`} className={cn("flex items-center justify-between gap-2 rounded-lg px-2 py-1.5", i === 0 ? "bg-leaf-50" : "bg-surface")}>
              <span className="min-w-0">
                <span className="block truncate text-sm font-bold">{i + 1}. {r.market}</span>
                <span className="text-xs text-ink-3">{r.district}{r.distance_km != null ? ` · ${r.distance_km} km` : ""}</span>
              </span>
              <span className="text-right">
                <span className="block text-sm font-bold text-leaf">{inr(r.net_per_qtl)}</span>
                <span className="text-[0.65rem] text-ink-3">{L("in hand / qtl", "हाथ में / क्विं.")}</span>
              </span>
            </li>
          ))}
        </ol>
      </CardShell>
    );
  }
  if (card.type === "plan") {
    const p = card.data as PlanResult;
    return (
      <CardShell icon={Sprout} title={L("Crop ideas for you", "आपके लिए फसलें")} href="/plan" cta={L("Compare in Plan", "Plan में देखें")}>
        <div className="grid gap-1.5 sm:grid-cols-3">
          {p.recommendations.slice(0, 3).map((c, i) => (
            <div key={c.key} className={cn("rounded-lg px-2.5 py-2", i === 0 ? "bg-leaf-50" : "bg-surface")}>
              <p className="text-sm font-bold">{hi ? c.name_hi ?? c.name : c.name}</p>
              <p className="text-xs text-ink-3">{inr(c.economics.net_per_acre)} / {L("acre", "एकड़")} · {c.duration_days} {L("days", "दिन")}</p>
            </div>
          ))}
        </div>
      </CardShell>
    );
  }
  if (card.type === "schemes") {
    const s = card.data as { schemes: Scheme[]; eligible: string[] };
    return (
      <CardShell icon={Landmark} title={L("Government schemes", "सरकारी योजनाएं")} href="/schemes" cta={L("Check eligibility", "पात्रता जाँचें")}>
        <ul className="space-y-1">
          {s.schemes.slice(0, 5).map((x) => (
            <li key={x.id} className="flex items-center justify-between gap-2 text-sm">
              <a href={x.url} target="_blank" rel="noreferrer noopener" className="truncate font-semibold hover:text-leaf hover:underline">{hi ? x.name_hi ?? x.name : x.name}</a>
              {s.eligible?.includes(x.id) && <span className="shrink-0 rounded-full bg-leaf-50 px-2 text-[0.65rem] font-bold text-leaf">{L("likely eligible", "संभवतः पात्र")}</span>}
            </li>
          ))}
        </ul>
      </CardShell>
    );
  }
  if (card.type === "livestock") {
    const h = card.data as Herd;
    const due = h.animals.flatMap((a) => a.reminders.filter((r) => r.state !== "ok").map((r) => ({ a, r }))).slice(0, 4);
    return (
      <CardShell icon={Syringe} title={L("Animal care due", "पशु देखभाल")} href="/livestock" cta={L("My animals", "मेरे पशु")}>
        {due.length ? (
          <ul className="space-y-1 text-sm">
            {due.map(({ a, r }) => (
              <li key={a.animal_id + r.key} className="flex justify-between gap-2">
                <span className="truncate"><b>{a.tag ?? a.species}</b> · {hi ? r.title_hi ?? r.title : r.title}</span>
                <span className={cn("shrink-0 text-xs font-bold", r.state === "overdue" ? "text-brick" : "text-amber")}>{r.due_date}</span>
              </li>
            ))}
          </ul>
        ) : <p className="text-sm text-ink-2">{L("Nothing due. Add animals to get reminders.", "कुछ बाकी नहीं। याद पाने के लिए पशु जोड़ें।")}</p>}
      </CardShell>
    );
  }
  if (card.type === "diagnosis") {
    const d = card.data as { id: number; condition: string; confidence: number; domain: string; route: string };
    const pct = Math.round((d.confidence ?? 0) * 100);
    return (
      <CardShell icon={d.domain === "livestock" ? Stethoscope : ScanLine} title={L("Photo check result", "फोटो जाँच का नतीजा")} href={`/history/${d.id}`} cta={L("Full report", "पूरी रिपोर्ट")}>
        <p className="font-bold">{d.condition}</p>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-paper-3">
          <div className={cn("h-full rounded-full", pct >= 75 ? "bg-leaf" : pct >= 50 ? "bg-amber" : "bg-brick")} style={{ width: `${pct}%` }} />
        </div>
        <p className="mt-1 flex items-center gap-1 text-xs text-ink-3"><Droplets className="size-3" /> {pct}% {L("confidence", "भरोसा")} · {d.route === "local" ? L("checked on device", "फोन पर जाँचा") : L("checked with cloud AI", "क्लाउड AI से जाँचा")}</p>
      </CardShell>
    );
  }
  return null;
}
