"use client";

import { useState } from "react";
import { FileText, Trash2, Search, Loader2, X, Plus, BookOpen } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { useKnowledgeQuery } from "../../query/queries";
import { useUploadKnowledgeMutation, useDeleteKnowledgeMutation } from "../../query/mutations";

export default function KnowledgeManager() {
  const [search, setSearch] = useState("");
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newText, setNewText] = useState("");

  const { data: docs = [], isLoading } = useKnowledgeQuery();
  const uploadMutation = useUploadKnowledgeMutation(() => {
    setIsUploadOpen(false);
    setNewTitle("");
    setNewText("");
  });
  const deleteMutation = useDeleteKnowledgeMutation();

  const filteredDocs = docs.filter((d) => d.title.toLowerCase().includes(search.toLowerCase()));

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
              placeholder="Search documents and FAQ entries..."
              className="w-full h-9 rounded-sm bg-canvas border border-hairline pl-9 pr-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink transition-all"
            />
          </div>

          <button 
            onClick={() => setIsUploadOpen(true)}
            className="flex items-center justify-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add Knowledge Doc</span>
          </button>
        </div>
      </div>

      {/* Document Grid */}
      <div className="flex-1 overflow-y-auto p-4 md:p-8">
        <div className="max-w-7xl mx-auto">
          {isLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-mute" />
            </div>
          ) : filteredDocs.length === 0 ? (
            <div className="rounded-lg bg-canvas border border-hairline p-10 text-center max-w-md mx-auto my-12">
              <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft border border-hairline">
                <BookOpen className="h-5 w-5 text-mute" />
              </div>
              <h3 className="text-sm font-bold text-ink">No Documents Indexed</h3>
              <p className="mt-1 text-xs text-body leading-relaxed">
                Add company policies, FAQs, or support articles so your agent can cite them when answering visitors.
              </p>
              <button
                onClick={() => setIsUploadOpen(true)}
                className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add Your First Doc</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredDocs.map((doc) => (
                <div 
                  key={doc.id} 
                  className="rounded-lg bg-canvas border border-hairline p-4 md:p-5 flex flex-col justify-between hover:border-hairline-strong transition-colors"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <div className="p-1.5 rounded-sm bg-canvas-soft text-ink border border-hairline">
                          <FileText className="h-4 w-4" />
                        </div>
                        <span className="rounded-full bg-success-subtle text-success px-2 py-0.5 text-[10px] font-semibold">
                          Active & Indexed
                        </span>
                      </div>
                      <button
                        onClick={() => deleteMutation.mutate(doc.id)}
                        disabled={deleteMutation.isPending}
                        className="p-1 text-mute hover:text-error transition-colors cursor-pointer"
                        title="Delete document"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <h4 className="text-sm font-bold text-ink line-clamp-1">{doc.title}</h4>
                    <p className="text-[11px] text-body mt-1">
                      {doc.chunks || 1} semantic vector chunks stored for RAG inference.
                    </p>
                  </div>

                  <div className="mt-4 pt-3 border-t border-hairline flex items-center justify-between text-[10px] text-mute">
                    <span>ID: {doc.id.slice(0, 8)}</span>
                    <span>{new Date(doc.created_at || Date.now()).toLocaleDateString()}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Add Document Dialog */}
      <Dialog.Root open={isUploadOpen} onOpenChange={setIsUploadOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-black/25 backdrop-blur-xs animate-in fade-in" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-lg bg-canvas border border-hairline p-6 animate-in zoom-in-95">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-ink">Add Knowledge Document</h3>
              <Dialog.Close asChild>
                <button className="text-mute hover:text-ink cursor-pointer p-1">
                  <X className="h-4 w-4" />
                </button>
              </Dialog.Close>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!newTitle.trim() || !newText.trim()) return;
                uploadMutation.mutate({ title: newTitle.trim(), text: newText.trim() });
              }}
              className="space-y-4"
            >
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                  Document Title
                </label>
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Return Policy, Pricing FAQ, Integration Guide"
                  className="w-full h-9 rounded-sm bg-canvas border border-hairline px-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1">
                  Knowledge Content
                </label>
                <textarea
                  rows={6}
                  value={newText}
                  onChange={(e) => setNewText(e.target.value)}
                  placeholder="Paste documentation, FAQ content, instructions, or business policies..."
                  className="w-full rounded-sm bg-canvas border border-hairline p-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
                  required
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
                  disabled={uploadMutation.isPending || !newTitle.trim() || !newText.trim()}
                  className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all disabled:opacity-50 cursor-pointer"
                >
                  {uploadMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
                  <span>Index Document</span>
                </button>
              </div>
            </form>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
