"use client";

import { useState, useEffect, useRef } from "react";
import { Eye, Save, Loader2 } from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";
import { toast } from "../../../../shared/components/Toast";



export default function BrandingEditor() {
  const queryClient = useQueryClient();

  const { data: agentData, isLoading } = useQuery({
    queryKey: ["agent"],
    queryFn: () => fetchApi("/admin/agent"),
  });

  
  const [apiKey, setApiKey] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function loadKey() {
      try {
        const keys = await fetchApi("/admin/api-keys");
        const widgetKey = keys.find((k: any) => k.key_type === "widget_public" && k.is_active);
        if (widgetKey && mounted) setApiKey(widgetKey.key);
      } catch (e: any) { }
    }
    loadKey();
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (apiKey && !document.querySelector('script[src="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = "/widget.js";
      script.async = true;
      document.body.appendChild(script);
    }
  }, [apiKey]);



  const [config, setConfig] = useState({
    businessName: "",
    greeting: "",
    brandColor: "#0070f3",
    chips: "",
  });

  // Update widget config dynamically
  useEffect(() => {
    const widget = document.querySelector("smart-agent-widget") as any;
    if (widget && widget.updateConfig) {
      widget.updateConfig({
        branding: {
          business_name: config.businessName,
          persona_name: config.businessName,
          primary_color: config.brandColor,
          avatar_initials: config.businessName ? config.businessName.charAt(0).toUpperCase() : "A"
        },
        greeting: config.greeting,
      }, null);
    }
  }, [config]);

  useEffect(() => {
    if (agentData) {
      setConfig({
        businessName: agentData.settings?.business_name || agentData.tenant_name || "",
        greeting: agentData.settings?.greeting || "Hi! How can I help you today?",
        brandColor: agentData.settings?.brand_color || "#0070f3",
        chips: (agentData.settings?.chips || [])
          .map((c: any) => (typeof c === "string" ? c : c?.label || ""))
          .filter(Boolean)
          .join(", ")
      });
    }
  }, [agentData]);

  const saveMutation = useMutation({
    mutationFn: () => fetchApi("/admin/agent", {
      method: "PUT",
      body: JSON.stringify({
        business_name: config.businessName,
        greeting: config.greeting,
        brand_color: config.brandColor,
        chips: config.chips.split(',').map(s => s.trim()).filter(Boolean),
      })
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent"] });
      toast.success("Settings saved successfully!");
    },
    onError: (err: any) => {
      toast.error("Failed to save settings", err.message);
    }
  });

  return (
    <div className="flex h-full flex-col md:flex-row">
      {/* Editor Panel */}
      <div className="flex w-full md:w-96 flex-col border-b md:border-b-0 md:border-r border-hairline bg-canvas shrink-0">
        <div className="border-b border-hairline p-lg shrink-0">
          <h1 className="text-display-md text-ink">Design</h1>
          <p className="mt-xs text-sm text-body">Customize your widget appearance</p>
        </div>

        <div className="flex-1 overflow-y-auto p-lg">
          {isLoading ? (
             <div className="flex justify-center p-xl"><Loader2 className="w-6 h-6 animate-spin text-link"/></div>
          ) : (
            <div className="space-y-lg">
              <div>
                <label className="block text-sm font-medium text-ink">Business Name</label>
                <input
                  type="text"
                  value={config.businessName}
                  onChange={(e) => setConfig({ ...config, businessName: e.target.value })}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Welcome Message</label>
                <textarea
                  value={config.greeting}
                  onChange={(e) => setConfig({ ...config, greeting: e.target.value })}
                  rows={3}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Primary Color</label>
                <div className="mt-xs flex gap-sm">
                  <input
                    type="color"
                    value={config.brandColor}
                    onChange={(e) => setConfig({ ...config, brandColor: e.target.value })}
                    className="h-10 w-10 cursor-pointer rounded-sm border border-hairline p-0"
                  />
                  <input
                    type="text"
                    value={config.brandColor}
                    onChange={(e) => setConfig({ ...config, brandColor: e.target.value })}
                    className="flex-1 rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Quick Action Chips (comma separated)</label>
                <input
                  type="text"
                  value={config.chips}
                  onChange={(e) => setConfig({ ...config, chips: e.target.value })}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  placeholder="e.g. Pricing, Book a Demo"
                />
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-hairline p-lg shrink-0">
          <button 
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending || isLoading}
            className="flex w-full items-center justify-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-50">
            {saveMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin"/> : <Save className="h-4 w-4" />}
            Save Changes
          </button>
        </div>
      </div>

      {/* Preview Panel */}
      <div className="flex flex-1 flex-col bg-[#f0f2f5] relative items-center justify-center p-xl">
        <div className="absolute top-0 w-full border-b border-hairline bg-canvas p-md flex items-center gap-xs text-mute justify-center shadow-sm z-10">
          <Eye className="h-4 w-4" />
          <span className="text-sm font-medium">Live Preview</span>
        </div>

        {/* Browser Mockup */}
        <div className="relative w-full max-w-4xl h-[700px] rounded-xl bg-white shadow-2xl border border-hairline overflow-hidden mt-xl">
           {/* Browser Header */}
           <div className="h-12 bg-canvas-soft border-b border-hairline flex items-center px-md gap-xs">
             <div className="flex gap-1.5">
               <div className="w-3 h-3 rounded-full bg-red-400"></div>
               <div className="w-3 h-3 rounded-full bg-yellow-400"></div>
               <div className="w-3 h-3 rounded-full bg-green-400"></div>
             </div>
             <div className="ml-md h-6 flex-1 max-w-md bg-white rounded-sm border border-hairline flex items-center px-sm">
               <span className="text-xs text-mute">yourwebsite.com</span>
             </div>
           </div>
           
           {/* Browser Body (Website Fake Content) */}
           <div className="p-2xl space-y-xl opacity-30 pointer-events-none">
             <div className="w-1/3 h-12 bg-canvas-soft rounded-lg"></div>
             <div className="w-2/3 h-4 bg-canvas-soft rounded"></div>
             <div className="w-1/2 h-4 bg-canvas-soft rounded"></div>
             <div className="w-full h-64 bg-canvas-soft rounded-xl mt-2xl"></div>
           </div>

           {/* WIDGET PREVIEW */}
           {apiKey ? (
             <div className="absolute bottom-0 right-0 w-full h-full pointer-events-auto">
               {/* @ts-ignore */}
               <smart-agent-widget 
                 data-tenant={apiKey}
                 data-api=""
                 data-inline="true"
               />
             </div>
           ) : (
             <div className="absolute bottom-xl right-xl flex flex-col items-end z-50">
                <Loader2 className="h-8 w-8 animate-spin text-link" />
             </div>
           )}
        </div>
      </div>
    </div>
  );
}
