"use client";

import { ExternalLink, Package, Pencil, Plus, Trash2 } from "lucide-react";
import type { OfferingItem } from "../types";

interface ReviewOfferingsSectionProps {
  offerings: OfferingItem[];
  onOpenModal: (idx: number | null) => void;
  onDelete: (idx: number) => void;
}

export function ReviewOfferingsSection({ offerings, onOpenModal, onDelete }: ReviewOfferingsSectionProps) {
  return (
    <section className="rounded-xl border border-hairline bg-canvas p-5">
      <div className="flex items-center justify-between mb-3.5">
        <div>
          <h3 className="text-xs font-semibold text-ink uppercase tracking-wider">
            Catalog Offerings ({offerings.length})
          </h3>
          <p className="text-[11px] text-mute mt-0.5">
            Products, tools, or services surfaced in chat responses.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onOpenModal(null)}
          className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1.5 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft text-ink transition cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add</span>
        </button>
      </div>

      {offerings.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-80 overflow-y-auto pr-1">
          {offerings.map((item, idx) => {
            const itemUrl = item.attributes?.url;
            const showPrice = item.price_min !== undefined && item.price_min !== null;
            return (
              <div
                key={idx}
                className="rounded-lg border border-hairline bg-canvas p-3 flex flex-col justify-between gap-2.5"
              >
                <div className="flex items-start gap-2.5">
                  <div className="w-11 h-11 rounded-md bg-canvas-soft border border-hairline flex items-center justify-center overflow-hidden shrink-0">
                    {item.image_url ? (
                      <img src={item.image_url} alt={item.name} className="w-full h-full object-cover" />
                    ) : (
                      <Package className="w-4 h-4 text-mute" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1.5">
                      <h4 className="text-xs font-semibold text-ink truncate">{item.name}</h4>
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-sm bg-canvas-soft border border-hairline text-body shrink-0">
                        {item.type || "item"}
                      </span>
                    </div>
                    {item.description ? (
                      <p className="text-[11px] text-body line-clamp-2 mt-1 leading-relaxed">{item.description}</p>
                    ) : null}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-hairline text-[11px]">
                  <div className="flex items-center gap-2 text-mute truncate">
                    {showPrice ? (
                      <span className="font-medium text-ink">
                        {item.currency || ""} {item.price_min}
                      </span>
                    ) : null}
                    {typeof itemUrl === "string" && itemUrl.startsWith("http") ? (
                      <span className="inline-flex items-center gap-0.5 text-ink">
                        <ExternalLink className="w-3 h-3" /> Link
                      </span>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => onOpenModal(idx)}
                      className="text-mute hover:text-ink transition cursor-pointer"
                      aria-label={`Edit ${item.name}`}
                    >
                      <Pencil className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onDelete(idx)}
                      className="text-mute hover:text-error transition cursor-pointer"
                      aria-label={`Delete ${item.name}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="p-5 rounded-md border border-dashed border-hairline text-center text-xs text-mute">
          No catalog offerings extracted yet. Add one manually or refine your source URL.
        </div>
      )}
    </section>
  );
}
