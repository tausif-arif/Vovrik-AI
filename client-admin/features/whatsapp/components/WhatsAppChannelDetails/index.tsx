"use client";

import { ChevronDown, ChevronUp, MessageSquare, Sparkles } from "lucide-react";
import Link from "next/link";
import WhatsAppCredentialsForm from "../WhatsAppCredentialsForm";
import WhatsAppWebhookGuide from "../WhatsAppWebhookGuide";
import { WhatsAppTenantConfig } from "../../types/whatsapp.types";

interface WhatsAppChannelDetailsProps {
  config: WhatsAppTenantConfig;
  showManualConfig: boolean;
  setShowManualConfig: (val: boolean | ((prev: boolean) => boolean)) => void;
  phoneNumberId: string;
  setPhoneNumberId: (val: string) => void;
  accessToken: string;
  setAccessToken: (val: string) => void;
  businessPhoneNumber: string;
  setBusinessPhoneNumber: (val: string) => void;
  onSave: (e?: React.FormEvent) => void;
  isSaving: boolean;
  copiedField: string | null;
  onCopy: (text: string, fieldName: string) => void;
}

export default function WhatsAppChannelDetails({
  config,
  showManualConfig,
  setShowManualConfig,
  phoneNumberId,
  setPhoneNumberId,
  accessToken,
  setAccessToken,
  businessPhoneNumber,
  setBusinessPhoneNumber,
  onSave,
  isSaving,
  copiedField,
  onCopy,
}: WhatsAppChannelDetailsProps) {
  return (
    <div className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
      <div>
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-bold text-ink">Channel Overview</h3>
        </div>
        <p className="mt-0.5 text-xs text-body">
          Your AI agent is running on WhatsApp and synchronized with your workspace.
        </p>
      </div>

      <div className="space-y-3 text-xs">
        <div className="flex items-center justify-between py-2 border-b border-hairline">
          <span className="text-mute">Channel Status:</span>
          <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-700">
            <span className="h-2 w-2 rounded-full bg-[#25D366] animate-pulse" />
            Active & Listening
          </span>
        </div>

        <div className="flex items-center justify-between py-2 border-b border-hairline">
          <span className="text-mute">Knowledge Base:</span>
          <span className="font-semibold text-ink">Catalog & Training Synced</span>
        </div>

        <div className="flex items-center justify-between py-2 border-b border-hairline">
          <span className="text-mute">Customer Chats:</span>
          <Link
            href="/dashboard/conversations"
            className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
          >
            <MessageSquare className="h-3 w-3" />
            <span>View Live Conversations</span>
          </Link>
        </div>
      </div>

      <div className="pt-2 border-t border-hairline">
        <button
          type="button"
          onClick={() => setShowManualConfig((prev) => !prev)}
          className="flex items-center justify-between w-full text-xs font-semibold text-mute hover:text-ink transition-colors cursor-pointer py-1"
        >
          <span>Advanced Developer Credentials & Webhooks</span>
          {showManualConfig ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>

        {showManualConfig && (
          <div className="space-y-4 pt-4 mt-2 border-t border-hairline">
            <WhatsAppCredentialsForm
              config={config}
              phoneNumberId={phoneNumberId}
              setPhoneNumberId={setPhoneNumberId}
              accessToken={accessToken}
              setAccessToken={setAccessToken}
              businessPhoneNumber={businessPhoneNumber}
              setBusinessPhoneNumber={setBusinessPhoneNumber}
              onSave={onSave}
              isSaving={isSaving}
            />
            <WhatsAppWebhookGuide
              config={config}
              copiedField={copiedField}
              onCopy={onCopy}
            />
          </div>
        )}
      </div>
    </div>
  );
}
