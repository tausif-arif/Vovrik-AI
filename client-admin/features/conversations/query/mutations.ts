"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { toast } from "../../../shared/components/Toast";

export function useSaveKnowledgeMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      toast({ title: "Answer saved! The agent has incorporated this knowledge." });
      if (onSuccessCallback) onSuccessCallback();
    },
  });
}
