"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface SessionUserInfo {
  id?: string;
  user_id?: string;
  email: string;
  tenant_id: string;
}

interface SessionStore {
  user: SessionUserInfo | null;
  token: string | null;
  _hasHydrated: boolean;
  setHasHydrated: (hydrated: boolean) => void;
  setSession: (user: SessionUserInfo, token: string) => void;
  signOut: () => void;
}

export const useSession = create<SessionStore>()(
  persist(
    (set) => ({
      user: null,
      token: null,
      _hasHydrated: false,
      setHasHydrated: (hydrated) => set({ _hasHydrated: hydrated }),
      setSession: (user, token) => {
        if (typeof window !== "undefined") {
          window.localStorage.setItem("sa_access_token", token);
          window.localStorage.setItem("sa_user", JSON.stringify({ accessToken: token, user }));
        }
        set({ user, token });
      },
      signOut: () => {
        if (typeof window !== "undefined") {
          window.localStorage.removeItem("sa_access_token");
          window.localStorage.removeItem("sa_user");
          void fetch("/v1/auth/logout", { method: "POST", credentials: "include" }).catch(() => {});
        }
        set({ user: null, token: null });
      },
    }),
    {
      name: "session",
      onRehydrateStorage: () => (state) => {
        state?.setHasHydrated(true);
      },
    }
  )
);
