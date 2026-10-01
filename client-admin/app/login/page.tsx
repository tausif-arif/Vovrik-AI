import type { Metadata } from "next";

import { SignInScreen } from "../../features/auth/screens/SignInScreen";

export const metadata: Metadata = { title: "Log in — Smart Agent" };

export default function Page() {
  return <SignInScreen />;
}
