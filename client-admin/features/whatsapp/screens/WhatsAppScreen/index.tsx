"use client";

import { Loader2 } from "lucide-react";
import WhatsAppCredentialsForm from "../../components/WhatsAppCredentialsForm";
import WhatsAppStatusCard from "../../components/WhatsAppStatusCard";
import WhatsAppTestMessage from "../../components/WhatsAppTestMessage";
import WhatsAppWebhookGuide from "../../components/WhatsAppWebhookGuide";
import { useWhatsAppSettings } from "../../hooks/useWhatsAppSettings";

export default function WhatsAppScreen({ embedded = false }: { embedded?: boolean }) {
  const {
    config,
    isLoading,
    phoneNumberId,
    setPhoneNumberId,
    accessToken,
    setAccessToken,
    businessPhoneNumber,
    setBusinessPhoneNumber,
    isEnabled,
    handleToggleEnabled,
    handleSave,
    isSaving,
    handleDisconnect,
    isDisconnecting,
    testPhone,
    setTestPhone,
    useTemplate,
    setUseTemplate,
    testMessage,
    setTestMessage,
    handleTestSend,
    isTesting,
    testResult,
    copiedField,
    handleCopy,
  } = useWhatsAppSettings();

  return (
    <div className={`flex flex-col text-ink font-sans ${embedded ? "w-full" : "h-full bg-canvas-soft overflow-hidden"}`}>
      {!embedded && (
        <div className="border-b border-hairline bg-canvas p-6 shrink-0">
          <div className="flex items-center gap-2">
            <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">WhatsApp AI Channel</h1>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
              Official Cloud API
            </span>
          </div>
          <p className="mt-1 text-xs text-body">
            Connect your Meta WhatsApp Business number so your Smart Agent AI can converse with customers on WhatsApp 24/7.
          </p>
        </div>
      )}

      <div className={embedded ? "space-y-6" : "flex-1 overflow-y-auto p-6 md:p-8"}>
        {isLoading ? (
          <div className="flex h-64 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-mute" />
          </div>
        ) : (
          <div className="max-w-4xl space-y-6">
            <WhatsAppStatusCard
              config={config}
              isEnabled={isEnabled}
              onToggleEnabled={handleToggleEnabled}
              onDisconnect={handleDisconnect}
              isDisconnecting={isDisconnecting}
            />

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
              <WhatsAppCredentialsForm
                config={config}
                phoneNumberId={phoneNumberId}
                setPhoneNumberId={setPhoneNumberId}
                accessToken={accessToken}
                setAccessToken={setAccessToken}
                businessPhoneNumber={businessPhoneNumber}
                setBusinessPhoneNumber={setBusinessPhoneNumber}
                onSave={handleSave}
                isSaving={isSaving}
              />

              <div className="space-y-6">
                <WhatsAppWebhookGuide
                  config={config}
                  copiedField={copiedField}
                  onCopy={handleCopy}
                />

                <WhatsAppTestMessage
                  testPhone={testPhone}
                  setTestPhone={setTestPhone}
                  useTemplate={useTemplate}
                  setUseTemplate={setUseTemplate}
                  testMessage={testMessage}
                  setTestMessage={setTestMessage}
                  onSend={handleTestSend}
                  isTesting={isTesting}
                  testResult={testResult}
                />
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export { WhatsAppScreen };
