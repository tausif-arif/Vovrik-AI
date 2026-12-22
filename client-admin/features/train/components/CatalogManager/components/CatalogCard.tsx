"use client";

import { ExternalLink, FileText, Pencil, Sparkles, Trash2 } from "lucide-react";
import type { CatalogItem } from "../../../query/queries";

interface CatalogCardProps {
  item: CatalogItem;
  isDeleting: boolean;
  onEdit: (item: CatalogItem) => void;
  onDelete: (id: string) => void;
}

export function CatalogCard({ item, isDeleting, onEdit, onDelete }: CatalogCardProps) {
  const thumb = item.media?.[0]?.url || item.attributes?.image_url;
  const pageUrl = item.contact?.website || item.attributes?.url || item.attributes?.website;
  const hasKnowledge = Boolean(item.attributes?.knowledge);
  const priceText =
    item.price_min !== undefined && item.price_min !== null
      ? `${item.currency || "₹"} ${item.price_min}`
      : item.price_state === "on_request"
      ? "On request"
      : "No fixed price";

  return (
    <div className="rounded-lg bg-canvas border border-hairline p-4 md:p-5 flex flex-col justify-between hover:border-hairline-strong transition-colors">
      <div>
        <div className="flex items-start justify-between gap-2 mb-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-full bg-canvas-soft px-2 py-0.5 text-[10px] font-semibold text-body border border-hairline">
              {item.entity_type || "Offering"}
            </span>
            <span className="rounded-full bg-primary-subtle text-primary px-2 py-0.5 text-[10px] font-semibold flex items-center gap-1">
              <Sparkles className="h-2.5 w-2.5" />
              <span>AI Active</span>
            </span>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            <button
              onClick={() => onEdit(item)}
              className="p-1 text-mute hover:text-ink transition-colors cursor-pointer"
              title="Edit offering"
            >
              <Pencil className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => onDelete(item.id)}
              disabled={isDeleting}
              className="p-1 text-mute hover:text-error transition-colors cursor-pointer"
              title="Delete offering"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="flex items-start gap-3">
          {thumb ? (
            <img
              src={thumb}
              alt={item.name}
              className="w-14 h-12 rounded-sm object-contain bg-canvas-soft border border-hairline shrink-0"
            />
          ) : null}
          <div className="min-w-0 flex-1">
            <h4 className="text-sm font-bold text-ink line-clamp-1">{item.name}</h4>
            <p className="text-xs text-body mt-1 line-clamp-2 leading-relaxed">
              {item.description || "No description provided."}
            </p>
          </div>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-2 text-[11px] text-mute">
          {pageUrl ? (
            <a
              href={pageUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-primary hover:underline truncate max-w-[200px]"
            >
              <ExternalLink className="h-3 w-3 shrink-0" />
              <span className="truncate">{pageUrl.replace(/^https?:\/\//, "")}</span>
            </a>
          ) : null}
          {hasKnowledge ? (
            <span className="inline-flex items-center gap-1 rounded bg-canvas-soft px-1.5 py-0.5 border border-hairline text-[10px]">
              <FileText className="h-2.5 w-2.5" /> Knowledge attached
            </span>
          ) : null}
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-hairline flex items-center justify-between">
        <div>
          <span className="text-[10px] text-mute uppercase font-semibold">Pricing</span>
          <p className="text-xs font-semibold text-ink">{priceText}</p>
        </div>
        <span className="text-[10px] text-mute font-mono">ID: {item.id.slice(0, 6)}</span>
      </div>
    </div>
  );
}
