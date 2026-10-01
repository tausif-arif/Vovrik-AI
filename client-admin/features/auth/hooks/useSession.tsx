/**
 * Session state for the whole app.
 *
 * This is genuinely global state — every route needs to know whether there is a
 * session — so it lives in one hook used by one provider rather than being duplicated
 * per feature (RULES.frontend 13, 40). Everything else stays feature-local.
 */
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import {
  clearSession,
  getSession,
  setSession,
  setUnauthorizedHandler,
  type SessionUser,
} from "../../../shared/api/client";
import { logout as logoutRequest, refreshSession } from "../api/authApi";

type SessionState = {
  user: SessionUser | null;
  /** True until the boot refresh settles, so we don't flash the login form. */
  initialising: boolean;
  signIn(accessToken: string, user: SessionUser): void;
  signOut(): Promise<void>;
};

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(
    () => getSession()?.user ?? null,
  );
  const [initialising, setInitialising] = useState(true);

  // Restore the session on boot from the refresh cookie. An account created moments
  // ago still has a valid refresh cookie even though localStorage may be empty.
  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        const session = await refreshSession();
        if (cancelled) return;
        setSession({ accessToken: session.access_token, user: session.user });
        setUser(session.user);
      } catch {
        // No valid refresh cookie: signed out is the correct resting state, and it is
        // not an error worth surfacing to someone landing on the login page.
        //
        // Guarded deliberately. This request is still in flight while a fast user can
        // complete a login on the same screen, and an unguarded `clearSession()` here
        // used to wipe the session that had just been created - leaving the dashboard
        // with no token and "an access token is required".
        if (!cancelled && !getSession()) clearSession();
      } finally {
        if (!cancelled) setInitialising(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  // A 401 from any request signs the user out centrally, so no feature has to
  // duplicate the check.
  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    return () => setUnauthorizedHandler(() => {});
  }, []);

  const signIn = useCallback((accessToken: string, nextUser: SessionUser) => {
    setSession({ accessToken, user: nextUser });
    setUser(nextUser);
  }, []);

  const signOut = useCallback(async () => {
    // Revoke server-side first so the refresh token family dies even if local storage
    // is cleared before this resolves.
    try {
      await logoutRequest();
    } catch {
      // Already invalid server-side; clearing locally is still correct.
    }
    clearSession();
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, initialising, signIn, signOut }),
    [user, initialising, signIn, signOut],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useSession must be used inside SessionProvider");
  return context;
}
