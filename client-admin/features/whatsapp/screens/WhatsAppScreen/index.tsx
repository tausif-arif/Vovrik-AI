"use client";

import { Loader2 } from "lucide-react";
import WhatsAppChannelDetails from "../../components/WhatsAppChannelDetails";
import WhatsAppConnectHero from "../../components/WhatsAppConnectHero";
import WhatsAppStatusCard from "../../components/WhatsAppStatusCard";
import WhatsAppTestMessage from "../../components/WhatsAppTestMessage";
import { useWhatsAppSettings } from "../../hooks/useWhatsAppSettings";

export default function WhatsAppScreen({ embedded = false }: { embedded?: boolean }) {
  const s = useWhatsAppSettings();

  return (
    <div className={`flex flex-col text-ink font-sans ${embedded ? "w-full" : "h-full bg-canvas-soft overflow-hidden"}`}>
      {!embedded && (
        <div className="border-b border-hairline bg-canvas p-6 shrink-0">
          <div className="flex items-center gap-2">
            <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">WhatsApp</h1>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
              Official Cloud API
            </span>
          </div>
          <p className="mt-1 text-xs text-body">
            Connect your official WhatsApp Business account to automate customer support 24/7.
          </p>
        </div>
      )}

      <div className={embedded ? "space-y-6" : "flex-1 overflow-y-auto p-6 md:p-8"}>
        {s.isLoading ? (
          <div className="flex h-64 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-mute" />
          </div>
        ) : (
          <div className="max-w-4xl space-y-6">
            {!s.config?.is_connected ? (
              <>
                <WhatsAppConnectHero
                  appInfo={s.appInfo}
                  isConnecting={s.isConnecting}
                  onQuickConnect={s.handleQuickConnect}
                  onEmbeddedSignup={s.handleEmbeddedSignup}
                  showManualConfig={s.showManualConfig}
                  setShowManualConfig={s.setShowManualConfig}
                />

                {s.showManualConfig && s.config && (
                  <WhatsAppChannelDetails
                    config={s.config}
                    showManualConfig={s.showManualConfig}
                    setShowManualConfig={s.setShowManualConfig}
                    phoneNumberId={s.phoneNumberId}
                    setPhoneNumberId={s.setPhoneNumberId}
                    accessToken={s.accessToken}
                    setAccessToken={s.setAccessToken}
                    businessPhoneNumber={s.businessPhoneNumber}
                    setBusinessPhoneNumber={s.setBusinessPhoneNumber}
                    onSave={s.handleSave}
                    isSaving={s.isSaving}
                    copiedField={s.copiedField}
                    onCopy={s.handleCopy}
                  />
                )}
              </>
            ) : (
              <>
                <WhatsAppStatusCard
                  config={s.config}
                  isEnabled={s.isEnabled}
                  onToggleEnabled={s.handleToggleEnabled}
                  onDisconnect={s.handleDisconnect}
                  isDisconnecting={s.isDisconnecting}
                />

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
                  <WhatsAppTestMessage
                    testPhone={s.testPhone}
                    setTestPhone={s.setTestPhone}
                    useTemplate={s.useTemplate}
                    setUseTemplate={s.setUseTemplate}
                    testMessage={s.testMessage}
                    setTestMessage={s.setTestMessage}
                    onSend={s.handleTestSend}
                    isTesting={s.isTesting}
                    testResult={s.testResult}
                    testError={s.testError}
                  />

                  <WhatsAppChannelDetails
                    config={s.config}
                    showManualConfig={s.showManualConfig}
                    setShowManualConfig={s.setShowManualConfig}
                    phoneNumberId={s.phoneNumberId}
                    setPhoneNumberId={s.setPhoneNumberId}
                    accessToken={s.accessToken}
                    setAccessToken={s.setAccessToken}
                    businessPhoneNumber={s.businessPhoneNumber}
                    setBusinessPhoneNumber={s.setBusinessPhoneNumber}
                    onSave={s.handleSave}
                    isSaving={s.isSaving}
                    copiedField={s.copiedField}
                    onCopy={s.handleCopy}
                  />
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export { WhatsAppScreen };
