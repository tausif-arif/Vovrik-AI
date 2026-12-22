"use client";

import { ArrowRight, FileText, Globe, Lock, UploadCloud } from "lucide-react";

interface StepSourceViewProps {
  inputMethod: "url" | "upload";
  setInputMethod: (m: "url" | "upload") => void;
  url: string;
  setUrl: (v: string) => void;
  file: File | null;
  setFile: (f: File | null) => void;
  lockedDomain: string;
  hasPreviousSetup: boolean;
  onAnalyze: () => void;
  onBackToReview: () => void;
}

export function StepSourceView({
  inputMethod,
  setInputMethod,
  url,
  setUrl,
  file,
  setFile,
  lockedDomain,
  hasPreviousSetup,
  onAnalyze,
  onBackToReview,
}: StepSourceViewProps) {
  const isDomainLocked = Boolean(lockedDomain);

  return (
    <div className="w-full max-w-lg mx-auto py-6 sm:py-10">
      <div className="flex items-start justify-between gap-4 mb-5">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold text-ink tracking-tight">
            {hasPreviousSetup ? "Workspace knowledge source" : "Set up your AI agent"}
          </h1>
          <p className="text-xs sm:text-sm text-body mt-1.5 leading-relaxed">
            {isDomainLocked
              ? "Re-crawl your bound project domain or upload an additional document."
              : "Connect your project website domain or upload a catalog document."}
          </p>
        </div>
        {hasPreviousSetup ? (
          <button
            type="button"
            onClick={onBackToReview}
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
            onClick={() => setInputMethod("url")}
            className={`py-2 text-xs font-medium rounded-sm transition flex items-center justify-center gap-1.5 cursor-pointer ${
              inputMethod === "url" ? "bg-canvas text-ink border border-hairline shadow-2xs" : "text-body hover:text-ink"
            }`}
          >
            <Globe className="w-3.5 h-3.5" />
            <span>Website URL</span>
          </button>
          <button
            type="button"
            onClick={() => setInputMethod("upload")}
            className={`py-2 text-xs font-medium rounded-sm transition flex items-center justify-center gap-1.5 cursor-pointer ${
              inputMethod === "upload" ? "bg-canvas text-ink border border-hairline shadow-2xs" : "text-body hover:text-ink"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Document / Catalog</span>
          </button>
        </div>

        {inputMethod === "url" ? (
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
                value={url}
                readOnly={isDomainLocked}
                onChange={(e) => { if (!isDomainLocked) setUrl(e.target.value); }}
                placeholder="https://yourcompany.com"
                className={`w-full h-10 rounded-md border border-hairline pl-9 pr-3 text-sm text-ink placeholder:text-mute focus:outline-none transition ${
                  isDomainLocked ? "bg-canvas-soft cursor-default" : "bg-canvas focus:border-ink"
                }`}
                onKeyDown={(e) => { if (e.key === "Enter") onAnalyze(); }}
              />
            </div>
            <p className="text-[11px] text-mute mt-1.5">
              {isDomainLocked
                ? "Each workspace is bound to one domain. Create a new workspace from the sidebar for another site."
                : "Inspects your homepage, sitemap, product links, and brand accent color."}
            </p>
          </div>
        ) : (
          <label className="flex flex-col items-center justify-center w-full h-32 rounded-md border border-dashed border-hairline-strong bg-canvas-soft/40 hover:bg-canvas-soft cursor-pointer transition p-4 text-center">
            <UploadCloud className="h-5 w-5 text-ink mb-1.5" />
            <span className="text-xs font-medium text-ink">
              {file ? file.name : "Upload brochure, catalog, or spec sheet"}
            </span>
            <span className="text-[11px] text-mute mt-0.5">PDF, DOCX, TXT, or CSV up to 30 MB</span>
            <input type="file" className="hidden" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>
        )}

        <button
          type="button"
          onClick={onAnalyze}
          disabled={!url && !file}
          className="w-full h-10 px-4 rounded-md bg-primary hover:bg-primary-hover text-on-primary font-medium text-xs sm:text-sm transition disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center gap-2 cursor-pointer"
        >
          <span>{isDomainLocked ? "Re-crawl Bound Domain" : "Scan Source & Build Agent"}</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
