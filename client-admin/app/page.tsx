import type { Metadata } from "next";
import { LandingScreen } from "../features/landing/screens/LandingScreen";

export const metadata: Metadata = {
  title: "Vovrik AI — The AI Agent Built to Turn Visitors into Customers",
  description: "Autonomous AI agent that grounds conversations in your docs, recommends catalog offerings in real-time, and converts visitors into pipeline.",
};

export default function Home() {
  return <LandingScreen />;
}
