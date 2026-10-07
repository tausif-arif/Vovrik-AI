"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "../../hooks/useSession";

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, token } = useSession();
  const router = useRouter();
  const pathname = usePathname();

  if (pathname === "/preview") {
    return <>{children}</>;
  }

  useEffect(() => {
    const isUnauthRoute = pathname === "/login" || pathname === "/signup" || pathname === "/" || pathname === "/preview";
    
    if (!user || !token) {
      if (!isUnauthRoute) {
        router.replace("/login");
      }
    } else {
      if (pathname === "/login" || pathname === "/signup") {
        router.replace("/dashboard/conversations");
      }
    }
  }, [user, token, pathname, router]);

  const isUnauthRoute = pathname === "/login" || pathname === "/signup" || pathname === "/" || pathname === "/preview";
  if (!user || !token) {
    if (!isUnauthRoute) {
      return null;
    }
  }

  return <>{children}</>;
}
