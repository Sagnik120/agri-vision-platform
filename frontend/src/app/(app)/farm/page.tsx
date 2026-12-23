import type { Metadata } from "next";

import { FarmHubView } from "@/features/farm-cycle/farm-hub-view";

export const metadata: Metadata = { title: "My farm" };

export default function Page() {
  return <FarmHubView />;
}
