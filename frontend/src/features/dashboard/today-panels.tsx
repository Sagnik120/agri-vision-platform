"use client";

import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight, Beef, Camera, ClipboardList, HandCoins, Landmark, Lightbulb, Mic, ScanLine, SendHorizontal, Sprout, UserRoundPen,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Card } from "@/components/ui/card";
import { farmApi } from "@/core/api/endpoints";
import { farmCycleApi } from "@/core/api/farm-cycle";
import type { Today } from "@/core/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

const inr = (v: number) => `₹${Math.round(v).toLocaleString("en-IN")}`;

export const useToday = () => useQuery({ queryKey: ["today"], queryFn: farmApi.today, staleTime: 60_000 });

function useL() {
  const { lang } = useI18n();
  return (en: string, hi: string) => (lang === "hi" ? hi : en);
}

/** The front door to Kisan Saathi: type, speak or send a photo from the home screen. */
export function AskSaathiBar() {
  const L = useL();
  const router = useRouter();
  const [q, setQ] = useState("");
  const go = (text?: string) => router.push(text ? `/saathi?q=${encodeURIComponent(text)}` : "/saathi");
  return (
    <div className="relative overflow-hidden rounded-3xl bg-leaf p-6 text-white shadow-[var(--shadow-lift)] sm:p-8">
      <div aria-hidden className="pointer-events-none absolute -top-24 -right-16 size-72 rounded-full bg-ochre/25 blur-3xl" />
      <div className="relative">
        <p className="text-xs font-bold tracking-widest text-leaf-100 uppercase">Kisan Saathi</p>
        <h2 className="mt-1 text-2xl font-semibold text-white sm:text-3xl">{L("Ask anything about your farm", "अपने खेत के बारे में कुछ भी पूछें")}</h2>
        <p className="mt-1 max-w-xl text-sm text-leaf-100">
          {L("Prices, weather, what to grow, schemes, a sick plant or animal — type, speak or send a photo.",
             "भाव, मौसम, क्या उगाएं, योजनाएं, बीमार पौधा या पशु — लिखें, बोलें या फोटो भेजें।")}
        </p>
        <form onSubmit={(e) => { e.preventDefault(); go(q.trim() || undefined); }}
              className="mt-5 flex items-center gap-1.5 rounded-2xl bg-white p-1.5 text-ink">
          <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={500} aria-label="Ask Kisan Saathi"
                 placeholder={L("e.g. Where should I sell my wheat?", "जैसे: गेहूं कहाँ बेचूँ?")}
                 className="min-w-0 flex-1 bg-transparent px-3 py-2 outline-none" />
          <Link href="/saathi" aria-label={L("Speak", "बोलें")} className="flex size-10 items-center justify-center rounded-xl text-ink-2 hover:bg-paper-2"><Mic className="size-5" /></Link>
          <button type="submit" aria-label={L("Ask", "पूछें")} className="flex size-10 items-center justify-center rounded-xl bg-leaf text-white"><SendHorizontal className="size-5" /></button>
        </form>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link href="/diagnose" className="inline-flex items-center gap-2 rounded-xl bg-ochre px-4 py-2 text-sm font-bold text-ink hover:bg-ochre-100">
            <ScanLine className="size-4" /> {L("Check a crop or animal", "फसल या पशु की जाँच")}
          </Link>
          <Link href="/saathi" className="inline-flex items-center gap-2 rounded-xl border border-white/25 px-4 py-2 text-sm font-bold text-white hover:bg-white/10">
            <Camera className="size-4" /> {L("Photo in chat", "चैट में फोटो")}
          </Link>
        </div>
      </div>
    </div>
  );
}

export function ProfilePrompt({ today }: { today: Today }) {
  const L = useL();
  if (today.profile_complete) return null;
  const labels: Record<string, string> = {
    region: L("state", "राज्य"), district: L("district", "ज़िला"), crops: L("crops", "फसलें"), acres: L("land", "ज़मीन"), irrigation: L("water", "पानी"),
  };
  return (
    <Link href="/settings#farm" className="group block">
      <Card className="flex items-center gap-4 border-ochre-100 bg-ochre-50 p-4 transition-colors group-hover:border-ochre">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-ochre text-ink"><UserRoundPen className="size-5" /></span>
        <span className="flex-1">
          <span className="block font-bold">{L("Tell us about your farm — 1 minute", "अपने खेत के बारे में बताएं — 1 मिनट")}</span>
          <span className="block text-sm text-ink-2">
            {L("For advice, prices and schemes that fit you. Missing: ", "आपके हिसाब से सलाह, भाव और योजनाओं के लिए। बाकी: ")}
            {today.missing.map((m) => labels[m] ?? m).join(", ")}
          </span>
        </span>
        <ArrowRight className="size-5 text-ochre-700 transition-transform group-hover:translate-x-1" />
      </Card>
    </Link>
  );
}

