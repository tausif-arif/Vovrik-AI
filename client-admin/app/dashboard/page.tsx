import type { Metadata } from "next";

import { DashboardScreen } from "../../features/dashboard/screens/DashboardScreen";

export const metadata: Metadata = { title: "Dashboard — Smart Agent" };

export default function Page() {
  return <DashboardScreen />;
}
