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

export function useSettingsApiKeysQuery() {
  return useQuery<ApiKey[]>({
    queryKey: settingsKeys.apiKeys(),
    queryFn: () => fetchApi("/admin/api-keys").catch(() => []),
  });
}
