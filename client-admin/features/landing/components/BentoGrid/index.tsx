"use client";

import Link from "next/link";
import { ArrowRight, Check, Copy, MessageCircle, ShieldCheck } from "lucide-react";
import { useEmbedCopy } from "../../hooks/useEmbedCopy";

export function BentoGrid() {
  const { copied, copyScript } = useEmbedCopy();

  return (
    <section id="setup" className="py-20 max-w-7xl mx-auto px-6">
      <div className="max-w-2xl mb-12">
        <span className="text-[11px] font-mono font-bold uppercase tracking-widest text-primary block mb-2.5">
          Simple Setup
        </span>
        <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-ink">
          Works seamlessly with your existing website.
        </h2>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-[#111215] text-white p-7 sm:p-8 rounded-xl border border-ink flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-6">
              <span className="text-xs font-mono font-semibold text-primary">1-MINUTE INSTALL</span>
              <button
                type="button"
                onClick={copyScript}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-white/10 hover:bg-white/15 text-xs text-white font-medium transition-colors cursor-pointer"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
            </div>
            <h3 className="text-xl font-semibold tracking-tight text-white">
              Add Vovrik to any site with one line
            </h3>
            <p className="mt-2 text-sm text-white/70 leading-relaxed max-w-xl">
              Works on WordPress, Shopify, Webflow, Wix, or custom websites without slowing down your pages or breaking your design.
            </p>
          </div>

          <pre className="mt-7 p-4 rounded-lg bg-black/60 border border-white/10 font-mono text-xs text-gray-200 overflow-x-auto leading-relaxed">
{`<script
  src="https://vovrik.com/widget.js"
  data-tenant="YOUR_SITE_KEY"
  async
></script>`}
          </pre>
        </div>

        <div className="lg:col-span-5 flex flex-col gap-6">
          <div className="flex-1 bg-canvas p-6 rounded-xl border border-hairline flex flex-col justify-between">
            <div>
              <ShieldCheck className="h-5 w-5 text-primary mb-3" />
              <h3 className="text-base font-semibold text-ink">Only Verified Information</h3>
              <p className="mt-1.5 text-xs text-body leading-relaxed">
                Your assistant never makes up prices, availability, or fake promises. If a customer asks something missing, you see it right away and can teach it in one click.
              </p>
            </div>
          </div>

          <div className="flex-1 bg-canvas p-6 rounded-xl border border-hairline flex flex-col justify-between">
            <div>
              <MessageCircle className="h-5 w-5 text-primary mb-3" />
              <h3 className="text-base font-semibold text-ink">Product Cards + WhatsApp Handoff</h3>
              <p className="mt-1.5 text-xs text-body leading-relaxed">
                Share photos, prices, and direct links right inside chat, and let serious buyers connect with your team on WhatsApp in one tap.
              </p>
            </div>
            <Link
              href="/preview"
              className="mt-4 pt-3 border-t border-hairline inline-flex items-center gap-1 text-xs font-semibold text-ink hover:text-primary transition-colors"
            >
              <span>Try Interactive Demo</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
