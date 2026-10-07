"use client";

import { useSignIn } from "./hooks/useSignIn";
import { SignInPanel } from "./components/SignInPanel";
import { BrandHeroPanel } from "./components/BrandHeroPanel";

export function SignInScreen() {
  const {
    email,
    setEmail,
    password,
    setPassword,
    submitting,
    error,
    handleSubmit,
    handleDemoLogin,
  } = useSignIn();

  return (
    <main className="flex min-h-screen w-full bg-canvas-soft">
      <SignInPanel
        email={email}
        setEmail={setEmail}
        password={password}
        setPassword={setPassword}
        submitting={submitting}
        error={error}
        onSubmit={handleSubmit}
        onDemoLogin={handleDemoLogin}
      />
      <BrandHeroPanel />
    </main>
  );
}
