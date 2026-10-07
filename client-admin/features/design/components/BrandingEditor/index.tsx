"use client";

import { useBrandingEditor } from "./hooks/useBrandingEditor";
import { BrandingForm } from "./components/BrandingForm";
import { LivePreviewFrame } from "./components/LivePreviewFrame";

export default function BrandingEditor() {
  const { config, setConfig, saveMutation, handleSave, isLoading } = useBrandingEditor();

  return (
    <div className="flex h-full flex-col md:flex-row bg-canvas-soft text-ink font-sans overflow-hidden">
      <BrandingForm
        config={config}
        onChangeConfig={setConfig}
        onSave={handleSave}
        isSaving={saveMutation.isPending}
        isLoading={isLoading}
      />

      <LivePreviewFrame businessName={config.businessName} />
    </div>
  );
}

export { BrandingEditor };
