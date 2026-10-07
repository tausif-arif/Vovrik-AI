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
        "data-inline"?: string;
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
          if (!currentToken) {
            currentToken = localStorage.getItem("sa_access_token");
            if (currentToken) {
              useSession.setState({ token: currentToken });
            }
          }
        } catch (e) { }
      }

      if (!currentToken && typeof window !== "undefined") {
        try {
          const refreshRes = await fetch("/v1/auth/refresh", { method: "POST" });
          if (refreshRes.ok) {
            const data = await refreshRes.json();
            if (typeof data?.access_token === "string" && data.access_token) {
              const freshToken: string = data.access_token;
              currentToken = freshToken;
              localStorage.setItem("sa_access_token", freshToken);
              useSession.setState({ token: freshToken });
            }
          }
        } catch (e) { }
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
    <div className="min-h-screen bg-gray-300 flex flex-col">
      <header className="bg-white border-b border-border px-8 py-4 flex items-center justify-between shadow-sm">
        <h1 className="text-xl font-bold text-ink tracking-tight">Your Website Preview</h1>
        <Link href="/dashboard" className="text-sm font-medium text-brand hover:underline">
          Back to Dashboard
        </Link>
      </header>

      <main className="flex-1">
        {/* Hero Section */}
        <section className="relative px-8 py-24 flex items-center justify-center overflow-hidden bg-white">
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-blue-50 via-white to-white z-0" />
          <div className="relative z-10 max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
            <div className="space-y-8">
              <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-blue-50 text-blue-600 font-medium text-sm border border-blue-100">
                <span className="flex h-2 w-2 rounded-full bg-blue-600"></span>
                Now introducing AI Agents
              </div>
              <h2 className="text-5xl lg:text-7xl font-bold text-gray-900 leading-tight tracking-tight">
                Build faster with <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 to-indigo-600">Smart UI</span>
              </h2>
              <p className="text-xl text-gray-600 leading-relaxed max-w-lg">
                Experience the next generation of web development. We provide the tools you need to build stunning, high-performance applications in record time.
              </p>
              <div className="flex items-center gap-4 pt-4">
                <button className="px-8 py-4 bg-gray-900 text-white rounded-full font-semibold hover:bg-gray-800 transition-colors shadow-lg shadow-gray-900/20">
                  Get Started Free
                </button>
                <button className="px-8 py-4 bg-white text-gray-900 border border-gray-200 rounded-full font-semibold hover:bg-gray-50 transition-colors">
                  View Documentation
                </button>
              </div>
            </div>
            <div className="relative">
              <div className="absolute -inset-4 bg-gradient-to-r from-blue-100 to-indigo-100 rounded-[2rem] blur-2xl opacity-50"></div>
              <img 
                src="https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=1200&q=80" 
                alt="Dashboard Preview" 
                className="relative rounded-2xl shadow-2xl border border-gray-100 object-cover aspect-[4/3] w-full"
              />
            </div>
          </div>
        </section>

        {/* Features Section */}
        <section className="px-8 py-24 bg-gray-50 border-t border-gray-100">
          <div className="max-w-6xl mx-auto space-y-16">
            <div className="text-center space-y-4">
              <h3 className="text-3xl font-bold text-gray-900 tracking-tight">Everything you need to scale</h3>
              <p className="text-gray-600 text-lg">Powerful features wrapped in an elegant, simple interface.</p>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
              {[
                {
                  title: "Real-time Analytics",
                  desc: "Monitor your application's performance with millisecond precision and gorgeous visualizations.",
                  img: "https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=600&q=80"
                },
                {
                  title: "Global Edge Network",
                  desc: "Deploy your application to the edge automatically. Zero configuration required.",
                  img: "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=600&q=80"
                },
                {
                  title: "Team Collaboration",
                  desc: "Work together seamlessly with built-in multiplayer editing and instant preview environments.",
                  img: "https://images.unsplash.com/photo-1522071820081-009f0129c71c?auto=format&fit=crop&w=600&q=80"
                }
              ].map((feature, i) => (
                <div key={i} className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 hover:shadow-md transition-shadow group">
                  <div className="aspect-video rounded-xl overflow-hidden mb-6">
                    <img src={feature.img} alt={feature.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" />
                  </div>
                  <h4 className="text-xl font-bold text-gray-900 mb-2">{feature.title}</h4>
                  <p className="text-gray-600 leading-relaxed">{feature.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
        
        {/* Footer */}
        <footer className="bg-white border-t border-gray-200 py-12 px-8 text-center text-gray-500">
          <p>© 2026 Smart UI Inc. All rights reserved.</p>
          <p className="mt-2 text-sm">Scroll around to see how the Aqvyn widget behaves over real content.</p>
        </footer>
      </main>

      {error ? (
        <div className="fixed bottom-lg right-lg bg-error text-white p-lg rounded-lg shadow-xl z-[10000]">
          {error}
        </div>
      ) : apiKey ? (
        /* @ts-ignore */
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
