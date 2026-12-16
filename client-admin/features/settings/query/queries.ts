"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { settingsKeys } from "./keys";

export interface ApiKey {
  id: string;
  label: string;
  prefix: string;
  key_type: string;
  created_at: string;
}

export interface TenantDomain {
  id: string;
  origin: string;
  is_widget_origin: boolean;
  is_admin_origin: boolean;
  allow_wildcard: boolean;
  created_at: string;
}

export function useSettingsApiKeysQuery() {
  return useQuery<ApiKey[]>({
    queryKey: settingsKeys.apiKeys(),
    queryFn: () => fetchApi("/admin/api-keys").catch(() => []),
  });
}

export function useSettingsDomainsQuery() {
  return useQuery<TenantDomain[]>({
    queryKey: [...settingsKeys.all, "domains"] as const,
    queryFn: () => fetchApi("/admin/domains").catch(() => []),
  });
}
