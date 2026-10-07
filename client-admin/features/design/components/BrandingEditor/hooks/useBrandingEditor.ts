"use client";

import { useState, useEffect } from "react";
import { useAgentConfigQuery, useApiKeysQuery } from "../../../query/queries";
import { useSaveAgentConfigMutation } from "../../../query/mutations";

export function useBrandingEditor() {
  const { data: agentData, isLoading } = useAgentConfigQuery();
  const { data: keys = [] } = useApiKeysQuery();

  const [apiKey, setApiKey] = useState<string | null>(null);

  useEffect(() => {
    if (keys && Array.isArray(keys)) {
      const widgetKey = keys.find((k: any) => k.key_type === "widget_public" && k.is_active);
      if (widgetKey) setApiKey(widgetKey.key);
    }
  }, [keys]);

  useEffect(() => {
    if (apiKey && !document.querySelector('script[src="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = "/widget.js";
      script.async = true;
      document.body.appendChild(script);
    }
  }, [apiKey]);

  const [config, setConfig] = useState({
    businessName: "",
    greeting: "",
    brandColor: "#f97316",
    chips: "",
  });

  useEffect(() => {
    const widget = document.querySelector("smart-agent-widget") as any;
    if (widget && widget.updateConfig) {
      widget.updateConfig({
        branding: {
          business_name: config.businessName,
          persona_name: config.businessName,
          primary_color: config.brandColor,
          avatar_initials: config.businessName ? config.businessName.charAt(0).toUpperCase() : "A",
        },
        greeting: config.greeting,
      }, null);
    }
  }, [config]);

  useEffect(() => {
    if (agentData) {
      setConfig({
        businessName: agentData.settings?.business_name || agentData.tenant_name || "",
        greeting: agentData.settings?.greeting || "Hi! How can I help you today?",
        brandColor: agentData.settings?.brand_color || "#f97316",
        chips: (agentData.settings?.chips || [])
          .map((c: any) => (typeof c === "string" ? c : c?.label || ""))
          .filter(Boolean)
          .join(", "),
      });
    }
  }, [agentData]);

  const saveMutation = useSaveAgentConfigMutation();

  const handleSave = () => {
    saveMutation.mutate({
      business_name: config.businessName,
      greeting: config.greeting,
      brand_color: config.brandColor,
      chips: config.chips.split(",").map((s) => s.trim()).filter(Boolean),
    });
  };

  return {
    config,
    setConfig,
    saveMutation,
    handleSave,
    isLoading,
  };
}
