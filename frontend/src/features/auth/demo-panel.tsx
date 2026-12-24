"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Loader2, PlayCircle, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { authApi } from "@/core/api/endpoints";
import { adminApi } from "@/features/admin/api";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";
import { useSession } from "@/providers/session-provider";

/** One-tap demo accounts (only when the server has AGRIVISION_DEMO_LOGIN on). */
export function DemoPanel({ highlight = false, role = "farmer" }: { highlight?: boolean; role?: "farmer" | "admin" }) {
  const { lang, setLang } = useI18n();
  const { signIn } = useSession();
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const demo = useQuery({ queryKey: ["demo-personas"], queryFn: authApi.demoPersonas, staleTime: 300_000, retry: false });
  if (!demo.data?.enabled) return null;
  const hi = lang === "hi";

  const openFarmer = async (id: string, language: "en" | "hi") => {
    setBusy(id);
    try {
      const s = await authApi.demoLogin(id);
      setLang(language);
      signIn(s);
      router.replace("/dashboard");
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(null);
    }
  };
  const openAdmin = async () => {
    setBusy("admin");
    try {
      await adminApi.demoLogin();
      router.replace("/admin");
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(null);
    }
  };

  const initials = (n: string) => n.split(" ").map((x) => x[0]).join("");
  const row = "group flex w-full min-w-0 items-center gap-3 rounded-xl border border-line bg-paper px-3 py-2.5 text-left transition-colors hover:border-leaf hover:bg-leaf-50 disabled:opacity-60";

  return (
    <section aria-label="Demo accounts" id="demo"
             className={cn("w-full min-w-0 rounded-2xl border border-dashed bg-surface/60 p-4", highlight ? "border-ochre shadow-[0_0_0_4px_var(--ochre-50)]" : "border-line")}>
      <p className="flex items-center gap-2 text-sm font-bold text-ink">
        <PlayCircle className="size-4 shrink-0 text-ochre-700" />
        {role === "admin" ? (hi ? "डेमो एडमिन खाता आज़माएं" : "Try the demo admin account")
                          : (hi ? "बिना खाते के आज़माएं — डेमो किसान चुनें" : "Just exploring? Try a demo farmer")}
      </p>
      <p className="mt-0.5 text-xs text-ink-3">{hi ? "एक टैप, कोई PIN नहीं। काल्पनिक डेटा, असली सुविधाएं।" : "One tap, no PIN needed. Fictional data, real features."}</p>
      <div className="mt-3 grid gap-2">
        {role === "farmer" ? demo.data.personas.map((p) => (
          <button key={p.id} onClick={() => openFarmer(p.id, p.language)} disabled={!!busy} className={row}>
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-leaf text-sm font-bold text-white">{initials(p.name)}</span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-bold text-ink">{p.name}</span>
              <span className="block truncate text-xs text-ink-2">{p.district}, {p.region}</span>
              <span className="block truncate text-xs text-ink-3">{p.summary}</span>
            </span>
            {busy === p.id ? <Loader2 className="size-4 shrink-0 animate-spin" /> : <ArrowRight className="size-4 shrink-0 text-ink-3 group-hover:text-leaf" />}
          </button>
        )) : (
          <button onClick={openAdmin} disabled={!!busy} className={row}>
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-ink text-white"><ShieldCheck className="size-4" /></span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-bold text-ink">{hi ? "एडमिन पोर्टल (डेमो)" : "Admin portal (demo)"}</span>
              <span className="block truncate text-xs text-ink-3">{hi ? "AI मेट्रिक्स, सुरक्षा अलर्ट, उपयोग" : "AI metrics, safety alerts, usage analytics"}</span>
            </span>
            {busy === "admin" ? <Loader2 className="size-4 shrink-0 animate-spin" /> : <ArrowRight className="size-4 shrink-0 text-ink-3" />}
          </button>
        )}
      </div>
    </section>
  );
}
