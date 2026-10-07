/**
 * Auth feature API layer.
 *
 * Feature-local (RULES.frontend 19): these functions know how to talk to `/v1/auth`,
 * and nothing above them knows a URL exists.
 */
import { apiFetch, type SessionUser } from "../../../shared/api/client";

export type SessionResponse = {
  access_token: string;
  expires_at: string;
  refresh_token: string;
  refresh_expires_at: string;
  user: SessionUser;
};

/**
 * Industries a client can pick at signup.
 *
 * Mirrors `SIGNUP_VERTICAL_PACKS` on the server, which is the set that actually has a
 * prompt layer loaded. A slug outside this list is refused, so offering anything here
 * that is not in it would produce a signup that fails on submit.
 */
export const INDUSTRIES = [
  {
    slug: "tourism",
    name: "Tourism & Travel",
    blurb: "Tours, hotels, transfers and availability.",
  },
  {
    slug: "steel",
    name: "Steel Trader",
    blurb: "Grades, standards, quantities and quotations.",
  },
  {
    slug: "medical",
    name: "Medical & Dental",
    blurb: "Treatments, practitioners and appointments.",
  },
  {
    slug: "sales",
    name: "General Sales",
    blurb: "Products, services and general enquiries.",
  },
] as const;

export type Industry = (typeof INDUSTRIES)[number]["slug"];

export type SignupInput = {
  email: string;
  password: string;
  tenantName: string;
  /** Decides the agent's guardrails, so it is part of creating the account. */
  verticalPack: Industry;
  brandColor?: string;
  tenantSlug?: string;
  displayName?: string;
  acceptedTerms: boolean;
};

export const signup = (input: SignupInput) =>
  apiFetch<SessionResponse>("/v1/auth/signup", {
    method: "POST",
    anonymous: true,
    body: {
      email: input.email,
      password: input.password,
      tenant_name: input.tenantName,
      tenant_slug: input.tenantSlug || undefined,
      display_name: input.displayName || undefined,
      vertical_pack: input.verticalPack,
      brand_color: input.brandColor || undefined,
      accepted_terms: input.acceptedTerms,
    },
  });

export const login = (email: string, password: string, tenantId?: string) =>
  apiFetch<SessionResponse>("/v1/auth/login", {
    method: "POST",
    anonymous: true,
    body: { email, password, ...(tenantId ? { tenant_id: tenantId } : {}) },
  });

/**
 * Exchanges the HttpOnly refresh cookie for a new access token.
 *
 * Runs on app boot: the access token in localStorage does not survive a browser
 * restart usefully, but the refresh cookie does, so a signed-in user should land back
 * on the dashboard rather than at the login form.
 *
 * `anonymous: true` matters here. Having no refresh cookie is the *normal* state for
 * a first-time visitor, and a 401 from this call must not run the global
 * "unauthorised -> sign the user out and wipe storage" path in `apiFetch`. It did,
 * which meant the boot check could erase a session created a moment later while the
 * request was still in flight.
 */
export const refreshSession = () =>
  apiFetch<SessionResponse>("/v1/auth/refresh", { method: "POST", anonymous: true });

export const logout = () => apiFetch<void>("/v1/auth/logout", { method: "POST" });
