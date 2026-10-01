"use client";

import { useState } from "react";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { useDashboard } from "../../hooks/useDashboard";
import { AgentTab } from "../AgentTab";
import { CatalogTab } from "../CatalogTab";
import { KnowledgeTab } from "../KnowledgeTab";

export function OnboardingFlow() {
  const dashboard = useDashboard();
  const [step, setStep] = useState<number>(1);
  const agent = dashboard.agent.data;

  if (!agent) return null;

  const totalSteps = 4;

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-8 px-6 py-12">
      <div className="flex flex-col gap-2 text-center">
        <h1 className="text-display-lg text-ink font-semibold tracking-tight">
          Welcome to Smart Agent
        </h1>
        <p className="text-body-lg text-body">
          Let's set up your {agent.vertical_pack || "custom"} agent in a few easy steps.
        </p>
      </div>

      <div className="flex justify-between items-center px-4 py-6">
        {[
          { id: 1, label: "Import Data" },
          { id: 2, label: "Set Contacts & Tone" },
          { id: 3, label: "Go Live Checklist" },
          { id: 4, label: "Test Playground" }
        ].map((s) => (
          <div key={s.id} className="flex flex-col items-center gap-2">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-full text-sm font-medium transition-colors ${
                step === s.id
                  ? "bg-primary text-on-primary ring-4 ring-canvas-soft-2"
                  : step > s.id
                  ? "bg-success text-white"
                  : "bg-canvas-soft-2 text-mute"
              }`}
            >
              {step > s.id ? "✓" : s.id}
            </div>
            <span
              className={`text-sm ${
                step === s.id ? "text-ink font-medium" : "text-mute"
              }`}
            >
              {s.label}
            </span>
          </div>
        ))}
      </div>

      <div className="rounded-lg bg-canvas p-8 shadow-level-3 border border-hairline">
        {step === 1 ? (
          <div className="flex flex-col gap-6">
            <div>
              <h2 className="text-display-md text-ink font-semibold">1. Import your data</h2>
              <p className="text-body text-body-md mt-1">
                Your agent needs to know what it is talking about. Import your catalog (CSV/Excel) or add items manually.
              </p>
            </div>
            <CatalogTab
              data={dashboard.catalog.data}
              loading={dashboard.catalog.loading}
              error={dashboard.catalog.error}
              onChanged={dashboard.catalog.refetch}
            />
            <div className="flex justify-end mt-4 pt-4 border-t border-hairline">
              <Button size="pill" onClick={() => setStep(2)}>
                Continue to Tone & Actions
              </Button>
            </div>
          </div>
        ) : null}

        {step === 2 ? (
          <div className="flex flex-col gap-6">
            <div>
              <h2 className="text-display-md text-ink font-semibold">2. Set tone and actions</h2>
              <p className="text-body text-body-md mt-1">
                Decide how your agent greets people and where to send them when they need human help.
              </p>
            </div>
            <AgentTab onSaved={dashboard.refetchAll} hidePlayground />
            <div className="flex justify-between mt-4 pt-4 border-t border-hairline">
              <Button variant="ghost" onClick={() => setStep(1)}>
                Back
              </Button>
              <Button size="pill" onClick={() => setStep(3)}>
                Continue to Go Live
              </Button>
            </div>
          </div>
        ) : null}

        {step === 3 ? (
          <div className="flex flex-col gap-6">
            <div>
              <h2 className="text-display-md text-ink font-semibold">3. Go Live Checklist</h2>
              <p className="text-body text-body-md mt-1">
                Create an API key to embed the agent on your website.
              </p>
            </div>
            {agent.missing.length > 0 && (
              <Card soft className="mb-4">
                <Eyebrow>Open items</Eyebrow>
                <ul className="mt-2 list-disc pl-5 text-sm text-body">
                  {agent.missing.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </Card>
            )}
            <KnowledgeTab onChanged={dashboard.refetchAll} />
            <div className="flex justify-between mt-4 pt-4 border-t border-hairline">
              <Button variant="ghost" onClick={() => setStep(2)}>
                Back
              </Button>
              <Button size="pill" onClick={() => setStep(4)}>
                Test your Agent
              </Button>
            </div>
          </div>
        ) : null}

        {step === 4 ? (
          <div className="flex flex-col gap-6">
            <div>
              <h2 className="text-display-md text-ink font-semibold">4. Test Playground</h2>
              <p className="text-body text-body-md mt-1">
                Have a conversation with your agent to make sure it behaves exactly how you want.
              </p>
            </div>
            {/* The playground sits natively inside AgentTab normally, but we can render HostedChat here */}
            <div className="rounded-md border border-hairline bg-canvas-soft p-4">
              <AgentTab onSaved={dashboard.refetchAll} onlyPlayground />
            </div>
            <div className="flex justify-between mt-4 pt-4 border-t border-hairline">
              <Button variant="ghost" onClick={() => setStep(3)}>
                Back
              </Button>
              <Button size="pill" onClick={() => window.location.reload()}>
                Complete Setup
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
