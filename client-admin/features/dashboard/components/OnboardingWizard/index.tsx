"use client";

import { useState } from "react";
import { ArrowRight, CheckCircle2, Globe, Sparkles, Upload, X } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";

interface OnboardingStep {
  id: number;
  title: string;
  description: string;
  icon: React.ReactNode;
  content: React.ReactNode;
}

const steps: OnboardingStep[] = [
  {
    id: 1,
    title: "Enter your website",
    description: "Provide your website URL so we can crawl and learn about your business",
    icon: <Globe className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <label className="block text-sm font-medium text-ink">Website URL</label>
        <input
          type="url"
          placeholder="https://yourbusiness.com"
          className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
        />
        <p className="mt-xs text-xs text-mute">
          We'll analyze your homepage, logo, colors, contact info, FAQs, and offerings
        </p>
      </div>
    ),
  },
  {
    id: 2,
    title: "Review what we found",
    description: "Accept, edit, or remove the information we extracted from your site",
    icon: <Sparkles className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <div className="border rounded-lg bg-canvas-soft p-md">
          <div className="flex items-center justify-between">
            <div className="flex-1">
              <p className="text-sm font-medium text-ink">Business Summary</p>
              <p className="mt-xs text-sm text-body">
                We found: "Family-owned restaurant serving authentic Vietnamese cuisine since 2010"
              </p>
            </div>
            <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
              Edit
            </button>
          </div>
        </div>

        <div className="mt-lg space-y-md">
          <div className="border rounded-lg bg-canvas-soft p-md">
            <div className="flex items-center justify-between">
              <div className="flex-1">
                <p className="text-sm font-medium text-ink">Services Found</p>
                <div className="mt-sm flex flex-wrap gap-xs">
                  <span className="rounded-sm bg-canvas px-sm py-xxs text-xs text-body">
                    Pho Bo
                  </span>
                  <span className="rounded-sm bg-canvas px-sm py-xxs text-xs text-body">
                    Banh Mi
                  </span>
                  <span className="rounded-sm bg-canvas px-sm py-xxs text-xs text-body">
                    Goi Cuon
                  </span>
                  <span className="rounded-sm bg-canvas px-sm py-xxs text-xs text-body">
                    Com Tam
                  </span>
                </div>
              </div>
              <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
                Edit
              </button>
            </div>
          </div>
        </div>

        <div className="mt-lg space-y-md">
          <div className="border rounded-lg bg-canvas-soft p-md">
            <div className="flex items-center justify-between">
              <div className="flex-1">
                <p className="text-sm font-medium text-ink">FAQs Found</p>
                <p className="mt-xs text-sm text-body">
                  5 questions including hours, location, and menu
                </p>
              </div>
              <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
                Edit
              </button>
            </div>
          </div>
        </div>
      </div>
    ),
  },
  {
    id: 3,
    title: "Set up contacts",
    description: "Add your phone number and message template for WhatsApp/call/email",
    icon: <Upload className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <div>
          <label className="block text-sm font-medium text-ink">Phone Number</label>
          <input
            type="tel"
            placeholder="+1 (555) 123-4567"
            className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
          />
          <p className="mt-xs text-xs text-mute">
            Used for WhatsApp, call, and SMS actions
          </p>
        </div>

        <div className="mt-lg">
          <label className="block text-sm font-medium text-ink">Message Template</label>
          <textarea
            rows={3}
            placeholder="Hi! I saw your website and want to learn more about your services."
            className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
          />
          <p className="mt-xs text-xs text-mute">
            This message will be pre-filled when customers click contact buttons
          </p>
        </div>
      </div>
    ),
  },
  {
    id: 4,
    title: "Customize your agent",
    description: "Set the look, greeting, and first message for your widget",
    icon: <Palette className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <div className="flex items-center justify-between">
          <label className="block text-sm font-medium text-ink">Agent Greeting</label>
          <button className="flex items-center gap-xs text-xs text-link hover:text-link-deep">
            <Sparkles className="h-3 w-3" />
            Suggest
          </button>
        </div>
        <textarea
          value="Hi! How can I help you today?"
          rows={2}
          className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
        />

        <div className="mt-lg">
          <label className="block text-sm font-medium text-ink">Primary Color</label>
          <div className="mt-xs flex gap-sm">
            <input
              type="color"
              value="#0070f3"
              className="h-10 w-10 cursor-pointer rounded-sm border border-hairline"
            />
            <input
              type="text"
              value="#0070f3"
              className="flex-1 rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink focus:border-ink focus:outline-none"
            />
          </div>
        </div>

        <div className="mt-lg">
          <label className="block text-sm font-medium text-ink">Quick Action Chips</label>
          <div className="flex flex-wrap gap-xs">
            <span className="rounded-sm bg-link px-sm py-xxs text-xs text-white">
              Browse Menu
            </span>
            <span className="rounded-sm bg-link px-sm py-xxs text-xs text-white">
              Make Reservation
            </span>
            <span className="rounded-sm bg-link px-sm py-xxs text-xs text-white">
              Contact Us
            </span>
          </div>
          <p className="mt-xs text-xs text-mute">
            These appear as buttons in your widget
          </p>
        </div>
      </div>
    ),
  },
  {
    id: 5,
    title: "Test your agent",
    description: "Ask 5 AI-suggested questions to verify your agent works correctly",
    icon: <TestTube className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <p className="text-sm text-body">
          Test your agent with these sample questions. Check if the answers are correct.
        </p>

        <div className="mt-lg space-y-md">
          <div className="border rounded-lg bg-canvas-soft p-md">
            <p className="text-sm font-medium text-ink">What are your hours?</p>
            <p className="mt-xs text-sm text-body">
              We're open Monday-Sunday, 11:00 AM - 9:00 PM
            </p>
            <button className="rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:bg-link-deep">
              Correct
            </button>
            <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft-2">
              Needs Improvement
            </button>
          </div>

          <div className="border rounded-lg bg-canvas-soft p-md">
            <p className="text-sm font-medium text-ink">Do you offer vegetarian options?</p>
            <p className="mt-xs text-sm text-body">
              Yes! We have tofu pho, vegetable spring rolls, and fresh salad options.
            </p>
            <button className="rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:bg-link-deep">
              Correct
            </button>
            <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft-2">
              Needs Improvement
            </button>
          </div>
        </div>

        <div className="mt-lg text-center">
          <p className="text-xs text-mute">
            2 questions tested • 3 remaining
          </p>
        </div>
      </div>
    ),
  },
  {
    id: 6,
    title: "You're ready to go live!",
    description: "Copy the widget snippet and add it to your website",
    icon: <CheckCircle2 className="h-5 w-5" />,
    content: (
      <div className="space-y-md">
        <div className="rounded-lg border border-hairline bg-canvas-soft p-lg text-center">
          <CheckCircle2 className="mx-auto mb-md h-12 w-12 text-link" />
          <p className="text-base font-medium text-ink">Congratulations!</p>
          <p className="mt-xs text-sm text-body">
            Your Smart Agent is ready to help customers
          </p>
        </div>

        <div className="mt-lg">
          <p className="text-sm font-medium text-ink">Copy this snippet to your website:</p>
          <pre className="mt-sm overflow-x-auto rounded-sm bg-canvas p-sm font-mono text-xs text-body">
{`<script
  src="https://cdn.smartagent.ai/widget.js"
  data-website="https://yourbusiness.com"
  data-api-key="sk_live_abc123..."
></script>`}
          </pre>
          <button className="mt-sm w-full rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
            Copy Snippet
          </button>
        </div>

        <div className="mt-lg text-center">
          <p className="text-xs text-mute">
            Once installed, your agent will appear on your website and start chatting with visitors
          </p>
        </div>
      </div>
    ),
  },
];

