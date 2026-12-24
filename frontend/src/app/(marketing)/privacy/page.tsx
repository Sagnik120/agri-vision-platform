import type { Metadata } from "next";

import { LegalPage } from "@/features/landing/legal";

export const metadata: Metadata = { title: "Privacy policy" };

export default function Page() {
  return <LegalPage doc="privacy" />;
}
