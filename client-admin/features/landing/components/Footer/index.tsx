"use client";

import Link from "next/link";
import { VovrikLogo } from "../../../../shared/components/VovrikLogo";

export function Footer() {
  return (
    <footer className="border-t border-hairline bg-canvas py-10">
      <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <VovrikLogo size={22} />
          <span className="text-base font-black tracking-tight font-sans">
            <span className="text-primary">V</span>
            <span className="text-ink">ovrik AI</span>
          </span>
          <span className="text-xs text-mute ml-2">
            © {new Date().getFullYear()} Customer Assistant Platform
          </span>
        </div>

        <div className="flex items-center gap-6 text-xs text-body font-medium">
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
            Demo
          </Link>
          <Link href="/login" className="hover:text-ink transition-colors">
            Log In
          </Link>
        </div>
      </div>
    </footer>
  );
}
