"use client";

import { Check, Globe2, LogOut, MapPin, UserRound } from "lucide-react";
import { motion } from "motion/react";

import { Stagger, StaggerItem } from "@/components/motion/reveal";
import { Card } from "@/components/ui/card";
import { formatDate } from "@/core/format";
import { LANGS, type Lang } from "@/core/i18n";
import { cn } from "@/lib/utils";
import { useI18n } from "@/providers/language-provider";

import { FarmProfileForm } from "./farm-profile-form";
import { useSession } from "@/providers/session-provider";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-line py-3.5 last:border-0">
      <span className="text-sm font-semibold text-ink-3">{label}</span>
      <span className="text-right text-sm font-bold text-ink">{children}</span>
    </div>
  );
}

function SectionCard({ icon: Icon, title, children }: { icon: typeof UserRound; title: string; children: React.ReactNode }) {
  return (
    <Card className="p-6">
      <h2 className="flex items-center gap-2.5 font-sans text-lg font-bold">
        <span className="flex size-9 items-center justify-center rounded-xl bg-leaf-50 text-leaf"><Icon className="size-4.5" /></span>
        {title}
      </h2>
      <div className="mt-4">{children}</div>
    </Card>
  );
}

const LANG_NAMES: Record<Lang, { native: string; en: string }> = {
  en: { native: "English", en: "English" },
  hi: { native: "हिन्दी", en: "Hindi" },
};

export function SettingsView() {
  const { t, lang, setLang, n } = useI18n();
  const { farmer, signOut } = useSession();
  return (
    <div>
      <h1 className="text-4xl font-medium sm:text-5xl">{t("set.title")}</h1>
      <Stagger inView={false} className="mt-8 grid gap-5 lg:grid-cols-2">
        <StaggerItem>
          <SectionCard icon={UserRound} title={t("set.profile")}>
            <Row label={t("set.name")}>{farmer?.name}</Row>
            <Row label={t("set.phone")}>+91 {farmer?.phone}</Row>
            {farmer?.created_at && <Row label={t("set.memberSince")}>{n(formatDate(farmer.created_at, lang))}</Row>}
            <button onClick={signOut} className="mt-4 inline-flex h-10 items-center gap-2 rounded-xl px-3 text-sm font-bold text-brick transition-colors hover:bg-brick-50">
              <LogOut className="size-4" /> {t("nav.logout")}
            </button>
          </SectionCard>
        </StaggerItem>

        <StaggerItem className="lg:col-span-2">
          <SectionCard icon={MapPin} title={lang === "hi" ? "मेरा खेत" : "My farm"}>
            <p className="-mt-2 mb-5 text-sm text-ink-2">
              {lang === "hi" ? "जितना बताएंगे, सलाह, मंडी भाव और योजनाएं उतनी सटीक होंगी।" : "The more you tell us, the better your advice, mandi prices and schemes."}
            </p>
            <FarmProfileForm />
          </SectionCard>
        </StaggerItem>

        <StaggerItem>
          <SectionCard icon={Globe2} title={t("set.language")}>
            <div className="grid grid-cols-2 gap-3">
              {LANGS.map((l) => (
                <button
                  key={l}
                  onClick={() => setLang(l)}
                  className={cn(
                    "relative rounded-2xl border-[1.5px] p-4 text-left transition-colors",
                    lang === l ? "border-leaf bg-leaf-50" : "border-line hover:border-line-2 hover:bg-paper-2",
                  )}
                >
                  <span className="block font-display text-2xl font-semibold text-ink">{LANG_NAMES[l].native}</span>
                  <span className="text-xs font-semibold text-ink-3">{LANG_NAMES[l].en}</span>
                  {lang === l && (
                    <motion.span layoutId="lang-check" className="absolute top-3 right-3 flex size-6 items-center justify-center rounded-full bg-leaf text-paper">
                      <Check className="size-3.5" strokeWidth={3} />
                    </motion.span>
                  )}
                </button>
              ))}
            </div>
          </SectionCard>
        </StaggerItem>

      </Stagger>
    </div>
  );
}
