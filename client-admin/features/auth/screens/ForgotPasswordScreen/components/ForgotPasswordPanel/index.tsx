"use client";

import Link from "next/link";
import { ArrowLeft, CheckCircle2, Loader2, Mail } from "lucide-react";
import { VovrikLogo } from "../../../../../../shared/components/VovrikLogo";

interface ForgotPasswordPanelProps {
  email: string;
  setEmail: (val: string) => void;
  submitting: boolean;
  error: string | null;
  successMessage: string | null;
  onSubmit: (e: React.FormEvent) => void;
}

export function ForgotPasswordPanel({
  email,
  setEmail,
  submitting,
  error,
  successMessage,
  onSubmit,
}: ForgotPasswordPanelProps) {
  return (
    <div className="flex w-full lg:w-1/2 min-h-screen flex-col justify-center items-center px-4 py-8 md:px-12 bg-canvas-soft">
      <div className="w-full max-w-[400px] bg-white rounded-2xl p-8 md:p-9 space-y-6">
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
              Reset your password
            </h1>
            <p className="mt-1 text-xs text-body">
              Enter your account email and we&apos;ll send you a reset link.
            </p>
          </div>
        </div>

        {successMessage ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-hairline bg-canvas-soft p-4 flex items-start gap-3">
              <CheckCircle2 className="h-4 w-4 text-primary shrink-0 mt-0.5" />
              <div className="space-y-1 text-xs text-ink">
                <p className="font-semibold">Check your inbox</p>
                <p className="text-body leading-relaxed">{successMessage}</p>
              </div>
            </div>
            <Link
              href="/login"
              className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-md border border-hairline bg-white hover:bg-canvas-soft-2 text-xs font-semibold text-ink transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to log in
            </Link>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-4">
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
            </div>

            {error ? (
              <div role="alert" className="rounded-md bg-error-soft/60 px-3 py-2 text-xs text-error-deep font-medium">
                {error}
              </div>
            ) : null}

            <div className="pt-2">
              <button
                type="submit"
                disabled={submitting}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-white text-sm font-semibold transition-colors cursor-pointer disabled:opacity-50"
              >
                {submitting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <span>Send reset link</span>
                )}
              </button>
            </div>
          </form>
        )}

        <div className="pt-4 border-t border-hairline text-center text-xs text-body">
          Remembered your password?{" "}
          <Link href="/login" className="font-semibold text-ink hover:text-primary transition-colors">
            Log in
          </Link>
        </div>
      </div>
    </div>
  );
}
