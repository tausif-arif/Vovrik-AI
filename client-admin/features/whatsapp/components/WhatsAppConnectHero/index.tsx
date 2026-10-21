"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, ChevronDown, ChevronUp, Loader2, MessageSquare, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { WhatsAppEmbeddedSignupPayload, WhatsAppMetaAppInfo } from "../../types/whatsapp.types";

interface WhatsAppConnectHeroProps {
  appInfo?: WhatsAppMetaAppInfo;
  isConnecting: boolean;
  onQuickConnect: () => void;
  onEmbeddedSignup: (payload: WhatsAppEmbeddedSignupPayload) => void;
  showManualConfig: boolean;
  setShowManualConfig: (val: boolean | ((prev: boolean) => boolean)) => void;
}

declare global {
  interface Window {
    fbAsyncInit?: () => void;
    FB?: any;
  }
}

export default function WhatsAppConnectHero({
  appInfo,
  isConnecting,
  onQuickConnect,
  onEmbeddedSignup,
  showManualConfig,
  setShowManualConfig,
}: WhatsAppConnectHeroProps) {
  const [sdkReady, setSdkReady] = useState(false);

  useEffect(() => {
    if (!appInfo?.app_id) return;
    if (window.FB) {
      setSdkReady(true);
      return;
    }
    window.fbAsyncInit = function () {
      window.FB.init({
        appId: appInfo.app_id,
        cookie: true,
        xfbml: true,
        version: "v20.0",
      });
      setSdkReady(true);
    };
    const script = document.createElement("script");
    script.src = "https://connect.facebook.net/en_US/sdk.js";
    script.async = true;
    script.defer = true;
    const onMessage = (e: MessageEvent) => {
      if (!e.origin.includes("facebook.com")) return;
      try {
        const d = typeof e.data === "string" ? JSON.parse(e.data) : e.data;
        if (d?.type === "WA_EMBEDDED_SIGNUP" && d?.data) {
          onEmbeddedSignup({ phone_number_id: d.data.phone_number_id, waba_id: d.data.waba_id });
        }
      } catch {}
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [appInfo?.app_id, onEmbeddedSignup]);

  const handleLaunchSignup = () => {
    if (window.FB && appInfo?.app_id) {
      const opts: any = {
        scope: "whatsapp_business_management,whatsapp_business_messaging",
        response_type: "code",
        override_default_response_type: true,
        extras: { setup: {} },
      };
      if (appInfo?.config_id) opts.config_id = appInfo.config_id;
      window.FB.login((res: any) => {
        if (res.authResponse?.code) onEmbeddedSignup({ code: res.authResponse.code });
        else if (res.authResponse?.accessToken) onEmbeddedSignup({ access_token: res.authResponse.accessToken });
      }, opts);
    } else {
      onQuickConnect();
    }
  };

  return (
    <div className="rounded-xl border border-hairline bg-canvas p-6 md:p-8 shadow-xs space-y-6">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 border-b border-hairline pb-6">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
            <Sparkles className="h-3 w-3 text-[#25D366]" />
            Official Meta WhatsApp Integration
          </div>
          <h2 className="text-xl font-bold tracking-tight text-ink">Connect Your WhatsApp Account</h2>
          <p className="text-xs text-body max-w-lg">
            Let your AI assistant handle customer chats 24/7 on WhatsApp without entering complex API keys.
          </p>
        </div>
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 shrink-0">
          {appInfo?.has_platform_default && (
            <button
              type="button"
              onClick={onQuickConnect}
              disabled={isConnecting}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-hairline bg-canvas-soft px-3.5 py-2 text-xs font-semibold text-ink hover:bg-canvas transition-colors disabled:opacity-50 cursor-pointer"
            >
              <Zap className="h-3.5 w-3.5 text-amber-500" />
              <span>Use Demo Sandbox</span>
            </button>
          )}
          <button
            type="button"
            onClick={handleLaunchSignup}
            disabled={isConnecting}
            className="flex items-center justify-center gap-2 rounded-lg bg-[#25D366] px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-[#20ba59] transition-all disabled:opacity-50 cursor-pointer"
          >
            {isConnecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <MessageSquare className="h-3.5 w-3.5" />}
            <span>Connect Official Account</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          { icon: Zap, color: "text-primary", title: "Zero Technical Friction", desc: "No developer tokens or webhook endpoints to configure. Connect in seconds." },
          { icon: ShieldCheck, color: "text-emerald-600", title: "Official Cloud API", desc: "Backed directly by Meta's enterprise infrastructure with end-to-end privacy." },
          { icon: CheckCircle2, color: "text-[#25D366]", title: "24/7 Autonomous Agent", desc: "Answers customer queries, provides recommendations, and captures qualified leads." },
        ].map((item, i) => (
          <div key={i} className="rounded-lg border border-hairline bg-canvas-soft/60 p-4 space-y-1.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-ink">
              <item.icon className={`h-4 w-4 shrink-0 ${item.color}`} />
              <span>{item.title}</span>
            </div>
            <p className="text-[11px] text-mute">{item.desc}</p>
          </div>
        ))}
      </div>

      <div className="pt-2 flex items-center justify-between text-xs text-mute border-t border-hairline">
        <span>Are you a developer who needs custom Meta app credentials?</span>
        <button
          type="button"
          onClick={() => setShowManualConfig((prev) => !prev)}
          className="flex items-center gap-1 font-semibold text-primary hover:underline cursor-pointer"
        >
          <span>{showManualConfig ? "Hide Manual Setup" : "Manual / Custom App Setup"}</span>
          {showManualConfig ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>
    </div>
  );
}
