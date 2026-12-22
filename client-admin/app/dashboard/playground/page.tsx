import type { Metadata } from "next";
import { PreviewScreen } from "../../../features/dashboard/screens/PreviewScreen";

export const metadata: Metadata = { title: "Live Playground — Vovrik AI" };

export default function Page() {
  return <PreviewScreen />;
}
