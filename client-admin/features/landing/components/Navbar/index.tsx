"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { VovrikLogo } from "../../../../shared/components/VovrikLogo";

export function Navbar() {
  return (
    <header className="w-full bg-canvas/95 backdrop-blur-xs border-b border-hairline sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5 select-none">
          <VovrikLogo size={28} />
          <span className="text-xl font-black tracking-tight font-sans">
            <span className="text-primary">V</span>
            <span className="text-ink">ovrik</span>
          </span>
        </Link>

        <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-8 text-xs font-semibold text-body">
          <a href="#showcase" className="hover:text-ink transition-colors">
            Product
          </a>
          <a href="#how-it-works" className="hover:text-ink transition-colors">
            How It Works
          </a>
          <a href="#setup" className="hover:text-ink transition-colors">
            Setup
          </a>
          <Link href="/preview" className="hover:text-ink transition-colors">
            Live Demo
          </Link>
        </nav>

        <div className="flex items-center gap-3">
          <Link href="/login" className="text-xs font-semibold text-body hover:text-ink px-3 py-2 transition-colors">
            Log in
          </Link>
          <Link
            href="/signup"
            className="flex items-center gap-1.5 rounded-md bg-primary hover:bg-primary-hover text-white text-xs font-semibold px-4 py-2 transition-colors cursor-pointer"
          >
            <span>Get Started</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </header>
  );
}
