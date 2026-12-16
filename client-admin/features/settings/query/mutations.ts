"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { toast } from "../../../shared/components/Toast";
import { settingsKeys } from "./keys";

export function useCreateApiKeyMutation(onSuccessCallback?: (key: string) => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () =>
      fetchApi("/admin/api-keys", {
        method: "POST",
        body: JSON.stringify({ label: "Widget Key", key_type: "widget_public" }),
      }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: settingsKeys.apiKeys() });
      toast({ title: "New API Key generated successfully!" });
      if (onSuccessCallback && data?.key) onSuccessCallback(data.key);
    },
  });
}

export function useAddDomainMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (origin: string) =>
      fetchApi("/admin/domains", {
        method: "POST",
        body: JSON.stringify({ origin, is_widget_origin: true, is_admin_origin: false }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [...settingsKeys.all, "domains"] });
      toast({ title: "Website origin added to allowlist." });
      if (onSuccessCallback) onSuccessCallback();
    },
  });
}

export function useDeleteDomainMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (domainId: string) =>
      fetchApi(`/admin/domains/${domainId}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [...settingsKeys.all, "domains"] });
      toast({ title: "Origin removed from allowlist." });
    },
  });
}
