"use client";

import { CheckCircle2, AlertCircle, Power, Loader2, Smartphone } from "lucide-react";
import { WhatsAppTenantConfig } from "../../types/whatsapp.types";

interface WhatsAppStatusCardProps {
  config?: WhatsAppTenantConfig;
  isEnabled: boolean;
  onToggleEnabled: () => void;
  onDisconnect: () => void;
  isDisconnecting: boolean;
}

export default function WhatsAppStatusCard({
  config,
  isEnabled,
  onToggleEnabled,
  onDisconnect,
  isDisconnecting,
}: WhatsAppStatusCardProps) {
  const isConnected = !!config?.is_connected;

  return (
    <div className="rounded-xl border border-hairline bg-canvas p-5 shadow-xs">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${
              isConnected ? "bg-emerald-50 text-[#25D366]" : "bg-canvas-soft text-mute"
            }`}
          >
            <Smartphone className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-bold font-mono text-ink tracking-tight">
                {config?.business_phone_number || (config?.phone_number_id ? `Phone ID: ${config.phone_number_id}` : "Connected WhatsApp")}
              </h3>
              {config?.verified_name && (
                <span className="rounded-md bg-canvas-soft px-2 py-0.5 text-[11px] font-medium text-mute">
                  {config.verified_name}
                </span>
              )}
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                  isConnected
                    ? "bg-emerald-100/80 text-emerald-800"
                    : "bg-canvas-soft-2 text-mute"
                }`}
              >
                {isConnected ? (
                  <>
                    <CheckCircle2 className="h-3 w-3 text-[#25D366]" />
                    Active
                  </>
                ) : (
                  <>
                    <AlertCircle className="h-3 w-3" />
                    Not Connected
                  </>
                )}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-body">
              {isConnected && config?.business_phone_number
                ? `Customers messaging ${config.business_phone_number} on WhatsApp receive instant AI replies.`
                : isConnected
                ? "Your AI agent is live and actively answering incoming customer inquiries."
                : "Connect your WhatsApp number to start answering customers automatically."}
            </p>
          </div>
        </div>

        {isConnected && (
          <div className="flex items-center gap-3 self-end sm:self-center">
            <button
              onClick={onToggleEnabled}
              type="button"
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                isEnabled
                  ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                  : "bg-canvas-soft text-mute hover:bg-canvas-soft-2"
              }`}
            >
              <Power className={`h-3.5 w-3.5 ${isEnabled ? "text-[#25D366]" : "text-mute"}`} />
              <span>{isEnabled ? "AI Active" : "AI Paused"}</span>
            </button>

            <button
              onClick={onDisconnect}
              disabled={isDisconnecting}
              type="button"
              className="rounded-md border border-hairline px-3 py-1.5 text-xs font-medium text-mute hover:border-error-soft hover:bg-error-soft/30 hover:text-error transition-colors disabled:opacity-50 cursor-pointer"
            >
              {isDisconnecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Disconnect"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
