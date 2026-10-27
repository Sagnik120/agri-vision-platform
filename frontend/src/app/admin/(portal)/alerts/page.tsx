import type { Metadata } from "next";

import { AlertsAdminView } from "@/features/admin/alerts-admin";

export const metadata: Metadata = { title: "Alerts · Admin" };

export default function AdminAlertsPage() {
  return <AlertsAdminView />;
}
