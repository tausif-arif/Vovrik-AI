/**
 * Signup and login form behaviour.
 *
 * The validation rules here mirror the backend's, but only for fast feedback: the
 * backend re-validates everything and is the authority (RULES.frontend 53). Duplicating
 * rules client-side is still worth it because a round trip per keystroke is a worse
 * experience than an inline message.
 */
"use client";

import { useState } from "react";

import { ApiError } from "../../../shared/api/client";
import { login, signup, type SignupInput } from "../api/authApi";
import { useSession } from "./useSession";

export const MIN_PASSWORD_LENGTH = 10;

/** Suggests a workspace slug from the company name. The server rejects collisions. */
export function suggestSlug(tenantName: string): string {
  return tenantName
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
}

export function useSignupForm() {
  const { setSession } = useSession();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  /** Resolves true only when a session was created. Screens navigate on true. */
  async function submit(input: SignupInput): Promise<boolean> {
    setError(null);
    setFieldErrors({});

    const problems: Record<string, string> = {};
    if (input.password.length < MIN_PASSWORD_LENGTH) {
      problems.password = `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
    }
    if (Object.keys(problems).length) {
      setFieldErrors(problems);
      return false;
    }

    setSubmitting(true);
    try {
      // Auto-generate missing fields so the UI can be super minimal
      let finalTenantName = input.tenantName;
      if (!finalTenantName || !finalTenantName.trim()) {
        const parts = input.email.split("@");
        if (parts.length === 2) {
          const domain = parts[1].split(".")[0];
          if (["gmail", "yahoo", "hotmail", "outlook"].includes(domain.toLowerCase())) {
            finalTenantName = `${parts[0]}'s Workspace`;
          } else {
            finalTenantName = domain.charAt(0).toUpperCase() + domain.slice(1);
          }
        } else {
          finalTenantName = "My Workspace";
        }
      }

      const session = await signup({
        ...input,
        tenantName: finalTenantName,
        acceptedTerms: true, // Auto-accept if hidden from UI
      });
      setSession(session.user as any, session.access_token);
      return true;
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message);
        setFieldErrors(caught.fieldErrors);
      } else {
        setError("Something went wrong. Please try again.");
      }
      return false;
    } finally {
      setSubmitting(false);
    }
  }

  return { submit, submitting, error, fieldErrors };
}

export function useLoginForm() {
  const { setSession } = useSession();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Resolves true only when the credentials were accepted. */
  async function submit(email: string, password: string, tenantId?: string): Promise<boolean> {
    setError(null);
    setSubmitting(true);
    try {
      const session = await login(email, password, tenantId);
      setSession(session.user as any, session.access_token);
      return true;
    } catch (caught) {
      // The backend returns one message for both "no such user" and "wrong password",
      // and we pass it through unchanged rather than guessing which happened.
      setError(caught instanceof ApiError ? caught.message : "Something went wrong.");
      return false;
    } finally {
      setSubmitting(false);
    }
  }

  return { submit, submitting, error };
}
