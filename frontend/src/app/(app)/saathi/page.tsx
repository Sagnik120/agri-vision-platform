import type { Metadata } from "next";

import { SaathiView } from "@/features/saathi/saathi-view";

export const metadata: Metadata = { title: "Kisan Saathi" };

export default function Page() {
  return <SaathiView />;
}
