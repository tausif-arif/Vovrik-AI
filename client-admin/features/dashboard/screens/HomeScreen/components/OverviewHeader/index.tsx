"use client";

import { Sparkles } from "lucide-react";

interface OverviewHeaderProps {
  onTestAgent: () => void;
}

export function OverviewHeader({ onTestAgent }: OverviewHeaderProps) {
  return (
    <div className="border-b border-hairline bg-canvas px-6 py-6 md:px-8">
      <div className="max-w-5xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">Overview</h1>
          <p className="mt-1 text-xs md:text-sm text-body">
            Monitor your agent's live conversations, resolution metrics, and visitor insights.
          </p>
        </div>

        <button
          onClick={onTestAgent}
          className="inline-flex items-center justify-center gap-2 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary shadow-level-2 hover:bg-primary-hover active:scale-[0.99] transition-all cursor-pointer self-start sm:self-auto"
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>Test in Playground</span>
        </button>
      </div>
    </div>
  );
}

export default OverviewHeader;
