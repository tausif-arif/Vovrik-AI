"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useSession } from "../../hooks/useSession";

export default function SignupForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const { setSession } = useSession();
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      const response = await fetch("http://localhost:8000/api/v1/auth/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, business_name: businessName }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Signup failed");
      }

      const data = await response.json();
      setSession(data.user, data.token);
      router.push("/dashboard/conversations");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas-soft px-md">
      <div className="w-full max-w-md rounded-lg bg-canvas p-xl shadow-sm">
        <h1 className="text-display-md text-ink">Create account</h1>
        <p className="mt-xs text-sm text-body">Get started with Smart Agent</p>

        <form onSubmit={handleSubmit} className="mt-xl space-y-md">
          <div>
            <label className="block text-sm font-medium text-ink">Business Name</label>
            <input
              type="text"
              value={businessName}
              onChange={(e) => setBusinessName(e.target.value)}
              required
              className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
              placeholder="Your Business"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-ink">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-ink">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
              className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
              placeholder="••••••••"
            />
            <p className="mt-xxs text-xs text-mute">At least 8 characters</p>
          </div>

          {error && (
            <div className="rounded-sm bg-error-soft p-sm text-sm text-error-deep">{error}</div>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="w-full rounded-pill bg-ink px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {isLoading ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="mt-lg text-center text-sm text-body">
          Already have an account?{" "}
          <a href="/auth/login" className="font-medium text-link hover:text-link-deep">
            Sign in
          </a>
        </p>
      </div>
    </div>
  );
}
