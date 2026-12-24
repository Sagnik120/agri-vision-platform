import type { Metadata } from "next";

import { AiMetricsView } from "@/features/admin/ai-views";

export const metadata: Metadata = { title: "AI metrics · Admin" };

export default function Page() {
  return <AiMetricsView />;
}
