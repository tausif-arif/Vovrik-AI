"use client";

import { useState } from "react";
import { Key, Globe, Bell, User, Save, Plus, Loader2 } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";
import * as Switch from "@radix-ui/react-switch";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";

interface ApiKey {
  id: string;
  label: string;
  prefix: string;
  key_type: string;
  created_at: string;
}

export default function SettingsPanel() {
  const queryClient = useQueryClient();
  const [newKey, setNewKey] = useState<string | null>(null);

  const { data: keys = [], isLoading } = useQuery<ApiKey[]>({
    queryKey: ["api-keys"],
    queryFn: () => fetchApi("/admin/api-keys"),
  });

  const createKeyMutation = useMutation({
    mutationFn: () => fetchApi("/admin/api-keys", {
      method: "POST",
      body: JSON.stringify({ label: "Widget Key", key_type: "widget_public" })
    }),
    onSuccess: (data) => {
      setNewKey(data.key);
      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    }
  });

  const widgetKeys = keys.filter(k => k.key_type === "widget_public");

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-hairline bg-canvas p-lg shrink-0">
        <h1 className="text-display-md text-ink">Settings</h1>
        <p className="mt-xs text-sm text-body">Manage your account and widget configuration</p>
      </div>

      <Tabs.Root defaultValue="api" className="flex flex-col md:flex-row flex-1 overflow-hidden">
        <Tabs.List className="flex md:flex-col flex-row md:w-64 overflow-x-auto border-b md:border-b-0 md:border-r border-hairline bg-canvas p-sm shrink-0">
          <Tabs.Trigger
            value="api"
            className="flex shrink-0 items-center gap-sm rounded-sm px-sm py-xs text-left text-sm font-medium text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft data-[state=active]:text-ink"
          >
            <Key className="h-4 w-4" />
            API Keys
          </Tabs.Trigger>
        </Tabs.List>

        <div className="flex-1 overflow-y-auto">
          <Tabs.Content value="api" className="p-xl">
            <h2 className="text-display-sm text-ink">API Keys</h2>
            <p className="mt-xs text-sm text-body">
              Use this key to authenticate your widget on your website
            </p>

            <div className="mt-lg space-y-md max-w-2xl">
              {newKey && (
                <div className="rounded-sm border border-success bg-canvas p-md mb-lg">
                  <h3 className="font-semibold text-ink text-sm">New Key Generated!</h3>
                  <p className="text-xs text-body mb-sm">Copy this now, you won't be able to see it again.</p>
                  <div className="flex gap-sm">
                    <input
                      type="text"
                      value={newKey}
                      readOnly
                      className="flex-1 rounded-sm border border-hairline bg-canvas-soft px-sm py-xs font-mono text-sm text-ink"
                    />
                    <button 
                      onClick={() => navigator.clipboard.writeText(newKey)}
                      className="rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90">
                      Copy
                    </button>
                  </div>
                </div>
              )}

              {isLoading ? (
                <Loader2 className="h-6 w-6 animate-spin text-link" />
              ) : (
                <div className="space-y-sm">
                  {widgetKeys.map(k => (
                    <div key={k.id} className="flex justify-between items-center p-sm border border-hairline rounded-sm">
                      <div>
                        <p className="text-sm font-medium text-ink">{k.label}</p>
                        <p className="text-xs text-mute font-mono">{k.prefix}••••••••••••••••••••</p>
                      </div>
                      <p className="text-xs text-mute">{new Date(k.created_at).toLocaleDateString()}</p>
                    </div>
                  ))}
                  
                  {widgetKeys.length === 0 && !newKey && (
                     <p className="text-sm text-mute">No keys found.</p>
                  )}
                </div>
              )}

              <button 
                onClick={() => createKeyMutation.mutate()}
                disabled={createKeyMutation.isPending}
                className="flex items-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90 mt-md">
                {createKeyMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin"/> : <Plus className="h-4 w-4" />}
                Generate New Key
              </button>
              
              <div className="rounded-sm border border-hairline bg-canvas-soft p-md mt-xl">
                <p className="text-sm text-ink">
                  Add this script tag to your website:
                </p>
                <pre className="mt-xs overflow-x-auto rounded-sm bg-canvas p-sm font-mono text-xs text-body">
{`<script
  src="https://cdn.smartagent.ai/widget.js"
  data-api-key="YOUR_WIDGET_KEY"
></script>`}
                </pre>
              </div>
            </div>
          </Tabs.Content>
        </div>
      </Tabs.Root>
    </div>
  );
}
