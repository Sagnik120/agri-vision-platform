import type { Metadata } from "next";

import { FarmActivityView } from "@/features/admin/farm-activity-view";

export const metadata: Metadata = { title: "Farm activity · Admin" };

export default function Page() {
  return <FarmActivityView />;
}
