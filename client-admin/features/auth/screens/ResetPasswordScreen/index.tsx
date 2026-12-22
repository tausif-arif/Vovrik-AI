"use client";

import { Suspense } from "react";
import { BrandHeroPanel } from "../SignInScreen/components/BrandHeroPanel";
import { ResetPasswordPanel } from "./components/ResetPasswordPanel";
import { useResetPassword } from "./hooks/useResetPassword";

function ResetPasswordInner() {
  const {
    hasToken,
    newPassword,
    setNewPassword,
    confirmPassword,
    setConfirmPassword,
    submitting,
    error,
    successMessage,
    handleSubmit,
  } = useResetPassword();

  return (
    <ResetPasswordPanel
      hasToken={hasToken}
      newPassword={newPassword}
      setNewPassword={setNewPassword}
      confirmPassword={confirmPassword}
      setConfirmPassword={setConfirmPassword}
      submitting={submitting}
      error={error}
      successMessage={successMessage}
      onSubmit={handleSubmit}
    />
  );
}

export function ResetPasswordScreen() {
  return (
    <main className="flex min-h-screen w-full bg-canvas-soft">
      <Suspense fallback={<div className="flex w-full lg:w-1/2 min-h-screen bg-canvas-soft" />}>
        <ResetPasswordInner />
      </Suspense>
      <BrandHeroPanel />
    </main>
  );
}
