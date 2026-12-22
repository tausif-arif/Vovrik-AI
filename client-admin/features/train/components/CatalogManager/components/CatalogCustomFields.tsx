"use client";

import { Plus, Trash2 } from "lucide-react";
import type { CatalogFormState } from "../hooks/useCatalogManager";

interface CatalogCustomFieldsProps {
  form: CatalogFormState;
  updateField: <K extends keyof CatalogFormState>(k: K, v: CatalogFormState[K]) => void;
}

export function CatalogCustomFields({ form, updateField }: CatalogCustomFieldsProps) {
  return (
    <div className="space-y-3.5">
      <div>
        <label className="block text-[11px] font-semibold uppercase text-body mb-1">
          Offering Knowledge / Details / FAQs (optional)
        </label>
        <textarea
          rows={3}
          value={form.knowledge}
          onChange={(e) => updateField("knowledge", e.target.value)}
          placeholder="Add usage notes, specs, eligibility, limits, or steps for the AI..."
          className="w-full rounded-sm bg-canvas border border-hairline p-2.5 text-xs text-ink focus:outline-none focus:border-ink"
        />
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label className="text-[11px] font-semibold uppercase text-body">Custom Fields (optional)</label>
          <button
            type="button"
            onClick={() => updateField("customAttrs", [...form.customAttrs, { key: "", value: "" }])}
            className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline cursor-pointer"
          >
            <Plus className="h-3 w-3" /> Add field
          </button>
        </div>
        {form.customAttrs.map((row, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <input
              type="text"
              placeholder="Key (e.g. formats)"
              value={row.key}
              onChange={(e) => {
                const next = [...form.customAttrs];
                next[idx] = { ...row, key: e.target.value };
                updateField("customAttrs", next);
              }}
              className="w-1/3 h-8 rounded-sm border border-hairline px-2.5 text-xs bg-canvas"
            />
            <input
              type="text"
              placeholder="Value (e.g. JPG, PNG, WebP)"
              value={row.value}
              onChange={(e) => {
                const next = [...form.customAttrs];
                next[idx] = { ...row, value: e.target.value };
                updateField("customAttrs", next);
              }}
              className="flex-1 h-8 rounded-sm border border-hairline px-2.5 text-xs bg-canvas"
            />
            <button
              type="button"
              onClick={() => updateField("customAttrs", form.customAttrs.filter((_, i) => i !== idx))}
              className="p-1 text-mute hover:text-error cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
