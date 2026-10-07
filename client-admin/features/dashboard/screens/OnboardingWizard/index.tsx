"use client";

import RealOnboardingWizard from "../../components/OnboardingWizard";

export function OnboardingWizard({ onSkip, dashboard }: { onSkip?: () => void, dashboard?: any }) {
  return (
    <div className="w-full min-h-screen">
      <RealOnboardingWizard />
    </div>
  );
}
