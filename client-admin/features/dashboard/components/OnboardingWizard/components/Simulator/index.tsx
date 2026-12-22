"use client";

import { X } from "lucide-react";
import type { OfferingItem } from "../../types";
import { useSimulatorState } from "./hooks/useSimulatorState";
import { SimulatorChatView } from "./SimulatorChatView";
import { SimulatorHomeView } from "./SimulatorHomeView";
import { SimulatorSiteShell } from "./SimulatorSiteShell";

interface SimulatorProps {
  businessName: string;
  greeting: string;
  brandColor: string;
  chips: string[];
  offerings: OfferingItem[];
  chatMessages: Array<{ role: "assistant" | "user"; text: string }>;
  onSendMessage: (text: string) => void;
  isSendingMessage: boolean;
  siteUrl?: string;
}

const NEUTRAL_COLORS = new Set(["", "#2563EB", "#2563eb", "#171717", "#000000", "#FFFFFF", "#ffffff"]);

export function WidgetSimulator({
  businessName,
  greeting,
  brandColor,
  chips,
  offerings,
  chatMessages,
  onSendMessage,
  isSendingMessage,
  siteUrl,
}: SimulatorProps) {
  const sim = useSimulatorState(onSendMessage);
  const hasBrandColor = Boolean(brandColor && !NEUTRAL_COLORS.has(brandColor.trim()));
  const effectiveColor = hasBrandColor ? brandColor.trim() : "#2563eb";
  const surfaceBg = hasBrandColor
    ? `linear-gradient(180deg, ${effectiveColor}12 0%, #f8fafc 45%, #ffffff 100%)`
    : "linear-gradient(180deg, #eff6ff 0%, #f8fafc 48%, #ffffff 100%)";

  const avatarInitials = businessName ? businessName.trim().slice(0, 2).toUpperCase() : "AI";
  const displayDomain = siteUrl ? siteUrl.replace(/^https?:\/\//, "").replace(/\/$/, "") : "preview.local";

  const innerFrame = (
    <div className="w-full h-full flex flex-col" style={{ background: surfaceBg }}>
      <div className="px-4 py-3 flex items-center justify-between text-white shrink-0" style={{ backgroundColor: effectiveColor }}>
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-full bg-white/20 flex items-center justify-center font-semibold text-xs shrink-0">
            {avatarInitials}
          </div>
          <div className="min-w-0">
            <div className="font-semibold text-xs truncate">{businessName || "Support Assistant"}</div>
            <div className="text-[10px] text-white/80">Online preview</div>
          </div>
        </div>
        {sim.viewMode === "website" ? (
          <button type="button" onClick={() => sim.setIsOpen(false)} className="p-1 text-white/80 hover:text-white cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        ) : null}
      </div>

      {sim.activeTab === "home" ? (
        <SimulatorHomeView
          businessName={businessName}
          greeting={greeting}
          effectiveColor={effectiveColor}
          avatarInitials={avatarInitials}
          chips={chips}
          offerings={offerings}
          onGoToChat={() => sim.setActiveTab("chat")}
          onChipClick={sim.handleChipClick}
          onOfferingClick={sim.handleOfferingClick}
        />
      ) : (
        <SimulatorChatView
          effectiveColor={effectiveColor}
          chips={chips}
          chatMessages={chatMessages}
          inputText={sim.inputText}
          setInputText={sim.setInputText}
          isSendingMessage={isSendingMessage}
          onChipClick={sim.handleChipClick}
          onSend={sim.handleSend}
        />
      )}

      <div className="h-11 border-t border-hairline bg-white flex items-center shrink-0">
        {(["home", "chat"] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => sim.setActiveTab(tab)}
            className="flex-1 h-full border-t-2 text-xs font-medium capitalize transition cursor-pointer"
            style={
              sim.activeTab === tab
                ? { borderTopColor: effectiveColor, color: effectiveColor }
                : { borderTopColor: "transparent", color: "#6b7280" }
            }
          >
            {tab}
          </button>
        ))}
      </div>
    </div>
  );

  return (
    <div className="w-full flex flex-col items-center">
      <div className="w-full flex items-center justify-between mb-2.5">
        <span className="text-xs font-semibold text-body">Live Widget Preview</span>
        <div className="flex bg-canvas border border-hairline rounded-md p-0.5">
          {(["standalone", "website"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              onClick={() => sim.setViewMode(mode)}
              className={`px-2.5 py-1 text-[11px] rounded-sm font-medium capitalize transition cursor-pointer ${
                sim.viewMode === mode ? "bg-ink text-white" : "text-body hover:text-ink"
              }`}
            >
              {mode === "standalone" ? "Widget" : "On Site"}
            </button>
          ))}
        </div>
      </div>

      {sim.viewMode === "standalone" ? (
        <div className="w-full max-w-[360px] h-[540px] rounded-xl border border-hairline bg-canvas shadow-sm overflow-hidden">
          {innerFrame}
        </div>
      ) : (
        <SimulatorSiteShell
          displayDomain={displayDomain}
          siteUrl={siteUrl}
          isOpen={sim.isOpen}
          effectiveColor={effectiveColor}
          onToggleOpen={() => sim.setIsOpen(!sim.isOpen)}
        >
          {innerFrame}
        </SimulatorSiteShell>
      )}
    </div>
  );
}
