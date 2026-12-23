"use client";

import { UploadCloud, X } from "lucide-react";

interface UploadDropzoneProps {
  file: File | null;
  setFile: (f: File | null) => void;
  isDraggingFile: boolean;
  onDragOver: (e: React.DragEvent) => void;
  onDragLeave: (e: React.DragEvent) => void;
  onDrop: (e: React.DragEvent) => void;
}

export function UploadDropzone({
  file,
  setFile,
  isDraggingFile,
  onDragOver,
  onDragLeave,
  onDrop,
}: UploadDropzoneProps) {
  return (
    <div className="space-y-2">
      <label
        onDragOver={onDragOver}
        onDragEnter={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        className={`flex flex-col items-center justify-center w-full h-36 rounded-md border border-dashed cursor-pointer transition p-4 text-center ${
          isDraggingFile ? "border-primary bg-primary/5" : "border-hairline-strong bg-canvas-soft/40 hover:bg-canvas-soft"
        }`}
      >
        <UploadCloud className={`h-5 w-5 mb-1.5 ${isDraggingFile ? "text-primary" : "text-ink"}`} />
        <span className="text-xs font-medium text-ink">
          {file ? file.name : "Drag & drop or click to upload brochure / catalog"}
        </span>
        <span className="text-[11px] text-mute mt-0.5">PDF, DOCX, TXT, or CSV up to 30 MB</span>
        <input
          type="file"
          accept=".pdf,.doc,.docx,.txt,.csv"
          className="hidden"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
      </label>
      {file ? (
        <div className="flex items-center justify-between px-3 py-1.5 rounded-sm bg-canvas-soft border border-hairline text-xs">
          <span className="truncate text-ink font-medium">{file.name}</span>
          <button
            type="button"
            onClick={() => setFile(null)}
            className="text-mute hover:text-ink cursor-pointer p-0.5"
            aria-label="Remove file"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      ) : null}
    </div>
  );
}
