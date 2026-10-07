"use client";

import { useSignUp } from "./hooks/useSignUp";
import { SignUpPanel } from "./components/SignUpPanel";
import { BrandHeroPanel } from "../SignInScreen/components/BrandHeroPanel";

export function SignUpScreen() {
  const {
    email,
    setEmail,
    password,
    setPassword,
    submitting,
    error,
    fieldErrors,
    handleSubmit,
  } = useSignUp();

  return (
    <main className="flex min-h-screen w-full bg-canvas-soft">
      <SignUpPanel
        email={email}
        setEmail={setEmail}
        password={password}
        setPassword={setPassword}
        submitting={submitting}
        error={error}
        fieldErrors={fieldErrors}
        onSubmit={handleSubmit}
      />
      <BrandHeroPanel />
    </main>
  );
}
