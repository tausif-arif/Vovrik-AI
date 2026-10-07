"use client";

import SettingsPanel from "../../components/SettingsPanel";

export function SettingsScreen() {
  return (
    <div className="flex h-full flex-col overflow-hidden bg-canvas-soft">
      <SettingsPanel />
    </div>
  );
}

export default SettingsScreen;
