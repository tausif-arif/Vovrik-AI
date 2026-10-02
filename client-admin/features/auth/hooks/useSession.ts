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
      setSession: (user, token) => set({ user, token }),
      signOut: () => set({ user: null, token: null }),
    }),
    {
      name: "session",
    }
  )
);
