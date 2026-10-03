"use client";

/**
 * Entry route. Sends people to the dashboard or the login form depending on whether a
 * session exists, which means this page cannot be server-rendered — the session lives
 * in localStorage and the refresh cookie is unreadable on the server.
 */
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useSession } from "../features/auth/hooks/useSession";

export default function Home() {
  const router = useRouter();
  const { user } = useSession();

  useEffect(() => {
    // Wait for the boot refresh, or a signed-in user is bounced to /login on a
    // cold load before their session has had a chance to restore.
    router.replace(user ? "/dashboard" : "/login");
  }, [user, router]);

  return (
    <main className="flex flex-1 items-center justify-center">
      <p className="text-sm text-mute">Loading…</p>
    </main>
  );
}
