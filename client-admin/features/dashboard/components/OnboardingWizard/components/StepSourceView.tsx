"use client";

import { ArrowRight, FileText, Globe, Lock } from "lucide-react";
import { UploadDropzone } from "./UploadDropzone";

interface StepSourceViewProps {
  inputMethod: "url" | "upload";
  setInputMethod: (m: "url" | "upload") => void;
  url: string;
  setUrl: (v: string) => void;
  file: File | null;
  setFile: (f: File | null) => void;
  isDraggingFile: boolean;
  onDragOver: (e: React.DragEvent) => void;
  onDragLeave: (e: React.DragEvent) => void;
  onDrop: (e: React.DragEvent) => void;
  lockedDomain: string;
  hasPreviousSetup: boolean;
  onAnalyze: () => void;
  onBackToReview: () => void;
}

export function StepSourceView(props: StepSourceViewProps) {
  const isDomainLocked = Boolean(props.lockedDomain);
  const canSubmit = props.inputMethod === "url" ? Boolean(props.url.trim()) : Boolean(props.file);

  return (
    <div className="w-full max-w-lg mx-auto py-6 sm:py-10">
      <div className="flex items-start justify-between gap-4 mb-5">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold text-ink tracking-tight">
            {props.hasPreviousSetup ? "Workspace knowledge source" : "Set up your AI agent"}
          </h1>
          <p className="text-xs sm:text-sm text-body mt-1.5 leading-relaxed">
            {isDomainLocked
              ? "Re-crawl your bound project domain or upload an additional document."
              : "Connect your project website domain or upload a catalog document."}
          </p>
        </div>
        {props.hasPreviousSetup ? (
          <button
            type="button"
            onClick={props.onBackToReview}
            className="shrink-0 text-xs font-medium text-ink px-3 py-1.5 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft transition cursor-pointer"
          >
            Back to Review
          </button>
        ) : null}
      </div>

      <div className="rounded-xl border border-hairline bg-canvas p-5 sm:p-6 shadow-xs space-y-5">
        <div className="grid grid-cols-2 bg-canvas-soft border border-hairline rounded-md p-1">
          <button
            type="button"
            onClick={() => props.setInputMethod("url")}
            className={`py-2 text-xs font-medium rounded-sm transition flex items-center justify-center gap-1.5 cursor-pointer ${
              props.inputMethod === "url" ? "bg-canvas text-ink border border-hairline shadow-2xs" : "text-body hover:text-ink"
            }`}
          >
            <Globe className="w-3.5 h-3.5" />
            <span>Website URL</span>
          </button>
          <button
            type="button"
            onClick={() => props.setInputMethod("upload")}
            className={`py-2 text-xs font-medium rounded-sm transition flex items-center justify-center gap-1.5 cursor-pointer ${
              props.inputMethod === "upload" ? "bg-canvas text-ink border border-hairline shadow-2xs" : "text-body hover:text-ink"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Document / Catalog</span>
          </button>
        </div>

        {props.inputMethod === "url" ? (
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label htmlFor="wizard-source-url" className="text-xs font-medium text-ink">
                Website Domain
              </label>
              {isDomainLocked ? (
                <span className="inline-flex items-center gap-1 text-[10px] font-medium text-mute">
                  <Lock className="w-3 h-3" /> Bound to workspace
                </span>
              ) : null}
            </div>
            <div className="relative">
              <Globe className="absolute left-3 top-3 h-4 w-4 text-mute" />
              <input
                id="wizard-source-url"
                type="url"
                value={props.url}
                readOnly={isDomainLocked}
                onChange={(e) => { if (!isDomainLocked) props.setUrl(e.target.value); }}
                placeholder="https://yourcompany.com"
                className={`w-full h-10 rounded-md border border-hairline pl-9 pr-3 text-sm text-ink placeholder:text-mute focus:outline-none transition ${
                  isDomainLocked ? "bg-canvas-soft cursor-default" : "bg-canvas focus:border-ink"
                }`}
                onKeyDown={(e) => { if (e.key === "Enter") props.onAnalyze(); }}
              />
            </div>
            <p className="text-[11px] text-mute mt-1.5">
              {isDomainLocked
                ? "Each workspace is bound to one domain. Create a new workspace from the sidebar for another site."
                : "Inspects your homepage, sitemap, product links, and brand accent color."}
            </p>
          </div>
        ) : (
          <UploadDropzone
            file={props.file}
            setFile={props.setFile}
            isDraggingFile={props.isDraggingFile}
            onDragOver={props.onDragOver}
            onDragLeave={props.onDragLeave}
            onDrop={props.onDrop}
          />
        )}

        <button
          type="button"
          onClick={props.onAnalyze}
          disabled={!canSubmit}
          className="w-full h-10 px-4 rounded-md bg-primary hover:bg-primary-hover text-on-primary font-medium text-xs sm:text-sm transition disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center gap-2 cursor-pointer"
        >
          <span>{isDomainLocked && props.inputMethod === "url" ? "Re-crawl Bound Domain" : "Scan Source & Build Agent"}</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
