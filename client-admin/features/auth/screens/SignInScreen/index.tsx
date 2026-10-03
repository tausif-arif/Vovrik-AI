/**
 * Login screen.
 *
 * Deliberately minimal: email, password, one submit. No "forgot password" yet
 * because the backend has no reset endpoint, and a link that goes nowhere is worse
 * than no link.
 */
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Eyebrow } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";
import { useLoginForm } from "../../hooks/useAuthForms";

export function SignInScreen() {
  const router = useRouter();
  const { submit, submitting, error } = useLoginForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    // Navigate only when the credentials were actually accepted. Pushing
    // unconditionally sent people to a dashboard that 401'd with "an access token is
    // required" instead of showing the login error they needed to see.
    const ok = await submit(email, password);
    if (ok) router.push("/dashboard");
  }

  async function handleDemoLogin() {
    setEmail("demo@example.com");
    setPassword("demo123456");
    const ok = await submit("demo@example.com", "demo123456");
    if (ok) router.push("/dashboard");
  }

  return (
    <main className="flex flex-1 flex-col items-center justify-center px-4 py-16">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <Eyebrow>Smart Agent</Eyebrow>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-ink">
            Welcome back.
          </h1>
          <p className="mt-2 text-base text-body">Log in to your workspace.</p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-5 rounded-lg bg-canvas-soft p-8 shadow-level-2"
        >
          <TextField
            label="Email"
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />

          <TextField
            label="Password"
            type="password"
            name="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <Button type="button" variant="secondary" size="pill" onClick={handleDemoLogin} disabled={submitting} className="w-full">
            Demo 1-Click Login
          </Button>

          {error ? (
            <p role="alert" className="rounded-sm bg-error-soft px-3 py-2 text-sm text-error-deep">
              {error}
            </p>
          ) : null}

          <Button type="submit" size="pill" loading={submitting} className="w-full">
            {submitting ? "Logging in" : "Log in"}
          </Button>



          <p className="text-center text-sm text-body">
            New here?{" "}
            <Link href="/signup" className="text-link hover:text-link-deep">
              Create an account
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
