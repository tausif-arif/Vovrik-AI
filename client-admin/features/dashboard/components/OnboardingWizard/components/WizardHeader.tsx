"use client";

import { ArrowLeft, Check } from "lucide-react";
import { VovrikLogo } from "../../../../../shared/components/VovrikLogo";

interface WizardHeaderProps {
  currentStep: 1 | 2 | 3 | 4;
  showDashboardExit: boolean;
  onBackToDashboard: () => void;
}

const STEPS = [
  { id: 1, label: "Connect Source" },
  { id: 2, label: "Review & Test" },
  { id: 3, label: "Deploy" },
] as const;

export function WizardHeader({ currentStep, showDashboardExit, onBackToDashboard }: WizardHeaderProps) {
  const activeGroup = currentStep === 1 ? 1 : currentStep === 2 || currentStep === 3 ? 2 : 3;

  return (
    <header className="sticky top-0 z-40 h-14 border-b border-hairline bg-canvas px-4 sm:px-6 flex items-center justify-between">
      <div className="flex items-center gap-2.5">
        <button
          type="button"
          onClick={onBackToDashboard}
          aria-label="Go to dashboard home"
          className="flex items-center gap-2 rounded-md py-1 pr-1.5 hover:opacity-80 transition cursor-pointer"
        >
          <div className="w-7 h-7 rounded-md bg-canvas border border-hairline flex items-center justify-center">
            <VovrikLogo size={18} />
          </div>
          <span className="text-sm font-semibold text-ink tracking-tight">Vovrik AI</span>
        </button>
        <span className="text-hairline-strong text-xs hidden sm:inline">/</span>
        <span className="text-xs font-medium text-mute hidden sm:inline">Agent Setup</span>
      </div>

      <nav aria-label="Setup steps" className="flex items-center gap-1.5 sm:gap-2">
        {STEPS.map((step, idx) => {
          const isCompleted = activeGroup > step.id;
          const isActive = activeGroup === step.id;
          return (
            <div key={step.id} className="flex items-center gap-1.5">
              {idx > 0 ? <span className="text-hairline-strong text-xs px-0.5">/</span> : null}
              <div
                className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition ${
                  isActive
                    ? "bg-canvas-soft-2 text-ink border border-hairline"
                    : isCompleted
                    ? "text-ink"
                    : "text-mute"
                }`}
              >
                <span
                  className={`w-4 h-4 rounded-full text-[10px] font-semibold flex items-center justify-center ${
                    isCompleted
                      ? "bg-success text-white"
                      : isActive
                      ? "bg-ink text-white"
                      : "bg-canvas-soft border border-hairline text-mute"
                  }`}
                >
                  {isCompleted ? <Check className="w-2.5 h-2.5" /> : step.id}
                </span>
                <span className="hidden xs:inline sm:inline">{step.label}</span>
              </div>
            </div>
          );
        })}
      </nav>

      <div className="min-w-[80px] flex justify-end">
        {showDashboardExit ? (
          <button
            type="button"
            onClick={onBackToDashboard}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-body hover:text-ink px-2.5 py-1.5 rounded-md border border-hairline bg-canvas hover:bg-canvas-soft transition cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Dashboard</span>
          </button>
        ) : null}
      </div>
    </header>
  );
}
