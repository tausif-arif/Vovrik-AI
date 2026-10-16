"use client";

import { CheckCircle2, Loader2, Send, Sparkles } from "lucide-react";
import { WhatsAppAdminTestSendResult } from "../../types/whatsapp.types";

interface WhatsAppTestMessageProps {
  testPhone: string;
  setTestPhone: (val: string) => void;
  useTemplate: boolean;
  setUseTemplate: (val: boolean) => void;
  testMessage: string;
  setTestMessage: (val: string) => void;
  onSend: (e: React.FormEvent) => void;
  isTesting: boolean;
  testResult?: WhatsAppAdminTestSendResult;
}

export default function WhatsAppTestMessage({
  testPhone,
  setTestPhone,
  useTemplate,
  setUseTemplate,
  testMessage,
  setTestMessage,
  onSend,
  isTesting,
  testResult,
}: WhatsAppTestMessageProps) {
  return (
    <form onSubmit={onSend} className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
      <div>
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-bold text-ink">Live Outbound Smoke Test</h3>
        </div>
        <p className="mt-0.5 text-xs text-body">
          Test message delivery from your Meta credentials directly to a WhatsApp mobile phone.
        </p>
      </div>

      <div className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-ink">
            Recipient WhatsApp Number <span className="text-error">*</span>
          </label>
          <p className="text-[11px] text-mute mb-1.5">
            Full international number with country code (e.g. 919876543210, without '+' or spaces).
          </p>
          <input
            type="tel"
            required
            placeholder="e.g. 919876543210"
            value={testPhone}
            onChange={(e) => setTestPhone(e.target.value)}
            className="w-full rounded-md border border-hairline bg-canvas-soft px-3 py-2 text-xs font-mono text-ink placeholder:text-mute focus:border-primary focus:bg-canvas focus:outline-none transition-colors"
          />
        </div>

        <div className="rounded-lg border border-hairline bg-canvas-soft/60 p-3.5 space-y-2">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={useTemplate}
              onChange={(e) => setUseTemplate(e.target.checked)}
              className="h-3.5 w-3.5 rounded-sm border-hairline text-primary focus:ring-primary"
            />
            <span className="text-xs font-semibold text-ink">
              Use Meta Pre-Approved Template (hello_world)
            </span>
          </label>
          <p className="text-[11px] text-mute pl-5">
            Recommended for Sandbox mode and cold messages. Meta requires templates to initiate conversations.
          </p>
        </div>

        {!useTemplate && (
          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">Custom Text Message</label>
            <textarea
              rows={2}
              value={testMessage}
              onChange={(e) => setTestMessage(e.target.value)}
              className="w-full rounded-md border border-hairline bg-canvas-soft px-3 py-2 text-xs text-ink placeholder:text-mute focus:border-primary focus:bg-canvas focus:outline-none transition-colors"
            />
          </div>
        )}
      </div>

      {testResult && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 flex items-center gap-2 text-xs text-emerald-800">
          <CheckCircle2 className="h-4 w-4 text-[#25D366] shrink-0" />
          <span>Message successfully queued for delivery to {testResult.to}!</span>
        </div>
      )}

      <div className="flex items-center justify-end pt-2 border-t border-hairline">
        <button
          type="submit"
          disabled={isTesting || !testPhone.trim()}
          className="flex items-center gap-1.5 rounded-md bg-[#25D366] px-4 py-2 text-xs font-semibold text-white hover:bg-[#20ba59] transition-colors disabled:opacity-50 cursor-pointer shadow-xs"
        >
          {isTesting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          <span>Send Test WhatsApp</span>
        </button>
      </div>
    </form>
  );
}