function Panel({ icon: Icon, title, href, cta, children, tone = "leaf" }: {
  icon: typeof Sprout; title: string; href: string; cta: string; children: React.ReactNode; tone?: "leaf" | "ochre" | "sky" | "brick";
}) {
  const tones = { leaf: "bg-leaf-50 text-leaf", ochre: "bg-ochre-50 text-ochre-700", sky: "bg-sky-50 text-sky", brick: "bg-brick-50 text-brick" };
  return (
    <Card className="flex h-full flex-col p-5">
      <div className="mb-3 flex items-center gap-2.5">
        <span className={cn("flex size-9 items-center justify-center rounded-lg", tones[tone])}><Icon className="size-4.5" /></span>
        <h3 className="font-sans text-base font-bold">{title}</h3>
      </div>
      <div className="flex-1">{children}</div>
      <Link href={href} className="mt-4 inline-flex items-center gap-1 text-sm font-bold text-leaf hover:underline">{cta} <ArrowRight className="size-3.5" /></Link>
    </Card>
  );
}

function PriceRow({ crop }: { crop: string }) {
  const q = useQuery({ queryKey: ["market", crop, null, 10, 1], queryFn: () => farmCycleApi.market(crop, null, 10, 1), staleTime: 30 * 60_000 });
  const best = q.data?.best;
  const name = crop.replace(/_/g, " ");
  return (
    <li className="flex items-center justify-between gap-2 py-1.5">
      <span className="font-semibold capitalize">{name}</span>
      {q.isPending ? <span className="skeleton h-4 w-20" /> : best ? (
        <span className="text-right text-sm">
          <b className="text-leaf">{inr(best.net_per_qtl)}</b><span className="text-ink-3">/qtl · {best.market}</span>
        </span>
      ) : <span className="text-xs text-ink-3">—</span>}
    </li>
  );
}

