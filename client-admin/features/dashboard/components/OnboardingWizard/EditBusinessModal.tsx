"use client";

import { useState } from "react";
import { X } from "lucide-react";

interface EditBusinessModalProps {
  initialName: string;
  initialType: string;
  initialDescription: string;
  initialGreeting: string;
  initialColor: string;
  onClose: () => void;
  onSave: (data: {
    name: string;
    type: string;
    description: string;
    greeting: string;
    color: string;
  }) => void;
}

export function EditBusinessModal({
  initialName,
  initialType,
  initialDescription,
  initialGreeting,
  initialColor,
  onClose,
  onSave,
}: EditBusinessModalProps) {
  const [name, setName] = useState(initialName);
  const [type, setType] = useState(initialType);
  const [description, setDescription] = useState(initialDescription);
  const [greeting, setGreeting] = useState(initialGreeting);
  const [color, setColor] = useState(initialColor);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    onSave({
      name: name.trim(),
      type: type.trim(),
      description: description.trim(),
      greeting: greeting.trim(),
      color: color.trim(),
    });
  };

  return (
    <div className="fixed inset-0 z-50 bg-ink/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="w-full max-w-md p-6 rounded-lg border border-hairline bg-canvas shadow-level-5 animate-in zoom-in-95 duration-150">
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-semibold text-ink text-base">Edit Business Details</h3>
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
            <label className="text-xs font-medium text-body block mb-1.5">Business Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full h-10 px-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
              required
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Inferred Category / Domain</label>
            <input
              type="text"
              value={type}
              onChange={(e) => setType(e.target.value)}
              placeholder="e.g. Manufacturing & Infrastructure"
              className="w-full h-10 px-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Description</label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full p-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink resize-none transition"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Welcome Greeting</label>
            <textarea
              rows={2}
              value={greeting}
              onChange={(e) => setGreeting(e.target.value)}
              className="w-full p-3 rounded-sm border border-hairline bg-canvas text-sm text-ink placeholder:text-mute focus:outline-none focus:border-ink resize-none transition"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-body block mb-1.5">Brand Accent Color</label>
            <div className="flex items-center gap-3">
              <input
                type="color"
                value={color}
                onChange={(e) => setColor(e.target.value)}
                className="w-8 h-8 rounded-sm cursor-pointer border border-hairline p-0.5 bg-canvas"
              />
              <span className="label-mono uppercase text-ink">{color}</span>
            </div>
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
              Save Changes
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
