"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { designKeys } from "./keys";

export function useAgentConfigQuery() {
  return useQuery({
    queryKey: designKeys.agent(),
    queryFn: () => fetchApi("/admin/agent"),
  });
}

export function useApiKeysQuery() {
  return useQuery({
    queryKey: designKeys.apiKeys(),
    queryFn: () => fetchApi("/admin/api-keys"),
  });
}
