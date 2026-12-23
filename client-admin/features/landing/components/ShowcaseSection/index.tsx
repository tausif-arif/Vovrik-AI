"use client";

import { CheckCircle2, Link2, Palette, Users } from "lucide-react";

const CLIENT_BENEFITS = [
  {
    icon: Palette,
    title: "Matched to Your Brand",
    body: "Automatically picks up your website colors and greeting so the assistant feels native to your brand.",
  },
  {
    icon: Link2,
    title: "Real Links, Photos & Pricing",
    body: "Shows your actual products, services, guides, and booking pages inside every helpful reply.",
  },
  {
    icon: CheckCircle2,
    title: "Never Makes Things Up",
    body: "Answers strictly from your approved catalog and pages — and alerts you whenever something needs adding.",
  },
  {
    icon: Users,
    title: "Built for Every Client & Team",
    body: "Keep separate workspaces for every business or brand, complete with conversation logs and WhatsApp handoff.",
  },
];

export function ShowcaseSection() {
  return (
    <section id="showcase" className="py-20 bg-canvas border-y border-hairline">
      <div className="max-w-7xl mx-auto px-6">
        <div className="max-w-2xl mb-10">
          <span className="text-[11px] font-mono font-bold uppercase tracking-widest text-primary block mb-2.5">
            Designed For Your Website
          </span>
          <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-ink">
            An assistant that knows your business as well as your best rep.
          </h2>
          <p className="mt-3 text-sm sm:text-base text-body leading-relaxed">
            Whether you run a clinic, online store, hotel, or software tool, Vovrik blends right into your website and guides visitors to take action.
          </p>
        </div>

        <div className="rounded-2xl border border-hairline bg-canvas-soft p-3 sm:p-4 mb-10 overflow-hidden">
          <img
            src="/images/vovrik-showcase.png"
            alt="Vovrik AI live storefront chat assistant showing product cards and quick replies"
            className="w-full h-auto rounded-xl block"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {CLIENT_BENEFITS.map((item) => (
            <div key={item.title} className="rounded-xl border border-hairline bg-canvas-soft/50 p-5">
              <item.icon className="h-4 w-4 text-primary mb-3" />
              <h3 className="text-sm font-semibold text-ink mb-1.5">{item.title}</h3>
              <p className="text-xs text-body leading-relaxed">{item.body}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
