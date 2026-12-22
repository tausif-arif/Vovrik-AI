"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useSignupForm } from "../../../hooks/useAuthForms";

export function useSignUp() {
  const router = useRouter();
  const {
    requestOtp,
    verifyOtp,
    resetOtpStep,
    otpEmail,
    resendIn,
    submitting,
    error,
    fieldErrors,
  } = useSignupForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (resendIn > 0) setCooldown(resendIn);
  }, [resendIn, otpEmail]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!otpEmail) {
      await requestOtp({
        email,
        password,
        tenantName: "",
        tenantSlug: undefined,
        verticalPack: "sales",
        acceptedTerms: true,
      });
      return;
    }
    const ok = await verifyOtp(otpEmail, otpCode);
    if (ok) {
      router.push("/dashboard/home");
    }
  };

  const handleResend = async () => {
    if (!otpEmail || cooldown > 0 || submitting) return;
    const sent = await requestOtp({
      email: otpEmail,
      password,
      tenantName: "",
      tenantSlug: undefined,
      verticalPack: "sales",
      acceptedTerms: true,
    });
    if (sent) {
      setCooldown(resendIn || 60);
    }
  };

  const handleChangeEmail = () => {
    setOtpCode("");
    setCooldown(0);
    resetOtpStep();
  };

  return {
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
  };
}
