"use client";

import { Globe, SlidersHorizontal, MessageSquare } from "lucide-react";

const STEPS = [
  {
    num: "01",
    title: "Add your website or brochure",
    description:
      "Paste your website link or upload a catalog PDF. Vovrik reads your pages, products, services, and brand colors automatically.",
    icon: Globe,
  },
  {
    num: "02",
    title: "Review & test your assistant",
    description:
      "Edit any product card, price, link, or FAQ from your dashboard and try out conversations before going live.",
    icon: SlidersHorizontal,
  },
  {
    num: "03",
    title: "Go live on your website & WhatsApp",
    description:
      "Add one short snippet to your website. Visitors get instant, accurate answers 24/7 and warm inquiries go straight to your team.",
    icon: MessageSquare,
  },
];

export function ProductStage() {
  return (
    <section id="how-it-works" className="py-20 max-w-7xl mx-auto px-6">
      <div className="max-w-2xl mb-12">
        <span className="text-[11px] font-mono font-bold uppercase tracking-widest text-primary block mb-2.5">
          How It Works
        </span>
        <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-ink">
          Ready for your customers in three simple steps.
        </h2>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {STEPS.map((step) => (
          <div
            key={step.num}
            className="rounded-xl border border-hairline bg-canvas p-6 sm:p-7 flex flex-col justify-between gap-5 hover:border-hairline-strong transition-colors"
          >
            <div>
              <div className="flex items-center justify-between mb-6">
                <div className="h-10 w-10 rounded-lg bg-canvas-soft border border-hairline flex items-center justify-center">
                  <step.icon className="h-5 w-5 text-primary" />
                </div>
                <span className="text-xs font-mono font-semibold text-mute">{step.num}</span>
              </div>
              <h3 className="text-lg font-semibold tracking-tight text-ink mb-2">{step.title}</h3>
              <p className="text-sm text-body leading-relaxed">{step.description}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
