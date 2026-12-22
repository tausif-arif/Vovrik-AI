"use client";

import { Loader2, X } from "lucide-react";
import { usePlayground } from "./hooks/usePlayground";

interface PlaygroundProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function Playground({ isOpen, onClose }: PlaygroundProps) {
  const { apiKey, loading, error, hostRef } = usePlayground(isOpen, onClose);
  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-[1000] bg-black/30 backdrop-blur-[1px]"
      onClick={onClose}
    >
      <div
        ref={hostRef}
        className="fixed bottom-0 right-0 z-[1001]"
        onClick={(e) => e.stopPropagation()}
      >
        {loading ? (
          <div className="mb-6 mr-6 flex items-center gap-2 rounded-full bg-canvas px-4 py-2.5 text-xs font-medium text-ink shadow-xl border border-hairline">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
            <span>Loading widget…</span>
          </div>
        ) : error ? (
          <div className="mb-6 mr-6 flex items-center gap-3 rounded-xl bg-canvas px-4 py-3 text-xs text-error-deep shadow-xl border border-error">
            <span>{error}</span>
            <button onClick={onClose} className="text-mute hover:text-ink cursor-pointer" aria-label="Close">
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : apiKey ? (
          <smart-agent-widget key={apiKey} data-tenant={apiKey} data-api="" data-open="true" />
        ) : null}
      </div>
    </div>
  );
}
