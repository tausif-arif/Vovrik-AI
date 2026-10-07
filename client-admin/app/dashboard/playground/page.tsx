import type { Metadata } from "next";
import { PreviewScreen } from "../../../features/dashboard/screens/PreviewScreen";

export const metadata: Metadata = { title: "Live Playground — Aqvyn" };

export default function Page() {
  return <PreviewScreen />;
}
