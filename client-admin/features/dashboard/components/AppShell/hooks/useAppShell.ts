"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { fetchApi } from "../../../../../lib/api";
import { useSession } from "../../../../auth/hooks/useSession";
import { resolvePostAuthRoute } from "../../../../auth/utils/resolveLandingRoute";

export interface TenantItem {
  id: string;
  name: string;
  slug: string;
  role: string;
}

function readCachedTenantName(tenantId?: string): string {
  if (!tenantId || typeof window === "undefined") return "";
  return window.sessionStorage.getItem(`sa_tenant_name:${tenantId}`) || "";
}

function writeCachedTenantName(tenantId: string, name: string): void {
  if (!tenantId || !name || typeof window === "undefined") return;
  window.sessionStorage.setItem(`sa_tenant_name:${tenantId}`, name);
}

export function useAppShell() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useSession();

  const [playgroundOpen, setPlaygroundOpen] = useState(false);
  const [tenants, setTenants] = useState<TenantItem[]>([]);
  const [tenantsLoaded, setTenantsLoaded] = useState(false);
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newAgentName, setNewAgentName] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadTenants() {
      try {
        const data = await fetchApi("/auth/my-tenants");
        if (active && Array.isArray(data)) {
          setTenants(data);
          for (const t of data) {
            if (t?.id && t?.name) writeCachedTenantName(t.id, t.name);
          }
        }
      } catch {
        // Non-fatal on initial load
      } finally {
        if (active) setTenantsLoaded(true);
      }
    }
    if (user) {
      setTenantsLoaded(false);
      void loadTenants();
    }
    return () => {
      active = false;
    };
  }, [user?.tenant_id]);

  const switchTenant = async (tenantId: string, knownName?: string) => {
    try {
      const data = await fetchApi("/auth/switch", {
        method: "POST",
        body: JSON.stringify({ tenant_id: tenantId }),
      });
      if (data?.access_token && data?.user) {
        const resolvedName = knownName || tenants.find((t) => t.id === tenantId)?.name || "";
        if (resolvedName) writeCachedTenantName(tenantId, resolvedName);
        useSession.getState().setSession(data.user, data.access_token);
      }
      setIsDropdownOpen(false);
      const nextRoute = await resolvePostAuthRoute();
      window.location.href = nextRoute;
    } catch {
      // Handled silently if switch fails
    }
  };

  const createAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanName = newAgentName.trim();
    if (!cleanName) return;
    setIsCreating(true);
    try {
      const data = await fetchApi("/auth/my-tenants", {
        method: "POST",
        body: JSON.stringify({ tenant_name: cleanName }),
      });
      setTenants((prev) => [...prev, data]);
      await switchTenant(data.id, data.name || cleanName);
    } catch {
      setIsCreating(false);
    }
  };

  const matched = tenants.find((t) => t.id === user?.tenant_id);
  const cachedName = readCachedTenantName(user?.tenant_id);
  const resolvedName = matched?.name || cachedName || (tenantsLoaded ? "Workspace" : "");

  return {
    pathname,
    navigate: router.push,
    user,
    signOut,
    tenants,
    currentTenant: {
      name: resolvedName,
      slug: matched?.slug || "",
      loading: !resolvedName && !tenantsLoaded,
    },
    playgroundOpen,
    setPlaygroundOpen,
    isDropdownOpen,
    setIsDropdownOpen,
    isCreateModalOpen,
    setIsCreateModalOpen,
    newAgentName,
    setNewAgentName,
    isCreating,
    switchTenant,
    createAgent,
  };
}
