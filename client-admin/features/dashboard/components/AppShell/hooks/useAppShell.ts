"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { fetchApi } from "../../../../../lib/api";
import { useSession } from "../../../../auth/hooks/useSession";

export interface TenantItem {
  id: string;
  name: string;
  slug: string;
  role: string;
}

export function useAppShell() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useSession();

  const [playgroundOpen, setPlaygroundOpen] = useState(false);
  const [tenants, setTenants] = useState<TenantItem[]>([]);
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newAgentName, setNewAgentName] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadTenants() {
      try {
        const data = await fetchApi("/auth/my-tenants");
        if (active && Array.isArray(data)) setTenants(data);
      } catch {
        // Non-fatal on initial load
      }
    }
    if (user) void loadTenants();
    return () => {
      active = false;
    };
  }, [user]);

  const switchTenant = async (tenantId: string) => {
    try {
      const data = await fetchApi("/auth/switch", {
        method: "POST",
        body: JSON.stringify({ tenant_id: tenantId }),
      });
      if (data?.access_token && data?.user) {
        useSession.getState().setSession(data.user, data.access_token);
      }
      setIsDropdownOpen(false);
      window.location.href = "/dashboard/home";
    } catch {
      // Handled silently if switch fails
    }
  };

  const createAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAgentName.trim()) return;
    setIsCreating(true);
    try {
      const data = await fetchApi("/auth/my-tenants", {
        method: "POST",
        body: JSON.stringify({ tenant_name: newAgentName.trim() }),
      });
      setTenants((prev) => [...prev, data]);
      await switchTenant(data.id);
    } catch {
      setIsCreating(false);
    }
  };

  const currentTenant = tenants.find((t) => t.id === user?.tenant_id) || {
    name: "My Agent",
    slug: "",
  };

  return {
    pathname,
    navigate: router.push,
    user,
    signOut,
    tenants,
    currentTenant,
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
