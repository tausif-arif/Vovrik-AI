"use client";

import { Check, Copy, ExternalLink, Globe, Shield } from "lucide-react";
import { WhatsAppTenantConfig } from "../../types/whatsapp.types";

interface WhatsAppWebhookGuideProps {
  config?: WhatsAppTenantConfig;
  copiedField: string | null;
  onCopy: (text: string, fieldName: string) => void;
}

export default function WhatsAppWebhookGuide({
  config,
  copiedField,
  onCopy,
}: WhatsAppWebhookGuideProps) {
  const webhookUrl = config?.webhook_url || "";
  const verifyToken = config?.verify_token || "smart_agent_verify_token_2026";

  return (
    <div className="rounded-xl border border-hairline bg-canvas p-6 shadow-xs space-y-5">
      <div>
        <h3 className="text-sm font-bold text-ink">Meta Webhook Configuration</h3>
        <p className="mt-0.5 text-xs text-body">
          Configure Meta's webhook to forward incoming WhatsApp messages to your AI agent.
        </p>
      </div>

      <div className="space-y-3.5">
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-ink">
              <Globe className="h-3.5 w-3.5 text-primary" />
              Callback URL
            </span>
            <button
              type="button"
              onClick={() => onCopy(webhookUrl, "webhook")}
              className="flex items-center gap-1 text-[11px] font-semibold text-primary hover:text-primary-hover cursor-pointer"
            >
              {copiedField === "webhook" ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
              <span>{copiedField === "webhook" ? "Copied" : "Copy URL"}</span>
            </button>
          </div>
          <div className="flex items-center rounded-md border border-hairline bg-canvas-soft px-3 py-2 font-mono text-xs text-ink select-all overflow-x-auto">
            {webhookUrl || "Loading webhook URL..."}
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-ink">
              <Shield className="h-3.5 w-3.5 text-primary" />
              Verify Token
            </span>
            <button
              type="button"
              onClick={() => onCopy(verifyToken, "token")}
              className="flex items-center gap-1 text-[11px] font-semibold text-primary hover:text-primary-hover cursor-pointer"
            >
              {copiedField === "token" ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
              <span>{copiedField === "token" ? "Copied" : "Copy Token"}</span>
            </button>
          </div>
          <div className="flex items-center rounded-md border border-hairline bg-canvas-soft px-3 py-2 font-mono text-xs text-ink select-all">
            {verifyToken}
          </div>
        </div>
      </div>

      <div className="rounded-lg bg-canvas-soft/80 border border-hairline p-4 space-y-2.5">
        <h4 className="text-xs font-bold text-ink">Meta Setup Steps (30 seconds):</h4>
        <ol className="list-decimal list-inside space-y-1.5 text-xs text-body leading-relaxed">
          <li>
            In <a href="https://developers.facebook.com/apps/" target="_blank" rel="noreferrer" className="text-primary hover:underline font-medium inline-flex items-center gap-0.5">Meta Developer Portal <ExternalLink className="h-2.5 w-2.5" /></a>, go to <strong>WhatsApp &gt; Configuration</strong>.
          </li>
          <li>
            Click <strong>Edit</strong> under Webhook, paste the <strong>Callback URL</strong> and <strong>Verify Token</strong> above, then click <strong>Verify and save</strong>.
          </li>
          <li>
            Under <strong>Webhook fields</strong>, click <strong>Manage</strong> and turn ON the <strong>messages</strong> subscription.
          </li>
        </ol>
      </div>
    </div>
  );
}
