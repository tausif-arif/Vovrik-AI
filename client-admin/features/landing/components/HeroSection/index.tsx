"use client";

import Link from "next/link";
import { ArrowRight, ChevronRight, Play } from "lucide-react";
import { VovrikLogo } from "../../../../shared/components/VovrikLogo";
import { useHeroDemo } from "../../hooks/useHeroDemo";

const TRUST_PILLS = [
  "24/7 Website & WhatsApp",
  "Matches Your Brand Colors",
  "Verified Prices & Links Only",
];

export function HeroSection() {
  const { examples, activeIndex, activeExample, step, selectExample } = useHeroDemo();

  return (
    <section className="pt-12 pb-16 sm:pt-20 sm:pb-24 max-w-7xl mx-auto px-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
        <div className="lg:col-span-6 space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-canvas border border-hairline text-xs font-medium text-body">
            <span className="w-2 h-2 rounded-full bg-primary" />
            <span>AI Assistant for Businesses</span>
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-[54px] font-bold tracking-tight leading-[1.08] text-ink">
            Turn website visitors into{" "}
            <span className="text-primary">customers.</span>
          </h1>

          <p className="text-base sm:text-lg text-body max-w-xl leading-relaxed">
            Vovrik learns your website, products, and prices in minutes — answering visitor questions 24/7, sharing exact offering cards, and sending interested customers straight to your team.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 rounded-md bg-primary hover:bg-primary-hover text-white text-sm font-semibold px-6 py-3 transition-colors cursor-pointer"
            >
              <span>Get Started Free</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/preview"
              className="inline-flex items-center gap-2 rounded-md bg-canvas hover:bg-canvas-soft-2 border border-hairline text-ink text-sm font-semibold px-5 py-3 transition-colors cursor-pointer"
            >
              <Play className="h-3.5 w-3.5 text-primary" />
              <span>Try Live Demo</span>
            </Link>
          </div>

          <div className="pt-4 border-t border-hairline flex flex-wrap gap-2">
            {TRUST_PILLS.map((item) => (
              <span
                key={item}
                className="text-xs px-2.5 py-1 rounded-md bg-canvas border border-hairline text-body font-medium"
              >
                {item}
              </span>
            ))}
          </div>
        </div>

        <div className="lg:col-span-6 space-y-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {examples.map((ex, idx) => (
              <button
                key={ex.id}
                type="button"
                onClick={() => selectExample(idx)}
                className={`px-3 py-1 rounded-full text-xs font-medium border transition cursor-pointer ${
                  idx === activeIndex
                    ? "bg-ink text-white border-ink"
                    : "bg-canvas text-body border-hairline hover:text-ink"
                }`}
              >
                {ex.label}
              </button>
            ))}
          </div>

          <div className="w-full max-w-[420px] lg:max-w-none rounded-2xl border border-hairline bg-canvas shadow-sm overflow-hidden flex flex-col">
            <div className="px-5 py-3.5 bg-canvas border-b border-hairline flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-full bg-canvas-soft border border-hairline flex items-center justify-center">
                  <VovrikLogo size={20} />
                </div>
                <div>
                  <div className="text-sm font-semibold text-ink leading-tight">Vovrik Assistant</div>
                  <div className="text-[11px] text-mute flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                    <span>Replies instantly</span>
                  </div>
                </div>
              </div>
              <span className="text-[11px] font-medium text-mute bg-canvas-soft px-2 py-0.5 rounded-sm border border-hairline">
                {activeExample.label}
              </span>
            </div>

            <div className="p-5 min-h-[340px] flex flex-col justify-end gap-4 bg-gradient-to-b from-[#eff6ff]/70 via-[#f8fafc] to-white">
              <div className="flex justify-end">
                <div className="bg-ink text-white text-xs sm:text-sm px-4 py-2.5 rounded-2xl rounded-tr-xs max-w-[85%] font-medium">
                  {activeExample.visitor}
                </div>
              </div>

              {step === 1 ? (
                <div className="flex items-center gap-1.5 bg-white border border-hairline rounded-2xl rounded-tl-xs px-4 py-3 w-fit">
                  <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce" />
                  <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce delay-75" />
                  <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce delay-150" />
                </div>
              ) : null}

              {step >= 2 ? (
                <div className="space-y-2.5 max-w-[90%]">
                  <div className="bg-white border border-hairline text-ink text-xs sm:text-sm px-4 py-3 rounded-2xl rounded-tl-xs leading-relaxed">
                    {activeExample.agent}
                  </div>
                  {step >= 3 ? (
                    <div className="bg-white border border-hairline rounded-xl p-3.5 flex items-center justify-between gap-3 shadow-2xs">
                      <div className="min-w-0">
                        <div className="text-xs sm:text-sm font-semibold text-ink truncate">
                          {activeExample.cardTitle}
                        </div>
                        <div className="text-[11px] text-mute truncate mt-0.5">
                          {activeExample.cardSubtitle}
                        </div>
                      </div>
                      <span className="shrink-0 inline-flex items-center gap-0.5 text-xs font-semibold text-primary">
                        <span>{activeExample.cardAction}</span>
                        <ChevronRight className="h-3.5 w-3.5" />
                      </span>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
