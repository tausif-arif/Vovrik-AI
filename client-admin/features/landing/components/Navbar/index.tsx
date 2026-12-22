"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { VovrikLogo } from "../../../../shared/components/VovrikLogo";

export function Navbar() {
  return (
    <header className="w-full bg-white border-b border-hairline sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2 select-none">
          <VovrikLogo size={28} />
          <span className="text-2xl font-black tracking-tight font-sans">
            <span className="text-primary">V</span>
            <span className="text-ink">ovrik</span>
          </span>
        </Link>

        <nav className="hidden md:flex items-center gap-8 text-xs font-semibold text-body uppercase tracking-wider">
          <a href="#capabilities" className="hover:text-ink transition-colors">
            Capabilities
          </a>
          <a href="#architecture" className="hover:text-ink transition-colors">
            Architecture
          </a>
          <a href="#embed" className="hover:text-ink transition-colors">
            Integration
          </a>
        </nav>

        <div className="flex items-center gap-3">
          <Link
            href="/login"
            className="text-xs font-semibold text-body hover:text-ink px-3 py-2 transition-colors"
          >
            Log in
          </Link>
          <Link
            href="/signup"
            className="flex items-center gap-1.5 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-white text-xs font-semibold px-4 py-2 transition-colors cursor-pointer"
          >
            <span>Deploy Agent</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </header>
  );
}
