"use client";

import { useState } from "react";
import { 
  Send, 
  Loader2, 
  Package, 
  X, 
  MessageCircle, 
  Phone, 
  ExternalLink,
  Search,
  ChevronRight,
  Maximize2,
  Minimize2
} from "lucide-react";
import { OfferingItem } from "./types";

interface WidgetSimulatorProps {
  businessName: string;
  greeting: string;
  brandColor: string;
  chips: string[];
  offerings: OfferingItem[];
  chatMessages: Array<{ role: "assistant" | "user"; text: string }>;
  onSendMessage: (text: string) => void;
  isSendingMessage: boolean;
  siteUrl?: string;
}

export function WidgetSimulator({
  businessName,
  greeting,
  brandColor,
  chips,
  offerings,
  chatMessages,
  onSendMessage,
  isSendingMessage,
  siteUrl,
}: WidgetSimulatorProps) {
  // Tabs inside the widget: 'home' | 'chat'
  const [activeWidgetTab, setActiveWidgetTab] = useState<"home" | "chat">("home");
  
  // Widget Open / Closed state (just like on a real website)
  const [isWidgetOpen, setIsWidgetOpen] = useState(true);

  // View mode: 'standalone' (focused widget panel) | 'website' (floating on site)
  const [viewMode, setViewMode] = useState<"website" | "standalone">("standalone");

  // Chat input state
  const [inputText, setInputText] = useState("");

  const effectiveColor = brandColor && brandColor !== "#2563EB" ? brandColor : "#171717";
  const displayDomain = siteUrl 
    ? siteUrl.replace(/^https?:\/\//, "").replace(/\/$/, "") 
    : (businessName ? `${businessName.toLowerCase().replace(/[^a-z0-9]/g, "")}.com` : "yourwebsite.com");

  const avatarInitials = businessName 
    ? businessName.trim().slice(0, 2).toUpperCase() 
    : "AI";

  const handleSend = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inputText.trim()) return;
    onSendMessage(inputText.trim());
    setInputText("");
  };

  const handleChipClick = (chip: string) => {
    setActiveWidgetTab("chat");
    setIsWidgetOpen(true);
    onSendMessage(chip);
  };

  const handleOfferingClick = (item: OfferingItem) => {
    setActiveWidgetTab("chat");
    setIsWidgetOpen(true);
    onSendMessage(`Tell me more about ${item.name}`);
  };

  return (
    <div className="w-full flex flex-col items-center">
      
      {/* Top Controls: Mode Switcher & Title */}
      <div className="w-full flex items-center justify-between mb-3 px-1">
        <div className="flex items-center gap-2">
          <span className="label-mono uppercase tracking-wider text-mute">
            Live Preview
          </span>
          <span className="label-mono text-ink bg-canvas-soft-2 border border-hairline px-2 py-0.5 rounded-sm">
            Exact Client UI
          </span>
        </div>

        {/* View Mode Toggle: Website Frame vs Standalone Widget */}
        <div className="flex items-center bg-canvas border border-hairline rounded-sm p-0.5 shadow-level-2">
          <button
            type="button"
            onClick={() => setViewMode("website")}
            className={`px-2.5 py-1 text-xs rounded-sm font-medium transition cursor-pointer ${
              viewMode === "website" ? "bg-ink text-white" : "text-body hover:text-ink"
            }`}
          >
            On Website
          </button>
          <button
            type="button"
            onClick={() => setViewMode("standalone")}
            className={`px-2.5 py-1 text-xs rounded-sm font-medium transition cursor-pointer ${
              viewMode === "standalone" ? "bg-ink text-white" : "text-body hover:text-ink"
            }`}
          >
            Widget Only
          </button>
        </div>
      </div>

      {/* ──────────────────────────────────────────────────────────── */}
      {/* VIEWPORT CONTAINER */}
      {/* ──────────────────────────────────────────────────────────── */}
      {viewMode === "website" ? (
        
        /* 1. SIMULATED WEBSITE WITH FLOATING WIDGET */
        <div className="w-full rounded-xl border border-hairline bg-canvas shadow-level-4 overflow-hidden flex flex-col relative h-[640px]">
          
          {/* Simulated Browser URL Chrome */}
          <div className="h-10 border-b border-hairline bg-canvas-soft flex items-center px-3.5 gap-2 select-none shrink-0 z-20">
            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-[#ff5f56]" />
              <span className="w-2.5 h-2.5 rounded-full bg-[#ffbd2e]" />
              <span className="w-2.5 h-2.5 rounded-full bg-[#27c93f]" />
            </div>
            
            <div className="flex-1 max-w-xs mx-auto flex items-center justify-center gap-1.5 h-6 rounded-sm bg-canvas border border-hairline px-2.5 text-[11px] font-mono text-body truncate">
              <span className="text-emerald-600 text-[10px]">🔒</span>
              <span className="truncate">https://{displayDomain}</span>
            </div>

            <span className="label-mono text-[10px] text-mute hidden sm:inline">
              100% Scale
            </span>
          </div>

          {/* Real Website Content Canvas or Clean Background */}
          <div className="flex-1 bg-canvas-soft-2 overflow-hidden relative">
            {siteUrl && (siteUrl.startsWith("http://") || siteUrl.startsWith("https://")) ? (
              <iframe
                src={siteUrl}
                title="Website Live View"
                className="w-full h-full border-0"
                sandbox="allow-scripts allow-same-origin allow-forms"
              />
            ) : (
              <div className="w-full h-full flex flex-col items-center justify-center p-8 text-center">
                <div className="w-10 h-10 rounded-sm bg-canvas border border-hairline flex items-center justify-center mb-3 shadow-level-2">
                  <ExternalLink className="w-4 h-4 text-mute" />
                </div>
                <span className="label-mono uppercase tracking-wider text-xs text-ink mb-1">
                  Live Integration Preview
                </span>
                <span className="text-xs text-body max-w-xs">
                  Your widget floats seamlessly over your site content and pages.
                </span>
              </div>
            )}

            {/* ──────────────────────────────────────────────────────────── */}
            {/* FLOATING EXACT WIDGET ON WEBSITE */}
            {/* ──────────────────────────────────────────────────────────── */}
            <div className="absolute bottom-4 right-4 z-30 flex flex-col items-end pointer-events-auto">
              
              {/* Widget Panel (When Open) */}
              {isWidgetOpen && (
                <div className="w-[340px] sm:w-[360px] h-[520px] rounded-xl border border-hairline bg-canvas shadow-level-5 overflow-hidden flex flex-col mb-3 animate-in fade-in zoom-in-95 duration-150">
                  <WidgetInnerContent
                    businessName={businessName}
                    greeting={greeting}
                    effectiveColor={effectiveColor}
                    avatarInitials={avatarInitials}
                    chips={chips}
                    offerings={offerings}
                    activeWidgetTab={activeWidgetTab}
                    setActiveWidgetTab={setActiveWidgetTab}
                    onClose={() => setIsWidgetOpen(false)}
                    onChipClick={handleChipClick}
                    onOfferingClick={handleOfferingClick}
                    chatMessages={chatMessages}
                    inputText={inputText}
                    setInputText={setInputText}
                    handleSend={handleSend}
                    isSendingMessage={isSendingMessage}
                  />
                </div>
              )}

              {/* Floating Launcher Button */}
              <button
                type="button"
                onClick={() => setIsWidgetOpen(!isWidgetOpen)}
                className="w-14 h-14 rounded-full flex items-center justify-center text-white shadow-level-4 transition-transform hover:scale-105 active:scale-95 cursor-pointer relative"
                style={{ backgroundColor: effectiveColor }}
                aria-label={isWidgetOpen ? "Close chat widget" : "Open chat widget"}
              >
                {isWidgetOpen ? (
                  <X className="w-6 h-6 stroke-[2.5]" />
                ) : (
                  <>
                    <svg viewBox="0 0 24 24" width="26" height="26" fill="currentColor">
                      <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z" />
                    </svg>
                    {/* Unread Indicator Pulse */}
                    <span className="absolute -top-1 -right-1 w-3.5 h-3.5 bg-emerald-500 border-2 border-white rounded-full animate-pulse" />
                  </>
                )}
              </button>

            </div>

          </div>
        </div>

      ) : (

        /* 2. STANDALONE WIDGET PREVIEW (FOCUSED EXACT UI) */
        <div className="w-full max-w-[360px] h-[580px] rounded-xl border border-hairline bg-canvas shadow-level-4 overflow-hidden flex flex-col relative animate-in fade-in duration-150">
          <WidgetInnerContent
            businessName={businessName}
            greeting={greeting}
            effectiveColor={effectiveColor}
            avatarInitials={avatarInitials}
            chips={chips}
            offerings={offerings}
            activeWidgetTab={activeWidgetTab}
            setActiveWidgetTab={setActiveWidgetTab}
            onClose={() => {}}
            onChipClick={handleChipClick}
            onOfferingClick={handleOfferingClick}
            chatMessages={chatMessages}
            inputText={inputText}
            setInputText={setInputText}
            handleSend={handleSend}
            isSendingMessage={isSendingMessage}
          />
        </div>

      )}

    </div>
  );
}

