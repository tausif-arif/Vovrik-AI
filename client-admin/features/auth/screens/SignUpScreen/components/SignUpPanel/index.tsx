"use client";

import Link from "next/link";
import { Loader2, Mail, Lock, KeyRound, ArrowLeft } from "lucide-react";
import { VovrikLogo } from "../../../../../../shared/components/VovrikLogo";

interface SignUpPanelProps {
  email: string;
  setEmail: (val: string) => void;
  password: string;
  setPassword: (val: string) => void;
  otpCode: string;
  setOtpCode: (val: string) => void;
  otpEmail: string | null;
  cooldown: number;
  submitting: boolean;
  error: string | null;
  fieldErrors: Record<string, string>;
  onSubmit: (e: React.FormEvent) => void;
  onResend: () => void;
  onChangeEmail: () => void;
}

export function SignUpPanel({
  email,
  setEmail,
  password,
  setPassword,
  otpCode,
  setOtpCode,
  otpEmail,
  cooldown,
  submitting,
  error,
  fieldErrors,
  onSubmit,
  onResend,
  onChangeEmail,
}: SignUpPanelProps) {
  const isOtpStep = Boolean(otpEmail);

  return (
    <div className="flex w-full lg:w-1/2 min-h-screen flex-col justify-center items-center px-4 py-8 md:px-12 bg-canvas-soft">
      {/* Left Content Rounded Card */}
      <div className="w-full max-w-[400px] bg-white rounded-2xl p-8 md:p-9 space-y-6">
        {/* Brand Header */}
        <div className="space-y-4">
          <div className="inline-flex items-center gap-2.5">
            <VovrikLogo size={36} />
            <span className="text-4xl md:text-5xl font-black tracking-tight select-none">
              <span className="text-primary">V</span>
              <span className="text-ink">ovrik</span>
            </span>
          </div>

          <div className="pt-1">
            <h1 className="text-xl font-bold tracking-tight text-ink">
              {isOtpStep ? "Check your email" : "Sign up"}
            </h1>
            <p className="mt-1 text-xs text-body">
              {isOtpStep
                ? `We sent a 6-digit verification code to ${otpEmail}.`
                : "Enter your email and password to create an account."}
            </p>
          </div>
        </div>

        {/* Registration / OTP Form */}
        <form onSubmit={onSubmit} className="space-y-4">
          {!isOtpStep ? (
            <>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-ink">Email</label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-mute pointer-events-none" />
                  <input
                    type="email"
                    required
                    placeholder="name@company.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-md bg-white border border-hairline text-ink text-sm placeholder:text-mute focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
                  />
                </div>
                {fieldErrors.email ? (
                  <p className="text-xs text-error">{fieldErrors.email}</p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-ink">Password</label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-mute pointer-events-none" />
                  <input
                    type="password"
                    required
                    placeholder="At least 10 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-md bg-white border border-hairline text-ink text-sm placeholder:text-mute focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
                  />
                </div>
                {fieldErrors.password ? (
                  <p className="text-xs text-error">{fieldErrors.password}</p>
                ) : null}
              </div>
            </>
          ) : (
            <div className="space-y-3">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-ink">Verification code</label>
                <div className="relative">
                  <KeyRound className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-mute pointer-events-none" />
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    autoFocus
                    maxLength={6}
                    required
                    placeholder="000000"
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                    className="w-full pl-10 pr-3.5 py-2.5 rounded-md bg-white border border-hairline text-ink text-base font-mono tracking-[0.35em] placeholder:text-mute placeholder:tracking-normal focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
                  />
                </div>
                {fieldErrors.code ? (
                  <p className="text-xs text-error">{fieldErrors.code}</p>
                ) : null}
              </div>

              <div className="flex items-center justify-between text-xs text-body">
                <button
                  type="button"
                  onClick={onChangeEmail}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 text-body hover:text-ink transition-colors cursor-pointer disabled:opacity-50"
                >
                  <ArrowLeft className="h-3.5 w-3.5" />
                  Change email
                </button>
                <button
                  type="button"
                  onClick={onResend}
                  disabled={cooldown > 0 || submitting}
                  className="font-medium text-primary hover:underline cursor-pointer disabled:text-mute disabled:no-underline disabled:cursor-not-allowed"
                >
                  {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend code"}
                </button>
              </div>
            </div>
          )}

          {error ? (
            <div role="alert" className="rounded-md bg-error-soft/60 px-3 py-2 text-xs text-error-deep font-medium">
              {error}
            </div>
          ) : null}

          <div className="pt-2">
            <button
              type="submit"
              disabled={submitting || (isOtpStep && otpCode.length !== 6)}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-white text-sm font-semibold transition-colors cursor-pointer disabled:opacity-50"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <span>{isOtpStep ? "Verify email" : "Continue"}</span>
              )}
            </button>
          </div>
        </form>

        {/* Footer Link */}
        <div className="pt-4 border-t border-hairline text-center text-xs text-body">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-ink hover:text-primary transition-colors">
            Log in
          </Link>
        </div>
      </div>
    </div>
  );
}
