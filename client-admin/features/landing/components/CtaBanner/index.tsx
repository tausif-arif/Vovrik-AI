"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function CtaBanner() {
  return (
    <section className="py-24 max-w-7xl mx-auto px-6">
      <div className="rounded-3xl bg-ink p-10 sm:p-16 text-left text-white">
        <span className="text-xs font-mono font-bold uppercase tracking-widest text-primary block mb-4">
          Start Now
        </span>

        <h2 className="text-4xl sm:text-6xl font-black tracking-tight uppercase leading-[0.95] max-w-3xl">
          Ready to turn visitors into <span className="text-primary">customers</span>?
        </h2>

        <p className="mt-6 text-base sm:text-lg text-gray-300 max-w-2xl leading-relaxed">
          Deploy your universal conversational agent today. Upload your knowledge base,
          connect your catalog, and start converting visitors into inquiries and sales.
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-4">
          <Link
            href="/signup"
            className="flex items-center gap-2 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-white text-sm font-semibold px-7 py-3.5 transition-colors cursor-pointer"
          >
            <span>Deploy Agent Free</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/login"
            className="flex items-center gap-2 rounded-md bg-white/10 hover:bg-white/15 text-white text-sm font-semibold px-6 py-3.5 transition-colors cursor-pointer"
          >
            <span>Sign In to Workspace</span>
          </Link>
        </div>
      </div>
    </section>
  );
}
