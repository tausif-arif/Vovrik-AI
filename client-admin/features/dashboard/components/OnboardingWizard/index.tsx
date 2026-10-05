"use client";

import { useState, useEffect } from "react";
import { ArrowRight, CheckCircle2, Globe, Sparkles, MessageSquare, Loader2, Play, FileText, UploadCloud, Settings2 } from "lucide-react";
import { fetchApi } from "../../../../lib/api";
import { useRouter } from "next/navigation";

export default function OnboardingWizard() {
  const [currentStep, setCurrentStep] = useState(1);
  const router = useRouter();

  // State
  const [inputMethod, setInputMethod] = useState<"url" | "upload">("url");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isCrawling, setIsCrawling] = useState(false);

  const [extractedDocText, setExtractedDocText] = useState("");
  const [summary, setSummary] = useState("");
  const [services, setServices] = useState<string[]>([]);
  const [faqs, setFaqs] = useState("");

  const [phone, setPhone] = useState("");
  const [messageTemplate, setMessageTemplate] = useState("Hi! I saw your website and want to learn more.");

  const [greeting, setGreeting] = useState("Hi! How can I help you today?");
  const [brandColor, setBrandColor] = useState("#0070f3");
  const [chips, setChips] = useState(["Browse Menu", "Contact Us"]);
  const [apiKey, setApiKey] = useState("");

  useEffect(() => {
    if (currentStep === 3 && !document.querySelector('script[src="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = "/widget.js";
      script.async = true;
      document.body.appendChild(script);
    }
  }, [currentStep]);

  const totalSteps = 4;
  const progress = ((currentStep - 1) / (totalSteps - 1)) * 100;

  const handleCrawl = async () => {
    setIsCrawling(true);
    try {
      let data;
      if (inputMethod === "url") {
        data = await fetchApi("/admin/crawl", {
          method: "POST",
          body: JSON.stringify({ url }),
        });
      } else if (file) {
        const formData = new FormData();
        formData.append("file", file);
        data = await fetchApi("/admin/extract-upload", {
          method: "POST",
          body: formData,
        });
        if (data.extracted_text) {
          setExtractedDocText(data.extracted_text);
        }
      }

      if (data) {
        setSummary(data.summary || "");
        setServices(data.services || []);
        setFaqs(data.faqs || "");
        if (data.greeting) setGreeting(data.greeting);
        if (data.chips && data.chips.length > 0) setChips(data.chips);
        if (data.contact_message) setMessageTemplate(data.contact_message);
      }
      setCurrentStep(2);
    } catch (e) {
      alert("Failed to extract data. Please enter details manually.");
      setCurrentStep(2);
    } finally {
      setIsCrawling(false);
    }
  };

  const handleSaveSettings = async () => {
    try {
      // 1. Save agent settings
      await fetchApi("/admin/agent", {
        method: "PUT",
        body: JSON.stringify({
          greeting,
          brand_color: brandColor,
          chips,
          actions: [
            {
              id: "whatsapp_1",
              label: "WhatsApp",
              kind: "link",
              value: `https://wa.me/${phone.replace(/\D/g, '')}?text=${encodeURIComponent(messageTemplate)}`
            }
          ]
        })
      });

      // 2. Ingest knowledge
      const docTextParts = [];
      if (extractedDocText) docTextParts.push(extractedDocText);
      docTextParts.push(`Business Summary: ${summary}`);
      docTextParts.push(`Services: ${services.join(', ')}`);
      docTextParts.push(`FAQs: ${faqs}`);

      await fetchApi("/admin/knowledge", {
        method: "POST",
        body: JSON.stringify({
          title: file ? file.name : "Website Crawl Data",
          text: docTextParts.join('\n\n')
        })
      });

      setCurrentStep(3);
    } catch (e) {
      alert("Failed to save settings");
    }
  };

  const handleGenerateKey = async () => {
    try {
      const data = await fetchApi("/admin/api-keys", {
        method: "POST",
        body: JSON.stringify({
          label: "Website Widget",
          key_type: "widget_public"
        })
      });
      setApiKey(data.key);
      setCurrentStep(4);
    } catch (e) {
      alert("Failed to generate key");
    }
  };

  const goToNextStep = async () => {
    if (currentStep === 1) {
      if ((inputMethod === "url" && url) || (inputMethod === "upload" && file)) {
        await handleCrawl();
      } else {
        setCurrentStep(2);
      }
    } else if (currentStep === 2) {
      await handleSaveSettings();
    } else if (currentStep === 3) {
      await handleGenerateKey();
    } else if (currentStep < totalSteps) {
      setCurrentStep(currentStep + 1);
    } else {
      router.push("/dashboard/home");
    }
  };

  const goToPrevStep = () => {
    if (currentStep > 1) {
      setCurrentStep(currentStep - 1);
    }
  };

  return (
    <div className="flex h-screen w-full flex-col bg-canvas-soft">
      {/* Header */}
      <header className="flex h-16 shrink-0 items-center justify-between border-b border-hairline bg-canvas px-xl shadow-sm">
        <div className="flex items-center gap-sm">
          <Sparkles className="h-6 w-6 text-link" />
          <h1 className="text-xl font-bold text-ink">Smart Agent Setup</h1>
        </div>
        <button
          onClick={() => router.push("/dashboard/home")}
          className="text-sm font-medium text-mute hover:text-ink"
        >
          Skip to Dashboard
        </button>
      </header>

      {/* Main Content */}
      <main className="flex flex-1 flex-col items-center justify-center overflow-y-auto p-md">
        <div className={`w-full ${currentStep === 2 ? 'max-w-4xl' : 'max-w-2xl'} transition-all duration-300 rounded-2xl border border-hairline bg-canvas p-4xl shadow-xl`}>

          {/* Progress Bar */}
          <div className="mb-2xl">
            <div className="flex items-center justify-between mb-sm">
              <span className="text-sm font-semibold text-ink uppercase tracking-wider">
                Step {currentStep} of {totalSteps}
              </span>
              <span className="text-sm font-medium text-link">{Math.round(progress)}% Complete</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-canvas-soft border border-hairline">
              <div
                className="h-full bg-link transition-all duration-500 ease-out"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>

          {/* Steps Content */}
          <div className="min-h-[400px]">
            {currentStep === 1 && (
              <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-xl">
                <div className="text-center">
                  <div className="mx-auto mb-md flex h-16 w-16 items-center justify-center rounded-full bg-link/10 text-link">
                    <Globe className="h-8 w-8" />
                  </div>
                  <h2 className="text-display-md text-ink">Teach your agent</h2>
                  <p className="mt-sm text-body">We'll automatically extract info to train your AI agent.</p>
                </div>

                {/* Tabs */}
                <div className="flex gap-2 p-1 bg-canvas-soft rounded-lg mb-6 max-w-sm mx-auto">
                  <button
                    className={`flex-1 py-2 text-sm font-semibold rounded-md flex items-center justify-center gap-2 transition-all ${inputMethod === 'url' ? 'bg-white shadow text-ink' : 'text-mute hover:text-ink'}`}
                    onClick={() => setInputMethod('url')}
                  >
                    <Globe className="w-4 h-4" /> Extract from URL
                  </button>
                  <button
                    className={`flex-1 py-2 text-sm font-semibold rounded-md flex items-center justify-center gap-2 transition-all ${inputMethod === 'upload' ? 'bg-white shadow text-ink' : 'text-mute hover:text-ink'}`}
                    onClick={() => setInputMethod('upload')}
                  >
                    <UploadCloud className="w-4 h-4" /> Upload Doc
                  </button>
                </div>

                {inputMethod === "url" ? (
                  <div>
                    <input
                      type="url"
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                      placeholder="https://yourbusiness.com"
                      className="w-full rounded-lg border-2 border-hairline bg-canvas px-lg py-md text-lg text-ink shadow-sm transition-colors focus:border-link focus:outline-none"
                      autoFocus
                    />
                    <p className="mt-sm text-center text-sm text-mute">
                      We extract your logo, colors, FAQs, and offerings in seconds.
                    </p>
                  </div>
                ) : (
                  <div>
                    <label className="flex flex-col items-center justify-center w-full h-32 rounded-lg border-2 border-dashed border-hairline bg-canvas hover:border-link hover:bg-canvas-soft cursor-pointer transition-colors">
                      <FileText className="h-8 w-8 text-mute mb-2" />
                      <span className="text-sm font-medium text-ink">{file ? file.name : "Click to select a document"}</span>
                      <span className="text-xs text-mute mt-1">PDF, Word, TXT, Excel, PPT</span>
                      <input
                        type="file"
                        className="hidden"
                        onChange={(e) => setFile(e.target.files?.[0] || null)}
                      />
                    </label>
                    <p className="mt-sm text-center text-sm text-mute">
                      Upload your knowledge base to auto-configure the agent.
                    </p>
                  </div>
                )}
              </div>
            )}

            {currentStep === 2 && (
              <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-lg">
                <div className="text-center">
                  <div className="mx-auto mb-md flex h-16 w-16 items-center justify-center rounded-full bg-link/10 text-link">
                    <Settings2 className="h-8 w-8" />
                  </div>
                  <h2 className="text-display-md text-ink">Review & Customize</h2>
                  <p className="mt-sm text-body">We've auto-extracted your config. Edit as needed.</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-xl">
                  {/* Column 1: Knowledge */}
                  <div className="space-y-md">
                    <h3 className="font-bold text-ink border-b border-hairline pb-xs">Knowledge Base</h3>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Business Summary</label>
                      <textarea
                        value={summary} onChange={(e) => setSummary(e.target.value)}
                        className="w-full rounded-md border border-hairline bg-canvas-soft p-md text-sm text-ink focus:border-link focus:bg-canvas focus:outline-none" rows={3} />
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Services (comma separated)</label>
                      <textarea
                        value={services.join(', ')}
                        onChange={(e) => setServices(e.target.value.split(',').map(s => s.trim()))}
                        className="w-full rounded-md border border-hairline bg-canvas-soft p-md text-sm text-ink focus:border-link focus:bg-canvas focus:outline-none" rows={2} />
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">FAQs</label>
                      <textarea
                        value={faqs} onChange={(e) => setFaqs(e.target.value)}
                        className="w-full rounded-md border border-hairline bg-canvas-soft p-md text-sm text-ink focus:border-link focus:bg-canvas focus:outline-none" rows={3} />
                    </div>
                  </div>

                  {/* Column 2: Agent Style & Contacts */}
                  <div className="space-y-md">
                    <h3 className="font-bold text-ink border-b border-hairline pb-xs">Agent Design & Contacts</h3>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Agent Greeting</label>
                      <textarea
                        value={greeting} onChange={(e) => setGreeting(e.target.value)}
                        rows={2}
                        className="w-full rounded-md border border-hairline bg-canvas-soft px-md py-sm text-ink focus:border-link focus:bg-canvas focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Primary Color</label>
                      <div className="flex gap-md items-center">
                        <input
                          type="color"
                          value={brandColor} onChange={(e) => setBrandColor(e.target.value)}
                          className="h-14 w-14 cursor-pointer rounded-lg border border-hairline p-1 bg-canvas-soft"
                        />
                        <span className="font-mono text-sm text-body bg-canvas-soft px-sm py-xs rounded border border-hairline">{brandColor}</span>
                      </div>
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Quick Action Chips (comma separated)</label>
                      <input
                        type="text"
                        value={chips.join(', ')} onChange={(e) => setChips(e.target.value.split(',').map(s => s.trim()))}
                        className="w-full rounded-md border border-hairline bg-canvas-soft px-md py-sm text-ink focus:border-link focus:bg-canvas focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">WhatsApp Number</label>
                      <input
                        type="tel"
                        value={phone} onChange={(e) => setPhone(e.target.value)}
                        placeholder="+1 (555) 123-4567"
                        className="w-full rounded-md border border-hairline bg-canvas px-md py-sm text-ink focus:border-link focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="mb-xs block text-sm font-semibold text-ink">Pre-filled Message Template</label>
                      <textarea
                        rows={2}
                        value={messageTemplate} onChange={(e) => setMessageTemplate(e.target.value)}
                        className="w-full rounded-md border border-hairline bg-canvas px-md py-sm text-ink focus:border-link focus:outline-none"
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}

            {currentStep === 3 && (
              <div className="animate-in fade-in zoom-in-95 duration-500 space-y-md">
                <div className="text-center">
                  <div className="mx-auto mb-md flex h-16 w-16 items-center justify-center rounded-full bg-success/10">
                    <CheckCircle2 className="h-8 w-8 text-success" />
                  </div>
                  <h2 className="text-display-md text-ink">Agent Trained Successfully!</h2>
                  <p className="mt-sm text-body">Try it out with these suggested questions:</p>
                </div>

                <div className="flex gap-xl mt-lg h-[400px]">
                  <div className="flex-1 flex flex-col gap-sm">
                    {faqs.split('\n').filter(Boolean).slice(0, 5).map((q, i) => (
                      <button key={i} className="text-left bg-canvas-soft p-md rounded-lg border border-hairline hover:border-link transition-colors" onClick={() => {
                        const widget = document.querySelector('smart-agent-widget') as any;
                        if (widget && widget.openChatWithText) {
                          widget.openChatWithText(q);
                          widget.sendMessage(q);
                        }
                      }}>
                        {q}
                      </button>
                    ))}
                  </div>
                  <div className="relative w-[380px] bg-white rounded-xl shadow-2xl border border-hairline overflow-hidden pointer-events-auto">
                    {/* @ts-ignore */}
                    <smart-agent-widget
                      data-tenant="placeholder"
                      data-api=""
                      data-inline="true"
                    />
                  </div>
                </div>
              </div>
            )}

            {currentStep === 4 && (
              <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-xl">
                <div className="text-center">
                  <div className="mx-auto mb-md flex h-16 w-16 items-center justify-center rounded-full bg-link/10 text-link">
                    <Play className="h-8 w-8 ml-1" />
                  </div>
                  <h2 className="text-display-md text-ink">You are ready to go live!</h2>
                  <p className="mt-sm text-body">Copy this snippet and paste it right before the closing <code>&lt;/body&gt;</code> tag on your website.</p>
                </div>

                <div className="rounded-xl border-2 border-hairline bg-canvas-soft p-xl relative overflow-hidden group">
                  <pre className="font-mono text-sm text-ink overflow-x-auto">
                    {`<script
  src="http://localhost:5000/widget.js"
  data-api-key="${apiKey || 'YOUR_API_KEY'}"
></script>`}
                  </pre>
                  <button
                    onClick={() => navigator.clipboard.writeText(`<script src="https://localhost:5000/widget.js" data-api-key="${apiKey}"></script>`)}
                    className="absolute top-md right-md rounded bg-link text-white px-md py-xs text-xs font-semibold opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    Copy Code
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Footer Navigation */}
          <div className="mt-2xl flex items-center justify-between border-t border-hairline pt-xl">
            {currentStep > 1 && currentStep < totalSteps ? (
              <button
                onClick={goToPrevStep}
                disabled={isCrawling}
                className="rounded-full px-xl py-md text-sm font-semibold text-body hover:bg-canvas-soft hover:text-ink disabled:opacity-50 transition-colors"
              >
                Back
              </button>
            ) : (
              <div />
            )}

            <button
              onClick={goToNextStep}
              disabled={isCrawling || (currentStep === 1 && inputMethod === "url" && !url) || (currentStep === 1 && inputMethod === "upload" && !file)}
              className="flex items-center gap-xs rounded-full bg-link px-2xl py-md text-sm font-semibold text-white shadow-md transition-transform hover:scale-105 hover:bg-link-deep disabled:opacity-50 disabled:hover:scale-100"
            >
              {isCrawling ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Processing...
                </>
              ) : currentStep === totalSteps ? (
                "Go to Dashboard"
              ) : (
                <>
                  {currentStep === 1 ? "Start" : currentStep === 2 ? "Save & Train Agent" : currentStep === 3 ? "Make Live" : "Continue"}
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
