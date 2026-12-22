"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface User {
  id: string;
  email: string;
  tenant_id: string;
}

interface SessionStore {
  user: User | null;
  token: string | null;
  setSession: (user: User, token: string) => void;
  signOut: () => void;
}

export const useSession = create<SessionStore>()(
  persist(
    (set) => ({
      user: null,
      token: null,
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
        }
        set({ user: null, token: null });
      },
    }),
    {
      name: "session",
    }
  )
);
