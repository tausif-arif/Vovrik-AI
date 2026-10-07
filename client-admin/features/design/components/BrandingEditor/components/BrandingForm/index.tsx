"use client";

import { Save, Loader2, Palette } from "lucide-react";

interface BrandingFormProps {
  config: {
    businessName: string;
    greeting: string;
    brandColor: string;
    chips: string;
  };
  onChangeConfig: (newConfig: any) => void;
  onSave: () => void;
  isSaving: boolean;
  isLoading: boolean;
}

const COLOR_PRESETS = [
  { label: "SaaS Orange", value: "#f97316" },
  { label: "Indigo", value: "#6366f1" },
  { label: "Emerald", value: "#10b981" },
  { label: "Charcoal", value: "#1e293b" },
  { label: "Violet", value: "#8b5cf6" },
];

export function BrandingForm({
  config,
  onChangeConfig,
  onSave,
  isSaving,
  isLoading,
}: BrandingFormProps) {
  return (
    <div className="flex w-full md:w-96 flex-col border-b md:border-b-0 md:border-r border-hairline bg-canvas shrink-0">
      <div className="border-b border-hairline p-5 shrink-0">
        <h1 className="text-lg font-bold text-ink">Widget Studio</h1>
        <p className="mt-0.5 text-xs text-body">Customize visual branding & visitor greetings</p>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {isLoading ? (
          <div className="flex justify-center p-8">
            <Loader2 className="w-6 h-6 animate-spin text-mute" />
          </div>
        ) : (
          <>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Assistant Name / Brand
              </label>
              <input
                type="text"
                value={config.businessName}
                onChange={(e) => onChangeConfig({ ...config, businessName: e.target.value })}
                className="w-full h-9 rounded-sm bg-canvas px-3 text-xs text-ink shadow-level-1 placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
                placeholder="e.g. Acme Assistant"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Welcome Message
              </label>
              <textarea
                value={config.greeting}
                onChange={(e) => onChangeConfig({ ...config, greeting: e.target.value })}
                rows={3}
                className="w-full rounded-sm bg-canvas p-3 text-xs text-ink shadow-level-1 placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
                placeholder="Hi! How can I help you today?"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Theme Color
              </label>
              <div className="flex items-center gap-2 mb-2">
                <input
                  type="color"
                  value={config.brandColor}
                  onChange={(e) => onChangeConfig({ ...config, brandColor: e.target.value })}
                  className="h-9 w-9 cursor-pointer rounded-sm bg-canvas shadow-level-1 p-0.5 border border-hairline"
                />
                <input
                  type="text"
                  value={config.brandColor}
                  onChange={(e) => onChangeConfig({ ...config, brandColor: e.target.value })}
                  className="flex-1 h-9 rounded-sm bg-canvas px-3 text-xs font-mono text-ink shadow-level-1 placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
                />
              </div>

              {/* Color Presets */}
              <div className="flex gap-1.5 flex-wrap">
                {COLOR_PRESETS.map((preset) => (
                  <button
                    key={preset.value}
                    type="button"
                    onClick={() => onChangeConfig({ ...config, brandColor: preset.value })}
                    className="flex items-center gap-1 rounded-sm bg-canvas-soft px-2 py-1 text-[11px] font-medium text-ink hover:bg-canvas-soft-2 transition-colors cursor-pointer shadow-level-1"
                  >
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: preset.value }} />
                    <span>{preset.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Quick-Inquiry Chips (comma separated)
              </label>
              <input
                type="text"
                value={config.chips}
                onChange={(e) => onChangeConfig({ ...config, chips: e.target.value })}
                className="w-full h-9 rounded-sm bg-canvas px-3 text-xs text-ink shadow-level-1 placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
                placeholder="e.g. View Pricing, Book Demo, Contact Sales"
              />
            </div>
          </>
        )}
      </div>

      <div className="border-t border-hairline p-5 shrink-0 bg-canvas">
        <button
          onClick={onSave}
          disabled={isSaving || isLoading}
          className="flex w-full items-center justify-center gap-2 rounded-sm bg-primary px-4 py-2.5 text-xs font-semibold text-on-primary hover:bg-primary-hover shadow-level-2 transition-all disabled:opacity-50 cursor-pointer"
        >
          {isSaving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          <span>Save Widget Settings</span>
        </button>
      </div>
    </div>
  );
}

export default BrandingForm;