export function TodayGrid({ today }: { today: Today }) {
  const L = useL();
  const { lang } = useI18n();
  const hi = lang === "hi";
  const tasks = today.plans.flatMap((p) => p.due_now.map((t) => ({ p, t }))).slice(0, 4);
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <Panel icon={ClipboardList} title={L("This week in your fields", "इस हफ्ते खेत में")} href="/grow" cta={today.plans.length ? L("Open crop tracker", "फसल ट्रैकर खोलें") : L("Start tracking a crop", "फसल ट्रैकिंग शुरू करें")}>
        {today.plans.length ? (
          <ul className="space-y-2.5">
            {today.plans.slice(0, 2).map((p) => (
              <li key={p.plan_id}>
                <div className="flex justify-between text-sm"><b>{hi ? p.crop_name_hi ?? p.crop_name : p.crop_name}</b>
                  <span className="text-ink-3">{L("day", "दिन")} {p.day}/{p.duration_days}</span></div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-paper-3"><div className="h-full rounded-full bg-leaf" style={{ width: `${Math.round(p.progress * 100)}%` }} /></div>
                <p className="mt-1 text-xs text-ink-3">{hi ? p.stage_hi ?? p.stage : p.stage}</p>
              </li>
            ))}
            {tasks.map(({ p, t }) => (
              <li key={p.plan_id + t.key} className="flex items-start gap-2 text-sm">
                <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", t.state === "overdue" ? "bg-brick" : "bg-amber")} />
                <span>{hi ? t.title_hi ?? t.title : t.title} <span className="text-ink-3">· {t.due_date}</span></span>
              </li>
            ))}
          </ul>
        ) : <p className="text-sm text-ink-2">{L("Track a crop to get a week-by-week task list and timely reminders.", "हफ्ते-दर-हफ्ते काम और समय पर याद के लिए फसल ट्रैक करें।")}</p>}
      </Panel>

      <Panel icon={HandCoins} title={L("Prices for your crops", "आपकी फसलों के भाव")} href="/sell" cta={L("Compare mandis", "मंडियाँ तुलना करें")} tone="ochre">
        {today.my_crops.length ? (
          <ul className="divide-y divide-line">{today.my_crops.slice(0, 3).map((c) => <PriceRow key={c} crop={c} />)}</ul>
        ) : <p className="text-sm text-ink-2">{L("Add the crops you grow in Settings to see their best mandi here.", "Settings में अपनी फसलें जोड़ें, यहाँ सबसे अच्छी मंडी दिखेगी।")}</p>}
        <p className="mt-2 text-xs text-ink-3">{L("Money in hand after transport (10 qtl, ₹1/qtl/km)", "भाड़ा काटकर हाथ में (10 क्विं., ₹1/क्विं./किमी)")}</p>
      </Panel>

      <Panel icon={Beef} title={L("Animal care due", "पशु देखभाल")} href="/livestock" cta={today.animals ? L("My animals", "मेरे पशु") : L("Add animals", "पशु जोड़ें")} tone="sky">
        {today.animals_due.length ? (
          <ul className="space-y-1.5 text-sm">
            {today.animals_due.slice(0, 4).map((a) => (
              <li key={a.animal_id + a.key} className="flex justify-between gap-2">
                <span className="truncate"><b>{a.tag ?? a.species}</b> · {hi ? a.title_hi ?? a.title : a.title}</span>
                <span className={cn("shrink-0 text-xs font-bold", a.state === "overdue" ? "text-brick" : "text-amber")}>
                  {a.state === "overdue" ? L("overdue", "देर") : a.due_date}
                </span>
              </li>
            ))}
          </ul>
        ) : <p className="text-sm text-ink-2">{today.animals ? L("All vaccinations and deworming are up to date. 👍", "सभी टीके और कृमिनाशक समय पर हैं। 👍")
                                                          : L("Add your animals for vaccination and deworming reminders.", "टीका और कृमिनाशक की याद के लिए पशु जोड़ें।")}</p>}
      </Panel>

      <Panel icon={Lightbulb} title={L(`Good crops for ${today.season}`, `${{ kharif: "खरीफ", rabi: "रबी", zaid: "ज़ायद" }[today.season]} के लिए अच्छी फसलें`)} href="/plan" cta={L("Plan my next crop", "अगली फसल की योजना")}>
        <ul className="space-y-1.5 text-sm">
          {today.crop_ideas.map((c, i) => (
            <li key={c.key} className="flex justify-between gap-2">
              <span><b>{i + 1}. {hi ? c.name_hi ?? c.name : c.name}</b> <span className="text-ink-3">· {c.duration_days} {L("days", "दिन")}</span></span>
              <span className="text-ink-2">~{inr(c.net_per_acre)}/{L("acre", "एकड़")}</span>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-ink-3">{today.state ? L(`For ${today.state}, your water and land`, `${today.state}, आपके पानी और ज़मीन के हिसाब से`) : L("Set your state for local picks", "स्थानीय सुझाव के लिए राज्य चुनें")}</p>
      </Panel>

      <Panel icon={Landmark} title={L("Schemes for you", "आपके लिए योजनाएं")} href="/schemes" cta={L("Check all schemes", "सभी योजनाएं देखें")} tone="ochre">
        <ul className="space-y-2 text-sm">
          {today.schemes.map((s) => (
            <li key={s.id}>
              <a href={s.url} target="_blank" rel="noreferrer noopener" className="font-bold hover:text-leaf hover:underline">{hi ? s.name_hi ?? s.name : s.name}</a>
              {s.sure && <span className="ml-2 rounded-full bg-leaf-50 px-2 py-0.5 text-[0.65rem] font-bold text-leaf">{L("likely eligible", "संभवतः पात्र")}</span>}
              <p className="line-clamp-2 text-xs text-ink-3">{hi ? s.benefit_hi ?? s.benefit : s.benefit}</p>
            </li>
          ))}
        </ul>
      </Panel>

      <Panel icon={ScanLine} title={L("Recent checks", "हाल की जाँचें")} href="/history" cta={L("Farm history", "खेत का इतिहास")} tone="brick">
        {today.recent_checks.length ? (
          <ul className="space-y-1.5 text-sm">
            {today.recent_checks.map((r) => (
              <li key={r.id}><Link href={`/history/${r.id}`} className="flex justify-between gap-2 hover:text-leaf">
                <span className="truncate font-semibold">{r.condition.replace(/_+/g, " ")}</span>
                <span className="shrink-0 text-xs text-ink-3">{r.created_at.slice(0, 10)}</span>
              </Link></li>
            ))}
          </ul>
        ) : <p className="text-sm text-ink-2">{L("No checks yet. Take a photo of a leaf or animal to start.", "अभी कोई जाँच नहीं। शुरू करने के लिए पत्ती या पशु की फोटो लें।")}</p>}
      </Panel>
    </div>
  );
}
