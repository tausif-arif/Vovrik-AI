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
    otpCode,
    setOtpCode,
    otpEmail,
    cooldown,
    submitting,
    error,
    fieldErrors,
    handleSubmit,
    handleResend,
    handleChangeEmail,
  } = useSignUp();

  return (
    <main className="flex min-h-screen w-full bg-canvas-soft">
      <SignUpPanel
        email={email}
        setEmail={setEmail}
        password={password}
        setPassword={setPassword}
        otpCode={otpCode}
        setOtpCode={setOtpCode}
        otpEmail={otpEmail}
        cooldown={cooldown}
        submitting={submitting}
        error={error}
        fieldErrors={fieldErrors}
        onSubmit={handleSubmit}
        onResend={handleResend}
        onChangeEmail={handleChangeEmail}
      />
      <BrandHeroPanel />
    </main>
  );
}
