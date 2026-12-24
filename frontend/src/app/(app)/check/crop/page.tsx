import type { Metadata } from "next";

import { DiagnoseView } from "@/features/diagnosis/diagnose-view";

export const metadata: Metadata = { title: "Check a crop" };

export default function Page() {
  return <DiagnoseView initialDomain="crop" />;
}
