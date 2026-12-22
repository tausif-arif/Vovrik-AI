"use client";

import { ChevronRight, Package, Search } from "lucide-react";
import type { OfferingItem } from "../../types";

interface SimulatorHomeViewProps {
  businessName: string;
  greeting: string;
  effectiveColor: string;
  avatarInitials: string;
  chips: string[];
  offerings: OfferingItem[];
  onGoToChat: () => void;
  onChipClick: (chip: string) => void;
  onOfferingClick: (item: OfferingItem) => void;
}

export function SimulatorHomeView({
  businessName,
  greeting,
  effectiveColor,
  avatarInitials,
  chips,
  offerings,
  onGoToChat,
  onChipClick,
  onOfferingClick,
}: SimulatorHomeViewProps) {
  return (
    <div className="flex-1 overflow-y-auto relative">
      <div className="p-4 space-y-3">
        <div className="flex items-center gap-3 py-1">
          <div
            className="w-10 h-10 rounded-full flex items-center justify-center text-white font-semibold text-sm shrink-0"
            style={{ backgroundColor: effectiveColor }}
          >
            {avatarInitials}
          </div>
          <div className="min-w-0">
            <h3 className="font-semibold text-sm text-ink leading-snug">{greeting || "Hi there!"}</h3>
            <p className="text-[11px] text-mute leading-snug mt-0.5 line-clamp-2">
              Ask questions or explore offerings from {businessName || "our team"}.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onGoToChat}
          className="w-full bg-white border border-hairline rounded-lg p-2.5 flex items-center justify-between text-xs text-body hover:border-ink transition cursor-pointer"
        >
          <span className="flex items-center gap-2 truncate">
            <Search className="w-3.5 h-3.5 text-mute shrink-0" />
            <span className="truncate">Ask anything about {businessName || "us"}...</span>
          </span>
          <ChevronRight className="w-4 h-4 text-mute shrink-0" />
        </button>

        {chips.length > 0 ? (
          <div className="bg-white border border-hairline rounded-xl p-3 space-y-2">
            <div className="text-[10px] font-semibold text-mute uppercase tracking-wider">Quick Inquiries</div>
            <div className="flex flex-wrap gap-1.5">
              {chips.slice(0, 5).map((chip, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onChipClick(chip)}
                  className="text-[11px] px-2.5 py-1 rounded-full bg-canvas-soft hover:bg-ink hover:text-white text-ink border border-hairline transition font-medium cursor-pointer"
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        {offerings.length > 0 ? (
          <div className="bg-white border border-hairline rounded-xl p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-semibold text-mute uppercase tracking-wider">Offerings</span>
              <span className="text-[10px] text-mute">{offerings.length}</span>
            </div>
            <div className="flex gap-2.5 overflow-x-auto pb-1">
              {offerings.slice(0, 6).map((item, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onOfferingClick(item)}
                  className="shrink-0 w-36 text-left rounded-lg border border-hairline bg-white hover:border-ink transition overflow-hidden flex flex-col cursor-pointer"
                >
                  <div className="w-full h-18 bg-canvas-soft flex items-center justify-center overflow-hidden border-b border-hairline">
                    {item.image_url ? (
                      <img src={item.image_url} alt={item.name} className="w-full h-full object-cover" />
                    ) : (
                      <Package className="w-4 h-4 text-mute" />
                    )}
                  </div>
                  <div className="p-2 flex-1">
                    <div className="text-[11px] font-semibold text-ink line-clamp-1">{item.name}</div>
                    <div className="text-[10px] text-mute line-clamp-2 mt-0.5 leading-tight">
                      {item.description || "View details"}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
