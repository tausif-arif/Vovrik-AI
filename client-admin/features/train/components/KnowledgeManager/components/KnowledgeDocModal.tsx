"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { Loader2, Plus, X } from "lucide-react";

interface KnowledgeDocModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingId: string | null;
  title: string;
  setTitle: (val: string) => void;
  text: string;
  setText: (val: string) => void;
  loadingDoc: boolean;
  isSaving: boolean;
  onSubmit: (e: React.FormEvent) => void;
}

export function KnowledgeDocModal({
  open,
  onOpenChange,
  editingId,
  title,
  setTitle,
  text,
  setText,
  loadingDoc,
  isSaving,
  onSubmit,
}: KnowledgeDocModalProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/25 backdrop-blur-xs" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-2xl max-h-[90vh] overflow-y-auto -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas border border-hairline p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-ink">
              {editingId ? "View & Edit Knowledge Document" : "Add Knowledge Document"}
            </h3>
            <Dialog.Close asChild>
              <button className="text-mute hover:text-ink cursor-pointer p-1">
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={onSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Document Title
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Return Policy, Pricing FAQ, Integration Guide"
                className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink focus:outline-none focus:border-ink"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                Knowledge Content
              </label>
              {loadingDoc ? (
                <div className="flex h-40 items-center justify-center rounded-sm border border-hairline bg-canvas-soft">
                  <Loader2 className="h-5 w-5 animate-spin text-mute" />
                </div>
              ) : (
                <textarea
                  rows={10}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Paste or edit facts, policies, URLs, FAQs, or instructions..."
                  className="w-full rounded-sm bg-canvas border border-hairline p-3 text-xs text-ink leading-relaxed focus:outline-none focus:border-ink"
                  required
                />
              )}
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Dialog.Close asChild>
                <button type="button" className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink cursor-pointer">
                  Cancel
                </button>
              </Dialog.Close>
              <button
                type="submit"
                disabled={isSaving || loadingDoc || !title.trim() || !text.trim()}
                className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover disabled:opacity-50 cursor-pointer"
              >
                {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : !editingId ? <Plus className="h-3.5 w-3.5" /> : null}
                <span>{editingId ? "Save Changes" : "Save & Index"}</span>
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
