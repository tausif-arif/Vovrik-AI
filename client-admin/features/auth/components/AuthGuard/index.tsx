"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { useSession } from "../../hooks/useSession";
import { isJwtExpired, resolvePostAuthRoute } from "../../utils/resolveLandingRoute";

const UNAUTH_ROUTES = new Set([
  "/",
  "/login",
  "/signup",
  "/forgot-password",
  "/reset-password",
  "/preview",
]);

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, token, _hasHydrated, signOut } = useSession();
  const router = useRouter();
  const pathname = usePathname();
  const isUnauthRoute = pathname ? UNAUTH_ROUTES.has(pathname) : false;
  const checkingRedirectRef = useRef(false);

  useEffect(() => {
    if (!_hasHydrated) return;

    if (!user || !token) {
      if (!isUnauthRoute) {
        router.replace("/login");
      }
      return;
    }

    if ((pathname === "/login" || pathname === "/signup") && !checkingRedirectRef.current) {
      if (isJwtExpired(token)) {
        signOut();
        return;
      }
      checkingRedirectRef.current = true;
      void resolvePostAuthRoute()
        .then((target) => {
          router.replace(target);
        })
        .finally(() => {
          checkingRedirectRef.current = false;
        });
    }
  }, [_hasHydrated, user, token, pathname, isUnauthRoute, router, signOut]);

  if (!_hasHydrated && !isUnauthRoute) {
    return null;
  }

  if ((!user || !token) && !isUnauthRoute) {
    return null;
  }

  return <>{children}</>;
}