export default function OnboardingWizard() {
  const [currentStep, setCurrentStep] = useState(1);
  const [isOpen, setIsOpen] = useState(true);

  const totalSteps = steps.length;
  const progress = ((currentStep - 1) / (totalSteps - 1)) * 100;

  const goToNextStep = () => {
    if (currentStep < totalSteps) {
      setCurrentStep(currentStep + 1);
    } else {
      setIsOpen(false);
    }
  };

  const goToPrevStep = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <Dialog.Root open={isOpen} onOpenChange={setIsOpen}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-ink/30 backdrop-blur-sm" />
        <Dialog.Content className="fixed left-1/2 top-1/2 max-w-[500px] -translate-x-1/2 -translate-y-1/2 bg-canvas shadow-2xl rounded-xl">
          <div className="flex h-full flex-col">
            {/* Header */}
            <div className="flex items-center justify-between border-b border-hairline p-lg">
              <div>
                <Dialog.Title className="text-lg font-semibold text-ink">
                  Setup your Smart Agent
                </Dialog.Title>
                <Dialog.Description className="mt-xs text-sm text-body">
                  Get your AI assistant ready in minutes
                </Dialog.Description>
              </div>
              <Dialog.Close asChild>
                <button className="rounded-sm p-xs text-mute hover:bg-canvas-soft hover:text-ink">
                  <X className="h-5 w-5" />
                </button>
              </Dialog.Close>
            </div>

            {/* Progress */}
            <div className="border-b border-hairline bg-canvas-soft px-lg py-sm">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-ink">
                  Step {currentStep} of {totalSteps}
                </span>
                <span className="text-sm font-medium text-ink">
                  {Math.round(progress)}%
                </span>
              </div>
              <div className="mt-xs h-0.5 bg-link" style={{ width: `${progress}%` }} />
            </div>

            {/* Step Content */}
            <div className="flex-1 overflow-y-auto p-lg">
              {steps.find((s) => s.id === currentStep)?.content}
            </div>

            {/* Footer */}
            <div className="border-t border-hairline bg-canvas px-lg py-md">
              <div className="flex justify-between">
                {currentStep > 1 && (
                  <button
                    onClick={goToPrevStep}
                    className="rounded-sm px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft"
                  >
                    Previous
                  </button>
                )}

                {currentStep < totalSteps ? (
                  <button
                    onClick={goToNextStep}
                    className="rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90"
                  >
                    {currentStep === totalSteps - 1 ? "Almost done" : "Next"}
                  </button>
                ) : (
                  <button
                    onClick={goToNextStep}
                    className="rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90"
                  >
                    Finish
                  </button>
                )}
              </div>
            </div>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
