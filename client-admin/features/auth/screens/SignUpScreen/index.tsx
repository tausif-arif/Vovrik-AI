/**
 * Create-account screen.
 *
 * The view stays declarative: it owns only its own form state and delegates every
 * submit and validation concern to `useSignupForm` (RULES.frontend 14, 33).
 */
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Eyebrow } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";
import { INDUSTRIES, type Industry } from "../../api/authApi";
import { suggestSlug, useSignupForm } from "../../hooks/useAuthForms";

export function SignUpScreen() {
  const router = useRouter();
  const { submit, submitting, error, fieldErrors } = useSignupForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [tenantName, setTenantName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("");
  // Only auto-fill the slug until the user edits it, then leave their value alone.
  const [slugEdited, setSlugEdited] = useState(false);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  // Prefilled so a client who already knows their trade can change one thing and go. The
  // default is general sales because it is the only template that is not wrong for an
  // industry we have not built yet.
  const [industry, setIndustry] = useState<Industry>("sales");

  function handleTenantName(value: string) {
    setTenantName(value);
    if (!slugEdited) setTenantSlug(suggestSlug(value));
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const ok = await submit({
      email,
      password,
      displayName: displayName || undefined,
      tenantName,
      tenantSlug: tenantSlug || undefined,
      verticalPack: industry,
      acceptedTerms,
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

          <TextField
            label="Your name"
            name="name"
            autoComplete="name"
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            error={fieldErrors.display_name}
          />

          <div className="border-t border-hairline pt-5">
            <p className="mb-4 text-sm font-medium text-ink">Your workspace</p>

            <div className="flex flex-col gap-5">
              <TextField
                label="Company name"
                name="organization"
                autoComplete="organization"
                required
                value={tenantName}
                onChange={(event) => handleTenantName(event.target.value)}
                error={fieldErrors.tenantName}
              />

              <TextField
                label="Workspace URL"
                name="tenantSlug"
                value={tenantSlug}
                onChange={(event) => {
                  setSlugEdited(true);
                  setTenantSlug(event.target.value);
                }}
                hint={tenantSlug ? `smart-agent.com/${tenantSlug}` : undefined}
                error={fieldErrors.tenantSlug}
              />

              <fieldset>
                <legend className="mb-1 text-sm font-medium text-ink">
                  What does your business do?
                </legend>
                {/* Radios, not a select: this choice decides the agent's guardrails, so
                    the client should see what each option actually changes rather than
                    pick from a one-line label. */}
                <div className="mt-2 grid gap-2">
                  {INDUSTRIES.map((item) => (
                    <label
                      key={item.slug}
                      className={`flex cursor-pointer items-start gap-3 rounded-sm border p-3 transition ${
                        industry === item.slug
                          ? "border-ink bg-canvas"
                          : "border-hairline hover:border-ink-soft"
                      }`}
                    >
                      <input
                        type="radio"
                        name="industry"
                        value={item.slug}
                        checked={industry === item.slug}
                        onChange={() => setIndustry(item.slug)}
                        className="mt-0.5 size-4 shrink-0 accent-ink"
                      />
                      <span>
                        <span className="block text-sm font-medium text-ink">
                          {item.name}
                        </span>
                        <span className="block text-xs text-body">{item.blurb}</span>
                      </span>
                    </label>
                  ))}
                </div>
                <p className="mt-2 text-xs text-body">
                  This sets the rules your agent follows. You can change your answers
                  later.
                </p>
                {fieldErrors.vertical_pack ? (
                  <p role="alert" className="mt-1 text-xs text-error-deep">
                    {fieldErrors.vertical_pack}
                  </p>
                ) : null}
              </fieldset>
            </div>
          </div>

          <label className="flex items-start gap-2 text-sm text-body">
            <input
              type="checkbox"
              checked={acceptedTerms}
              onChange={(event) => setAcceptedTerms(event.target.checked)}
              className="mt-0.5 size-4 shrink-0 rounded-xs border border-hairline accent-ink"
              required
            />
            <span>I accept the terms of service and privacy policy.</span>
          </label>

          {error ? (
            <p role="alert" className="rounded-sm bg-error-soft px-3 py-2 text-sm text-error-deep">
              {error}
            </p>
          ) : null}

          <Button type="submit" size="pill" loading={submitting} className="w-full">
            {submitting ? "Creating account" : "Create account"}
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
