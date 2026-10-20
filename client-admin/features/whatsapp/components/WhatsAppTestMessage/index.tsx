"use client";

import { AlertCircle, CheckCircle2, Loader2, Send, Sparkles } from "lucide-react";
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
  testError?: string | null;
}

export default function WhatsAppTestMessage({
  testPhone,
  setTestPhone,
  onSend,
  isTesting,
  testResult,
  testError,
}: WhatsAppTestMessageProps) {
  return (
    <form onSubmit={onSend} className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
      <div>
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[#25D366]" />
          <h3 className="text-sm font-bold text-ink">Test Your WhatsApp Assistant</h3>
        </div>
        <p className="mt-0.5 text-xs text-body">
          Send a greeting to your personal phone to experience your AI agent in action.
        </p>
      </div>

      <div className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-ink">
            Your Phone Number <span className="text-error">*</span>
          </label>
          <p className="text-[11px] text-mute mb-1.5">
            Include country code (e.g. 919876543210 for India, 14155552671 for US, without '+' or spaces).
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
      </div>

      {testError && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 p-3.5 space-y-1 text-xs text-rose-900">
          <div className="flex items-center gap-2 font-semibold">
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            <span>Delivery Notice</span>
          </div>
          <p className="text-[11px] text-rose-800 break-words leading-relaxed">{testError}</p>
        </div>
      )}

      {testResult && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3.5 space-y-1 text-xs text-emerald-900">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 text-[#25D366] shrink-0" />
            <span>Test message delivered to {testResult.wa_id || testResult.to}!</span>
          </div>
          <p className="text-[11px] text-emerald-800 leading-relaxed">
            Check your WhatsApp app. You can reply directly to the message to chat live with your AI agent.
          </p>
        </div>
      )}

      <div className="flex items-center justify-end pt-2 border-t border-hairline">
        <button
          type="submit"
          disabled={isTesting || !testPhone.trim()}
          className="flex items-center gap-1.5 rounded-md bg-[#25D366] px-4 py-2 text-xs font-semibold text-white hover:bg-[#20ba59] transition-colors disabled:opacity-50 cursor-pointer shadow-xs"
        >
          {isTesting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          <span>Send Test Message</span>
        </button>
      </div>
    </form>
  );
}
