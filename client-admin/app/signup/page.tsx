import type { Metadata } from "next";

import { SignUpScreen } from "../../features/auth/screens/SignUpScreen";

export const metadata: Metadata = { title: "Create account — Aqvyn" };

export default function Page() {
  return <SignUpScreen />;
}
