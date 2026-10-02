"use client";

import { useState } from "react";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";

export function OnboardingWizard({ onSkip, dashboard }: { onSkip: () => void, dashboard: any }) {
  const [step, setStep] = useState(1);
  const totalSteps = 6;

  // Step 1 State
  const [url, setUrl] = useState("");
  const [crawling, setCrawling] = useState(false);

  // Step 2 State
  const [businessSummary, setBusinessSummary] = useState("");

  // Step 3 State
  const [whatsapp, setWhatsapp] = useState("");
  const [whatsappTemplate, setWhatsappTemplate] = useState("");

  // Step 4 State
  const [brandColor, setBrandColor] = useState(dashboard?.agent?.data?.settings?.brand_color || "");
  const [agentName, setAgentName] = useState(dashboard?.agent?.data?.settings?.business_name || "");
  const [greeting, setGreeting] = useState(dashboard?.agent?.data?.settings?.greeting || "");
  const [chips, setChips] = useState<any[]>(dashboard?.agent?.data?.settings?.chips || []);

  const nextStep = () => setStep((s) => Math.min(s + 1, totalSteps));
  const prevStep = () => setStep((s) => Math.max(s - 1, 1));

  const handleCrawl = async (e: React.FormEvent) => {
    e.preventDefault();
    setCrawling(true);
    // Simulate finding information from the website
    setTimeout(() => {
      setBusinessSummary("Namsai is a premium spa and wellness center offering authentic Thai massages, hot stone therapies, and beauty treatments. Open 7 days a week, 9 AM to 9 PM.");
      setWhatsappTemplate("Hi Namsai team, I'd like to book an appointment.");
      setWhatsapp("+66123456789");
      setAgentName("Namsai Assistant");
      setGreeting("Welcome to Namsai Spa! How can I help you relax today?");
      setChips([
        { label: "Book Appointment" },
        { label: "View Services & Prices" },
        { label: "Opening Hours" }
      ]);
      setCrawling(false);
      nextStep();
    }, 4000);
  };

  const handleFinish = async () => {
    alert("Agent configuration saved!");
    // In real implementation, this calls saveAgent()
  };

  return (
    <div className="flex h-full w-full flex-col bg-canvas">
      {/* Header with Progress Bar */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-hairline px-8">
        <div className="flex items-center gap-4">
          <Eyebrow>Onboarding</Eyebrow>
          <span className="text-sm font-medium text-mute">Step {step} of {totalSteps}</span>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={onSkip}>Skip for now</Button>
        </div>
      </header>
      <div className="h-1 w-full bg-canvas-soft">
        <div 
          className="h-full bg-primary transition-all duration-300 ease-in-out" 
          style={{ width: `${(step / totalSteps) * 100}%` }}
        />
      </div>

      {/* Main Content Area */}
      <main className="flex-1 overflow-y-auto p-8">
        <div className="mx-auto w-full max-w-2xl mt-12">
          
          {step === 1 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">Let's build your AI Agent</h1>
                <p className="mt-2 text-body">We'll scan your website to automatically train the agent on your business.</p>
              </div>
              <form onSubmit={handleCrawl} className="flex flex-col gap-4">
                <TextField 
                  label="Website URL" 
                  type="url" 
                  placeholder="https://example.com" 
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  required
                />
                <Button type="submit" loading={crawling} className="w-full">
                  {crawling ? "Gathering data, relax..." : "Scan Website"}
                </Button>
              </form>
            </div>
          )}

          {step === 2 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">Review Training Data</h1>
                <p className="mt-2 text-body">Here is what we learned about your business. You can edit this later.</p>
              </div>
              <Card className="flex flex-col gap-4">
                <div className="flex flex-col gap-2">
                  <label className="text-sm font-medium text-ink">Business Summary</label>
                  <textarea 
                    className="w-full rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                    rows={4}
                    value={businessSummary}
                    onChange={(e) => setBusinessSummary(e.target.value)}
                  />
                </div>
                {/* Catalog and FAQs will go here */}
              </Card>
              <div className="flex gap-3 justify-end mt-4">
                <Button variant="secondary" onClick={prevStep}>Back</Button>
                <Button onClick={nextStep}>Looks Good</Button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">How should customers reach you?</h1>
                <p className="mt-2 text-body">Provide your WhatsApp number to seamlessly route inquiries.</p>
              </div>
              <form className="flex flex-col gap-4">
                <TextField 
                  label="WhatsApp Number (with country code)" 
                  type="tel" 
                  placeholder="+1234567890" 
                  value={whatsapp}
                  onChange={(e) => setWhatsapp(e.target.value)}
                />
                <div className="flex flex-col gap-2">
                  <label className="text-sm font-medium text-ink">Pre-filled Message Template</label>
                  <textarea 
                    className="w-full rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                    rows={2}
                    value={whatsappTemplate}
                    onChange={(e) => setWhatsappTemplate(e.target.value)}
                  />
                  <p className="text-xs text-mute">We will auto-generate the wa.me link for the widget.</p>
                </div>
              </form>
              <div className="flex gap-3 justify-end mt-4">
                <Button variant="secondary" onClick={prevStep}>Back</Button>
                <Button onClick={nextStep}>Next</Button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">Design & Greeting</h1>
                <p className="mt-2 text-body">Customize how your agent looks and introduces itself.</p>
              </div>
              <div className="flex flex-col gap-4">
                <TextField 
                  label="Agent Name" 
                  value={agentName}
                  onChange={(e) => setAgentName(e.target.value)}
                  placeholder="e.g. Namsai Assistant"
                />
                <TextField 
                  label="Brand Color (Hex)" 
                  value={brandColor}
                  onChange={(e) => setBrandColor(e.target.value)}
                />
                <div className="flex flex-col gap-2">
                  <label className="text-sm font-medium text-ink flex justify-between">
                    Greeting Message
                    <button className="text-xs text-primary hover:underline" onClick={() => setGreeting("Welcome to our site! Let me know if you need help planning your visit.")}>Suggest with AI</button>
                  </label>
                  <textarea 
                    className="w-full rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                    rows={2}
                    value={greeting}
                    onChange={(e) => setGreeting(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-2">
                  <label className="text-sm font-medium text-ink flex justify-between">
                    Suggested Quick Actions (Chips)
                  </label>
                  {chips.map((chip, idx) => (
                    <div key={idx} className="flex gap-2">
                      <TextField 
                        label={`Option ${idx + 1}`}
                        value={typeof chip === 'string' ? chip : chip.label || ''} 
                        onChange={(e) => {
                          const c = [...chips];
                          if (typeof c[idx] === 'string') {
                            c[idx] = e.target.value;
                          } else {
                            c[idx] = { ...c[idx], label: e.target.value };
                          }
                          setChips(c);
                        }} 
                      />
                      <Button variant="secondary" onClick={() => setChips(chips.filter((_, i) => i !== idx))}>Remove</Button>
                    </div>
                  ))}
                  <Button variant="secondary" onClick={() => setChips([...chips, "New option"])}>+ Add Option</Button>
                </div>
              </div>
              <div className="flex gap-3 justify-end mt-4">
                <Button variant="secondary" onClick={prevStep}>Back</Button>
                <Button onClick={nextStep}>Next</Button>
              </div>
            </div>
          )}

          {step === 5 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">Test Your Agent</h1>
                <p className="mt-2 text-body">Try out a few questions below to see how it responds.</p>
              </div>
              <Card className="p-8 flex flex-col items-center justify-center bg-canvas-soft border-dashed">
                <p className="text-mute mb-4">Playground component will render here.</p>
                <div className="flex gap-2 flex-wrap justify-center">
                  <span className="px-3 py-1 bg-canvas rounded-full text-sm border border-hairline cursor-pointer hover:bg-canvas-soft">What are your hours?</span>
                  <span className="px-3 py-1 bg-canvas rounded-full text-sm border border-hairline cursor-pointer hover:bg-canvas-soft">Do you offer refunds?</span>
                  <span className="px-3 py-1 bg-canvas rounded-full text-sm border border-hairline cursor-pointer hover:bg-canvas-soft">How do I book?</span>
                </div>
              </Card>
              <div className="flex gap-3 justify-end mt-4">
                <Button variant="secondary" onClick={prevStep}>Back</Button>
                <Button onClick={nextStep}>Looks Good</Button>
              </div>
            </div>
          )}

          {step === 6 && (
            <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
              <div>
                <h1 className="text-2xl font-semibold text-ink">You're ready to go live!</h1>
                <p className="mt-2 text-body">Copy the snippet below and paste it into your website's <code>&lt;head&gt;</code> tag.</p>
              </div>
              <div className="relative">
                <pre className="bg-ink text-canvas p-4 rounded-md text-sm overflow-x-auto">
{`<script src="https://agent.example.com/widget.js" data-agent="test-key"></script>`}
                </pre>
              </div>
              <div className="flex gap-3 justify-end mt-4">
                <Button variant="secondary" onClick={prevStep}>Back</Button>
                <Button onClick={handleFinish}>Finish Setup</Button>
              </div>
            </div>
          )}

        </div>
      </main>
    </div>
  );
}
