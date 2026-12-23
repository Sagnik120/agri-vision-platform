import type { Metadata } from "next";

import { LivestockView } from "@/features/farm-cycle/livestock-view";

export const metadata: Metadata = { title: "Livestock" };

export default function Page() {
  return <LivestockView />;
}
