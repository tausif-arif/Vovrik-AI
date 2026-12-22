"use client";

import { useState } from "react";
import { useForgotPasswordForm } from "../../../hooks/useAuthForms";

export function useForgotPassword() {
  const { submit, submitting, error, successMessage } = useForgotPasswordForm();
  const [email, setEmail] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    await submit(email);
  };

  return {
    email,
    setEmail,
    submitting,
    error,
    successMessage,
    handleSubmit,
  };
}
