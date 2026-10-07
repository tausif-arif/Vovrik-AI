"use client";

import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-hairline bg-white py-12">
      <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-6">
        <div className="flex items-center gap-2">
          <span className="text-xl font-black tracking-tight font-sans">
            <span className="text-primary">A</span>
            <span className="text-ink">qvyn</span>
          </span>
          <span className="text-xs text-mute ml-3">
            © {new Date().getFullYear()} Aqvyn. Universal Conversational Agent.
          </span>
        </div>

        <div className="flex items-center gap-6 text-xs text-body font-medium">
          <a href="#capabilities" className="hover:text-ink transition-colors">
            Capabilities
          </a>
          <a href="#architecture" className="hover:text-ink transition-colors">
            Architecture
          </a>
          <a href="#embed" className="hover:text-ink transition-colors">
            Integration
          </a>
          <Link href="/login" className="hover:text-ink transition-colors">
            Sign In
          </Link>
          <Link href="/signup" className="hover:text-ink transition-colors">
            Deploy
          </Link>
        </div>
      </div>
    </footer>
  );
}