{/* ──────────────────────────────────────────────────────────────────────── */}
{/* INTERNAL EXACT WIDGET CONTENT (MATCHES packages/widget/src/widget.ts) */}
{/* ──────────────────────────────────────────────────────────────────────── */}
interface WidgetInnerContentProps {
  businessName: string;
  greeting: string;
  effectiveColor: string;
  avatarInitials: string;
  chips: string[];
  offerings: OfferingItem[];
  activeWidgetTab: "home" | "chat";
  setActiveWidgetTab: (tab: "home" | "chat") => void;
  onClose: () => void;
  onChipClick: (chip: string) => void;
  onOfferingClick: (item: OfferingItem) => void;
  chatMessages: Array<{ role: "assistant" | "user"; text: string }>;
  inputText: string;
  setInputText: (text: string) => void;
  handleSend: (e?: React.FormEvent) => void;
  isSendingMessage: boolean;
}

function WidgetInnerContent({
  businessName,
  greeting,
  effectiveColor,
  avatarInitials,
  chips,
  offerings,
  activeWidgetTab,
  setActiveWidgetTab,
  onClose,
  onChipClick,
  onOfferingClick,
  chatMessages,
  inputText,
  setInputText,
  handleSend,
  isSendingMessage,
}: WidgetInnerContentProps) {
  return (
    <div className="w-full h-full flex flex-col bg-[#fafafa]">
      
      {/* ──────────────────────────────────────────────────────────── */}
      {/* 1. HEADER (Exact .header from packages/widget) */}
      {/* ──────────────────────────────────────────────────────────── */}
      <div 
        className="p-4 flex items-center justify-between text-white shrink-0 relative z-10 transition-colors shadow-xs"
        style={{ backgroundColor: effectiveColor }}
      >
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-full bg-white/20 backdrop-blur-xs flex items-center justify-center font-semibold text-xs text-white">
            {avatarInitials}
          </div>
          <div>
            <div className="font-semibold text-sm leading-tight text-white line-clamp-1">
              {businessName || "Support"}
            </div>
            <div className="text-[11px] text-white/85 flex items-center gap-1.5 mt-0.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              AI Assistant
            </div>
          </div>
        </div>

        <button 
          type="button"
          onClick={onClose}
          className="w-7 h-7 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-white transition cursor-pointer"
          aria-label="Close widget"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* ──────────────────────────────────────────────────────────── */}
      {/* 2. TAB 1: HOME VIEW (Exact .home-view & .blocks-container) */}
      {/* ──────────────────────────────────────────────────────────── */}
      {activeWidgetTab === "home" && (
        <div className="flex-1 overflow-y-auto relative bg-[#fafafa]">
          
          {/* Top Ambient Primary Fade Gradient (.home-gradient) */}
          <div 
            className="absolute top-0 left-0 right-0 h-28 pointer-events-none opacity-15"
            style={{
              background: `linear-gradient(180deg, ${effectiveColor} 0%, transparent 100%)`
            }}
          />

          <div className="p-4 space-y-3 relative z-10">
            
            {/* Block 1: Hero Block (.block-hero) */}
            <div className="flex items-center gap-3.5 py-1">
              <div 
                className="w-11 h-11 rounded-full flex items-center justify-center text-white font-bold text-base shadow-xs shrink-0"
                style={{ backgroundColor: effectiveColor }}
              >
                {avatarInitials}
              </div>
              <div className="flex-1 min-w-0">
                <h3 className="font-semibold text-sm text-[#171717] leading-snug">
                  {greeting || "Hi there!"}
                </h3>
                <p className="text-xs text-[#6b7280] leading-snug mt-0.5 line-clamp-2">
                  Ask questions, check specs, or connect with our team.
                </p>
              </div>
            </div>

            {/* Block 2: Ask Anything Input (.ask-anything-block) */}
            <div 
              onClick={() => setActiveWidgetTab("chat")}
              className="bg-white border border-[#e5e7eb] rounded-[10px] p-3 flex items-center justify-between text-xs text-[#6b7280] cursor-pointer hover:border-[#171717] transition shadow-xs"
            >
              <div className="flex items-center gap-2 truncate">
                <Search className="w-3.5 h-3.5 text-[#9ca3af] shrink-0" />
                <span className="truncate">Ask anything about {businessName}...</span>
              </div>
              <ChevronRight className="w-4 h-4 text-[#9ca3af] shrink-0 ml-2" />
            </div>

            {/* Block 3: Quick Inquiries (.quick-actions-grid) */}
            {chips && chips.length > 0 && (
              <div className="bg-white border border-[#e5e7eb] rounded-xl p-3.5 shadow-xs">
                <div className="text-[11px] font-semibold text-[#171717] uppercase tracking-wider mb-2.5">
                  Quick Inquiries
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {chips.map((chip, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => onChipClick(chip)}
                      className="text-xs px-3 py-1.5 rounded-full bg-[#f9fafb] hover:bg-[#171717] hover:text-white text-[#171717] border border-[#e5e7eb] transition text-left font-medium cursor-pointer"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Block 4: Featured Products (.featured-cards) */}
            {offerings && offerings.length > 0 && (
              <div className="bg-white border border-[#e5e7eb] rounded-xl p-3.5 shadow-xs">
                <div className="flex items-center justify-between mb-2.5">
                  <span className="text-[11px] font-semibold text-[#171717] uppercase tracking-wider">
                    Featured Offerings
                  </span>
                  <span className="text-[10px] text-[#6b7280]">
                    {offerings.length} available
                  </span>
                </div>

                <div className="flex gap-2.5 overflow-x-auto pb-1 scrollbar-none">
                  {offerings.slice(0, 6).map((item, idx) => (
                    <div
                      key={idx}
                      onClick={() => onOfferingClick(item)}
                      className="shrink-0 w-36 rounded-[10px] border border-[#e5e7eb] bg-white hover:border-[#171717] cursor-pointer transition flex flex-col overflow-hidden shadow-2xs group"
                    >
                      {/* Product Scraped Image */}
                      <div className="w-full h-20 bg-[#f3f4f6] flex items-center justify-center overflow-hidden border-b border-[#e5e7eb]">
                        {item.image_url ? (
                          <img 
                            src={item.image_url} 
                            alt={item.name} 
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                            onError={(e) => {
                              (e.target as HTMLElement).style.display = "none";
                            }}
                          />
                        ) : (
                          <div className="flex flex-col items-center justify-center text-[#9ca3af]">
                            <Package className="w-5 h-5 mb-0.5" />
                            <span className="text-[9px] uppercase font-mono">No Image</span>
                          </div>
                        )}
                      </div>

                      <div className="p-2.5 flex-1 flex flex-col justify-between">
                        <div>
                          <div className="text-xs font-semibold text-[#171717] line-clamp-1 mb-0.5">
                            {item.name}
                          </div>
                          <div className="text-[10px] text-[#6b7280] line-clamp-2 leading-tight">
                            {item.description || "Inquire for specifications"}
                          </div>
                        </div>
                        <div className="text-[10px] text-[#171717] font-medium mt-2 pt-1 border-t border-[#f3f4f6] flex items-center justify-between">
                          <span>Inquire</span>
                          <span>→</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Block 5: Contact Actions (.contact-actions-list) */}
            <div className="bg-white border border-[#e5e7eb] rounded-xl p-3.5 shadow-xs space-y-2">
              <button 
                type="button"
                onClick={() => {
                  setActiveWidgetTab("chat");
                  onChipClick("I want to speak with sales on WhatsApp.");
                }}
                className="w-full py-2.5 px-3 rounded-[10px] border border-[#e5e7eb] hover:bg-[#f9fafb] text-xs font-medium text-[#171717] flex items-center justify-center gap-2 transition cursor-pointer"
              >
                <MessageCircle className="w-4 h-4 text-emerald-600" />
                <span>Chat on WhatsApp</span>
              </button>
              <button 
                type="button"
                onClick={() => {
                  setActiveWidgetTab("chat");
                  onChipClick("Can I request a phone call back?");
                }}
                className="w-full py-2.5 px-3 rounded-[10px] border border-[#e5e7eb] hover:bg-[#f9fafb] text-xs font-medium text-[#171717] flex items-center justify-center gap-2 transition cursor-pointer"
              >
                <Phone className="w-3.5 h-3.5 text-[#171717]" />
                <span>Call Sales Team</span>
              </button>
            </div>

          </div>
        </div>
      )}

      {/* ──────────────────────────────────────────────────────────── */}
      {/* 3. TAB 2: CHAT VIEW (Exact .chat-view from packages/widget) */}
      {/* ──────────────────────────────────────────────────────────── */}
      {activeWidgetTab === "chat" && (
        <div className="flex-1 flex flex-col justify-between overflow-hidden bg-[#fafafa]">
          
          {/* Messages Stream (.messages) */}
          <div className="flex-1 p-4 overflow-y-auto space-y-3">
            {chatMessages.map((msg, i) => (
              <div 
                key={i} 
                className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
              >
                <div 
                  className={`max-w-[85%] p-3 text-xs leading-relaxed ${
                    msg.role === "user" 
                      ? "rounded-2xl rounded-br-xs text-white" 
                      : "rounded-2xl rounded-bl-xs bg-white text-[#171717] border border-[#e5e7eb] shadow-2xs"
                  }`}
                  style={msg.role === "user" ? { backgroundColor: effectiveColor } : {}}
                >
                  {msg.text}
                </div>
              </div>
            ))}

            {isSendingMessage && (
              <div className="flex items-start">
                <div className="p-2.5 rounded-2xl rounded-bl-xs bg-white border border-[#e5e7eb] text-xs text-[#6b7280] flex items-center gap-2 shadow-2xs">
                  <Loader2 className="w-3 h-3 animate-spin text-[#171717]" />
                  <span>Assistant is thinking...</span>
                </div>
              </div>
            )}
          </div>

          {/* Chat Quick Chips Row */}
          {chips && chips.length > 0 && (
            <div className="px-3 py-1.5 flex gap-1.5 overflow-x-auto border-t border-[#e5e7eb] bg-white scrollbar-none">
              {chips.slice(0, 4).map((chip, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onChipClick(chip)}
                  className="whitespace-nowrap px-2.5 py-1 rounded-full bg-[#f3f4f6] hover:bg-[#e5e7eb] text-xs font-medium text-[#171717] transition cursor-pointer"
                >
                  {chip}
                </button>
              ))}
            </div>
          )}

          {/* Form Input Area (.input-area) */}
          <form 
            onSubmit={handleSend}
            className="p-3 border-t border-[#e5e7eb] bg-white flex items-center gap-2"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Type a message..."
              className="flex-1 bg-white border border-[#e5e7eb] rounded-full px-3.5 py-2 text-xs text-[#171717] placeholder-[#9ca3af] focus:outline-none focus:border-[#171717] transition"
            />
            <button
              type="submit"
              disabled={!inputText.trim() || isSendingMessage}
              className="w-8 h-8 rounded-full flex items-center justify-center text-white transition disabled:opacity-40 cursor-pointer shrink-0"
              style={{ backgroundColor: effectiveColor }}
              aria-label="Send message"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>

        </div>
      )}

      {/* ──────────────────────────────────────────────────────────── */}
      {/* 4. TAB BAR (Exact .tab-bar from packages/widget) */}
      {/* ──────────────────────────────────────────────────────────── */}
      <div className="h-12 border-t border-[#e5e7eb] bg-white flex items-center justify-around shrink-0">
        <button
          type="button"
          onClick={() => setActiveWidgetTab("home")}
          className={`flex-1 h-full border-t-2 font-medium text-xs transition flex items-center justify-center gap-1.5 cursor-pointer ${
            activeWidgetTab === "home" 
              ? "border-current text-[#171717]" 
              : "border-transparent text-[#6b7280] hover:text-[#171717]"
          }`}
          style={activeWidgetTab === "home" ? { borderTopColor: effectiveColor, color: effectiveColor } : {}}
        >
          <span>Home</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveWidgetTab("chat")}
          className={`flex-1 h-full border-t-2 font-medium text-xs transition flex items-center justify-center gap-1.5 relative cursor-pointer ${
            activeWidgetTab === "chat" 
              ? "border-current text-[#171717]" 
              : "border-transparent text-[#6b7280] hover:text-[#171717]"
          }`}
          style={activeWidgetTab === "chat" ? { borderTopColor: effectiveColor, color: effectiveColor } : {}}
        >
          <span>Chat</span>
          {/* Unread badge */}
          {activeWidgetTab !== "chat" && (
            <span className="w-2 h-2 rounded-full bg-rose-500" />
          )}
        </button>
      </div>

    </div>
  );
}
