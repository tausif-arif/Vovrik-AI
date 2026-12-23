"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function CtaBanner() {
  return (
    <section className="py-20 max-w-7xl mx-auto px-6">
      <div className="rounded-2xl bg-ink p-8 sm:p-14 text-white flex flex-col lg:flex-row lg:items-center lg:justify-between gap-8">
        <div className="max-w-2xl">
          <span className="text-[11px] font-mono font-bold uppercase tracking-widest text-primary block mb-3">
            Start Today
          </span>
          <h2 className="text-2xl sm:text-4xl font-bold tracking-tight leading-tight">
            Ready to put a smart assistant on your website?
          </h2>
          <p className="mt-3 text-sm text-white/75 leading-relaxed">
            Connect your business domain in under two minutes, preview your custom-branded chat widget, and start answering visitors 24/7.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <Link
            href="/signup"
            className="flex items-center gap-2 rounded-md bg-primary hover:bg-primary-hover text-white text-xs sm:text-sm font-semibold px-6 py-3 transition-colors cursor-pointer"
          >
            <span>Get Started Free</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/login"
            className="flex items-center gap-2 rounded-md bg-white/10 hover:bg-white/15 text-white text-xs sm:text-sm font-semibold px-5 py-3 transition-colors cursor-pointer"
          >
            <span>Sign In</span>
          </Link>
        </div>
      </div>
    </section>
  );
}
