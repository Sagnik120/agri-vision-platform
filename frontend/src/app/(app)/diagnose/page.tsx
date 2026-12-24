import type { Metadata } from "next";

import { DiagnoseView } from "@/features/diagnosis/diagnose-view";

export const metadata: Metadata = { title: "Health check" };

export default async function DiagnosePage({ searchParams }: { searchParams: Promise<{ type?: string }> }) {
  const { type } = await searchParams;
  const domain = type === "crop" || type === "livestock" ? type : undefined;
  return <DiagnoseView key={domain ?? "auto"} initialDomain={domain} />;
}
