"use client";

import { Edit3 } from "lucide-react";

interface ReviewProfileCardProps {
  businessName: string;
  businessType: string;
  businessDescription: string;
  brandColor: string;
  url: string;
  offeringsCount: number;
  chipsCount: number;
  pagesCount: number;
  onEditBusiness: () => void;
}

export function ReviewProfileCard({
  businessName,
  businessType,
  businessDescription,
  brandColor,
  url,
  offeringsCount,
  chipsCount,
  pagesCount,
  onEditBusiness,
}: ReviewProfileCardProps) {
  return (
    <section className="rounded-xl border border-hairline bg-canvas p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 mb-1.5">
            <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-sm bg-canvas-soft border border-hairline text-body">
              {businessType}
            </span>
            {url ? (
              <span className="text-[11px] font-mono text-mute truncate max-w-[220px]">{url}</span>
            ) : null}
            <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-mute">
              <span
                className="w-2.5 h-2.5 rounded-full border border-hairline"
                style={{ backgroundColor: brandColor || "#2563EB" }}
              />
              {brandColor}
            </span>
          </div>
          <h2 className="text-lg font-semibold text-ink tracking-tight truncate">
            {businessName || "Workspace Agent"}
          </h2>
        </div>
        <button
          type="button"
          onClick={onEditBusiness}
          className="shrink-0 inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1.5 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft text-ink transition cursor-pointer"
        >
          <Edit3 className="w-3.5 h-3.5 text-mute" />
          <span>Edit Profile</span>
        </button>
      </div>
      <p className="text-xs text-body mt-2 leading-relaxed">
        {businessDescription || "Business profile and greeting extracted from source."}
      </p>
      <div className="grid grid-cols-3 gap-3 mt-4 pt-3.5 border-t border-hairline text-xs">
        <div>
          <span className="text-mute block text-[11px]">Offerings</span>
          <span className="font-semibold text-ink">{offeringsCount}</span>
        </div>
        <div>
          <span className="text-mute block text-[11px]">Quick Replies</span>
          <span className="font-semibold text-ink">{chipsCount}</span>
        </div>
        <div>
          <span className="text-mute block text-[11px]">Indexed Pages</span>
          <span className="font-semibold text-ink">{pagesCount}</span>
        </div>
      </div>
    </section>
  );
}
