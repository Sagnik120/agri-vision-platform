import type { Metadata } from "next";

import { SchemesView } from "@/features/farm-cycle/plan-view";

export const metadata: Metadata = { title: "Government schemes" };

export default function Page() {
  return <SchemesView />;
}
