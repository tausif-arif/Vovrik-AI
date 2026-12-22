"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { dashboardKeys } from "./keys";

export function useOverviewQuery() {
  return useQuery<any>({
    queryKey: dashboardKeys.overview,
    queryFn: () => fetchApi("/admin/overview").catch(() => ({})),
    staleTime: 0,
    refetchOnMount: "always",
  });
}

export function useContentGapsQuery() {
  return useQuery<any[]>({
    queryKey: dashboardKeys.contentGaps,
    queryFn: () => fetchApi("/admin/content-gaps").catch(() => []),
  });
}

export function useCatalogOfferingsQuery() {
  return useQuery<any[]>({
    queryKey: dashboardKeys.catalogOfferings,
    queryFn: () => fetchApi("/admin/offerings").catch(() => []),
  });
}
