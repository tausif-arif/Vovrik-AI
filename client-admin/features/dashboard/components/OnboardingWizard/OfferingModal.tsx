"use client";

import { useState } from "react";
import { X } from "lucide-react";
import { OfferingItem } from "./types";

interface OfferingModalProps {
  initialItem?: OfferingItem | null;
  onClose: () => void;
  onSave: (item: OfferingItem) => void;
}

export function OfferingModal({
  initialItem,
  onClose,
  onSave,
}: OfferingModalProps) {
  const [name, setName] = useState(initialItem?.name || "");
  const [type, setType] = useState(initialItem?.type || "Product");
  const [description, setDescription] = useState(initialItem?.description || "");
  const [imageUrl, setImageUrl] = useState(initialItem?.image_url || "");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    onSave({
      name: name.trim(),
      type: type.trim() || "Product",
      description: description.trim(),
      image_url: imageUrl.trim() || null,
      attributes: initialItem?.attributes || {},
    });
  };

  return (
    <div className="fixed inset-0 z-50 bg-ink/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="w-full max-w-md p-6 rounded-lg border border-hairline bg-canvas shadow-level-5 animate-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-semibold text-ink text-base">
            {initialItem ? "Edit Offering Card" : "Add Offering Card"}
          </h3>
          <button 
            onClick={onClose} 
            className="text-mute hover:text-ink transition cursor-pointer"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Offering Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. 550D TMT Bar"
              className="w-full h-10 px-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
              required
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Type / Category</label>
            <input
              type="text"
              value={type}
              onChange={(e) => setType(e.target.value)}
              placeholder="e.g. Grade, Service, Package"
              className="w-full h-10 px-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Summary of specifications or details..."
              className="w-full p-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink resize-none transition"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Image URL (Optional)</label>
            <input
              type="url"
              value={imageUrl}
              onChange={(e) => setImageUrl(e.target.value)}
              placeholder="https://.../product.jpg"
              className="w-full h-10 px-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
            />
            <p className="label-mono text-mute mt-1">Leave empty to use clean icon badge</p>
          </div>

          <div className="flex gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 h-9 rounded-sm border border-hairline bg-canvas hover:bg-canvas-soft-2 text-xs font-medium text-ink transition cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="flex-1 h-9 rounded-sm bg-ink hover:bg-[#383838] text-xs font-medium text-white transition cursor-pointer"
            >
              Save Offering
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
