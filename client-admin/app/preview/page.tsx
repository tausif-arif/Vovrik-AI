"use client";

import { useEffect, useState } from "react";
import { fetchApi } from "../../lib/api";
import { useSession } from "../../features/auth/hooks/useSession";
import Link from "next/link";

declare global {
  namespace JSX {
    interface IntrinsicElements {
      "smart-agent-widget": React.DetailedHTMLProps<React.HTMLAttributes<HTMLElement> & {
        "data-tenant"?: string;
        "data-api"?: string;
      }, HTMLElement>;
    }
  }
}

export default function PreviewPage() {
  const { token } = useSession();
  const [apiKey, setApiKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [debugMsg, setDebugMsg] = useState("Waiting for session...");

  useEffect(() => {
    let mounted = true;

    async function loadKey() {
      let currentToken = token;
      if (!currentToken && typeof window !== "undefined") {
        try {
          const stored = localStorage.getItem("session");
          if (stored) {
            const parsed = JSON.parse(stored);
            if (parsed.state && parsed.state.token) {
              currentToken = parsed.state.token;
              useSession.setState({ user: parsed.state.user, token: currentToken });
            }
          }
        } catch (e) {}
      }

      if (!currentToken) {
        if (mounted) setDebugMsg("No session found. Please log in from the dashboard.");
        return;
      }
      
      if (mounted) setDebugMsg("Fetching API key...");
      if (mounted) setDebugMsg("Fetching API key...");
      try {
        const keys = await fetchApi("/admin/api-keys");
        let fullKey = localStorage.getItem("sa_playground_key");

        if (fullKey) {
          const prefix = fullKey.split("_")[2];
          const isActive = keys.some((k: any) => k.prefix === prefix && k.is_active);
          if (!isActive) fullKey = null;
        }

        if (!fullKey) {
          if (mounted) setDebugMsg("Creating new widget key...");
          const newKey = await fetchApi("/admin/api-keys", {
            method: "POST",
            body: JSON.stringify({ label: "Preview Key (Auto)", key_type: "widget_public" })
          });
          fullKey = newKey.key;
          localStorage.setItem("sa_playground_key", fullKey!);
        }

        if (mounted) {
          setApiKey(fullKey);
          setDebugMsg("Key loaded successfully.");
        }
      } catch (e: any) {
        if (mounted) {
          setError(e.message || "Failed to load widget key");
          setDebugMsg(`Error: ${e.message}`);
        }
      }
    }
    
    loadKey();
    return () => { mounted = false; };
  }, [token]);

  useEffect(() => {
    if (apiKey && !document.querySelector('script[src="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = `/widget.js?t=${Date.now()}`;
      script.async = true;
      document.body.appendChild(script);
    }
  }, [apiKey]);

  return (
    <div className="min-h-screen bg-surface flex flex-col">
      <header className="bg-white border-b border-border px-8 py-4 flex items-center justify-between shadow-sm">
        <h1 className="text-xl font-bold text-ink tracking-tight">Your Website Preview</h1>
        <Link href="/dashboard" className="text-sm font-medium text-brand hover:underline">
          Back to Dashboard
        </Link>
      </header>
      
      <main className="flex-1 p-8 max-w-5xl mx-auto w-full mt-12">
        <div className="bg-white p-12 rounded-2xl shadow-sm border border-border/50 text-center space-y-6">
          <h2 className="text-display-sm font-bold text-ink">Welcome to your beautiful website</h2>
          <p className="text-mute text-lg max-w-2xl mx-auto leading-relaxed">
            This is a preview page. The Smart Agent widget should appear floating in the bottom right corner of this screen. 
            Try clicking the widget to start a conversation!
          </p>
          <div className="grid grid-cols-3 gap-8 mt-12">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-48 bg-surface rounded-xl border border-border animate-pulse" />
            ))}
          </div>
        </div>
      </main>

      {error ? (
        <div className="fixed bottom-lg right-lg bg-error text-white p-lg rounded-lg shadow-xl z-[10000]">
          {error}
        </div>
      ) : apiKey ? (
        <smart-agent-widget 
          data-tenant={apiKey}
          data-api=""
        />
      ) : (
        <div className="fixed bottom-8 right-8 bg-ink text-white px-4 py-2 rounded-lg shadow-xl text-sm font-medium">
          {debugMsg}
        </div>
      )}
    </div>
  );
}
