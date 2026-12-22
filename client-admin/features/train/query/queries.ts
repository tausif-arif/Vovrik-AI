"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { trainKeys } from "./keys";

export interface KnowledgeDoc {
  id: string;
  title: string;
  source_type?: string;
  source_ref?: string | null;
  raw_text?: string | null;
  status: string;
  chunks: number;
  indexed: number;
  created_at: string;
}

export interface CatalogItem {
  id: string;
  name: string;
  description?: string | null;
  entity_type: string;
  price_min?: number | null;
  price_max?: number | null;
  price_state?: string;
  currency?: string | null;
  contact?: Record<string, any>;
  location?: Record<string, any>;
  media?: Array<{ url?: string; type?: string }>;
  attributes?: Record<string, any>;
  tags?: string[];
}

export interface ContentGap {
  id: string;
  query: string;
  occurrences: number;
  last_seen_at: string;
  asked_question: boolean;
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
