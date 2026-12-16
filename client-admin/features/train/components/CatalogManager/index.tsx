"use client";

import { useState } from "react";
import { Plus, Search, Trash2, Loader2, X, ShoppingBag, Sparkles } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { useCatalogQuery } from "../../query/queries";
import { useCreateCatalogMutation, useDeleteCatalogMutation } from "../../query/mutations";

export default function CatalogManager() {
  const [search, setSearch] = useState("");
  const [isAddDialogOpen, setIsAddDialogOpen] = useState(false);
  
  const [newItemName, setNewItemName] = useState("");
  const [newItemDescription, setNewItemDescription] = useState("");
  const [newItemEntityType, setNewItemEntityType] = useState("offering");
  const [newItemPrice, setNewItemPrice] = useState("");
  const [newItemLocation, setNewItemLocation] = useState("");

  const { data: items = [], isLoading } = useCatalogQuery();
  const createMutation = useCreateCatalogMutation(() => {
    setIsAddDialogOpen(false);
    setNewItemName("");
    setNewItemDescription("");
    setNewItemPrice("");
    setNewItemLocation("");
  });
  const deleteMutation = useDeleteCatalogMutation();

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newItemName.trim()) return;
    const parsedPrice = newItemPrice ? parseFloat(newItemPrice) : undefined;
    createMutation.mutate({
      name: newItemName.trim(),
      description: newItemDescription.trim(),
      entity_type: newItemEntityType.trim() || "offering",
      price_min: parsedPrice,
      price_state: parsedPrice !== undefined ? "live" : "unknown",
      currency: "INR",
      location: newItemLocation.trim() ? { landmark: newItemLocation.trim() } : {},
    });
  };

  const filteredItems = items.filter(
    (item) =>
      item.name.toLowerCase().includes(search.toLowerCase()) ||
      item.description?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex h-full flex-col bg-canvas-soft overflow-hidden">
      {/* Subheader & Controls */}
      <div className="p-4 md:px-8 border-b border-hairline bg-canvas shrink-0">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-mute" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search products, services, or plans..."
              className="w-full h-9 rounded-sm bg-canvas border border-hairline pl-9 pr-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink transition-all"
            />
          </div>

          <button 
            onClick={() => setIsAddDialogOpen(true)}
            className="flex items-center justify-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add Catalog Offering</span>
          </button>
        </div>
      </div>

      {/* Offerings Grid */}
      <div className="flex-1 overflow-y-auto p-4 md:p-8">
        <div className="max-w-7xl mx-auto">
          {isLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-mute" />
            </div>
          ) : filteredItems.length === 0 ? (
            <div className="rounded-lg bg-canvas border border-hairline p-10 text-center max-w-md mx-auto my-12">
              <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft border border-hairline">
                <ShoppingBag className="h-5 w-5 text-mute" />
              </div>
              <h3 className="text-sm font-bold text-ink">No Catalog Offerings Yet</h3>
              <p className="mt-1 text-xs text-body leading-relaxed">
                Add products, services, or pricing tiers so your on-site agent can present interactive cards and convert visitors.
              </p>
              <button
                onClick={() => setIsAddDialogOpen(true)}
                className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add First Offering</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredItems.map((item) => (
                <div 
                  key={item.id} 
                  className="rounded-lg bg-canvas border border-hairline p-4 md:p-5 flex flex-col justify-between hover:border-hairline-strong transition-colors"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div className="flex items-center gap-1.5">
                        <span className="rounded-full bg-canvas-soft px-2 py-0.5 text-[10px] font-semibold text-body border border-hairline">
                          {item.entity_type || "Offering"}
                        </span>
                        <span className="rounded-full bg-primary-subtle text-primary px-2 py-0.5 text-[10px] font-semibold flex items-center gap-1">
                          <Sparkles className="h-2.5 w-2.5" />
                          <span>AI Active</span>
                        </span>
                      </div>
                      <button
                        onClick={() => deleteMutation.mutate(item.id)}
                        disabled={deleteMutation.isPending}
                        className="p-1 text-mute hover:text-error transition-colors cursor-pointer"
                        title="Delete offering"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <h4 className="text-sm font-bold text-ink line-clamp-1">{item.name}</h4>
                    <p className="text-xs text-body mt-1 line-clamp-2 leading-relaxed">
                      {item.description || "No description provided."}
                    </p>
                    {item.location && (item.location.landmark || item.location.address) && (
                      <p className="text-[11px] text-mute mt-1 line-clamp-1">
                        Location: {item.location.landmark || item.location.address}
                      </p>
                    )}
                  </div>

                  <div className="mt-4 pt-3 border-t border-hairline flex items-center justify-between">
                    <div>
                      <span className="text-[10px] text-mute uppercase font-semibold">Pricing</span>
                      <p className="text-sm font-bold text-ink">
                        {item.price_min !== undefined && item.price_min !== null
                          ? `${item.currency || "₹"} ${item.price_min}`
                          : "On request"}
                      </p>
                    </div>
                    <span className="text-[10px] text-mute font-mono">ID: {item.id.slice(0, 6)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Add Offering Dialog */}
      <Dialog.Root open={isAddDialogOpen} onOpenChange={setIsAddDialogOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-black/25 backdrop-blur-xs animate-in fade-in" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas border border-hairline p-6 animate-in zoom-in-95">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-ink">Add Catalog Offering</h3>
              <Dialog.Close asChild>
                <button className="text-mute hover:text-ink cursor-pointer p-1">
                  <X className="h-4 w-4" />
                </button>
              </Dialog.Close>
            </div>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                  Product / Service Name
                </label>
                <input
                  type="text"
                  value={newItemName}
                  onChange={(e) => setNewItemName(e.target.value)}
                  placeholder="e.g. Pro Plan, Strategic Consultation, Dental Cleaning"
                  className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                    Item Type
                  </label>
                  <input
                    type="text"
                    value={newItemEntityType}
                    onChange={(e) => setNewItemEntityType(e.target.value)}
                    placeholder="e.g. pass, stay, food, parking, product"
                    className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                    required
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                    Price (optional)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={newItemPrice}
                    onChange={(e) => setNewItemPrice(e.target.value)}
                    placeholder="e.g. 499"
                    className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                  Location / Nearby Landmark (optional)
                </label>
                <input
                  type="text"
                  value={newItemLocation}
                  onChange={(e) => setNewItemLocation(e.target.value)}
                  placeholder="e.g. Gate 2 Main Venue, 300m from Main Stage"
                  className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                  Description & Value Pitch
                </label>
                <textarea
                  rows={3}
                  value={newItemDescription}
                  onChange={(e) => setNewItemDescription(e.target.value)}
                  placeholder="Describe features, target audience, and perks for the agent to recommend..."
                  className="w-full rounded-sm bg-canvas border border-hairline p-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Dialog.Close asChild>
                  <button type="button" className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink cursor-pointer">
                    Cancel
                  </button>
                </Dialog.Close>
                <button
                  type="submit"
                  disabled={createMutation.isPending || !newItemName.trim()}
                  className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all disabled:opacity-50 cursor-pointer"
                >
                  {createMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
                  <span>Save to Catalog</span>
                </button>
              </div>
            </form>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
