"use client";

import { useEffect, useState } from "react";
import {
  useDisconnectWhatsAppMutation,
  useEmbeddedSignupWhatsAppMutation,
  useQuickConnectWhatsAppMutation,
  useTestSendWhatsAppMutation,
  useUpdateWhatsAppConfigMutation,
} from "../query/mutations";
import { useWhatsAppConfigQuery, useWhatsAppMetaAppInfoQuery } from "../query/queries";
import { WhatsAppEmbeddedSignupPayload } from "../types/whatsapp.types";

export function useWhatsAppSettings() {
  const { data: config, isLoading, isError, refetch } = useWhatsAppConfigQuery();
  const { data: appInfo } = useWhatsAppMetaAppInfoQuery();

  const [phoneNumberId, setPhoneNumberId] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [businessPhoneNumber, setBusinessPhoneNumber] = useState("");
  const [isEnabled, setIsEnabled] = useState(true);
  const [showManualConfig, setShowManualConfig] = useState(false);

  // Test send state
  const [testPhone, setTestPhone] = useState("");
  const [useTemplate, setUseTemplate] = useState(true);
  const [testMessage, setTestMessage] = useState("Hello from Smart Agent AI!");
  const [copiedField, setCopiedField] = useState<string | null>(null);

  useEffect(() => {
    if (config) {
      setPhoneNumberId(config.phone_number_id || "");
      setBusinessPhoneNumber(config.business_phone_number || "");
      setIsEnabled(config.is_enabled);
    }
  }, [config]);

  const updateMutation = useUpdateWhatsAppConfigMutation();
  const disconnectMutation = useDisconnectWhatsAppMutation();
  const testSendMutation = useTestSendWhatsAppMutation();
  const quickConnectMutation = useQuickConnectWhatsAppMutation();
  const embeddedSignupMutation = useEmbeddedSignupWhatsAppMutation();

  const handleQuickConnect = () => quickConnectMutation.mutate();
  const handleEmbeddedSignup = (p: WhatsAppEmbeddedSignupPayload) => embeddedSignupMutation.mutate(p);

  const handleSave = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!phoneNumberId.trim()) return;

    updateMutation.mutate({
      phone_number_id: phoneNumberId.trim(),
      access_token: accessToken.trim() || undefined,
      business_phone_number: businessPhoneNumber.trim() || undefined,
      is_enabled: isEnabled,
    });
  };

  const handleToggleEnabled = () => {
    const nextState = !isEnabled;
    setIsEnabled(nextState);
    if (config?.is_connected) {
      updateMutation.mutate({
        phone_number_id: phoneNumberId.trim() || config.phone_number_id || "",
        business_phone_number: businessPhoneNumber.trim() || undefined,
        is_enabled: nextState,
      });
    }
  };

  const handleDisconnect = () => {
    if (confirm("Are you sure you want to disconnect WhatsApp? Your AI agent will stop answering on this number.")) {
      disconnectMutation.mutate(undefined, {
        onSuccess: () => {
          setPhoneNumberId("");
          setAccessToken("");
          setBusinessPhoneNumber("");
        },
      });
    }
  };

  const handleTestSend = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!testPhone.trim()) return;

    testSendMutation.reset();
    testSendMutation.mutate({
      to_phone: testPhone.trim(),
      use_template: useTemplate,
      message: testMessage.trim() || undefined,
    });
  };

  const handleCopy = (text: string, fieldName: string) => {
    navigator.clipboard.writeText(text);
    setCopiedField(fieldName);
    setTimeout(() => setCopiedField(null), 2000);
  };

  return {
    config,
    isLoading,
    isError,
    refetch,
    // Form fields
    phoneNumberId,
    setPhoneNumberId,
    accessToken,
    setAccessToken,
    businessPhoneNumber,
    setBusinessPhoneNumber,
    isEnabled,
    handleToggleEnabled,
    handleSave,
    isSaving: updateMutation.isPending,
    // Disconnect
    handleDisconnect,
    isDisconnecting: disconnectMutation.isPending,
    // Test send
    testPhone,
    setTestPhone,
    useTemplate,
    setUseTemplate,
    testMessage,
    setTestMessage,
    handleTestSend,
    isTesting: testSendMutation.isPending,
    testResult: testSendMutation.data,
    testError: testSendMutation.error ? testSendMutation.error.message : null,
    // Onboarding / Connection
    appInfo,
    handleQuickConnect,
    handleEmbeddedSignup,
    isConnecting: quickConnectMutation.isPending || embeddedSignupMutation.isPending,
    showManualConfig,
    setShowManualConfig,
    // Copy
    copiedField,
    handleCopy,
  };
}
