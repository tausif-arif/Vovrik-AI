"use client";

import { useState } from "react";
import { Copy, Check, ArrowRight } from "lucide-react";
import Link from "next/link";

export function BentoGrid() {
  const [copied, setCopied] = useState(false);

  const copyScript = () => {
    navigator.clipboard.writeText(
      '<script src="https://vovrik.com/widget.js" data-tenant="your_key" async></script>'
    );
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <section id="architecture" className="py-20 max-w-7xl mx-auto px-6">
      <div className="mb-12">
        <span className="text-xs font-mono font-bold uppercase tracking-widest text-primary block mb-2">
          Deployment & Integration
        </span>
        <h2 className="text-3xl sm:text-5xl font-black tracking-tight text-ink uppercase">
          Zero friction. Instant deployment.
        </h2>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Card 1: 1-Line Embed Terminal */}
        <div id="embed" className="bg-[#0c0d0e] text-white p-8 sm:p-10 rounded-2xl flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-6">
              <span className="text-xs font-mono font-bold text-primary">01 // CODE SNIPPET</span>
              <button
                onClick={copyScript}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-white/10 hover:bg-white/15 text-xs text-white font-medium transition-colors cursor-pointer"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                <span>{copied ? "Copied" : "Copy Code"}</span>
              </button>
            </div>
            <h3 className="text-2xl font-black tracking-tight text-white uppercase">
              1-Line Embed Script
            </h3>
            <p className="mt-3 text-sm text-gray-400 leading-relaxed">
              Add Vovrik AI to any website or app. Compatible with WordPress, Shopify, Next.js, Webflow, or custom stacks.
            </p>
          </div>

          <div className="mt-8 p-4 rounded-xl bg-black/80 font-mono text-xs text-gray-300 break-all leading-relaxed">
            &lt;script src=&quot;https://vovrik.com/widget.js&quot; data-tenant=&quot;your_key&quot; async&gt;&lt;/script&gt;
          </div>
        </div>

        {/* Card 2: Any Business Vertical */}
        <div className="bg-canvas-soft p-8 sm:p-10 rounded-2xl flex flex-col justify-between">
          <div>
            <span className="text-xs font-mono font-bold text-primary block mb-6">
              02 // UNIVERSAL ENGINE
            </span>
            <h3 className="text-2xl font-black tracking-tight text-ink uppercase">
              Works with any business
            </h3>
            <p className="mt-3 text-sm text-body leading-relaxed">
              Upload your documents, link your website, or import your catalog. Vovrik adapts to your terminology, offerings, and conversion goals.
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-hairline flex items-center justify-between">
            <span className="text-xs font-mono text-mute uppercase">Self-hosted or hosted chat</span>
            <Link
              href="/signup"
              className="inline-flex items-center gap-1 text-xs font-bold text-ink hover:text-primary transition-colors cursor-pointer"
            >
              <span>Get Started</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
