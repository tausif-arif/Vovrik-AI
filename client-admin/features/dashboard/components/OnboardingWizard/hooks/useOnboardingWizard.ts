"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { fetchApi } from "../../../../../lib/api";
import { toast } from "../../../../../shared/components/Toast";
import type { ActionItem, CrawledPage, CrawlResponse, OfferingItem } from "../types";
import { useExistingSetup } from "./useExistingSetup";

export function useOnboardingWizard() {
  const router = useRouter();

  const [currentStep, setCurrentStep] = useState<1 | 2 | 3 | 4>(1);
  const [inputMethod, setInputMethod] = useState<"url" | "upload">("url");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isDraggingFile, setIsDraggingFile] = useState(false);
  const [isCrawling, setIsCrawling] = useState(false);
  const [isActivating, setIsActivating] = useState(false);

  const [businessName, setBusinessName] = useState("");
  const [businessDescription, setBusinessDescription] = useState("");
  const [businessType, setBusinessType] = useState("General Business");
  const [greeting, setGreeting] = useState("Hello! How can I help you today?");
  const [brandColor, setBrandColor] = useState("#2563EB");
  const [chips, setChips] = useState<string[]>(["Request Quote", "View Products"]);
  const [offerings, setOfferings] = useState<OfferingItem[]>([]);
  const [customerTasks, setCustomerTasks] = useState<any[]>([]);
  const [requiredInformation, setRequiredInformation] = useState<Record<string, any>>({});
  const [actions, setActions] = useState<ActionItem[]>([]);
  const [potentialIssues, setPotentialIssues] = useState<string[]>([]);
  const [crawledPages, setCrawledPages] = useState<CrawledPage[]>([]);
  const [extractedKnowledge, setExtractedKnowledge] = useState("");

  const [newChipInput, setNewChipInput] = useState("");
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isOfferingModalOpen, setIsOfferingModalOpen] = useState(false);
  const [editingOfferingIdx, setEditingOfferingIdx] = useState<number | null>(null);
  const [selectedOffering, setSelectedOffering] = useState<OfferingItem | null>(null);

  const [chatMessages, setChatMessages] = useState<Array<{ role: "assistant" | "user"; text: string }>>([]);
  const [isChatSending, setIsChatSending] = useState(false);

  const [apiKey, setApiKey] = useState("");
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  const { isLoadingExisting, hasPreviousSetup, lockedDomain, previousSummary } = useExistingSetup({
    setUrl,
    setBusinessName,
    setBusinessDescription,
    setBusinessType,
    setGreeting,
    setBrandColor,
    setChips,
    setOfferings,
    setCustomerTasks,
    setRequiredInformation,
    setActions,
    setExtractedKnowledge,
    setCrawledPages,
    onExistingLoaded: () => setCurrentStep(3),
  });

  useEffect(() => {
    if (greeting) {
      setChatMessages([{ role: "assistant", text: greeting }]);
    }
  }, [greeting]);

  const handleAnalyze = async () => {
    if (inputMethod === "url" && !url.trim()) return;
    if (inputMethod === "upload" && !file) return;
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
        const fallbackName = url
          ? url.replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0]
          : file
          ? file.name.replace(/\.[^/.]+$/, "")
          : "";
        setBusinessName(data.business_name || fallbackName);
        setBusinessDescription(data.business_description || "");
        setBusinessType(data.business_type || "Business");
        if (data.brand_color) setBrandColor(data.brand_color);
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
      toast.error(
        "Analysis failed",
        err.message || "Unable to extract content from the provided source. Please verify the URL or try uploading a document."
      );
      setCurrentStep(1);
    } finally {
      setIsCrawling(false);
    }
  };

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

  const handleOpenOfferingModal = (idx: number | null) => {
    setEditingOfferingIdx(idx);
    setSelectedOffering(idx !== null && offerings[idx] ? offerings[idx] : null);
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
        brand_color: brandColor || "#2563EB",
        chips: chips || [],
        offerings: offerings || [],
        customer_tasks: customerTasks || [],
        required_information: requiredInformation || {},
        actions: actions || [],
        knowledge_text: knowledgeText,
        source_url: url.trim().startsWith("http") ? url.trim() : undefined,
        source_ref: url.trim().startsWith("http") ? url.trim() : (file ? file.name : undefined),
      };

      const res = await fetchApi("/admin/onboarding/activate", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (res?.api_key) setApiKey(res.api_key);
      toast.success("Agent activated successfully!", "Your smart agent and catalog are ready.");
      setCurrentStep(4);
    } catch (err: any) {
      toast.error("Activation error", err.message || "Failed to activate agent.");
    } finally {
      setIsActivating(false);
    }
  };

  const handleSendSimulatorMessage = (textToSend: string) => {
    if (!textToSend.trim()) return;
    const updated = [...chatMessages, { role: "user" as const, text: textToSend }];
    setChatMessages(updated);
    setIsChatSending(true);

    setTimeout(() => {
      let reply = "I would be happy to help with that. ";
      const matching = offerings.find(
        (o) =>
          textToSend.toLowerCase().includes(o.name.toLowerCase()) ||
          o.name.toLowerCase().includes(textToSend.toLowerCase())
      );

      if (matching) {
        reply = `We provide ${matching.name}. ${matching.description || ""}. Would you like details or further assistance?`;
      } else if (textToSend.toLowerCase().includes("quote") || textToSend.toLowerCase().includes("price")) {
        reply = "We can share exact pricing for your requirements or connect you with our team.";
      } else {
        reply += `Regarding ${businessName || "our service"}, what specific details are you looking for?`;
      }

      setChatMessages([...updated, { role: "assistant", text: reply }]);
      setIsChatSending(false);
    }, 500);
  };

  const handleFileDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDraggingFile) setIsDraggingFile(true);
  };

  const handleFileDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.currentTarget.contains(e.relatedTarget as Node | null)) return;
    setIsDraggingFile(false);
  };

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDraggingFile(false);
    const dropped = e.dataTransfer?.files?.[0];
    if (dropped) {
      setFile(dropped);
    }
  };

  const handleCopySnippet = (snippet: string) => {
    navigator.clipboard.writeText(snippet);
    setCopiedSnippet(true);
    setTimeout(() => setCopiedSnippet(false), 2000);
  };

  return {
    navigate: router.push,
    currentStep,
    setCurrentStep,
    inputMethod,
    setInputMethod,
    url,
    setUrl,
    file,
    setFile,
    isDraggingFile,
    handleFileDragOver,
    handleFileDragLeave,
    handleFileDrop,
    isCrawling,
    isActivating,
    businessName,
    setBusinessName,
    businessDescription,
    setBusinessDescription,
    businessType,
    setBusinessType,
    greeting,
    setGreeting,
    brandColor,
    setBrandColor,
    chips,
    newChipInput,
    setNewChipInput,
    offerings,
    customerTasks,
    crawledPages,
    potentialIssues,
    isEditModalOpen,
    setIsEditModalOpen,
    isOfferingModalOpen,
    setIsOfferingModalOpen,
    selectedOffering,
    chatMessages,
    isChatSending,
    apiKey,
    copiedSnippet,
    isLoadingExisting,
    hasPreviousSetup,
    lockedDomain,
    previousSummary,
    handleAnalyze,
    handleAddChip,
    handleRemoveChip,
    handleOpenOfferingModal,
    handleSaveOffering,
    handleDeleteOffering,
    handleActivate,
    handleSendSimulatorMessage,
    handleCopySnippet,
  };
}
