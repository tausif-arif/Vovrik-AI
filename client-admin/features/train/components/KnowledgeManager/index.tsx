"use client";

import { BookOpen, Loader2, Plus, Search } from "lucide-react";
import { KnowledgeCard } from "./components/KnowledgeCard";
import { KnowledgeDocModal } from "./components/KnowledgeDocModal";
import { useKnowledgeManager } from "./hooks/useKnowledgeManager";

export default function KnowledgeManager() {
  const mgr = useKnowledgeManager();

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
              placeholder="Search documents and FAQ entries..."
              className="w-full h-9 rounded-sm bg-canvas border border-hairline pl-9 pr-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink transition-all"
            />
          </div>

          <button
            onClick={mgr.openCreateModal}
            className="flex items-center justify-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Add Knowledge Doc</span>
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 md:p-8">
        <div className="max-w-7xl mx-auto">
          {mgr.isLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-mute" />
            </div>
          ) : mgr.filteredDocs.length === 0 ? (
            <div className="rounded-lg bg-canvas border border-hairline p-10 text-center max-w-md mx-auto my-12">
              <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-canvas-soft border border-hairline">
                <BookOpen className="h-5 w-5 text-mute" />
              </div>
              <h3 className="text-sm font-bold text-ink">No Documents Indexed</h3>
              <p className="mt-1 text-xs text-body leading-relaxed">
                Add company policies, FAQs, or support articles so your agent can cite them when answering visitors.
              </p>
              <button
                onClick={mgr.openCreateModal}
                className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all cursor-pointer"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Add Your First Doc</span>
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {mgr.filteredDocs.map((doc) => (
                <KnowledgeCard
                  key={doc.id}
                  doc={doc}
                  isDeleting={mgr.isDeleting}
                  onEdit={mgr.openEditModal}
                  onDelete={mgr.deleteDoc}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      <KnowledgeDocModal
        open={mgr.isModalOpen}
        onOpenChange={mgr.setIsModalOpen}
        editingId={mgr.editingId}
        title={mgr.title}
        setTitle={mgr.setTitle}
        text={mgr.text}
        setText={mgr.setText}
        loadingDoc={mgr.loadingDoc}
        isSaving={mgr.isSaving}
        onSubmit={mgr.handleSubmit}
      />
    </div>
  );
}
