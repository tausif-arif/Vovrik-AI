"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useSignupForm } from "../../../hooks/useAuthForms";

export function useSignUp() {
  const router = useRouter();
  const { submit, submitting, error, fieldErrors } = useSignupForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const ok = await submit({
      email,
      password,
      tenantName: "",
      tenantSlug: undefined,
      verticalPack: "sales",
      acceptedTerms: true,
    });
    if (ok) {
      router.push("/dashboard/home");
    }
  };

  return {
    email,
    setEmail,
    password,
    setPassword,
    submitting,
    error,
    fieldErrors,
    handleSubmit,
  };
}
