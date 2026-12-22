"use client";

import Link from "next/link";
import { Loader2, Mail, Lock } from "lucide-react";
import { VovrikLogo } from "../../../../../../shared/components/VovrikLogo";

interface SignInPanelProps {
  email: string;
  setEmail: (val: string) => void;
  password: string;
  setPassword: (val: string) => void;
  submitting: boolean;
  error: string | null;
  onSubmit: (e: React.FormEvent) => void;
  onDemoLogin: () => void;
}

export function SignInPanel({
  email,
  setEmail,
  password,
  setPassword,
  submitting,
  error,
  onSubmit,
  onDemoLogin,
}: SignInPanelProps) {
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
              Log in
            </h1>
            <p className="mt-1 text-xs text-body">
              Enter your email and password to access your account.
            </p>
          </div>
        </div>

        {/* Credentials Form */}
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

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-ink">Password</label>
              <Link
                href="/forgot-password"
                className="text-xs font-medium text-primary hover:underline"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-mute pointer-events-none" />
              <input
                type="password"
                required
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-10 pr-3.5 py-2.5 rounded-md bg-white border border-hairline text-ink text-sm placeholder:text-mute focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
              />
            </div>
          </div>

          {error ? (
            <div role="alert" className="rounded-md bg-error-soft/60 px-3 py-2 text-xs text-error-deep font-medium">
              {error}
            </div>
          ) : null}

          <div className="space-y-2.5 pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-white text-sm font-semibold transition-colors cursor-pointer disabled:opacity-50"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <span>Log in</span>
              )}
            </button>

            <button
              type="button"
              onClick={onDemoLogin}
              disabled={submitting}
              className="w-full py-2 px-4 rounded-md border border-hairline bg-white hover:bg-canvas-soft-2 text-xs font-medium text-ink transition-colors cursor-pointer"
            >
              Demo 1-Click Login
            </button>
          </div>
        </form>

        {/* Footer Link */}
        <div className="pt-4 border-t border-hairline text-center text-xs text-body">
          Don&apos;t have an account?{" "}
          <Link href="/signup" className="font-semibold text-ink hover:text-primary transition-colors">
            Sign up
          </Link>
        </div>
      </div>
    </div>
  );
}
