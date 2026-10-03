"use client";

import { useEffect, useState, useRef } from "react";
import { fetchApi } from "../../../../lib/api";

declare global {
  namespace JSX {
    interface IntrinsicElements {
      "smart-agent-widget": React.DetailedHTMLProps<React.HTMLAttributes<HTMLElement> & {
        "data-tenant"?: string;
        "data-api"?: string;
        "data-inline"?: string;
      }, HTMLElement>;
    }
  }
}

interface PlaygroundProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function Playground({ isOpen, onClose }: PlaygroundProps) {
  const [apiKey, setApiKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const widgetContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let mounted = true;
    async function loadKey() {
      try {
        const keys = await fetchApi("/admin/api-keys");
        let fullKey = localStorage.getItem("sa_playground_key");

        if (fullKey) {
          const prefix = fullKey.split("_")[2];
          const isActive = keys.some((k: any) => k.prefix === prefix && k.is_active);
          if (!isActive) fullKey = null;
        }

        if (!fullKey) {
          const newKey = await fetchApi("/admin/api-keys", {
            method: "POST",
            body: JSON.stringify({ label: "Playground Key", key_type: "widget_public" })
          });
          fullKey = newKey.key;
          localStorage.setItem("sa_playground_key", fullKey!);
        }
        
        if (mounted) setApiKey(fullKey);
      } catch (e: any) {
        if (mounted) setError(e.message || "Failed to load widget key");
      }
    }
    
    if (isOpen && !apiKey) {
      loadKey();
    }
    
    return () => { mounted = false; };
  }, [isOpen, apiKey]);

  useEffect(() => {
    // Inject the widget script if it's not already there
    if (isOpen && apiKey && !document.querySelector('script[src="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = "/widget.js";
      script.async = true;
      document.body.appendChild(script);
    }
  }, [isOpen, apiKey]);

  // When playground closes, we could theoretically destroy the widget, but the web component
  // encapsulate its state. The easiest way is to just hide it or completely remove it.
  if (!isOpen) return null;

  return (
    <>
      {/* Semi-transparent overlay to indicate playground mode in admin */}
      <div className="fixed inset-0 bg-ink/10 backdrop-blur-[1px] z-[9999]" onClick={onClose} />
      
      {/* Help text */}
      <div className="fixed top-4 left-1/2 -translate-x-1/2 bg-ink text-white px-xl py-sm rounded-full shadow-2xl z-[10000] flex items-center gap-md">
        <span className="font-semibold text-sm">Playground Mode</span>
        <span className="text-sm opacity-80 border-l border-white/20 pl-md">Click anywhere outside the widget to close</span>
      </div>

      {error ? (
        <div className="fixed bottom-lg right-lg bg-error text-white p-lg rounded-lg shadow-xl z-[10000]">
          {error}
        </div>
      ) : apiKey ? (
        <div ref={widgetContainerRef}>
          {/* @ts-ignore */}
               <smart-agent-widget 
            data-tenant={apiKey}
            data-api=""
          />
        </div>
      ) : null}
    </>
  );
}
