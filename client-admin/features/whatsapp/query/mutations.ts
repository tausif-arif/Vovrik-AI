"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { whatsappApi } from "../api/whatsappApi";
import { whatsappKeys } from "./keys";
import { toast } from "../../../shared/components/Toast";
import {
  WhatsAppAdminTestSendPayload,
  WhatsAppTenantConfigUpdatePayload,
} from "../types/whatsapp.types";

export function useUpdateWhatsAppConfigMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: WhatsAppTenantConfigUpdatePayload) =>
      whatsappApi.updateConfig(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: whatsappKeys.config() });
      toast.success("WhatsApp configuration saved successfully!");
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Failed to save WhatsApp configuration", err.message);
    },
  });
}

export function useDisconnectWhatsAppMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => whatsappApi.disconnect(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: whatsappKeys.config() });
      toast.success("WhatsApp disconnected successfully.");
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Failed to disconnect WhatsApp", err.message);
    },
  });
}

export function useTestSendWhatsAppMutation(onSuccessCallback?: () => void) {
  return useMutation({
    mutationFn: (payload: WhatsAppAdminTestSendPayload) =>
      whatsappApi.testSend(payload),
    onSuccess: (data) => {
      toast.success(
        "Test message delivered to Meta!",
        `Sent to ${data.to} via WhatsApp.`
      );
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Message delivery failed", err.message);
    },
  });
}
