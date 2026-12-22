import type { Metadata } from "next";
import { PreviewScreen } from "../../../features/dashboard/screens/PreviewScreen";

export const metadata: Metadata = { title: "Preview Agent — Vovrik AI" };

export default function Page() {
  return <PreviewScreen />;
}
