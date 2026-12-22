"use client";

import { ArrowRight, Check, Copy, MessageSquare } from "lucide-react";

interface StepDeployViewProps {
  businessName: string;
  apiKey: string;
  copiedSnippet: boolean;
  onCopySnippet: (snippet: string) => void;
  onGoPlayground: () => void;
  onGoDashboard: () => void;
}

export function StepDeployView({
  businessName,
  apiKey,
  copiedSnippet,
  onCopySnippet,
  onGoPlayground,
  onGoDashboard,
}: StepDeployViewProps) {
  const host = typeof window !== "undefined" ? window.location.origin : "https://your-widget-host";
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const snippet = `<script src="${host}/widget.js" data-tenant="${apiKey || "your_api_key"}" data-api="${apiUrl}" async></script>`;
  const formattedSnippet = `<script\n  src="${host}/widget.js"\n  data-tenant="${apiKey || "your_api_key"}"\n  data-api="${apiUrl}"\n  async\n></script>`;

  return (
    <div className="w-full max-w-lg mx-auto py-8 sm:py-12">
      <div className="rounded-xl border border-hairline bg-canvas p-6 sm:p-8 shadow-xs space-y-6">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-full bg-emerald-50 border border-emerald-200 flex items-center justify-center shrink-0">
            <Check className="w-4 h-4 text-emerald-600" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-ink tracking-tight">Agent active and indexed</h1>
            <p className="text-xs text-body mt-1 leading-relaxed">
              {businessName || "Your workspace"} knowledge base, catalog items, and live widget configuration are saved.
            </p>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-ink">Install on your website</span>
            <span className="text-[11px] font-mono text-mute">Before &lt;/body&gt;</span>
          </div>
          <div className="relative">
            <pre className="font-mono text-[11px] text-ink bg-canvas-soft p-3.5 rounded-md border border-hairline overflow-x-auto leading-relaxed">
              {formattedSnippet}
            </pre>
            <button
              type="button"
              onClick={() => onCopySnippet(snippet)}
              className="absolute top-2 right-2 px-2.5 py-1 rounded-sm bg-canvas hover:bg-canvas-soft-2 text-[11px] font-medium text-ink border border-hairline transition flex items-center gap-1 cursor-pointer"
            >
              {copiedSnippet ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
              <span>{copiedSnippet ? "Copied" : "Copy"}</span>
            </button>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2.5 pt-1">
          <button
            type="button"
            onClick={onGoPlayground}
            className="flex-1 h-10 px-4 rounded-md bg-primary hover:bg-primary-hover text-on-primary text-xs font-medium transition flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>Open Playground</span>
          </button>
          <button
            type="button"
            onClick={onGoDashboard}
            className="flex-1 h-10 px-4 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft text-ink text-xs font-medium transition flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <span>Go to Overview</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
