"use client";

import { Key, Loader2, Save, ShieldCheck } from "lucide-react";
import { WhatsAppTenantConfig } from "../../types/whatsapp.types";

interface WhatsAppCredentialsFormProps {
  config?: WhatsAppTenantConfig;
  phoneNumberId: string;
  setPhoneNumberId: (val: string) => void;
  accessToken: string;
  setAccessToken: (val: string) => void;
  businessPhoneNumber: string;
  setBusinessPhoneNumber: (val: string) => void;
  onSave: (e: React.FormEvent) => void;
  isSaving: boolean;
}

export default function WhatsAppCredentialsForm({
  config,
  phoneNumberId,
  setPhoneNumberId,
  accessToken,
  setAccessToken,
  businessPhoneNumber,
  setBusinessPhoneNumber,
  onSave,
  isSaving,
}: WhatsAppCredentialsFormProps) {
  const hasExistingToken = !!config?.has_access_token;

  return (
    <form onSubmit={onSave} className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
      <div>
        <h3 className="text-sm font-bold text-ink">Meta Cloud API Credentials</h3>
        <p className="mt-0.5 text-xs text-body">
          Enter your Meta WhatsApp Cloud API credentials from your Meta Developer Portal.
        </p>
      </div>

      <div className="space-y-4">
        <div>
          <label className="block text-xs font-semibold text-ink">
            Phone Number ID <span className="text-error">*</span>
          </label>
          <p className="text-[11px] text-mute mb-1.5">
            Found on your Meta App Dashboard under WhatsApp &gt; API Setup &gt; Phone number ID.
          </p>
          <input
            type="text"
            required
            placeholder="e.g. 512345678901234"
            value={phoneNumberId}
            onChange={(e) => setPhoneNumberId(e.target.value)}
            className="w-full rounded-md border border-hairline bg-canvas-soft px-3 py-2 text-xs font-mono text-ink placeholder:text-mute focus:border-primary focus:bg-canvas focus:outline-none transition-colors"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-ink">
            Meta Access Token{" "}
            {hasExistingToken ? (
              <span className="font-normal text-mute">(Leave blank to keep existing token)</span>
            ) : (
              <span className="text-error">*</span>
            )}
          </label>
          <p className="text-[11px] text-mute mb-1.5">
            Permanent System User Token (recommended) or 24-hr Temporary Access Token.
          </p>
          <div className="relative">
            <input
              type="password"
              placeholder={hasExistingToken ? "••••••••••••••••••••••••••••••••" : "Paste your Meta Access Token (EAAB...)"}
              value={accessToken}
              onChange={(e) => setAccessToken(e.target.value)}
              className="w-full rounded-md border border-hairline bg-canvas-soft px-3 py-2 text-xs font-mono text-ink placeholder:text-mute focus:border-primary focus:bg-canvas focus:outline-none transition-colors"
            />
          </div>
          {hasExistingToken && config?.access_token_preview && (
            <p className="mt-1 flex items-center gap-1 text-[11px] text-emerald-600 font-medium">
              <ShieldCheck className="h-3 w-3" />
              Active token configured ({config.access_token_preview})
            </p>
          )}
        </div>

        <div>
          <label className="block text-xs font-semibold text-ink">
            Display Business Phone Number <span className="font-normal text-mute">(Optional)</span>
          </label>
          <p className="text-[11px] text-mute mb-1.5">
            Friendly display label (e.g. +1 555-023-4567 or +91 98765 43210).
          </p>
          <input
            type="text"
            placeholder="e.g. +91 98765 43210"
            value={businessPhoneNumber}
            onChange={(e) => setBusinessPhoneNumber(e.target.value)}
            className="w-full rounded-md border border-hairline bg-canvas-soft px-3 py-2 text-xs text-ink placeholder:text-mute focus:border-primary focus:bg-canvas focus:outline-none transition-colors"
          />
        </div>
      </div>

      <div className="flex items-center justify-end pt-2 border-t border-hairline">
        <button
          type="submit"
          disabled={isSaving || !phoneNumberId.trim()}
          className="flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-colors disabled:opacity-50 cursor-pointer"
        >
          {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          <span>{config?.is_connected ? "Save Changes" : "Connect WhatsApp"}</span>
        </button>
      </div>
    </form>
  );
}
