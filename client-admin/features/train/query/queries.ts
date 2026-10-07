"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { trainKeys } from "./keys";

export interface KnowledgeDoc {
  id: string;
  title: string;
  status: string;
  chunks: number;
  indexed: number;
  created_at: string;
}

export interface CatalogItem {
  id: string;
  name: string;
  description: string;
  price?: number;
  category: string;
  meta?: Record<string, any>;
}

export interface ContentGap {
  id: string;
  query: string;
  occurrences: number;
  last_seen_at: string;
  asked_question: string;
}

export function useKnowledgeQuery() {
  return useQuery<KnowledgeDoc[]>({
    queryKey: trainKeys.knowledge(),
    queryFn: () => fetchApi("/admin/knowledge").catch(() => []),
  });
}

export function useCatalogQuery() {
  return useQuery<CatalogItem[]>({
    queryKey: trainKeys.catalog(),
    queryFn: () => fetchApi("/admin/catalog").catch(() => []),
  });
}

export function useContentGapsQuery() {
  return useQuery<ContentGap[]>({
    queryKey: trainKeys.contentGaps(),
    queryFn: () => fetchApi("/admin/content-gaps").catch(() => []),
  });
}
