import type { Metadata } from "next";

import { GrowView } from "@/features/farm-cycle/grow-view";

export const metadata: Metadata = { title: "Grow" };

export default function Page() {
  return <GrowView />;
}
