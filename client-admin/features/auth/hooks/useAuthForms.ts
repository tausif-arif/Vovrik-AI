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
import {
  forgotPassword,
  login,
  requestSignupOtp,
  resetPassword,
  verifySignupOtp,
  type SignupInput,
} from "../api/authApi";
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

function resolveTenantName(input: SignupInput): string {
  const raw = input.tenantName?.trim();
  if (raw) return raw;
  const parts = input.email.split("@");
  if (parts.length === 2) {
    const domain = parts[1].split(".")[0];
    if (["gmail", "yahoo", "hotmail", "outlook"].includes(domain.toLowerCase())) {
      return `${parts[0]}'s Workspace`;
    }
    return domain.charAt(0).toUpperCase() + domain.slice(1);
  }
  return "My Workspace";
}

export function useSignupForm() {
  const { setSession } = useSession();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [otpEmail, setOtpEmail] = useState<string | null>(null);
  const [resendIn, setResendIn] = useState(0);

  async function requestOtp(input: SignupInput): Promise<boolean> {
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
      const res = await requestSignupOtp({
        ...input,
        tenantName: resolveTenantName(input),
        acceptedTerms: true,
      });
      setOtpEmail(res.email);
      setResendIn(res.resend_in);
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

  async function verifyOtp(email: string, code: string): Promise<boolean> {
    setError(null);
    setFieldErrors({});
    const cleanCode = code.replace(/\D/g, "");
    if (cleanCode.length !== 6) {
      setFieldErrors({ code: "Enter the 6-digit code from your email." });
      return false;
    }

    setSubmitting(true);
    try {
      const session = await verifySignupOtp(email, cleanCode);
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

  function resetOtpStep() {
    setOtpEmail(null);
    setError(null);
    setFieldErrors({});
  }

  return {
    submit: requestOtp,
    requestOtp,
    verifyOtp,
    resetOtpStep,
    otpEmail,
    resendIn,
    submitting,
    error,
    fieldErrors,
  };
}

export function useLoginForm() {
  const { setSession } = useSession();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Resolves true only when the credentials were accepted. */
  async function submit(email: string, password: string): Promise<boolean> {
    setError(null);
    setSubmitting(true);
    try {
      const session = await login(email, password);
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

export function useForgotPasswordForm() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  async function submit(email: string): Promise<boolean> {
    setError(null);
    setSuccessMessage(null);
    setSubmitting(true);
    try {
      const res = await forgotPassword(email);
      setSuccessMessage(res.message);
      return true;
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Something went wrong. Please try again.");
      return false;
    } finally {
      setSubmitting(false);
    }
  }

  return { submit, submitting, error, successMessage };
}

export function useResetPasswordForm() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  async function submit(token: string, newPassword: string): Promise<boolean> {
    setError(null);
    setSuccessMessage(null);
    if (newPassword.length < MIN_PASSWORD_LENGTH) {
      setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters.`);
      return false;
    }

    setSubmitting(true);
    try {
      const res = await resetPassword(token, newPassword);
      setSuccessMessage(res.message);
      return true;
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Something went wrong. Please try again.");
      return false;
    } finally {
      setSubmitting(false);
    }
  }

  return { submit, submitting, error, successMessage };
}
