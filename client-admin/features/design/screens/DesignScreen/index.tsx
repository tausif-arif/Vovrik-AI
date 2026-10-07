"use client";

import BrandingEditor from "../../components/BrandingEditor";

export function DesignScreen() {
  return (
    <div className="flex h-full flex-col overflow-hidden bg-canvas-soft">
      <BrandingEditor />
    </div>
  );
}

export default DesignScreen;
