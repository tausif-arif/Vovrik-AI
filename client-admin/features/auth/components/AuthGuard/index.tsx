"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "../../hooks/useSession";

const UNAUTH_ROUTES = new Set([
  "/",
  "/login",
  "/signup",
  "/forgot-password",
  "/reset-password",
  "/preview",
]);

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, token } = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const isUnauthRoute = pathname ? UNAUTH_ROUTES.has(pathname) : false;

  useEffect(() => {
    if (!user || !token) {
      if (!isUnauthRoute) {
        router.replace("/login");
      }
    } else if (pathname === "/login" || pathname === "/signup") {
      router.replace("/dashboard/home");
    }
  }, [user, token, pathname, isUnauthRoute, router]);

  if ((!user || !token) && !isUnauthRoute) {
    return null;
  }

  return <>{children}</>;
}
