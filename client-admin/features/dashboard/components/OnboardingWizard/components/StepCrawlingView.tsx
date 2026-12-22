"use client";

import { Globe, Loader2 } from "lucide-react";

interface StepCrawlingViewProps {
  sourceLabel: string;
}

const STAGES = [
  "Fetching website pages and sitemap links",
  "Extracting products, services, and brand theme",
  "Preparing assistant profile and quick replies",
];

export function StepCrawlingView({ sourceLabel }: StepCrawlingViewProps) {
  return (
    <div className="w-full max-w-md mx-auto py-14">
      <div className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-md border border-hairline bg-canvas-soft flex items-center justify-center shrink-0">
            <Loader2 className="w-4 h-4 text-primary animate-spin" />
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-ink">Analyzing source content</h2>
            <p className="text-xs text-mute truncate flex items-center gap-1 mt-0.5">
              <Globe className="w-3 h-3 shrink-0" />
              <span className="truncate">{sourceLabel}</span>
            </p>
          </div>
        </div>

        <ul className="space-y-2.5 border-t border-hairline pt-4">
          {STAGES.map((stage) => (
            <li key={stage} className="flex items-center gap-2.5 text-xs text-body">
              <span className="w-1.5 h-1.5 rounded-full bg-primary/80 shrink-0" />
              <span>{stage}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
