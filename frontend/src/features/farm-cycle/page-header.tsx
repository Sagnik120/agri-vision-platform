"use client";

import type { LucideIcon } from "lucide-react";

export function PageHeader({ icon: Icon, title, subtitle, action }: { icon: LucideIcon; title: string; subtitle: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <p className="flex items-center gap-2 text-xs font-bold tracking-wide text-leaf uppercase"><Icon className="size-4" /> {title}</p>
        <h1 className="mt-1 font-display text-3xl font-medium sm:text-4xl">{title}</h1>
        <p className="mt-2 leading-relaxed text-ink-2">{subtitle}</p>
      </div>
      {action}
    </div>
  );
}

export const inr = (v: number | null | undefined) =>
  v == null ? "—" : `₹${Math.round(v).toLocaleString("en-IN")}`;
