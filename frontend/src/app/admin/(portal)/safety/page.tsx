import type { Metadata } from "next";

import { SafetyView } from "@/features/admin/ai-views";

export const metadata: Metadata = { title: "Safety · Admin" };

export default function Page() {
  return <SafetyView />;
}
