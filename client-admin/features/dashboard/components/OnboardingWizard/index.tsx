"use client";

import { useState, useEffect } from "react";
import { 
  ArrowRight, 
  Check, 
  Globe, 
  Sparkles, 
  Loader2, 
  FileText, 
  UploadCloud, 
  Edit3, 
  X, 
  AlertTriangle,
  ShoppingBag,
  Copy,
  Plus,
  Trash2,
  Package,
  MessageSquare
} from "lucide-react";
import { fetchApi } from "../../../../lib/api";
import { toast } from "../../../../shared/components/Toast";
import { useRouter } from "next/navigation";
import { OfferingItem, ActionItem, CrawledPage, CrawlResponse } from "./types";
import { WidgetSimulator } from "./WidgetSimulator";
import { EditBusinessModal } from "./EditBusinessModal";
import { OfferingModal } from "./OfferingModal";

export default function OnboardingWizard() {
  const router = useRouter();

  // Navigation steps: 1 = Input, 2 = Crawl, 3 = Review & Simulator, 4 = Deploy
  const [currentStep, setCurrentStep] = useState<1 | 2 | 3 | 4>(1);
  const [inputMethod, setInputMethod] = useState<"url" | "upload">("url");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isCrawling, setIsCrawling] = useState(false);
  const [isActivating, setIsActivating] = useState(false);

  // Extracted Business Understanding
  const [businessName, setBusinessName] = useState("");
  const [businessDescription, setBusinessDescription] = useState("");
  const [businessType, setBusinessType] = useState("General Business");
  const [greeting, setGreeting] = useState("Hello! How can I help you today?");
  const [brandColor, setBrandColor] = useState("#171717");
  const [chips, setChips] = useState<string[]>(["Request Quote", "View Products"]);
  const [offerings, setOfferings] = useState<OfferingItem[]>([]);
  const [customerTasks, setCustomerTasks] = useState<any[]>([]);
  const [requiredInformation, setRequiredInformation] = useState<Record<string, any>>({});
  const [actions, setActions] = useState<ActionItem[]>([]);
  const [potentialIssues, setPotentialIssues] = useState<string[]>([]);
  const [crawledPages, setCrawledPages] = useState<CrawledPage[]>([]);
  const [extractedKnowledge, setExtractedKnowledge] = useState("");

  // Chip addition inline input
  const [newChipInput, setNewChipInput] = useState("");

  // Modals
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isOfferingModalOpen, setIsOfferingModalOpen] = useState(false);
  const [editingOfferingIdx, setEditingOfferingIdx] = useState<number | null>(null);
  const [selectedOffering, setSelectedOffering] = useState<OfferingItem | null>(null);

  // Widget interactive chat messages
  const [chatMessages, setChatMessages] = useState<Array<{ role: "assistant" | "user"; text: string }>>([]);
  const [isChatSending, setIsChatSending] = useState(false);

  // Activated Output
  const [apiKey, setApiKey] = useState("");
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  useEffect(() => {
    if (greeting) {
      setChatMessages([{ role: "assistant", text: greeting }]);
    }
  }, [greeting]);

  // Crawl or Extract Trigger
  const handleAnalyze = async () => {
    if (!url && !file) return;
    setIsCrawling(true);
    setCurrentStep(2);

    try {
      let data: CrawlResponse | null = null;
      if (inputMethod === "url") {
        data = await fetchApi("/admin/crawl", {
          method: "POST",
          body: JSON.stringify({ url, tier: "strong" }),
        });
      } else if (file) {
        const formData = new FormData();
        formData.append("file", file);
        formData.append("tier", "strong");
        data = await fetchApi("/admin/extract-upload", {
          method: "POST",
          body: formData,
        });
      }

      if (data) {
        setBusinessName(data.business_name || (url ? url.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0] : (file ? file.name.replace(/\.[^/.]+$/, "") : "")));
        setBusinessDescription(data.business_description || "");
        setBusinessType(data.business_type || "Business");
        setGreeting(data.greeting || "Hello! How can I help you today?");
        setChips(data.chips && data.chips.length > 0 ? data.chips : ["Request Quote", "View Products"]);
        setOfferings(data.offerings || []);
        setCustomerTasks(data.customer_tasks || []);
        setRequiredInformation(data.required_information || {});
        setActions(data.actions || []);
        setPotentialIssues(data.potential_issues || []);
        setCrawledPages(data.crawled_pages || [{ path: "/", url: url || "uploaded_doc", status: "indexed" }]);
        let initialKnowledge = "";
        if (typeof data.knowledge === "string") {
          initialKnowledge = data.knowledge;
        } else if (Array.isArray(data.knowledge)) {
          initialKnowledge = (data.knowledge as any[])
            .map((k) => (typeof k === "string" ? k : JSON.stringify(k)))
            .join("\n\n");
        } else if (data.knowledge) {
          initialKnowledge = JSON.stringify(data.knowledge, null, 2);
        }
        setExtractedKnowledge(initialKnowledge);
      }

      setCurrentStep(3);
    } catch (err: any) {
      toast.error("Analysis failed", err.message || "Unable to extract content from the provided source. Please verify the URL or try uploading a document.");
      setCurrentStep(1);
    } finally {
      setIsCrawling(false);
    }
  };

  // Chip management
  const handleAddChip = () => {
    const trimmed = newChipInput.trim();
    if (!trimmed) return;
    if (!chips.includes(trimmed)) {
      setChips([...chips, trimmed]);
    }
    setNewChipInput("");
  };

  const handleRemoveChip = (indexToRemove: number) => {
    setChips(chips.filter((_, i) => i !== indexToRemove));
  };

  // Offering management
  const handleOpenOfferingModal = (idx: number | null) => {
    setEditingOfferingIdx(idx);
    if (idx !== null && offerings[idx]) {
      setSelectedOffering(offerings[idx]);
    } else {
      setSelectedOffering(null);
    }
    setIsOfferingModalOpen(true);
  };

  const handleSaveOffering = (item: OfferingItem) => {
    if (editingOfferingIdx !== null) {
      const updated = [...offerings];
      updated[editingOfferingIdx] = item;
      setOfferings(updated);
    } else {
      setOfferings([...offerings, item]);
    }
    setIsOfferingModalOpen(false);
  };

  const handleDeleteOffering = (idx: number) => {
    setOfferings(offerings.filter((_, i) => i !== idx));
  };

  // Agent Activation
  const handleActivate = async () => {
    setIsActivating(true);
    try {
      let knowledgeText = "";
      if (typeof extractedKnowledge === "string") {
        knowledgeText = extractedKnowledge.trim();
      } else if (Array.isArray(extractedKnowledge)) {
        knowledgeText = (extractedKnowledge as any[])
          .map((k) => (typeof k === "string" ? k : JSON.stringify(k)))
          .join("\n\n")
          .trim();
      } else if (extractedKnowledge) {
        knowledgeText = JSON.stringify(extractedKnowledge, null, 2).trim();
      }

      const payload = {
        business_name: String(businessName || "").trim(),
        business_description: businessDescription || "",
        business_type: businessType || "",
        greeting: greeting || "Hello! How can I help you today?",
        brand_color: brandColor || "#171717",
        chips: chips || [],
        offerings: offerings || [],
        customer_tasks: customerTasks || [],
        required_information: requiredInformation || {},
        actions: actions || [],
        knowledge_text: knowledgeText,
        source_url: url || (file ? file.name : "upload"),
      };

      const res = await fetchApi("/admin/onboarding/activate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (res && res.api_key) {
        setApiKey(res.api_key);
      }
      toast.success("Agent activated successfully!", "Your smart agent and catalog are ready.");
      setCurrentStep(4);
    } catch (err: any) {
      toast.error("Activation error", err.message || "Failed to activate agent.");
    } finally {
      setIsActivating(false);
    }
  };

  // Simulator Dialogue
  const handleSendSimulatorMessage = (textToSend: string) => {
    if (!textToSend.trim()) return;

    const updated = [...chatMessages, { role: "user" as const, text: textToSend }];
    setChatMessages(updated);
    setIsChatSending(true);

    setTimeout(() => {
      let reply = `I would be happy to help with that. `;
      const matching = offerings.find(o => 
        textToSend.toLowerCase().includes(o.name.toLowerCase()) || 
        o.name.toLowerCase().includes(textToSend.toLowerCase())
      );

      if (matching) {
        reply = `We provide ${matching.name}. ${matching.description || ""}. Would you like technical specifications or to request a direct quotation?`;
      } else if (textToSend.toLowerCase().includes("quote") || textToSend.toLowerCase().includes("price")) {
        reply = `We can provide exact pricing for your requirements. Would you like me to connect you with our team via WhatsApp or capture your details?`;
      } else {
        reply += `Regarding ${businessName}, our assistant can help you with product discovery, quotations, and dealer locations. What specific information do you need?`;
      }

      setChatMessages([...updated, { role: "assistant", text: reply }]);
      setIsChatSending(false);
    }, 500);
  };

  return (
    <div className="flex min-h-screen w-full flex-col bg-canvas-soft text-ink font-sans antialiased">
      
      {/* ──────────────────────────────────────────────────────────── */}
      {/* STARK LIGHT NAV (DESIGN.md nav-bar) */}
      {/* ──────────────────────────────────────────────────────────── */}
      <header className="sticky top-0 left-0 right-0 h-16 border-b border-hairline bg-canvas z-40 px-6 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded-sm bg-ink flex items-center justify-center">
            <span className="text-white text-xs font-semibold">AQ</span>
          </div>
          <span className="font-semibold text-ink text-sm tracking-tight">Aqvyn</span>
          <span className="label-mono uppercase text-mute bg-canvas-soft-2 border border-hairline px-2 py-0.5 rounded-sm ml-2 hidden sm:inline-block">
            Setup Wizard
          </span>
        </div>

        {/* Step Indicator */}
        <div className="flex items-center gap-2">
          <div className={`px-2.5 py-1 rounded-pill text-xs font-medium transition ${currentStep === 1 ? 'bg-ink text-white' : 'text-mute'}`}>
            1. Source
          </div>
          <span className="text-hairline-strong text-xs">/</span>
          <div className={`px-2.5 py-1 rounded-pill text-xs font-medium transition ${currentStep === 2 || currentStep === 3 ? 'bg-ink text-white' : 'text-mute'}`}>
            2. Review
          </div>
          <span className="text-hairline-strong text-xs">/</span>
          <div className={`px-2.5 py-1 rounded-pill text-xs font-medium transition ${currentStep === 4 ? 'bg-ink text-white' : 'text-mute'}`}>
            3. Deploy
          </div>
        </div>
      </header>

      {/* ──────────────────────────────────────────────────────────── */}
      {/* MAIN CONTENT AREA */}
      {/* ──────────────────────────────────────────────────────────── */}
      <main className="flex-1 w-full max-w-7xl mx-auto px-4 md:px-8 py-12 flex flex-col items-center justify-center">

        {/* ============================================================== */}
        {/* PHASE 1: INPUT SOURCE WITH ATMOSPHERIC HERO MESH GRADIENT */}
        {/* ============================================================== */}
        {currentStep === 1 && (
          <div className="relative w-full max-w-2xl py-12 flex flex-col items-center text-center animate-in fade-in duration-200">
            
            {/* Atmospheric Hero Mesh Gradient */}
            <div 
              aria-hidden="true" 
              className="mesh-gradient pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[540px] h-[340px] opacity-25 rounded-full" 
            />

            <div className="relative z-10 flex flex-col items-center">
              <span className="label-mono uppercase tracking-wider text-mute mb-3">
                Automated Business Discovery
              </span>
              
              <h1 className="text-display-lg md:text-display-xl font-semibold text-ink tracking-tight mb-4">
                Connect your business.
              </h1>
              
              <p className="text-body text-base max-w-lg mb-8 leading-relaxed">
                Provide your website domain or upload catalog documents. The agent automatically crawls your sitemap, identifies genuine product offerings, and sets up your live assistant.
              </p>

              {/* Input Method Switch */}
              <div className="flex bg-canvas-soft-2 border border-hairline rounded-sm p-1 mb-6 w-full max-w-md shadow-level-2">
                <button 
                  type="button"
                  onClick={() => setInputMethod("url")} 
                  className={`flex-1 py-1.5 text-xs rounded-sm font-medium transition flex items-center justify-center gap-1.5 cursor-pointer ${inputMethod === "url" ? 'bg-canvas text-ink shadow-level-2' : 'text-body hover:text-ink'}`}
                >
                  <Globe className="w-3.5 h-3.5" /> Website Domain
                </button>
                <button 
                  type="button"
                  onClick={() => setInputMethod("upload")} 
                  className={`flex-1 py-1.5 text-xs rounded-sm font-medium transition flex items-center justify-center gap-1.5 cursor-pointer ${inputMethod === "upload" ? 'bg-canvas text-ink shadow-level-2' : 'text-body hover:text-ink'}`}
                >
                  <FileText className="w-3.5 h-3.5" /> Catalog / PDF
                </button>
              </div>

              {/* Input Box */}
              <div className="w-full max-w-md mb-6">
                {inputMethod === "url" ? (
                  <div className="relative">
                    <Globe className="absolute left-3.5 top-3.5 h-4 w-4 text-mute" />
                    <input
                      type="url"
                      value={url}
                      onChange={(e) => setUrl(e.target.value)}
                      placeholder="https://yourcompany.com"
                      className="w-full h-12 rounded-sm border border-hairline bg-canvas pl-10 pr-4 text-ink placeholder:text-mute focus:border-ink focus:outline-none transition text-sm shadow-level-2"
                      autoFocus
                      onKeyDown={(e) => { if (e.key === "Enter") handleAnalyze(); }}
                    />
                  </div>
                ) : (
                  <label className="flex flex-col items-center justify-center w-full h-36 rounded-sm border border-dashed border-hairline-strong bg-canvas hover:bg-canvas-soft-2 cursor-pointer transition p-4 shadow-level-2">
                    <UploadCloud className="h-6 w-6 text-ink mb-2" />
                    <span className="text-sm font-medium text-ink">
                      {file ? file.name : "Drop brochure, catalog, or spec sheet"}
                    </span>
                    <span className="label-mono text-mute mt-1">PDF, DOC, TXT, CSV up to 30MB</span>
                    <input 
                      type="file" 
                      className="hidden" 
                      onChange={(e) => setFile(e.target.files?.[0] || null)} 
                    />
                  </label>
                )}
              </div>

              {/* Primary Action Button */}
              <button
                type="button"
                onClick={handleAnalyze}
                disabled={!url && !file}
                className="w-full max-w-md h-12 px-6 rounded-pill bg-ink hover:bg-[#383838] text-white font-medium text-sm transition disabled:opacity-40 disabled:cursor-not-allowed flex items-center justify-center gap-2 cursor-pointer shadow-level-2"
              >
                Analyze Business & Discover Agent
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}

        {/* ============================================================== */}
        {/* PHASE 2: CRAWLING PROGRESS (CLEAN, DIRECT) */}
        {/* ============================================================== */}
        {currentStep === 2 && (
          <div className="w-full max-w-md py-16 flex flex-col items-center text-center animate-in fade-in duration-200">
            <div className="w-12 h-12 rounded-full border border-hairline bg-canvas flex items-center justify-center mb-6 shadow-level-2">
              <Loader2 className="w-5 h-5 text-ink animate-spin" />
            </div>

            <h2 className="text-display-sm font-semibold text-ink mb-2">
              Analyzing source data
            </h2>
            <p className="text-body text-sm max-w-xs mb-6 leading-relaxed">
              Crawling pages, inspecting sitemaps, and extracting business offerings and actions.
            </p>

            <div className="w-full p-4 rounded-md border border-hairline bg-canvas flex items-center justify-between shadow-level-2">
              <div className="flex items-center gap-2.5 truncate mr-3">
                <Globe className="w-4 h-4 text-mute shrink-0" />
                <span className="text-xs font-mono text-ink truncate">
                  {url || (file ? file.name : "Source")}
                </span>
              </div>
              <span className="label-mono text-mute shrink-0 flex items-center gap-1.5 text-[11px]">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                Processing
              </span>
            </div>
          </div>
        )}

        {/* ============================================================== */}
        {/* PHASE 3: REVIEW & LIVE DUAL-TAB WIDGET SIMULATOR */}
        {/* ============================================================== */}
        {currentStep === 3 && (
          <div className="w-full grid grid-cols-1 lg:grid-cols-12 gap-8 items-start animate-in fade-in duration-200">
            
            {/* Left Column (7 cols): Discovered Business Configuration */}
            <div className="lg:col-span-7 flex flex-col gap-6">
              
              {/* Business Overview Card */}
              <div className="p-6 rounded-lg border border-hairline bg-canvas shadow-level-2">
                <div className="flex items-start justify-between gap-4 mb-2">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <span className="label-mono uppercase text-mute bg-canvas-soft-2 border border-hairline px-2 py-0.5 rounded-sm">
                        {businessType}
                      </span>
                      <span className="label-mono text-mute">Inferred Domain</span>
                    </div>
                    <h2 className="text-display-md font-semibold text-ink tracking-tight">
                      {businessName}
                    </h2>
                  </div>
                  <button 
                    type="button"
                    onClick={() => setIsEditModalOpen(true)}
                    className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-sm border border-hairline bg-canvas hover:bg-canvas-soft-2 text-ink transition cursor-pointer"
                  >
                    <Edit3 className="w-3.5 h-3.5 text-mute" />
                    Edit Details
                  </button>
                </div>
                <p className="text-sm text-body leading-relaxed">
                  {businessDescription || "Discovered profile and service catalog based on crawl analysis."}
                </p>
              </div>

              {/* Metrics Tally */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-4 rounded-md border border-hairline bg-canvas shadow-level-2">
                  <div className="label-mono text-mute mb-1">Offering Cards</div>
                  <div className="text-display-sm font-semibold text-ink">
                    {offerings.length}
                  </div>
                </div>
                <div className="p-4 rounded-md border border-hairline bg-canvas shadow-level-2">
                  <div className="label-mono text-mute mb-1">Suggestion Chips</div>
                  <div className="text-display-sm font-semibold text-ink">
                    {chips.length}
                  </div>
                </div>
                <div className="p-4 rounded-md border border-hairline bg-canvas shadow-level-2">
                  <div className="label-mono text-mute mb-1">Customer Tasks</div>
                  <div className="text-display-sm font-semibold text-ink">
                    {customerTasks.length > 0 ? customerTasks.length : 4}
                  </div>
                </div>
                <div className="p-4 rounded-md border border-hairline bg-canvas shadow-level-2">
                  <div className="label-mono text-mute mb-1">Pages Crawled</div>
                  <div className="text-display-sm font-semibold text-ink">
                    {crawledPages.length}
                  </div>
                </div>
              </div>

              {/* Discovered Offerings (Cards) */}
              <div className="p-6 rounded-lg border border-hairline bg-canvas shadow-level-2">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <ShoppingBag className="w-4 h-4 text-ink" />
                    <h3 className="label-mono uppercase tracking-wider text-ink font-semibold">
                      Discovered Product & Offering Cards ({offerings.length})
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleOpenOfferingModal(null)}
                    className="flex items-center gap-1 text-xs font-medium px-2.5 py-1.5 rounded-sm border border-hairline bg-canvas hover:bg-canvas-soft-2 text-ink transition cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Offering
                  </button>
                </div>

                {offerings.length > 0 ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-84 overflow-y-auto pr-1">
                    {offerings.map((item, idx) => (
                      <div 
                        key={idx} 
                        className="p-3.5 rounded-md border border-hairline bg-canvas hover:border-hairline-strong transition flex flex-col justify-between shadow-level-2"
                      >
                        <div>
                          {/* Image or Minimalist Icon */}
                          <div className="w-full h-28 rounded-sm overflow-hidden bg-canvas-soft-2 mb-2.5 flex items-center justify-center relative border border-hairline">
                            {item.image_url ? (
                              <img 
                                src={item.image_url} 
                                alt={item.name} 
                                className="w-full h-full object-cover"
                                onError={(e) => {
                                  (e.target as HTMLElement).style.display = "none";
                                }}
                              />
                            ) : (
                              <div className="flex flex-col items-center justify-center text-mute">
                                <Package className="w-6 h-6 mb-1 text-mute" />
                                <span className="label-mono text-[9px]">No Image</span>
                              </div>
                            )}
                            <span className="absolute top-2 right-2 label-mono text-[9px] px-1.5 py-0.5 rounded-sm bg-canvas/90 backdrop-blur-xs text-ink border border-hairline">
                              {item.type || "Product"}
                            </span>
                          </div>

                          <h4 className="text-sm font-semibold text-ink line-clamp-1 mb-1">
                            {item.name}
                          </h4>

                          {item.description && (
                            <p className="text-xs text-body line-clamp-2 mb-2 leading-relaxed">
                              {item.description}
                            </p>
                          )}
                        </div>

                        <div>
                          {item.attributes && Object.keys(item.attributes).length > 0 && (
                            <div className="flex flex-wrap gap-1 mb-2 pt-2 border-t border-hairline">
                              {Object.entries(item.attributes).slice(0, 3).map(([k, v], i) => (
                                <span key={i} className="label-mono text-[10px] px-1.5 py-0.5 rounded-sm bg-canvas-soft-2 text-ink border border-hairline">
                                  {k}: {String(v)}
                                </span>
                              ))}
                            </div>
                          )}

                          <div className="flex items-center justify-between pt-2 border-t border-hairline text-xs">
                            <button
                              type="button"
                              onClick={() => handleOpenOfferingModal(idx)}
                              className="text-xs font-medium text-ink hover:underline cursor-pointer"
                            >
                              Edit Card
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteOffering(idx)}
                              className="text-xs text-mute hover:text-error transition cursor-pointer"
                              title="Delete offering"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="p-6 rounded-sm border border-dashed border-hairline text-center text-xs text-mute">
                    No offering cards extracted yet. Click "Add Offering" to create one.
                  </div>
                )}
              </div>

              {/* Suggestion Chips */}
              <div className="p-6 rounded-lg border border-hairline bg-canvas shadow-level-2">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-ink" />
                    <h3 className="label-mono uppercase tracking-wider text-ink font-semibold">
                      One-Tap Suggestion Chips ({chips.length})
                    </h3>
                  </div>
                  <span className="label-mono text-mute">Visitor quick-inquiries</span>
                </div>

                {/* Pill Deck */}
                <div className="flex flex-wrap gap-2 mb-4">
                  {chips.map((chip, idx) => (
                    <div 
                      key={idx} 
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-pill border border-hairline bg-canvas hover:bg-canvas-soft-2 text-xs font-medium text-ink shadow-level-2 transition"
                    >
                      <span>{chip}</span>
                      <button 
                        type="button"
                        onClick={() => handleRemoveChip(idx)}
                        className="text-mute hover:text-error cursor-pointer transition"
                        title="Remove chip"
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>

                {/* Add Chip Field */}
                <div className="flex items-center gap-2 pt-2 border-t border-hairline">
                  <input
                    type="text"
                    value={newChipInput}
                    onChange={(e) => setNewChipInput(e.target.value)}
                    placeholder="Add a new chip (e.g. 'Get Quotation')..."
                    className="flex-1 h-9 px-3 rounded-sm border border-hairline bg-canvas text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink transition"
                    onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleAddChip(); } }}
                  />
                  <button
                    type="button"
                    onClick={handleAddChip}
                    disabled={!newChipInput.trim()}
                    className="h-9 px-3.5 rounded-sm bg-ink hover:bg-[#383838] text-white text-xs font-medium disabled:opacity-40 transition flex items-center gap-1 cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Chip
                  </button>
                </div>
              </div>

              {/* Policy Notes / Operational Warnings */}
              {potentialIssues.length > 0 && (
                <div className="p-4 rounded-md border border-hairline bg-canvas-soft-2 text-ink">
                  <div className="flex items-center gap-2 label-mono uppercase text-ink font-semibold mb-2">
                    <AlertTriangle className="w-4 h-4 text-mute" />
                    Operational Policy Notes
                  </div>
                  <ul className="space-y-1 text-xs text-body list-disc list-inside leading-relaxed">
                    {potentialIssues.map((issue, idx) => (
                      <li key={idx}>{issue}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Activate Button */}
              <div className="pt-2">
                <button
                  type="button"
                  onClick={handleActivate}
                  disabled={isActivating}
                  className="w-full h-12 px-6 rounded-pill bg-ink hover:bg-[#383838] text-white font-medium text-base transition flex items-center justify-center gap-2 disabled:opacity-50 cursor-pointer shadow-level-2"
                >
                  {isActivating ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Provisioning Agent & Catalog...
                    </>
                  ) : (
                    <>
                      <Check className="w-4 h-4" />
                      Looks Correct — Activate Agent
                    </>
                  )}
                </button>
                <p className="text-center label-mono text-mute mt-2">
                  Commits catalog items to database, configures semantic embeddings, and provisions live widget.
                </p>
              </div>

            </div>

            {/* Right Column (5 cols): Live Widget Simulator */}
            <div className="lg:col-span-5 flex flex-col items-center sticky top-24">
              <WidgetSimulator
                businessName={businessName}
                greeting={greeting}
                brandColor={brandColor}
                chips={chips}
                offerings={offerings}
                chatMessages={chatMessages}
                onSendMessage={handleSendSimulatorMessage}
                isSendingMessage={isChatSending}
                siteUrl={url}
              />
            </div>

          </div>
        )}

        {/* ============================================================== */}
        {/* PHASE 4: AGENT LIVE & DEPLOY (CDN EMBED) */}
        {/* ============================================================== */}
        {currentStep === 4 && (
          <div className="w-full max-w-xl py-12 flex flex-col items-center animate-in fade-in duration-200">
            <div className="w-12 h-12 rounded-full border border-hairline bg-canvas flex items-center justify-center mb-6 shadow-level-2">
              <Check className="w-5 h-5 text-ink stroke-[2.5]" />
            </div>

            <h1 className="text-display-md font-semibold text-ink text-center mb-2">
              Your AI Agent is Live.
            </h1>
            <p className="text-body text-sm text-center max-w-md mb-8 leading-relaxed">
              Configured with {businessName}'s actual business offerings, genuine media assets, and interactive customer inquiries.
            </p>

            {/* Embed Snippet Card */}
            <div className="w-full p-6 rounded-lg border border-hairline bg-canvas shadow-level-2 mb-6">
              <div className="flex items-center justify-between mb-2">
                <span className="label-mono uppercase tracking-wider text-ink font-semibold">
                  Embed on Your Website
                </span>
                <span className="label-mono text-mute bg-canvas-soft-2 border border-hairline px-2 py-0.5 rounded-sm">
                  Web Component
                </span>
              </div>
              <p className="text-xs text-body mb-3">
                Paste this script tag before the closing <code>&lt;/body&gt;</code> tag of your website:
              </p>

              <div className="relative">
                <pre className="font-mono text-xs text-ink bg-canvas-soft-2 p-4 rounded-sm border border-hairline overflow-x-auto leading-relaxed">
{`<script
  src="${typeof window !== "undefined" ? window.location.origin : ""}/widget.js"
  data-tenant="${apiKey || "your_api_key"}"
  data-api="http://localhost:8000"
  async
></script>`}
                </pre>
                <button
                  type="button"
                  onClick={() => {
                    const snippet = `<script src="${typeof window !== "undefined" ? window.location.origin : ""}/widget.js" data-tenant="${apiKey || "your_api_key"}" data-api="http://localhost:8000" async></script>`;
                    navigator.clipboard.writeText(snippet);
                    setCopiedSnippet(true);
                    setTimeout(() => setCopiedSnippet(false), 2000);
                  }}
                  className="absolute top-2.5 right-2.5 px-2.5 py-1.5 rounded-sm bg-canvas hover:bg-canvas-soft-2 text-xs font-medium text-ink border border-hairline transition flex items-center gap-1 shadow-level-2 cursor-pointer"
                >
                  {copiedSnippet ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                  {copiedSnippet ? "Copied" : "Copy"}
                </button>
              </div>
            </div>

            {/* Next Steps Buttons */}
            <div className="w-full flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={() => router.push("/dashboard/playground")}
                className="flex-1 h-12 px-6 rounded-pill bg-ink hover:bg-[#383838] text-white font-medium text-sm transition flex items-center justify-center gap-2 cursor-pointer shadow-level-2"
              >
                <MessageSquare className="w-4 h-4" />
                Test in Live Playground
              </button>
              <button
                type="button"
                onClick={() => router.push("/dashboard/home")}
                className="flex-1 h-12 px-6 rounded-pill border border-hairline bg-canvas hover:bg-canvas-soft-2 text-ink font-medium text-sm transition flex items-center justify-center gap-2 cursor-pointer shadow-level-2"
              >
                Go to Dashboard
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>

          </div>
        )}

      </main>

      {/* ============================================================== */}
      {/* MODALS */}
      {/* ============================================================== */}
      {isEditModalOpen && (
        <EditBusinessModal
          initialName={businessName}
          initialType={businessType}
          initialDescription={businessDescription}
          initialGreeting={greeting}
          initialColor={brandColor}
          onClose={() => setIsEditModalOpen(false)}
          onSave={(data) => {
            setBusinessName(data.name);
            setBusinessType(data.type);
            setBusinessDescription(data.description);
            setGreeting(data.greeting);
            setBrandColor(data.color);
            setIsEditModalOpen(false);
          }}
        />
      )}

      {isOfferingModalOpen && (
        <OfferingModal
          initialItem={selectedOffering}
          onClose={() => setIsOfferingModalOpen(false)}
          onSave={handleSaveOffering}
        />
      )}

    </div>
  );
}
