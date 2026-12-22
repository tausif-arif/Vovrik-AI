"use client";

import type { CatalogFormState } from "../hooks/useCatalogManager";

interface CatalogCoreFieldsProps {
  form: CatalogFormState;
  updateField: <K extends keyof CatalogFormState>(k: K, v: CatalogFormState[K]) => void;
}

export function CatalogCoreFields({ form, updateField }: CatalogCoreFieldsProps) {
  return (
    <div className="space-y-3.5">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Name *</label>
          <input
            type="text"
            required
            value={form.name}
            onChange={(e) => updateField("name", e.target.value)}
            placeholder="e.g. Remove Background, Pro Plan"
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Type *</label>
          <input
            type="text"
            required
            value={form.entityType}
            onChange={(e) => updateField("entityType", e.target.value)}
            placeholder="e.g. tool, product, service, event"
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Page / Action URL (optional)</label>
          <input
            type="url"
            value={form.url}
            onChange={(e) => updateField("url", e.target.value)}
            placeholder="https://..."
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Image URL (optional)</label>
          <input
            type="url"
            value={form.imageUrl}
            onChange={(e) => updateField("imageUrl", e.target.value)}
            placeholder="https://.../image.png"
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Pricing Mode</label>
          <select
            value={form.priceMode}
            onChange={(e) => updateField("priceMode", e.target.value as CatalogFormState["priceMode"])}
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-2.5 text-xs text-ink focus:outline-none focus:border-ink"
          >
            <option value="none">Free / No price</option>
            <option value="fixed">Fixed / Starting price</option>
            <option value="on_request">Price on request</option>
          </select>
        </div>
        {form.priceMode === "fixed" ? (
          <div>
            <label className="block text-[11px] font-semibold uppercase text-body mb-1">Amount</label>
            <input
              type="number"
              step="0.01"
              value={form.price}
              onChange={(e) => updateField("price", e.target.value)}
              placeholder="499"
              className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
            />
          </div>
        ) : null}
        <div className={form.priceMode === "fixed" ? "" : "sm:col-span-2"}>
          <label className="block text-[11px] font-semibold uppercase text-body mb-1">Location (optional)</label>
          <input
            type="text"
            value={form.location}
            onChange={(e) => updateField("location", e.target.value)}
            placeholder="e.g. City, Gate 2, Online"
            className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
          />
        </div>
      </div>

      <div>
        <label className="block text-[11px] font-semibold uppercase text-body mb-1">Short Description</label>
        <textarea
          rows={2}
          value={form.description}
          onChange={(e) => updateField("description", e.target.value)}
          placeholder="Brief summary shown on cards..."
          className="w-full rounded-sm bg-canvas border border-hairline p-2.5 text-xs text-ink focus:outline-none focus:border-ink"
        />
      </div>
    </div>
  );
}
