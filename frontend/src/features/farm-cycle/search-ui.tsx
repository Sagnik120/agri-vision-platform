"use client";

/** Shared search pieces for Plan / Schemes / Sell: query box with suggestions, live progress, and the real trace. */
import { Check, ChevronDown, Loader2, Search, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";

import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

export interface TraceStep { step: string; label: string; detail?: string; method?: string; source?: string | null; ms?: number | null }

export function SearchBar({ value, onSubmit, placeholder, suggestions, busy, label }: {
  value: string; onSubmit: (q: string) => void; placeholder: string; suggestions: string[]; busy?: boolean; label: string;
}) {
  const { lang } = useI18n();
  const hi = lang === "hi";
  const [draft, setDraft] = useState(value);
  const [synced, setSynced] = useState(value);
  if (value !== synced) { setSynced(value); setDraft(value); }  // a suggestion chip / clear updates the box
  return (
    <div className="rounded-2xl border border-line bg-white p-3 shadow-sm sm:p-4">
      <form role="search" aria-label={label} className="flex items-center gap-2"
            onSubmit={(e) => { e.preventDefault(); onSubmit(draft.trim()); }}>
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 size-5 -translate-y-1/2 text-ink-3" />
          <input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={placeholder} aria-label={label}
                 className="h-12 w-full rounded-xl border border-line bg-paper pr-10 pl-11 text-base outline-none focus:border-leaf focus:ring-2 focus:ring-leaf/20" />
          {draft && (
            <button type="button" aria-label={hi ? "साफ़ करें" : "Clear"} onClick={() => { setDraft(""); onSubmit(""); }}
                    className="absolute top-1/2 right-3 -translate-y-1/2 rounded-full p-1 text-ink-3 hover:bg-paper-2"><X className="size-4" /></button>
          )}
        </div>
        <button type="submit" disabled={busy}
                className="inline-flex h-12 items-center gap-2 rounded-xl bg-leaf px-5 font-bold text-paper hover:bg-forest-900 disabled:opacity-70">
          {busy ? <Loader2 className="size-4 animate-spin" /> : <Search className="size-4" />}<span className="hidden sm:inline">{hi ? "खोजें" : "Search"}</span>
        </button>
      </form>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1 text-xs font-bold text-ink-3 uppercase"><Sparkles className="size-3.5 text-ochre" /> {hi ? "आज़माएं" : "Try"}</span>
        {suggestions.map((s) => (
          <button key={s} type="button" onClick={() => onSubmit(s)}
                  className={cn("rounded-full border px-3 py-1 text-sm hover:border-leaf hover:text-leaf", value === s ? "border-leaf bg-leaf-50 text-leaf" : "border-line text-ink-2")}>{s}</button>
        ))}
      </div>
    </div>
  );
}

/** While the request runs: the pipeline steps light up one by one (they are the steps the server really runs). */
export function SearchProgress({ steps }: { steps: string[] }) {
  const [i, setI] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => setI((x) => Math.min(x + 1, steps.length - 1)), 650);
    return () => window.clearInterval(id);
  }, [steps.length]);
  return (
    <div role="status" aria-live="polite" className="rounded-2xl border border-line bg-white p-5">
      <ol className="space-y-2.5">
        {steps.map((s, k) => (
          <li key={s} className={cn("flex items-center gap-3 text-sm transition-opacity", k > i ? "opacity-35" : "opacity-100")}>
            {k < i ? <Check className="size-4 text-leaf" /> : k === i ? <Loader2 className="size-4 animate-spin text-leaf" /> : <span className="size-4 rounded-full border border-line" />}
            <span className={k === i ? "font-semibold text-ink" : "text-ink-2"}>{s}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

const SOURCE_LABEL: Record<string, { en: string; hi: string; tone: string }> = {
  live: { en: "live", hi: "लाइव", tone: "bg-leaf-50 text-leaf" },
  cache: { en: "fresh cache", hi: "ताज़ा कैश", tone: "bg-leaf-50 text-leaf" },
  stale_cache: { en: "older cache", hi: "पुराना कैश", tone: "bg-amber-50 text-amber" },
  snapshot: { en: "saved snapshot", hi: "सेव किया डेटा", tone: "bg-amber-50 text-amber" },
  unavailable: { en: "unavailable", hi: "उपलब्ध नहीं", tone: "bg-paper-2 text-ink-3" },
};

/** The real trace returned by the server: what ran, on which data, how long it took. */
export function HowWeGotThis({ trace, totalMs, understoodBy, defaultOpen = false }: {
  trace: TraceStep[]; totalMs?: number; understoodBy?: string; defaultOpen?: boolean;
}) {
  const { lang } = useI18n();
  const hi = lang === "hi";
  const [open, setOpen] = useState(defaultOpen);
  const total = totalMs ?? trace.reduce((a, s) => a + (s.ms ?? 0), 0);
  return (
    <div className="rounded-2xl border border-line bg-paper-2/60">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
              className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left text-sm">
        <span className="font-bold text-ink">{hi ? "यह नतीजा कैसे मिला" : "How we got this"}</span>
        <span className="text-ink-3">{trace.length} {hi ? "चरण" : "steps"} · {total >= 1000 ? `${(total / 1000).toFixed(1)} s` : `${Math.round(total)} ms`}
          {understoodBy === "gemini" && (hi ? " · Gemini ने सवाल समझा" : " · question read by Gemini")}</span>
        <ChevronDown className={cn("ml-auto size-4 text-ink-3 transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <ol className="space-y-2 border-t border-line px-4 py-3">
          {trace.map((s, k) => {
            const src = s.source ? SOURCE_LABEL[s.source] : null;
            return (
              <li key={`${s.step}-${k}`} className="flex gap-3 text-sm">
                <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-leaf text-[11px] font-bold text-paper">{k + 1}</span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-ink">{s.label}
                    {src && <span className={cn("ml-2 rounded-full px-2 py-0.5 text-[11px] font-bold", src.tone)}>{hi ? src.hi : src.en}</span>}
                    {s.method === "gemini" && <span className="ml-2 rounded-full bg-sky/10 px-2 py-0.5 text-[11px] font-bold text-sky">Gemini</span>}
                  </p>
                  {s.detail && <p className="text-ink-2">{s.detail}</p>}
                </div>
                {s.ms != null && <span className="shrink-0 text-xs text-ink-3 tabular-nums">{s.ms >= 1000 ? `${(s.ms / 1000).toFixed(1)} s` : `${Math.round(s.ms)} ms`}</span>}
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}

export function ResultsHeading({ query, count, suggestedLabel, onClear }: { query: string; count: number; suggestedLabel: string; onClear: () => void }) {
  const { lang } = useI18n();
  const hi = lang === "hi";
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
      <h2 className="font-display text-2xl font-medium">
        {query ? <>{hi ? "नतीजे: " : "Results for "}<span className="text-leaf">“{query}”</span></> : suggestedLabel}
      </h2>
      <span className="text-sm text-ink-3">{count} {hi ? "नतीजे" : count === 1 ? "result" : "results"}</span>
      {query && <button type="button" onClick={onClear} className="text-sm font-bold text-leaf underline">{hi ? "मेरे लिए सुझाव दिखाएं" : "Back to suggestions for me"}</button>}
    </div>
  );
}
