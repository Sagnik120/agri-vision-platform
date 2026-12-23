import type { Metadata } from "next";

import { SellView } from "@/features/farm-cycle/sell-view";

export const metadata: Metadata = { title: "Sell" };

export default function Page() {
  return <SellView />;
}
