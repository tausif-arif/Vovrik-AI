"use client";

import { Plus, X } from "lucide-react";

interface ReviewChipsSectionProps {
  chips: string[];
  newChipInput: string;
  setNewChipInput: (v: string) => void;
  onAddChip: () => void;
  onRemoveChip: (idx: number) => void;
}

export function ReviewChipsSection({
  chips,
  newChipInput,
  setNewChipInput,
  onAddChip,
  onRemoveChip,
}: ReviewChipsSectionProps) {
  return (
    <section className="rounded-xl border border-hairline bg-canvas p-5 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold text-ink uppercase tracking-wider">
          Quick Reply Chips ({chips.length})
        </h3>
        <span className="text-[11px] text-mute">Shown in chat</span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {chips.map((chip, idx) => (
          <span
            key={idx}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-hairline bg-canvas-soft text-xs font-medium text-ink"
          >
            <span>{chip}</span>
            <button type="button" onClick={() => onRemoveChip(idx)} className="text-mute hover:text-error cursor-pointer">
              <X className="w-3 h-3" />
            </button>
          </span>
        ))}
      </div>
      <div className="flex items-center gap-2 pt-2 border-t border-hairline">
        <input
          type="text"
          value={newChipInput}
          onChange={(e) => setNewChipInput(e.target.value)}
          placeholder="Add quick reply (e.g. Pricing)..."
          className="flex-1 h-9 px-3 rounded-md border border-hairline bg-canvas text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              onAddChip();
            }
          }}
        />
        <button
          type="button"
          onClick={onAddChip}
          disabled={!newChipInput.trim()}
          className="h-9 px-3 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft text-ink text-xs font-medium disabled:opacity-40 flex items-center gap-1 cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add</span>
        </button>
      </div>
    </section>
  );
}
