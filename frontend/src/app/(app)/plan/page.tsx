import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { PlanView } from "@/features/farm-cycle/plan-view";

export const metadata: Metadata = { title: "Plan a crop" };

export default async function Page({ searchParams }: { searchParams: Promise<{ tab?: string }> }) {
  if ((await searchParams).tab === "schemes") redirect("/schemes");
  return <PlanView />;
}
