"use client";

import { X, Sparkles, Loader2 } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { Message } from "../../hooks/useConversationList";

interface TeachAgentModalProps {
  improvingMsg: Message | null;
  onClose: () => void;
  improveText: string;
  onTextChange: (text: string) => void;
  onSave: () => void;
  isSaving: boolean;
}

export function TeachAgentModal({
  improvingMsg,
  onClose,
  improveText,
  onTextChange,
  onSave,
  isSaving,
}: TeachAgentModalProps) {
  return (
    <Dialog.Root open={!!improvingMsg} onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/30 backdrop-blur-xs animate-in fade-in" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas p-6 shadow-level-5 animate-in zoom-in-95">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <div className="p-1.5 rounded-sm bg-primary-subtle text-primary">
                <Sparkles className="h-4 w-4" />
              </div>
              <h3 className="text-base font-bold text-ink">Teach Agent Verified Answer</h3>
            </div>
            <Dialog.Close asChild>
              <button className="text-mute hover:text-ink cursor-pointer p-1">
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <p className="text-xs text-body mb-3">
            Refine the response. The agent will save this to semantic knowledge and use it for future customer queries.
          </p>

          <textarea
            rows={5}
            value={improveText}
            onChange={(e) => onTextChange(e.target.value)}
            className="w-full rounded-sm bg-canvas px-3 py-2 text-xs text-ink shadow-level-2 focus:outline-none focus:ring-2 focus:ring-primary/20 placeholder:text-mute"
            placeholder="Write the ideal accurate response..."
          />

          <div className="mt-4 flex justify-end gap-2">
            <Dialog.Close asChild>
              <button className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink cursor-pointer">
                Cancel
              </button>
            </Dialog.Close>
            <button
              onClick={onSave}
              disabled={isSaving || !improveText.trim()}
              className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover shadow-level-2 transition-all disabled:opacity-50 cursor-pointer"
            >
              {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              Save & Learn
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export default TeachAgentModal;
