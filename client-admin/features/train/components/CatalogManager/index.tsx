"use client";

import { useState } from "react";
import { Plus, Search, Edit2, Trash2, Loader2 } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";

interface CatalogItem {
  id: string;
  name: string;
  description: string;
  price?: number;
  category: string;
  meta?: Record<string, any>;
}

export default function CatalogManager() {
  const [search, setSearch] = useState("");
  const [isAddDialogOpen, setIsAddDialogOpen] = useState(false);
  
  const [newItemName, setNewItemName] = useState("");
  const [newItemDescription, setNewItemDescription] = useState("");
  const [newItemCategory, setNewItemCategory] = useState("");
  const [newItemPrice, setNewItemPrice] = useState("");

  const queryClient = useQueryClient();

  const { data: items = [], isLoading } = useQuery<CatalogItem[]>({
    queryKey: ["catalog"],
    queryFn: () => fetchApi("/admin/catalog"),
  });

  const createMutation = useMutation({
    mutationFn: (item: { name: string; description: string; category: string; price?: number }) =>
      fetchApi("/admin/catalog", {
        method: "POST",
        body: JSON.stringify(item),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["catalog"] });
      setIsAddDialogOpen(false);
      setNewItemName("");
      setNewItemDescription("");
      setNewItemCategory("");
      setNewItemPrice("");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      fetchApi(`/admin/catalog/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["catalog"] });
    },
  });

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate({
      name: newItemName,
      description: newItemDescription,
      category: newItemCategory,
      price: newItemPrice ? parseFloat(newItemPrice) : undefined,
    });
  };

  const filteredItems = items.filter(
    (item) =>
      item.name.toLowerCase().includes(search.toLowerCase()) ||
      item.description.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="border-b border-hairline bg-canvas p-lg">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-display-md text-ink">Catalog</h1>
            <p className="mt-xs text-sm text-body">Manage your products and services</p>
          </div>
          <Dialog.Root open={isAddDialogOpen} onOpenChange={setIsAddDialogOpen}>
            <Dialog.Trigger asChild>
              <button className="flex items-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90">
                <Plus className="h-4 w-4" />
                Add Item
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 bg-ink/20 backdrop-blur-sm" />
              <Dialog.Content className="fixed left-1/2 top-1/2 w-full max-w-md -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas p-xl shadow-lg">
                <Dialog.Title className="text-display-sm text-ink">Add Catalog Item</Dialog.Title>
                <Dialog.Description className="mt-xs text-sm text-body">
                  Add a new product or service to your catalog
                </Dialog.Description>

                <form onSubmit={handleCreate} className="mt-lg space-y-md">
                  <div>
                    <label className="block text-sm font-medium text-ink">Name</label>
                    <input
                      type="text"
                      required
                      value={newItemName}
                      onChange={(e) => setNewItemName(e.target.value)}
                      className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                      placeholder="Package name"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-ink">Description</label>
                    <textarea
                      rows={3}
                      required
                      value={newItemDescription}
                      onChange={(e) => setNewItemDescription(e.target.value)}
                      className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                      placeholder="Describe this item"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-ink">Category</label>
                    <input
                      type="text"
                      required
                      value={newItemCategory}
                      onChange={(e) => setNewItemCategory(e.target.value)}
                      className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                      placeholder="e.g., tour, hotel, package"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-ink">Price</label>
                    <input
                      type="number"
                      step="0.01"
                      value={newItemPrice}
                      onChange={(e) => setNewItemPrice(e.target.value)}
                      className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
                      placeholder="0.00"
                    />
                  </div>

                  <div className="mt-xl flex justify-end gap-sm">
                    <Dialog.Close asChild>
                      <button type="button" className="rounded-pill px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft">
                        Cancel
                      </button>
                    </Dialog.Close>
                    <button 
                      type="submit" 
                      disabled={createMutation.isPending}
                      className="flex items-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
                    >
                      {createMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                      Add Item
                    </button>
                  </div>
                </form>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        </div>

        {/* Search */}
        <div className="relative mt-lg">
          <Search className="absolute left-sm top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search catalog..."
            className="w-full rounded-pill border border-hairline bg-canvas py-xs pl-xl pr-md text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
          />
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto">
        {isLoading ? (
          <div className="flex h-full flex-col items-center justify-center p-4xl">
             <Loader2 className="h-8 w-8 text-link animate-spin" />
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center p-4xl">
            <div className="rounded-lg bg-canvas-soft p-3xl text-center">
              <div className="mx-auto mb-md flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
                <Plus className="h-6 w-6 text-mute" />
              </div>
              <p className="text-base font-medium text-ink">No catalog items found</p>
              <p className="mt-xs text-sm text-body">
                Add your first product or service to get started
              </p>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-hairline">
            {filteredItems.map((item) => (
              <div key={item.id} className="p-lg hover:bg-canvas-soft transition-colors">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-sm">
                      <h3 className="font-medium text-ink">{item.name}</h3>
                      <span className="rounded-pill bg-canvas-soft border border-hairline px-sm py-xxs text-xs text-body">
                        {item.category}
                      </span>
                    </div>
                    <p className="mt-xs text-sm text-body">{item.description}</p>
                    {item.price && (
                      <p className="mt-xs text-sm font-medium text-ink">
                        ${item.price}
                      </p>
                    )}
                  </div>
                  <div className="flex gap-xs">
                    <button 
                      onClick={() => deleteMutation.mutate(item.id)}
                      disabled={deleteMutation.isPending}
                      className="rounded-sm p-xs text-body hover:bg-canvas-soft hover:text-error disabled:opacity-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
