"use client";

import { Loader2, Plus, Search, ShoppingBag } from "lucide-react";
import { CatalogCard } from "./components/CatalogCard";
import { CatalogFormModal } from "./components/CatalogFormModal";
import { useCatalogManager } from "./hooks/useCatalogManager";

export default function CatalogManager() {
  const mgr = useCatalogManager();

  return (
    <div className="flex h-full flex-col bg-canvas-soft overflow-hidden">
      <div className="p-4 md:px-8 border-b border-hairline bg-canvas shrink-0">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-mute" />
            <input
              type="text"
              value={mgr.search}
              onChange={(e) => mgr.setSearch(e.target.value)}
              placeholder="Search products, tools, services, or plans..."
              className="w-full h-9 rounded-sm bg-canvas border border-hairline pl-9 pr-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink transition-all"
            />
          </div>

          <button
            onClick={mgr.openCreateModal}
            className="flex items-center justify-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add Catalog Offering</span>
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 md:p-8">
        <div className="max-w-7xl mx-auto">
          {mgr.isLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-mute" />
            </div>
          ) : mgr.filteredItems.length === 0 ? (
            <div className="rounded-lg bg-canvas border border-hairline p-10 text-center max-w-md mx-auto my-12">
              <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft border border-hairline">
                <ShoppingBag className="h-5 w-5 text-mute" />
              </div>
              <h3 className="text-sm font-bold text-ink">No Catalog Offerings Yet</h3>
              <p className="mt-1 text-xs text-body leading-relaxed">
                Add products, tools, services, or events with optional URLs, images, pricing, and custom knowledge.
              </p>
              <button
                onClick={mgr.openCreateModal}
                className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add First Offering</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {mgr.filteredItems.map((item) => (
                <CatalogCard
                  key={item.id}
                  item={item}
                  isDeleting={mgr.isDeleting}
                  onEdit={mgr.openEditModal}
                  onDelete={mgr.deleteItem}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      <CatalogFormModal
        open={mgr.isModalOpen}
        onOpenChange={mgr.setIsModalOpen}
        form={mgr.form}
        setForm={mgr.setForm}
        isSaving={mgr.isSaving}
        onSubmit={mgr.handleSave}
      />
    </div>
  );
}
