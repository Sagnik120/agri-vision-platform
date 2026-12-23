"use client";

import { ArrowRight, LayoutGrid } from "lucide-react";
import Link from "next/link";

import { Card } from "@/components/ui/card";
import { FARM_HUB } from "@/config/nav";
import { useI18n } from "@/providers/language-provider";

import { PageHeader } from "./page-header";

export function FarmHubView() {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader icon={LayoutGrid} title={t("farm.title")} subtitle={t("farm.subtitle")} />
      <div className="grid gap-3 sm:grid-cols-2">
        {FARM_HUB.map((item) => (
          <Link key={item.href} href={item.href} className="group">
            <Card className="flex items-center gap-4 p-5 transition-colors group-hover:border-leaf">
              <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-leaf-50 text-leaf"><item.icon className="size-6" /></span>
              <div className="min-w-0 flex-1">
                <p className="font-display text-lg font-medium">{t(item.label)}</p>
                <p className="line-clamp-2 text-sm text-ink-2">{t(item.body)}</p>
              </div>
              <ArrowRight className="size-5 text-ink-3 transition-transform group-hover:translate-x-1" />
            </Card>
          </Link>
        ))}
      </div>
    </div>
  );
}
