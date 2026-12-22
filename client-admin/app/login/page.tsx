import type { Metadata } from "next";

import { SignInScreen } from "../../features/auth/screens/SignInScreen";

export const metadata: Metadata = { title: "Log in — Vovrik AI" };

export default function Page() {
  return <SignInScreen />;
}
