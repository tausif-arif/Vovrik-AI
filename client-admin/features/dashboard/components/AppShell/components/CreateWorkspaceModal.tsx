"use client";

import { Loader2, Plus } from "lucide-react";

interface CreateWorkspaceModalProps {
  isOpen: boolean;
  name: string;
  isCreating: boolean;
  onNameChange: (value: string) => void;
  onClose: () => void;
  onSubmit: (e: React.FormEvent) => void;
}

export function CreateWorkspaceModal({
  isOpen,
  name,
  isCreating,
  onNameChange,
  onClose,
  onSubmit,
}: CreateWorkspaceModalProps) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/30 backdrop-blur-xs p-4">
      <div className="w-full max-w-md rounded-lg bg-canvas p-6 border border-hairline">
        <h2 className="text-lg font-bold text-ink">Create New Workspace</h2>
        <p className="mt-1 text-xs text-body">
          Provision an independent AI Agent for a new domain or product line.
        </p>

        <form onSubmit={onSubmit} className="mt-5 space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1.5">
              Workspace / Business Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => onNameChange(e.target.value)}
              placeholder="e.g. Acme SaaS"
              className="w-full rounded-sm bg-canvas px-3.5 py-2 text-sm text-ink border border-hairline placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
              autoFocus
              disabled={isCreating}
            />
          </div>
          <div className="flex gap-2 justify-end pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink transition-colors cursor-pointer"
              disabled={isCreating}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!name.trim() || isCreating}
              className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all disabled:opacity-50 cursor-pointer"
            >
              {isCreating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              Create Workspace
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
