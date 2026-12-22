import type { Metadata } from "next";
import { LandingScreen } from "../features/landing/screens/LandingScreen";

const LANDING_TITLE = "Vovrik AI — The AI Agent Built to Turn Visitors into Customers";
const LANDING_DESCRIPTION =
  "Autonomous AI agent that grounds conversations in your docs, recommends catalog offerings in real-time, and converts visitors into pipeline.";

export const metadata: Metadata = {
  title: LANDING_TITLE,
  description: LANDING_DESCRIPTION,
  openGraph: {
    title: LANDING_TITLE,
    description: LANDING_DESCRIPTION,
    url: "/",
  },
};

export default function Home() {
  return <LandingScreen />;
}
