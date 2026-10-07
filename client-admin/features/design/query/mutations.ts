"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { toast } from "../../../shared/components/Toast";
import { designKeys } from "./keys";

export function useSaveAgentConfigMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (config: {
      business_name: string;
      greeting: string;
      brand_color: string;
      chips: string[];
    }) =>
      fetchApi("/admin/agent", {
        method: "PUT",
        body: JSON.stringify(config),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: designKeys.agent() });
      toast({ title: "Widget branding saved successfully!" });
    },
  });
}
