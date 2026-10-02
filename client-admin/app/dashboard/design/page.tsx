"use client";

import { useState } from "react";
import { Eye, Save, Sparkles } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";

interface BrandConfig {
  brandName: string;
  primaryColor: string;
  logoUrl?: string;
  greeting: string;
  assistantName: string;
  chips: string[];
  position: "bottom-right" | "bottom-left";
}

export default function DesignPage() {
  const [config, setConfig] = useState<BrandConfig>({
    brandName: "My Business",
    primaryColor: "#0070f3",
    greeting: "Hi! How can I help you today?",
    assistantName: "Assistant",
    chips: ["Browse catalog", "Contact us", "Learn more"],
    position: "bottom-right",
  });

  const [selectedElement, setSelectedElement] = useState<string | null>(null);

  return (
    <div className="flex h-full overflow-hidden">
      {/* Controls Panel */}
      <div className="flex w-96 flex-col border-r border-hairline">
        <div className="border-b border-hairline bg-canvas p-lg">
          <h1 className="text-display-md text-ink">Design</h1>
          <p className="mt-xs text-sm text-body">Customize your widget appearance</p>
        </div>

        <Tabs.Root defaultValue="branding" className="flex flex-1 flex-col overflow-hidden">
          <Tabs.List className="flex border-b border-hairline bg-canvas px-md">
            <Tabs.Trigger
              value="branding"
              className="relative px-md py-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Branding
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
            <Tabs.Trigger
              value="home"
              className="relative px-md py-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Home Blocks
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
            <Tabs.Trigger
              value="chips"
              className="relative px-md py-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Quick Actions
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
          </Tabs.List>

          <Tabs.Content value="branding" className="flex-1 overflow-y-auto p-lg">
            <div className="space-y-lg">
              <div>
                <div className="flex items-center justify-between">
                  <label className="block text-sm font-medium text-ink">Brand Name</label>
                  <button className="flex items-center gap-xs text-xs text-link hover:text-link-deep">
                    <Sparkles className="h-3 w-3" />
                    Suggest
                  </button>
                </div>
                <input
                  type="text"
                  value={config.brandName}
                  onChange={(e) => setConfig({ ...config, brandName: e.target.value })}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label className="block text-sm font-medium text-ink">Greeting Message</label>
                  <button className="flex items-center gap-xs text-xs text-link hover:text-link-deep">
                    <Sparkles className="h-3 w-3" />
                    Suggest
                  </button>
                </div>
                <textarea
                  value={config.greeting}
                  onChange={(e) => setConfig({ ...config, greeting: e.target.value })}
                  rows={2}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Assistant Name</label>
                <input
                  type="text"
                  value={config.assistantName}
                  onChange={(e) => setConfig({ ...config, assistantName: e.target.value })}
                  className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Primary Color</label>
                <div className="mt-xs flex gap-sm">
                  <input
                    type="color"
                    value={config.primaryColor}
                    onChange={(e) => setConfig({ ...config, primaryColor: e.target.value })}
                    className="h-10 w-10 cursor-pointer rounded-sm border border-hairline"
                  />
                  <input
                    type="text"
                    value={config.primaryColor}
                    onChange={(e) => setConfig({ ...config, primaryColor: e.target.value })}
                    className="flex-1 rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Logo</label>
                <div className="mt-xs">
                  <button className="rounded-sm border border-hairline bg-canvas px-md py-xs text-sm text-body hover:bg-canvas-soft">
                    Upload Logo
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-ink">Widget Position</label>
                <div className="mt-xs flex gap-sm">
                  <button
                    onClick={() => setConfig({ ...config, position: "bottom-right" })}
                    className={`flex-1 rounded-sm border px-sm py-xs text-sm font-medium transition-colors ${
                      config.position === "bottom-right"
                        ? "border-ink bg-ink text-white"
                        : "border-hairline bg-canvas text-body hover:border-hairline-strong"
                    }`}
                  >
                    Bottom Right
                  </button>
                  <button
                    onClick={() => setConfig({ ...config, position: "bottom-left" })}
                    className={`flex-1 rounded-sm border px-sm py-xs text-sm font-medium transition-colors ${
                      config.position === "bottom-left"
                        ? "border-ink bg-ink text-white"
                        : "border-hairline bg-canvas text-body hover:border-hairline-strong"
                    }`}
                  >
                    Bottom Left
                  </button>
                </div>
              </div>
            </div>
          </Tabs.Content>

          <Tabs.Content value="home" className="flex-1 overflow-y-auto p-lg">
            <div className="space-y-md">
              <p className="text-sm text-body">
                Add and reorder blocks that appear on your widget's home screen
              </p>

              <button className="flex w-full items-center justify-center gap-xs rounded-sm border border-dashed border-hairline-strong py-md text-sm font-medium text-body hover:bg-canvas-soft">
                <Sparkles className="h-4 w-4" />
                Add Block
              </button>

              <div className="rounded-sm bg-canvas-soft p-md text-center">
                <p className="text-sm text-mute">Coming soon: Drag-and-drop block builder</p>
              </div>
            </div>
          </Tabs.Content>

          <Tabs.Content value="chips" className="flex-1 overflow-y-auto p-lg">
            <div className="space-y-md">
              <div className="flex items-center justify-between">
                <label className="block text-sm font-medium text-ink">Quick Action Chips</label>
                <button className="flex items-center gap-xs text-xs text-link hover:text-link-deep">
                  <Sparkles className="h-3 w-3" />
                  Suggest
                </button>
              </div>

              <div className="space-y-sm">
                {config.chips.map((chip, idx) => (
                  <div key={idx} className="flex gap-sm">
                    <input
                      type="text"
                      value={chip}
                      onChange={(e) => {
                        const newChips = [...config.chips];
                        newChips[idx] = e.target.value;
                        setConfig({ ...config, chips: newChips });
                      }}
                      className="flex-1 rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                    />
                    <button
                      onClick={() => {
                        const newChips = config.chips.filter((_, i) => i !== idx);
                        setConfig({ ...config, chips: newChips });
                      }}
                      className="rounded-sm px-md py-xs text-sm font-medium text-body hover:text-error"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>

              <button
                onClick={() => setConfig({ ...config, chips: [...config.chips, ""] })}
                className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2"
              >
                Add Chip
              </button>
            </div>
          </Tabs.Content>
        </Tabs.Root>

        <div className="border-t border-hairline bg-canvas p-md">
          <p className="text-xs text-mute">Changes save automatically</p>
        </div>
      </div>

      {/* Live Preview Panel */}
      <div className="flex flex-1 flex-col">
        <div className="border-b border-hairline bg-canvas p-md">
          <div className="flex items-center gap-xs text-mute">
            <Eye className="h-4 w-4" />
            <span className="text-sm font-medium">Live Preview</span>
          </div>
        </div>

        <div className="relative flex-1 bg-canvas-soft">
          <div className="absolute inset-0 flex items-center justify-center overflow-hidden">
            {/* Mock website background */}
            <div className="h-full w-full max-w-3xl bg-white p-xl">
              <div className="h-8 w-48 rounded-sm bg-canvas-soft" />
              <div className="mt-xl space-y-md">
                <div className="h-4 w-full rounded-sm bg-canvas-soft" />
                <div className="h-4 w-5/6 rounded-sm bg-canvas-soft" />
                <div className="h-4 w-4/6 rounded-sm bg-canvas-soft" />
              </div>
            </div>
          </div>

          {/* Widget launcher */}
          <div
            className={`absolute bottom-lg rounded-full p-lg shadow-xl transition-all ${
              config.position === "bottom-right" ? "right-lg" : "left-lg"
            }`}
            style={{ backgroundColor: config.primaryColor }}
          >
            <div className="h-6 w-6 rounded-full bg-white/30" />
          </div>
        </div>
      </div>
    </div>
  );
}
