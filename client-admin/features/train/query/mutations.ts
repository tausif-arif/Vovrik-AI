"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { toast } from "../../../shared/components/Toast";
import { trainKeys } from "./keys";

export interface CatalogPayload {
  name: string;
  description: string;
  entity_type: string;
  price_min?: number | null;
  price_state?: "live" | "on_request" | "unknown";
  currency?: string;
  contact?: Record<string, any>;
  location?: Record<string, any>;
  media?: Array<{ url: string; type: string }>;
  attributes?: Record<string, any>;
}

export function useUploadKnowledgeMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", { method: "POST", body: JSON.stringify(data) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.knowledge() });
      toast({ title: "Document indexed into semantic knowledge base." });
      onSuccessCallback?.();
    },
  });
}

export function useUpdateKnowledgeMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: { id: string; title: string; text: string }) =>
      fetchApi(`/admin/knowledge/${data.id}`, {
        method: "PUT",
        body: JSON.stringify({ title: data.title, text: data.text }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.knowledge() });
      toast({ title: "Document updated and re-indexed." });
      onSuccessCallback?.();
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
    mutationFn: (item: CatalogPayload) =>
      fetchApi("/admin/catalog", { method: "POST", body: JSON.stringify(item) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.catalog() });
      toast({ title: "Offering added and indexed for AI search." });
      onSuccessCallback?.();
    },
  });
}

export function useUpdateCatalogMutation(onSuccessCallback?: () => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, item }: { id: string; item: CatalogPayload }) =>
      fetchApi(`/admin/catalog/${id}`, { method: "PUT", body: JSON.stringify(item) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: trainKeys.catalog() });
      toast({ title: "Offering updated and re-indexed." });
      onSuccessCallback?.();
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
