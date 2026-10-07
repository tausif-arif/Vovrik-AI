"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useLoginForm } from "../../../hooks/useAuthForms";

export function useSignIn() {
  const router = useRouter();
  const { submit, submitting, error } = useLoginForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const ok = await submit(email, password);
    if (ok) {
      router.push("/dashboard/home");
    }
  };

  const handleDemoLogin = async () => {
    setEmail("demo@example.com");
    setPassword("demo123456");
    const ok = await submit("demo@example.com", "demo123456");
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
    handleSubmit,
    handleDemoLogin,
  };
}
