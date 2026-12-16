"use client";

import { useState } from "react";
import { Key, Plus, Loader2, Copy, Check, Smartphone, Globe, Trash2 } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";
import { useSettingsApiKeysQuery, useSettingsDomainsQuery } from "../../query/queries";
import { useCreateApiKeyMutation, useAddDomainMutation, useDeleteDomainMutation } from "../../query/mutations";
import WhatsAppScreen from "../../../whatsapp";

export default function SettingsPanel() {
  const [newKey, setNewKey] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [newOrigin, setNewOrigin] = useState("");

  const { data: keys = [], isLoading } = useSettingsApiKeysQuery();
  const { data: domains = [], isLoading: isDomainsLoading } = useSettingsDomainsQuery();
  const createKeyMutation = useCreateApiKeyMutation((generatedKey) => {
    setNewKey(generatedKey);
  });
  const addDomainMutation = useAddDomainMutation(() => setNewOrigin(""));
  const deleteDomainMutation = useDeleteDomainMutation();

  const widgetKeys = keys.filter((k) => k.key_type === "widget_public");

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 2000);
  };

  return (
    <div className="flex h-full flex-col bg-canvas-soft text-ink font-sans overflow-hidden">
      <div className="border-b border-hairline bg-canvas p-6 shrink-0">
        <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">Settings</h1>
        <p className="mt-1 text-xs text-body">Manage authentication keys and live widget installation</p>
      </div>

      <Tabs.Root defaultValue="api" className="flex flex-col md:flex-row flex-1 overflow-hidden">
        <Tabs.List className="flex md:flex-col flex-row md:w-56 overflow-x-auto border-b md:border-b-0 md:border-r border-hairline bg-canvas p-3 shrink-0 gap-1">
          <Tabs.Trigger
            value="api"
            className="flex shrink-0 items-center gap-2 rounded-sm px-3 py-2 text-left text-xs font-semibold text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft-2 data-[state=active]:text-ink cursor-pointer"
          >
            <Key className="h-3.5 w-3.5 text-primary" />
            <span>API & Embed Keys</span>
          </Tabs.Trigger>
          <Tabs.Trigger
            value="domains"
            className="flex shrink-0 items-center gap-2 rounded-sm px-3 py-2 text-left text-xs font-semibold text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft-2 data-[state=active]:text-ink cursor-pointer"
          >
            <Globe className="h-3.5 w-3.5 text-primary" />
            <span>Allowed Domains</span>
          </Tabs.Trigger>
          <Tabs.Trigger
            value="whatsapp"
            className="flex shrink-0 items-center gap-2 rounded-sm px-3 py-2 text-left text-xs font-semibold text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft-2 data-[state=active]:text-ink cursor-pointer"
          >
            <Smartphone className="h-3.5 w-3.5 text-[#25D366]" />
            <span>WhatsApp</span>
          </Tabs.Trigger>
        </Tabs.List>

        <div className="flex-1 overflow-y-auto p-6 md:p-8">
          <Tabs.Content value="api" className="max-w-2xl space-y-6">
            <div>
              <h2 className="text-base font-bold text-ink">Widget Public API Keys</h2>
              <p className="mt-0.5 text-xs text-body">
                Public API keys authenticate your on-site widget and allow safe client-side turn execution.
              </p>
            </div>

            {newKey && (
              <div className="rounded-lg bg-canvas border border-primary/30 p-4 space-y-2">
                <div className="flex items-center gap-2">
                  <span className="flex h-2 w-2 rounded-full bg-success" />
                  <h3 className="font-bold text-ink text-xs">New Key Generated</h3>
                </div>
                <p className="text-[11px] text-body">Copy this key now. It won't be shown again in full.</p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newKey}
                    readOnly
                    className="flex-1 rounded-sm bg-canvas-soft border border-hairline px-3 py-1.5 font-mono text-xs text-ink select-all focus:outline-none"
                  />
                  <button
                    onClick={() => handleCopy(newKey)}
                    className="flex items-center gap-1 rounded-sm bg-primary px-3 py-1.5 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-colors cursor-pointer"
                  >
                    {copiedKey ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    <span>{copiedKey ? "Copied" : "Copy"}</span>
                  </button>
                </div>
              </div>
            )}

            {isLoading ? (
              <div className="flex justify-center p-8">
                <Loader2 className="h-6 w-6 animate-spin text-mute" />
              </div>
            ) : (
              <div className="space-y-3">
                {widgetKeys.map((k) => (
                  <div key={k.id} className="flex justify-between items-center p-4 bg-canvas border border-hairline rounded-lg">
                    <div>
                      <p className="text-xs font-bold text-ink">{k.label}</p>
                      <p className="text-[11px] text-mute font-mono mt-0.5">{k.prefix}••••••••••••••••••••</p>
                    </div>
                    <span className="text-[10px] text-mute">{new Date(k.created_at).toLocaleDateString()}</span>
                  </div>
                ))}

                {widgetKeys.length === 0 && !newKey && (
                  <div className="p-6 rounded-lg bg-canvas border border-hairline text-center text-xs text-mute">
                    No active API keys found.
                  </div>
                )}
              </div>
            )}

            <button
              onClick={() => createKeyMutation.mutate()}
              disabled={createKeyMutation.isPending}
              className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-colors disabled:opacity-50 cursor-pointer"
            >
              {createKeyMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              <span>Generate New Key</span>
            </button>

            <div className="rounded-lg bg-canvas border border-hairline p-5 mt-6">
              <h3 className="text-xs font-bold text-ink">Installation Code Snippet</h3>
              <p className="text-[11px] text-body mt-0.5">Embed on any HTML page (and register the site domain in Allowed Domains):</p>
              <pre className="mt-2 overflow-x-auto rounded-sm bg-canvas-soft border border-hairline p-3 font-mono text-[11px] text-ink leading-relaxed">
{`<script
  src="${typeof window !== "undefined" ? window.location.origin : "https://your-widget-host"}/widget.js"
  data-tenant="${newKey || "YOUR_WIDGET_PUBLIC_KEY"}"
  data-api="http://localhost:8000"
  async
></script>`}
              </pre>
            </div>
          </Tabs.Content>

          <Tabs.Content value="domains" className="max-w-2xl space-y-6">
            <div>
              <h2 className="text-base font-bold text-ink">Allowed Website Origins</h2>
              <p className="mt-0.5 text-xs text-body">
                Only registered origins (for example, https://youreventsite.com) are allowed to boot the public widget.
              </p>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!newOrigin.trim()) return;
                addDomainMutation.mutate(newOrigin.trim());
              }}
              className="flex gap-2"
            >
              <input
                type="url"
                value={newOrigin}
                onChange={(e) => setNewOrigin(e.target.value)}
                placeholder="https://client-website.com"
                className="flex-1 h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                required
              />
              <button
                type="submit"
                disabled={addDomainMutation.isPending || !newOrigin.trim()}
                className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-colors disabled:opacity-50 cursor-pointer"
              >
                {addDomainMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
                <span>Add Origin</span>
              </button>
            </form>

            {isDomainsLoading ? (
              <div className="flex justify-center p-8">
                <Loader2 className="h-6 w-6 animate-spin text-mute" />
              </div>
            ) : (
              <div className="space-y-2">
                {domains.map((dom) => (
                  <div key={dom.id} className="flex justify-between items-center p-3.5 bg-canvas border border-hairline rounded-lg">
                    <div>
                      <p className="text-xs font-mono font-semibold text-ink">{dom.origin}</p>
                      <p className="text-[10px] text-mute mt-0.5">Widget origin allowed</p>
                    </div>
                    <button
                      onClick={() => deleteDomainMutation.mutate(dom.id)}
                      disabled={deleteDomainMutation.isPending}
                      className="p-1.5 text-mute hover:text-error transition-colors cursor-pointer"
                      title="Remove origin"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
                {domains.length === 0 && (
                  <div className="p-6 rounded-lg bg-canvas border border-hairline text-center text-xs text-mute">
                    No website origins registered yet. Add the client website URL above before embedding.
                  </div>
                )}
              </div>
            )}
          </Tabs.Content>

          <Tabs.Content value="whatsapp" className="max-w-4xl space-y-6">
            <WhatsAppScreen embedded={true} />
          </Tabs.Content>
        </div>
      </Tabs.Root>
    </div>
  );
}

export { SettingsPanel };
