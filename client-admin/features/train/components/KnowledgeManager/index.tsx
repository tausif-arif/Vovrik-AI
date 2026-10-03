"use client";

import { useState } from "react";
import { Upload, FileText, Trash2, Search, Loader2, X } from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";
import * as Dialog from "@radix-ui/react-dialog";

interface KnowledgeDoc {
  id: string;
  title: string;
  status: string;
  chunks: number;
  indexed: number;
  created_at: string;
}

export default function KnowledgeManager() {
  const [search, setSearch] = useState("");
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newText, setNewText] = useState("");
  
  const queryClient = useQueryClient();

  const { data: docs = [], isLoading } = useQuery<KnowledgeDoc[]>({
    queryKey: ["knowledge"],
    queryFn: () => fetchApi("/admin/knowledge"),
  });

  const uploadMutation = useMutation({
    mutationFn: (data: { title: string; text: string }) => 
      fetchApi("/admin/knowledge", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      setIsUploadOpen(false);
      setNewTitle("");
      setNewText("");
    }
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => fetchApi(`/admin/knowledge/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["knowledge"] })
  });

  const filteredDocs = docs.filter(d => d.title.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="border-b border-hairline bg-canvas p-lg shrink-0">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-md">
          <div>
            <h1 className="text-display-md text-ink">Knowledge Base</h1>
            <p className="mt-xs text-sm text-body">Upload documents to train your agent</p>
          </div>
          <button 
            onClick={() => setIsUploadOpen(true)}
            className="flex w-full sm:w-auto items-center justify-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90">
            <Upload className="h-4 w-4" />
            Add Knowledge
          </button>
        </div>

        {/* Search */}
        <div className="relative mt-lg">
          <Search className="absolute left-sm top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search knowledge base..."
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
        ) : filteredDocs.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center p-4xl">
            <div className="rounded-lg bg-canvas-soft p-3xl text-center">
              <div className="mx-auto mb-md flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
                <FileText className="h-6 w-6 text-mute" />
              </div>
              <p className="text-base font-medium text-ink">No documents yet</p>
              <p className="mt-xs text-sm text-body">
                Add text to train your agent
              </p>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-hairline">
            {filteredDocs.map((doc) => (
              <div key={doc.id} className="p-lg">
                <div className="flex items-start justify-between">
                  <div className="flex gap-sm">
                    <FileText className="h-5 w-5 text-mute" />
                    <div className="flex-1">
                      <h3 className="font-medium text-ink">{doc.title}</h3>
                      <p className="mt-xs text-xs text-mute">
                        Indexed chunks: {doc.indexed}/{doc.chunks} • {new Date(doc.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <button 
                    onClick={() => { if(confirm("Delete this document?")) deleteMutation.mutate(doc.id) }}
                    className="rounded-sm p-xs text-body hover:bg-canvas-soft hover:text-error">
                    {deleteMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Upload Dialog */}
      <Dialog.Root open={isUploadOpen} onOpenChange={setIsUploadOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 bg-ink/30 backdrop-blur-sm" />
          <Dialog.Content className="fixed left-1/2 top-1/2 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl bg-canvas p-lg shadow-2xl">
            <div className="flex items-center justify-between border-b border-hairline pb-md">
              <Dialog.Title className="text-lg font-semibold text-ink">Add Knowledge</Dialog.Title>
              <Dialog.Close asChild>
                <button className="rounded-sm p-xs text-mute hover:bg-canvas-soft hover:text-ink">
                  <X className="h-5 w-5" />
                </button>
              </Dialog.Close>
            </div>
            
            <div className="py-md space-y-md">
              <div>
                <label className="block text-sm font-medium text-ink mb-xs">Title</label>
                <input
                  type="text"
                  value={newTitle}
                  onChange={e => setNewTitle(e.target.value)}
                  className="w-full rounded-sm border border-hairline bg-canvas p-sm text-sm"
                  placeholder="e.g. Return Policy"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-ink mb-xs">Content Text</label>
                <textarea
                  value={newText}
                  onChange={e => setNewText(e.target.value)}
                  className="w-full rounded-sm border border-hairline bg-canvas p-sm text-sm"
                  rows={8}
                  placeholder="Paste the text content here..."
                />
              </div>
            </div>

            <div className="flex justify-end gap-sm border-t border-hairline pt-md">
              <Dialog.Close asChild>
                <button className="rounded-sm px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft">
                  Cancel
                </button>
              </Dialog.Close>
              <button
                onClick={() => uploadMutation.mutate({ title: newTitle, text: newText })}
                disabled={!newTitle || !newText || uploadMutation.isPending}
                className="flex items-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
              >
                {uploadMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                Add Document
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

    </div>
  );
}
