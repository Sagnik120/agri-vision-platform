"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Minus, Plus, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input, Label, Select } from "@/components/ui/field";
import { farmApi } from "@/core/api/endpoints";
import type { FarmDetails, FarmerPatch, Irrigation } from "@/core/types";
import { queryKeys, useMeta } from "@/features/farm/queries";
import { useCatalog } from "@/features/farm-cycle/queries";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

const EMPTY: FarmDetails = { district: null, acres: null, irrigation: null, crops: [], animals: {}, owns_land: null, category: null, is_woman: null, language: null };

const SPECIES_HI: Record<string, string> = { cattle: "गाय", buffalo: "भैंस", goat: "बकरी", sheep: "भेड़", poultry: "मुर्गी", pig: "सूअर" };

function Chip({ on, children, onClick }: { on: boolean; children: React.ReactNode; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
            className={cn("inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-sm font-semibold transition-colors",
              on ? "border-leaf bg-leaf text-paper" : "border-line bg-surface text-ink-2 hover:border-leaf")}>
      {on && <Check className="size-3.5" />}{children}
    </button>
  );
}

/** The whole farm in one simple form: every field optional, every answer improves advice, prices and schemes. */
export function FarmProfileForm() {
  const { lang, region: regionName } = useI18n();
  const hi = lang === "hi";
  const L = (en: string, h: string) => (hi ? h : en);
  const { farmer, setFarmer } = useSession();
  const meta = useMeta();
  const catalog = useCatalog();
  const qc = useQueryClient();
  const [d, setD] = useState<FarmDetails>({ ...EMPTY, ...(farmer?.details ?? {}) });
  const [region, setRegion] = useState(farmer?.region ?? "");
  const set = <K extends keyof FarmDetails>(k: K, v: FarmDetails[K]) => setD((x) => ({ ...x, [k]: v }));

  const save = useMutation({
    mutationFn: () => {
      const patch: FarmerPatch = {
        district: d.district?.trim() || null, acres: d.acres, irrigation: d.irrigation, crops: d.crops,
        animals: Object.fromEntries(Object.entries(d.animals).filter(([, n]) => n > 0)),
        owns_land: d.owns_land, category: d.category, is_woman: d.is_woman, language: d.language,
      };
      if (region) patch.region = region;
      return farmApi.update(patch);
    },
    onSuccess: (f) => {
      setFarmer(f);
      qc.setQueryData(queryKeys.me, f);
      qc.invalidateQueries({ queryKey: ["today"] });
      qc.invalidateQueries({ queryKey: queryKeys.alerts });
      toast.success(L("Farm profile saved", "खेत की जानकारी सेव हुई"));
    },
    onError: (e) => toast.error((e as Error).message),
  });

  const yn = (k: "owns_land" | "is_woman", label: string) => (
    <div>
      <p className="mb-1.5 text-sm font-semibold">{label}</p>
      <div className="flex gap-2">
        <Chip on={d[k] === true} onClick={() => set(k, d[k] === true ? null : true)}>{L("Yes", "हाँ")}</Chip>
        <Chip on={d[k] === false} onClick={() => set(k, d[k] === false ? null : false)}>{L("No", "नहीं")}</Chip>
      </div>
    </div>
  );

  return (
    <form id="farm" className="space-y-6" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <Label htmlFor="fp-region">{L("State", "राज्य")}</Label>
          <Select id="fp-region" value={region} onChange={(e) => setRegion(e.target.value)} disabled={!meta.data}>
            <option value="">{L("Choose…", "चुनें…")}</option>
            {meta.data?.regions.map((r) => <option key={r} value={r}>{regionName(r)}</option>)}
          </Select>
        </div>
        <div>
          <Label htmlFor="fp-district">{L("District / nearest town", "ज़िला / नज़दीकी शहर")}</Label>
          <Input id="fp-district" maxLength={80} value={d.district ?? ""} placeholder={L("e.g. Agra", "जैसे: आगरा")} onChange={(e) => set("district", e.target.value)} />
        </div>
        <div>
          <Label htmlFor="fp-acres">{L("Land you farm (acres)", "खेती की ज़मीन (एकड़)")}</Label>
          <Input id="fp-acres" type="number" min={0.1} max={1000} step={0.1} value={d.acres ?? ""}
                 onChange={(e) => set("acres", e.target.value === "" ? null : Math.min(1000, Math.max(0.1, Number(e.target.value))))} />
        </div>
        <div>
          <p className="mb-1.5 text-sm font-semibold">{L("Water for crops", "फसल के लिए पानी")}</p>
          <div className="flex flex-wrap gap-2">
            {([["rainfed", "Rain only", "सिर्फ बारिश"], ["limited", "Some (well/canal)", "थोड़ा (कुआँ/नहर)"], ["assured", "Plenty (borewell)", "भरपूर (बोरवेल)"]] as [Irrigation, string, string][]).map(([v, en, h]) => (
              <Chip key={v} on={d.irrigation === v} onClick={() => set("irrigation", d.irrigation === v ? null : v)}>{L(en, h)}</Chip>
            ))}
          </div>
        </div>
      </div>

      <div>
        <p className="mb-1.5 text-sm font-semibold">{L("Crops you grow (up to 10)", "आप कौन सी फसलें उगाते हैं (10 तक)")}</p>
        <div className="flex flex-wrap gap-2">
          {catalog.data?.crops.map((c) => {
            const on = d.crops.includes(c.key);
            return (
              <Chip key={c.key} on={on} onClick={() => set("crops", on ? d.crops.filter((x) => x !== c.key) : d.crops.length < 10 ? [...d.crops, c.key] : d.crops)}>
                {hi ? c.name_hi ?? c.name : c.name}
              </Chip>
            );
          }) ?? <span className="skeleton h-8 w-full" />}
        </div>
      </div>

      <div>
        <p className="mb-1.5 text-sm font-semibold">{L("Animals you keep", "आपके पशु")}</p>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {catalog.data?.species.map((s) => {
            const n = d.animals[s] ?? 0;
            const bump = (by: number) => set("animals", { ...d.animals, [s]: Math.max(0, Math.min(5000, n + by)) });
            return (
              <div key={s} className={cn("flex items-center justify-between rounded-xl border px-3 py-2", n ? "border-leaf bg-leaf-50" : "border-line")}>
                <span className="text-sm font-semibold capitalize">{hi ? SPECIES_HI[s] ?? s : s}</span>
                <span className="flex items-center gap-1">
                  <button type="button" aria-label={`less ${s}`} onClick={() => bump(-1)} className="flex size-7 items-center justify-center rounded-lg hover:bg-paper-2"><Minus className="size-3.5" /></button>
                  <span className="w-6 text-center text-sm font-bold tabular-nums">{n}</span>
                  <button type="button" aria-label={`more ${s}`} onClick={() => bump(1)} className="flex size-7 items-center justify-center rounded-lg hover:bg-paper-2"><Plus className="size-3.5" /></button>
                </span>
              </div>
            );
          })}
        </div>
      </div>

      <details className="rounded-xl border border-line p-4">
        <summary className="cursor-pointer text-sm font-bold">{L("For government schemes (optional)", "सरकारी योजनाओं के लिए (वैकल्पिक)")}</summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {yn("owns_land", L("Is the land in your name?", "क्या ज़मीन आपके नाम पर है?"))}
          {yn("is_woman", L("Are you a woman farmer?", "क्या आप महिला किसान हैं?"))}
          <div>
            <Label htmlFor="fp-cat">{L("Category", "वर्ग")}</Label>
            <Select id="fp-cat" value={d.category ?? ""} onChange={(e) => set("category", (e.target.value || null) as FarmDetails["category"])}>
              <option value="">{L("Prefer not to say", "नहीं बताना")}</option>
              <option value="general">General</option><option value="obc">OBC</option><option value="sc">SC</option><option value="st">ST</option>
            </Select>
          </div>
        </div>
        <p className="mt-3 text-xs text-ink-3">{L("Used only to match schemes. Never shared.", "सिर्फ योजनाएं मिलाने के लिए। किसी से साझा नहीं।")}</p>
      </details>

      <Button type="submit" loading={save.isPending} className="w-full sm:w-auto"><Save /> {L("Save farm profile", "खेत की जानकारी सेव करें")}</Button>
    </form>
  );
}
