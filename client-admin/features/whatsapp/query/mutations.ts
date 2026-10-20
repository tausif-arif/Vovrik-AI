"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { whatsappApi } from "../api/whatsappApi";
import { whatsappKeys } from "./keys";
import { toast } from "../../../shared/components/Toast";
import {
  WhatsAppAdminTestSendPayload,
  WhatsAppEmbeddedSignupPayload,
  WhatsAppTenantConfigUpdatePayload,
} from "../types/whatsapp.types";

export function useQuickConnectWhatsAppMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => whatsappApi.quickConnect(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: whatsappKeys.config() });
      toast.success("WhatsApp Connected!", "Your AI agent is now active on WhatsApp.");
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Failed to connect WhatsApp", err.message);
    },
  });
}

export function useEmbeddedSignupWhatsAppMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: WhatsAppEmbeddedSignupPayload) =>
      whatsappApi.embeddedSignup(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: whatsappKeys.config() });
      toast.success("WhatsApp Connected!", "Your Meta WhatsApp Business account is linked.");
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Embedded Signup Failed", err.message);
    },
  });
}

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
        "Meta API Accepted Message",
        `Queued by Meta for ${data.wa_id || data.to}`
      );
      if (onSuccessCallback) onSuccessCallback();
    },
    onError: (err: Error) => {
      toast.error("Message delivery failed", err.message);
    },
  });
}
