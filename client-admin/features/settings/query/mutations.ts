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
