"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactNode, useEffect, useRef, useState } from "react";
import { ToastProvider } from "../shared/components/Toast";
import { useSession } from "../features/auth/hooks/useSession";

export function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  const tenantId = useSession((s) => s.user?.tenant_id ?? null);
  const prevTenantRef = useRef<string | null | undefined>(undefined);

  useEffect(() => {
    if (prevTenantRef.current !== undefined && prevTenantRef.current !== tenantId) {
      queryClient.clear();
    }
    prevTenantRef.current = tenantId;
  }, [tenantId, queryClient]);

  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        {children}
      </ToastProvider>
    </QueryClientProvider>
  );
}
