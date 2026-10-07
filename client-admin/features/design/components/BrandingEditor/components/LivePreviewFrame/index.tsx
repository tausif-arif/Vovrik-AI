"use client";

import { Eye, ExternalLink } from "lucide-react";

interface LivePreviewFrameProps {
  businessName: string;
}

export function LivePreviewFrame({ businessName }: LivePreviewFrameProps) {
  return (
    <div className="flex flex-1 flex-col bg-canvas-soft relative items-center justify-center p-4 md:p-8 overflow-hidden">
      <div className="w-full max-w-4xl flex items-center justify-between mb-3 text-xs text-mute">
        <div className="flex items-center gap-1.5 font-medium text-ink">
          <Eye className="h-3.5 w-3.5 text-primary" />
          <span>Interactive Preview Frame</span>
        </div>
        <a
          href="/preview"
          target="_blank"
          rel="noopener noreferrer"
          className="flex items-center gap-1 hover:text-ink transition-colors font-medium"
        >
          <span>Full Website View</span>
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>

      {/* Browser Mockup */}
      <div className="relative w-full max-w-4xl h-[540px] md:h-[620px] rounded-lg bg-canvas shadow-level-4 overflow-hidden flex flex-col">
        {/* Browser Header */}
        <div className="h-10 bg-canvas-soft border-b border-hairline flex items-center px-4 gap-2 shrink-0">
          <div className="flex gap-1.5">
            <div className="w-2.5 h-2.5 rounded-full bg-hairline-strong/60" />
            <div className="w-2.5 h-2.5 rounded-full bg-hairline-strong/60" />
            <div className="w-2.5 h-2.5 rounded-full bg-hairline-strong/60" />
          </div>
          <div className="flex-1 max-w-sm mx-auto h-6 bg-canvas rounded-sm text-[10px] text-mute flex items-center justify-center font-mono shadow-level-1">
            https://yourwebsite.com
          </div>
        </div>

        {/* Website Simulation Body */}
        <div className="flex-1 bg-canvas-soft p-6 md:p-10 relative overflow-hidden flex flex-col items-center justify-center text-center">
          <div className="max-w-md space-y-3">
            <span className="rounded-full bg-canvas px-3 py-1 text-[11px] font-semibold text-body shadow-level-1">
              Your Company Website
            </span>
            <h2 className="text-2xl md:text-3xl font-bold tracking-tight text-ink">
              Accelerate Growth with {businessName || "AI Assistant"}
            </h2>
            <p className="text-xs md:text-sm text-body leading-relaxed">
              Your floating smart agent widget is mounted in the bottom right corner of this simulated browser window. Click it to interact.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default LivePreviewFrame;
