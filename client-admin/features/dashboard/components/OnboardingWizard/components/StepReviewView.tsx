"use client";

import { AlertTriangle, ArrowLeft, Check, Loader2 } from "lucide-react";
import type { CrawledPage, OfferingItem } from "../types";
import { ReviewChipsSection } from "./ReviewChipsSection";
import { ReviewOfferingsSection } from "./ReviewOfferingsSection";
import { ReviewProfileCard } from "./ReviewProfileCard";
import { WidgetSimulator } from "./Simulator";

interface StepReviewViewProps {
  businessName: string;
  businessType: string;
  businessDescription: string;
  greeting: string;
  brandColor: string;
  url: string;
  offerings: OfferingItem[];
  chips: string[];
  newChipInput: string;
  setNewChipInput: (v: string) => void;
  crawledPages: CrawledPage[];
  potentialIssues: string[];
  isActivating: boolean;
  chatMessages: Array<{ role: "assistant" | "user"; text: string }>;
  isChatSending: boolean;
  onEditBusiness: () => void;
  onOpenOfferingModal: (idx: number | null) => void;
  onDeleteOffering: (idx: number) => void;
  onAddChip: () => void;
  onRemoveChip: (idx: number) => void;
  onSendSimulatorMessage: (msg: string) => void;
  onChangeSource: () => void;
  onActivate: () => void;
}

export function StepReviewView(props: StepReviewViewProps) {
  return (
    <div className="w-full grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <div className="lg:col-span-7 space-y-5">
        <ReviewProfileCard
          businessName={props.businessName}
          businessType={props.businessType}
          businessDescription={props.businessDescription}
          brandColor={props.brandColor}
          url={props.url}
          offeringsCount={props.offerings.length}
          chipsCount={props.chips.length}
          pagesCount={props.crawledPages.length}
          onEditBusiness={props.onEditBusiness}
        />

        <ReviewOfferingsSection
          offerings={props.offerings}
          onOpenModal={props.onOpenOfferingModal}
          onDelete={props.onDeleteOffering}
        />

        <ReviewChipsSection
          chips={props.chips}
          newChipInput={props.newChipInput}
          setNewChipInput={props.setNewChipInput}
          onAddChip={props.onAddChip}
          onRemoveChip={props.onRemoveChip}
        />

        {props.potentialIssues.length > 0 ? (
          <div className="rounded-lg border border-hairline bg-canvas p-4">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-ink mb-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-warning" />
              <span>Detected Gaps & Notes</span>
            </div>
            <ul className="space-y-1 text-xs text-body list-disc list-inside">
              {props.potentialIssues.map((issue, idx) => (
                <li key={idx}>{issue}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="flex flex-col sm:flex-row items-center gap-3 pt-1">
          <button
            type="button"
            onClick={props.onChangeSource}
            className="w-full sm:w-auto h-10 px-4 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft text-xs font-medium text-ink flex items-center justify-center gap-1.5 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Re-sync Source</span>
          </button>
          <button
            type="button"
            onClick={props.onActivate}
            disabled={props.isActivating}
            className="w-full sm:flex-1 h-10 px-5 rounded-md bg-primary hover:bg-primary-hover text-on-primary text-xs sm:text-sm font-medium flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer"
          >
            {props.isActivating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
            <span>{props.isActivating ? "Saving & Indexing..." : "Save & Activate Agent"}</span>
          </button>
        </div>
      </div>

      <div className="lg:col-span-5 sticky top-20">
        <WidgetSimulator
          businessName={props.businessName}
          greeting={props.greeting}
          brandColor={props.brandColor}
          chips={props.chips}
          offerings={props.offerings}
          chatMessages={props.chatMessages}
          onSendMessage={props.onSendSimulatorMessage}
          isSendingMessage={props.isChatSending}
          siteUrl={props.url}
        />
      </div>
    </div>
  );
}
