"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { Loader2, X } from "lucide-react";
import type { CatalogFormState } from "../hooks/useCatalogManager";
import { CatalogCoreFields } from "./CatalogCoreFields";
import { CatalogCustomFields } from "./CatalogCustomFields";

interface CatalogFormModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  form: CatalogFormState;
  setForm: React.Dispatch<React.SetStateAction<CatalogFormState>>;
  isSaving: boolean;
  onSubmit: (e: React.FormEvent) => void;
}

export function CatalogFormModal({
  open,
  onOpenChange,
  form,
  setForm,
  isSaving,
  onSubmit,
}: CatalogFormModalProps) {
  const updateField = <K extends keyof CatalogFormState>(k: K, v: CatalogFormState[K]) =>
    setForm((prev) => ({ ...prev, [k]: v }));

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/25 backdrop-blur-xs" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-xl max-h-[90vh] overflow-y-auto -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas border border-hairline p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-ink">
              {form.editingId ? "Edit Catalog Offering" : "Add Catalog Offering"}
            </h3>
            <Dialog.Close asChild>
              <button className="text-mute hover:text-ink cursor-pointer p-1">
                <X className="h-4 w-4" />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={onSubmit} className="space-y-3.5">
            <CatalogCoreFields form={form} updateField={updateField} />
            <CatalogCustomFields form={form} updateField={updateField} />

            <div className="flex justify-end gap-2 pt-2">
              <Dialog.Close asChild>
                <button type="button" className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink cursor-pointer">
                  Cancel
                </button>
              </Dialog.Close>
              <button
                type="submit"
                disabled={isSaving || !form.name.trim()}
                className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover disabled:opacity-50 cursor-pointer"
              >
                {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
                <span>{form.editingId ? "Update Offering" : "Save Offering"}</span>
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
