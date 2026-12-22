"use client";

import type { ReactNode } from "react";
import { MessageSquare, X } from "lucide-react";

interface SimulatorSiteShellProps {
  displayDomain: string;
  siteUrl?: string;
  isOpen: boolean;
  effectiveColor: string;
  onToggleOpen: () => void;
  children: ReactNode;
}

export function SimulatorSiteShell({
  displayDomain,
  siteUrl,
  isOpen,
  effectiveColor,
  onToggleOpen,
  children,
}: SimulatorSiteShellProps) {
  return (
    <div className="w-full h-[540px] rounded-xl border border-hairline bg-canvas overflow-hidden flex flex-col relative">
      <div className="h-8 border-b border-hairline bg-canvas-soft flex items-center px-3 text-[11px] font-mono text-mute truncate">
        {displayDomain}
      </div>
      <div className="flex-1 bg-canvas-soft-2 relative overflow-hidden">
        {siteUrl?.startsWith("http") ? (
          <iframe src={siteUrl} title="Site preview" className="w-full h-full border-0" sandbox="allow-scripts allow-same-origin" />
        ) : null}
        <div className="absolute bottom-4 right-4 flex flex-col items-end gap-2.5">
          {isOpen ? (
            <div className="w-[310px] h-[420px] rounded-xl border border-hairline bg-canvas shadow-lg overflow-hidden">
              {children}
            </div>
          ) : null}
          <button
            type="button"
            onClick={onToggleOpen}
            className="w-12 h-12 rounded-full text-white shadow-md flex items-center justify-center cursor-pointer"
            style={{ backgroundColor: effectiveColor }}
            aria-label="Toggle widget"
          >
            {isOpen ? <X className="w-5 h-5" /> : <MessageSquare className="w-5 h-5" />}
          </button>
        </div>
      </div>
    </div>
  );
}
