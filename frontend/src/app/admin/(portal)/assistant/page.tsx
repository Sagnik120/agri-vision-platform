import type { Metadata } from "next";

import { AssistantView } from "@/features/admin/ai-views";

export const metadata: Metadata = { title: "Assistant · Admin" };

export default function Page() {
  return <AssistantView />;
}
