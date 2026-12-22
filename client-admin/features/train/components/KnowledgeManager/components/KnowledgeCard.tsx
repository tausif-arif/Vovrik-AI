"use client";

import { FileText, Pencil, Trash2 } from "lucide-react";
import type { KnowledgeDoc } from "../../../query/queries";

interface KnowledgeCardProps {
  doc: KnowledgeDoc;
  isDeleting: boolean;
  onEdit: (doc: KnowledgeDoc) => void;
  onDelete: (id: string) => void;
}

export function KnowledgeCard({ doc, isDeleting, onEdit, onDelete }: KnowledgeCardProps) {
  return (
    <div className="rounded-lg bg-canvas border border-hairline p-4 md:p-5 flex flex-col justify-between hover:border-hairline-strong transition-colors">
      <div>
        <div className="flex items-start justify-between gap-2 mb-2">
          <div className="flex items-center gap-2">
            <div className="p-1.5 rounded-sm bg-canvas-soft text-ink border border-hairline">
              <FileText className="h-4 w-4" />
            </div>
            <span className="rounded-full bg-success-subtle text-success px-2 py-0.5 text-[10px] font-semibold">
              {doc.chunks || 1} chunks · Indexed
            </span>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            <button
              onClick={() => onEdit(doc)}
              className="p-1 text-mute hover:text-ink transition-colors cursor-pointer"
              title="View / edit document"
            >
              <Pencil className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => onDelete(doc.id)}
              disabled={isDeleting}
              className="p-1 text-mute hover:text-error transition-colors cursor-pointer"
              title="Delete document"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={() => onEdit(doc)}
          className="text-left w-full group cursor-pointer"
        >
          <h4 className="text-sm font-bold text-ink line-clamp-1 group-hover:text-primary transition-colors">
            {doc.title}
          </h4>
          {doc.raw_text ? (
            <p className="text-xs text-body mt-1 line-clamp-3 leading-relaxed">
              {doc.raw_text}
            </p>
          ) : (
            <p className="text-[11px] text-mute mt-1">
              Click to view or edit extracted knowledge content.
            </p>
          )}
        </button>
      </div>

      <div className="mt-4 pt-3 border-t border-hairline flex items-center justify-between text-[10px] text-mute">
        <span>{doc.source_type || "manual"}</span>
        <span>{new Date(doc.created_at || Date.now()).toLocaleDateString()}</span>
      </div>
    </div>
  );
}
