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



export type SignupInput = {
  email: string;
  password: string;
  tenantName: string;
  verticalPack?: string;
  businessType?: string;
  brandColor?: string;
  tenantSlug?: string;
  displayName?: string;
  acceptedTerms: boolean;
};

export type SignupOtpResponse = {
  email: string;
  expires_in: number;
  resend_in: number;
};

export const requestSignupOtp = (input: SignupInput) =>
  apiFetch<SignupOtpResponse>("/v1/auth/signup/request-otp", {
    method: "POST",
    anonymous: true,
    body: {
      email: input.email,
      password: input.password,
      tenant_name: input.tenantName,
      tenant_slug: input.tenantSlug || undefined,
      display_name: input.displayName || undefined,
      vertical_pack: input.verticalPack || input.businessType || undefined,
      business_type: input.businessType || input.verticalPack || undefined,
      brand_color: input.brandColor || undefined,
      accepted_terms: input.acceptedTerms,
    },
  });

export const verifySignupOtp = (email: string, code: string) =>
  apiFetch<SessionResponse>("/v1/auth/signup/verify-otp", {
    method: "POST",
    anonymous: true,
    body: { email, code },
  });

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
      vertical_pack: input.verticalPack || input.businessType || undefined,
      business_type: input.businessType || input.verticalPack || undefined,
      brand_color: input.brandColor || undefined,
      accepted_terms: input.acceptedTerms,
    },
  });

export const login = (email: string, password: string) =>
  apiFetch<SessionResponse>("/v1/auth/login", {
    method: "POST",
    anonymous: true,
    body: { email, password },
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

export type StatusMessageResponse = {
  status: string;
  message: string;
};

export const forgotPassword = (email: string) =>
  apiFetch<StatusMessageResponse>("/v1/auth/forgot-password", {
    method: "POST",
    anonymous: true,
    body: { email },
  });

export const resetPassword = (token: string, newPassword: string) =>
  apiFetch<StatusMessageResponse>("/v1/auth/reset-password", {
    method: "POST",
    anonymous: true,
    body: { token, new_password: newPassword },
  });
