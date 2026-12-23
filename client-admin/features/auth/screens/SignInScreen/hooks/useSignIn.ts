"use client";

import { useState } from "react";
import { useLoginForm } from "../../../hooks/useAuthForms";

export function useSignIn() {
  const { submit, submitting, error } = useLoginForm();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    await submit(email, password);
  };

  const handleDemoLogin = async () => {
    setEmail("demo@example.com");
    setPassword("demo123456");
    await submit("demo@example.com", "demo123456");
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
