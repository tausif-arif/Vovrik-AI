"use client";

import { Navbar } from "../../components/Navbar";
import { HeroSection } from "../../components/HeroSection";
import { ShowcaseSection } from "../../components/ShowcaseSection";
import { ProductStage } from "../../components/ProductStage";
import { BentoGrid } from "../../components/BentoGrid";
import { CtaBanner } from "../../components/CtaBanner";
import { Footer } from "../../components/Footer";

export function LandingScreen() {
  return (
    <div className="min-h-screen bg-canvas-soft text-ink flex flex-col font-sans">
      <Navbar />
      <main className="flex-1">
        <HeroSection />
        <ShowcaseSection />
        <ProductStage />
        <BentoGrid />
        <CtaBanner />
      </main>
      <Footer />
    </div>
  );
}
