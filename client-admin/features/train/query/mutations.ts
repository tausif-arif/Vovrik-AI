"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { toast } from "../../../shared/components/Toast";
import { trainKeys } from "./keys";

export function useUploadKnowledgeMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.knowledge() });
      toast({ title: "Document indexed into semantic knowledge base." });
      if (onSuccessCallback) onSuccessCallback();
    },
  });
}

export function useDeleteKnowledgeMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => fetchApi(`/admin/knowledge/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.knowledge() });
      toast({ title: "Document removed." });
    },
  });
}

export function useCreateCatalogMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (item: {
      name: string;
      description: string;
      entity_type: string;
      price_min?: number;
      price_state?: "live" | "on_request" | "unknown";
      currency?: string;
      location?: Record<string, any>;
    }) =>
      fetchApi("/admin/catalog", { method: "POST", body: JSON.stringify(item) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.catalog() });
      toast({ title: "Offering added and indexed for AI search." });
      if (onSuccessCallback) onSuccessCallback();
    },
  });
}

export function useDeleteCatalogMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => fetchApi(`/admin/catalog/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.catalog() });
      toast({ title: "Offering removed from catalog." });
    },
  });
}

export function useSaveGapAnswerMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.knowledge() });
      queryClient.invalidateQueries({ queryKey: trainKeys.contentGaps() });
      toast({ title: "Answer indexed! The agent will use this for future queries." });
    },
  });
}
