"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Eyebrow } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";
import { suggestSlug, useSignupForm } from "../../hooks/useAuthForms";

export function SignUpScreen() {
  const router = useRouter();
  const { submit, submitting, error, fieldErrors } = useSignupForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const ok = await submit({
      email,
      password,
      tenantName: "", // Auto-generated in hook
      tenantSlug: undefined, // Auto-generated in hook
      verticalPack: "sales", // Defaulted
      acceptedTerms: true, // Auto-accepted in hook
    });
    // Push only on success, and only after the session is stored so the dashboard's
    // first render sees a token. On failure the inline error is the useful output.
    if (ok) router.push("/dashboard");
  }

  return (
    <main className="flex flex-1 flex-col items-center justify-center px-4 py-16">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <Eyebrow>Smart Agent</Eyebrow>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-ink">
            Create your account.
          </h1>
          <p className="mt-2 text-base text-body">
            You get a workspace with its own widget, knowledge base and analytics.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-5 rounded-lg bg-canvas-soft p-8 shadow-level-2"
        >
          <TextField
            label="Work email"
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={fieldErrors.email}
          />

          <TextField
            label="Password"
            type="password"
            name="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            hint="At least 10 characters."
            error={fieldErrors.password}
          />

          {error ? (
            <p role="alert" className="rounded-sm bg-error-soft px-3 py-2 text-sm text-error-deep">
              {error}
            </p>
          ) : null}

          <Button type="submit" size="pill" loading={submitting} className="w-full">
            {submitting ? "Creating account..." : "Create account"}
          </Button>

          <p className="text-center text-sm text-body">
            Already have an account?{" "}
            <Link href="/login" className="text-link hover:text-link-deep">
              Log in
            </Link>
          </p>
        </form>
      </div>
    </main>
  );
}
