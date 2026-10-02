"use client";

import { useState } from "react";
import { Key, Globe, Bell, User, Save } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";
import * as Switch from "@radix-ui/react-switch";

export default function SettingsPanel() {
  const [apiKey, setApiKey] = useState("sk_test_PJ7JGTv3Wj_QXe4DCzRbZ0vBaiouKgBgWCAFRVio5Kz");
  const [domains, setDomains] = useState(["localhost:3000", "localhost:9000"]);
  const [notifications, setNotifications] = useState({
    newConversation: true,
    lowRating: true,
    dailyDigest: false,
  });

  return (
    <div className="flex h-full flex-col">
      <div className="border-b border-hairline bg-canvas p-lg">
        <h1 className="text-display-md text-ink">Settings</h1>
        <p className="mt-xs text-sm text-body">Manage your account and widget configuration</p>
      </div>

      <Tabs.Root defaultValue="api" className="flex flex-1 overflow-hidden">
        <Tabs.List className="flex w-64 flex-col border-r border-hairline bg-canvas p-sm">
          <Tabs.Trigger
            value="api"
            className="flex items-center gap-sm rounded-sm px-sm py-xs text-left text-sm font-medium text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft data-[state=active]:text-ink"
          >
            <Key className="h-4 w-4" />
            API Keys
          </Tabs.Trigger>
          <Tabs.Trigger
            value="domains"
            className="flex items-center gap-sm rounded-sm px-sm py-xs text-left text-sm font-medium text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft data-[state=active]:text-ink"
          >
            <Globe className="h-4 w-4" />
            Allowed Domains
          </Tabs.Trigger>
          <Tabs.Trigger
            value="notifications"
            className="flex items-center gap-sm rounded-sm px-sm py-xs text-left text-sm font-medium text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft data-[state=active]:text-ink"
          >
            <Bell className="h-4 w-4" />
            Notifications
          </Tabs.Trigger>
          <Tabs.Trigger
            value="profile"
            className="flex items-center gap-sm rounded-sm px-sm py-xs text-left text-sm font-medium text-body transition-colors hover:bg-canvas-soft hover:text-ink data-[state=active]:bg-canvas-soft data-[state=active]:text-ink"
          >
            <User className="h-4 w-4" />
            Profile
          </Tabs.Trigger>
        </Tabs.List>

        <div className="flex-1 overflow-y-auto">
          <Tabs.Content value="api" className="p-xl">
            <h2 className="text-display-sm text-ink">API Keys</h2>
            <p className="mt-xs text-sm text-body">
              Use this key to authenticate your widget on your website
            </p>

            <div className="mt-lg space-y-md">
              <div>
                <label className="block text-sm font-medium text-ink">Public Widget Key</label>
                <div className="mt-xs flex gap-sm">
                  <input
                    type="text"
                    value={apiKey}
                    readOnly
                    className="flex-1 rounded-sm border border-hairline bg-canvas-soft px-sm py-xs font-mono text-sm text-ink"
                  />
                  <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
                    Copy
                  </button>
                </div>
                <p className="mt-xs text-xs text-mute">
                  This key is safe to use in client-side code
                </p>
              </div>

              <div className="rounded-sm border border-hairline bg-canvas-soft p-md">
                <p className="text-sm text-ink">
                  Add this script tag to your website:
                </p>
                <pre className="mt-xs overflow-x-auto rounded-sm bg-canvas p-sm font-mono text-xs text-body">
{`<script
  src="https://cdn.smartagent.ai/widget.js"
  data-api-key="${apiKey}"
></script>`}
                </pre>
              </div>
            </div>
          </Tabs.Content>

          <Tabs.Content value="domains" className="p-xl">
            <h2 className="text-display-sm text-ink">Allowed Domains</h2>
            <p className="mt-xs text-sm text-body">
              Only these domains can use your widget
            </p>

            <div className="mt-lg space-y-md">
              {domains.map((domain, idx) => (
                <div key={idx} className="flex gap-sm">
                  <input
                    type="text"
                    value={domain}
                    onChange={(e) => {
                      const newDomains = [...domains];
                      newDomains[idx] = e.target.value;
                      setDomains(newDomains);
                    }}
                    className="flex-1 rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  />
                  <button
                    onClick={() => setDomains(domains.filter((_, i) => i !== idx))}
                    className="rounded-pill px-md py-xs text-sm font-medium text-body hover:text-error"
                  >
                    Remove
                  </button>
                </div>
              ))}

              <button
                onClick={() => setDomains([...domains, ""])}
                className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2"
              >
                Add Domain
              </button>
            </div>

            <div className="mt-lg">
              <button className="flex items-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                <Save className="h-4 w-4" />
                Save Changes
              </button>
            </div>
          </Tabs.Content>

          <Tabs.Content value="notifications" className="p-xl">
            <h2 className="text-display-sm text-ink">Notifications</h2>
            <p className="mt-xs text-sm text-body">
              Choose what notifications you want to receive
            </p>

            <div className="mt-lg space-y-lg">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-ink">New Conversation</p>
                  <p className="mt-xxs text-xs text-body">
                    Get notified when a visitor starts a new conversation
                  </p>
                </div>
                <Switch.Root
                  checked={notifications.newConversation}
                  onCheckedChange={(checked) =>
                    setNotifications({ ...notifications, newConversation: checked })
                  }
                  className="relative h-6 w-11 rounded-pill bg-hairline transition-colors data-[state=checked]:bg-ink"
                >
                  <Switch.Thumb className="block h-5 w-5 translate-x-0.5 rounded-full bg-canvas transition-transform data-[state=checked]:translate-x-5" />
                </Switch.Root>
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-ink">Low Rating</p>
                  <p className="mt-xxs text-xs text-body">
                    Get alerted when a conversation receives a low rating
                  </p>
                </div>
                <Switch.Root
                  checked={notifications.lowRating}
                  onCheckedChange={(checked) =>
                    setNotifications({ ...notifications, lowRating: checked })
                  }
                  className="relative h-6 w-11 rounded-pill bg-hairline transition-colors data-[state=checked]:bg-ink"
                >
                  <Switch.Thumb className="block h-5 w-5 translate-x-0.5 rounded-full bg-canvas transition-transform data-[state=checked]:translate-x-5" />
                </Switch.Root>
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-ink">Daily Digest</p>
                  <p className="mt-xxs text-xs text-body">
                    Receive a daily summary of all conversations
                  </p>
                </div>
                <Switch.Root
                  checked={notifications.dailyDigest}
                  onCheckedChange={(checked) =>
                    setNotifications({ ...notifications, dailyDigest: checked })
                  }
                  className="relative h-6 w-11 rounded-pill bg-hairline transition-colors data-[state=checked]:bg-ink"
                >
                  <Switch.Thumb className="block h-5 w-5 translate-x-0.5 rounded-full bg-canvas transition-transform data-[state=checked]:translate-x-5" />
                </Switch.Root>
              </div>
            </div>
          </Tabs.Content>

          <Tabs.Content value="profile" className="p-xl">
            <h2 className="text-display-sm text-ink">Profile</h2>
            <p className="mt-xs text-sm text-body">Manage your account information</p>

            <div className="mt-lg space-y-md">
              <div>
                <label className="block text-sm font-medium text-ink">Email</label>
                <input
                  type="email"
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  placeholder="you@example.com"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Business Name</label>
                <input
                  type="text"
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  placeholder="Your Business"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Change Password</label>
                <input
                  type="password"
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  placeholder="New password"
                />
              </div>

              <button className="flex items-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                <Save className="h-4 w-4" />
                Save Changes
              </button>
            </div>
          </Tabs.Content>
        </div>
      </Tabs.Root>
    </div>
  );
}
