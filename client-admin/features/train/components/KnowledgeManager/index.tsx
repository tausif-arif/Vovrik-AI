"use client";

import { useState } from "react";
import { Upload, FileText, Trash2, Search } from "lucide-react";

interface KnowledgeDoc {
  id: string;
  title: string;
  content: string;
  created_at: string;
}

export default function KnowledgeManager() {
  const [docs, setDocs] = useState<KnowledgeDoc[]>([]);
  const [search, setSearch] = useState("");

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="border-b border-hairline bg-canvas p-lg">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-display-md text-ink">Knowledge Base</h1>
            <p className="mt-xs text-sm text-body">Upload documents to train your agent</p>
          </div>
          <button className="flex items-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90">
            <Upload className="h-4 w-4" />
            Upload Document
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
        {docs.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center p-4xl">
            <div className="rounded-lg bg-canvas-soft p-3xl text-center">
              <div className="mx-auto mb-md flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
                <FileText className="h-6 w-6 text-mute" />
              </div>
              <p className="text-base font-medium text-ink">No documents yet</p>
              <p className="mt-xs text-sm text-body">
                Upload your first document to train your agent
              </p>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-hairline">
            {docs.map((doc) => (
              <div key={doc.id} className="p-lg">
                <div className="flex items-start justify-between">
                  <div className="flex gap-sm">
                    <FileText className="h-5 w-5 text-mute" />
                    <div className="flex-1">
                      <h3 className="font-medium text-ink">{doc.title}</h3>
                      <p className="mt-xs line-clamp-2 text-sm text-body">{doc.content}</p>
                      <p className="mt-xs text-xs text-mute">
                        {new Date(doc.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <button className="rounded-sm p-xs text-body hover:bg-canvas-soft hover:text-error">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
