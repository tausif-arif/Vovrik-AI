"use client";

import { BrandHeroPanel } from "../SignInScreen/components/BrandHeroPanel";
import { ForgotPasswordPanel } from "./components/ForgotPasswordPanel";
import { useForgotPassword } from "./hooks/useForgotPassword";

export function ForgotPasswordScreen() {
  const {
    email,
    setEmail,
    submitting,
    error,
    successMessage,
    handleSubmit,
  } = useForgotPassword();

  return (
    <main className="flex min-h-screen w-full bg-canvas-soft">
      <ForgotPasswordPanel
        email={email}
        setEmail={setEmail}
        submitting={submitting}
        error={error}
        successMessage={successMessage}
        onSubmit={handleSubmit}
      />
      <BrandHeroPanel />
    </main>
  );
}
