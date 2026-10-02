"use client";

import { useState } from "react";
import { Eye, Save } from "lucide-react";

export default function BrandingEditor() {
  const [config, setConfig] = useState({
    primaryColor: "#0070f3",
    fontFamily: "Inter",
    brandName: "My Business",
    welcomeMessage: "Hi! How can I help you today?",
    position: "bottom-right" as "bottom-right" | "bottom-left",
  });

  return (
    <div className="flex h-full">
      {/* Editor Panel */}
      <div className="flex w-96 flex-col border-r border-hairline bg-canvas">
        <div className="border-b border-hairline p-lg">
          <h1 className="text-display-md text-ink">Design</h1>
          <p className="mt-xs text-sm text-body">Customize your widget appearance</p>
        </div>

        <div className="flex-1 overflow-y-auto p-lg">
          <div className="space-y-lg">
            <div>
              <label className="block text-sm font-medium text-ink">Brand Name</label>
              <input
                type="text"
                value={config.brandName}
                onChange={(e) => setConfig({ ...config, brandName: e.target.value })}
                className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-ink">Welcome Message</label>
              <textarea
                value={config.welcomeMessage}
                onChange={(e) => setConfig({ ...config, welcomeMessage: e.target.value })}
                rows={3}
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
              <label className="block text-sm font-medium text-ink">Font Family</label>
              <select
                value={config.fontFamily}
                onChange={(e) => setConfig({ ...config, fontFamily: e.target.value })}
                className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
              >
                <option value="Inter">Inter</option>
                <option value="Roboto">Roboto</option>
                <option value="Open Sans">Open Sans</option>
                <option value="Lato">Lato</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-ink">Position</label>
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
        </div>

        <div className="border-t border-hairline p-lg">
          <button className="flex w-full items-center justify-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90">
            <Save className="h-4 w-4" />
            Save Changes
          </button>
        </div>
      </div>

      {/* Preview Panel */}
      <div className="flex flex-1 flex-col bg-canvas-soft">
        <div className="border-b border-hairline bg-canvas p-lg">
          <div className="flex items-center gap-xs text-mute">
            <Eye className="h-4 w-4" />
            <span className="text-sm font-medium">Live Preview</span>
          </div>
        </div>

        <div className="relative flex-1 overflow-hidden">
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-center">
              <p className="text-sm text-body">Widget preview will appear here</p>
              <p className="mt-xs text-xs text-mute">Changes update in real-time</p>
            </div>
          </div>

          {/* Mock widget launcher */}
          <div
            className={`absolute bottom-lg rounded-full p-md shadow-lg transition-all ${
              config.position === "bottom-right" ? "right-lg" : "left-lg"
            }`}
            style={{ backgroundColor: config.primaryColor }}
          >
            <div className="h-6 w-6 rounded-full bg-white/20" />
          </div>
        </div>
      </div>
    </div>
  );
}
