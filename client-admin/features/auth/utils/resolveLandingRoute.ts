"use client";

import { fetchApi } from "../../../lib/api";

export function isJwtExpired(token: string | null): boolean {
  if (!token) return true;
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return true;
    const payload = JSON.parse(atob(parts[1].replace(/-/g, "+").replace(/_/g, "/")));
    if (typeof payload?.exp !== "number") return false;
    return payload.exp * 1000 <= Date.now() + 5000;
  } catch {
    return true;
  }
}

export async function resolvePostAuthRoute(): Promise<"/onboarding" | "/dashboard/home"> {
  try {
    const overview = await fetchApi("/admin/overview");
    if (typeof overview?.documents === "number" && overview.documents === 0) {
      return "/onboarding";
    }
  } catch {
    // Default safely to dashboard home if overview check fails transiently
  }
  return "/dashboard/home";
}
