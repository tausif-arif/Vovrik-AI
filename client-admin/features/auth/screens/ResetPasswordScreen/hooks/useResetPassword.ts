"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useResetPasswordForm } from "../../../hooks/useAuthForms";

export function useResetPassword() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const { submit, submitting, error, successMessage } = useResetPasswordForm();

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [mismatchError, setMismatchError] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setMismatchError(null);
    if (newPassword !== confirmPassword) {
      setMismatchError("Passwords do not match.");
      return;
    }
    const ok = await submit(token, newPassword);
    if (ok) {
      setTimeout(() => router.push("/login"), 1200);
    }
  };

  return {
    hasToken: Boolean(token),
    newPassword,
    setNewPassword,
    confirmPassword,
    setConfirmPassword,
    submitting,
    error: mismatchError ?? error,
    successMessage,
    handleSubmit,
  };
}
