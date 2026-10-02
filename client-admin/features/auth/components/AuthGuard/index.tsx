"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "../../hooks/useSession";

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, token } = useSession();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!user || !token) {
      if (!pathname?.startsWith("/auth")) {
        router.replace("/auth/login");
      }
    } else {
      if (pathname?.startsWith("/auth")) {
        router.replace("/dashboard/conversations");
      }
    }
  }, [user, token, pathname, router]);

  if (!user || !token) {
    if (!pathname?.startsWith("/auth")) {
      return null;
    }
  }

  return <>{children}</>;
}
