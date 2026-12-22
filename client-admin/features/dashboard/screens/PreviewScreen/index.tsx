"use client";

import { Loader2 } from "lucide-react";
import { usePlayground } from "../../components/Playground/hooks/usePlayground";

export function PreviewScreen() {
  const { apiKey, loading, error } = usePlayground(true);

  return (
    <div className="min-h-full bg-canvas-soft p-6 md:p-10 relative">
      <div className="max-w-3xl">
        <h1 className="text-xl font-bold text-ink">Widget Preview</h1>
        <p className="mt-1 text-sm text-body">
          Test your live widget in the bottom-right corner just as visitors see it on your website.
        </p>
      </div>

      {loading ? (
        <div className="fixed bottom-6 right-6 flex items-center gap-2 rounded-full bg-canvas px-4 py-2.5 text-xs font-medium text-ink border border-hairline shadow-lg">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
          <span>Loading widget…</span>
        </div>
      ) : error ? (
        <div className="fixed bottom-6 right-6 rounded-xl bg-error-soft px-4 py-3 text-xs text-error-deep border border-error">
          {error}
        </div>
      ) : apiKey ? (
        <smart-agent-widget key={apiKey} data-tenant={apiKey} data-api="" data-open="true" />
      ) : null}
    </div>
  );
}
