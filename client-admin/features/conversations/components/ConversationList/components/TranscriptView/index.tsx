"use client";

import { ArrowLeft, User, Bot, Sparkles, MessageSquare, Loader2 } from "lucide-react";
import { Conversation, Message } from "../../hooks/useConversationList";

interface TranscriptViewProps {
  selectedConv: Conversation | null;
  messages: Message[];
  isLoadingMessages: boolean;
  onBack: () => void;
  onTeachAgent: (msg: Message) => void;
}

export function TranscriptView({
  selectedConv,
  messages,
  isLoadingMessages,
  onBack,
  onTeachAgent,
}: TranscriptViewProps) {
  if (!selectedConv) {
    return (
      <div className="hidden md:flex flex-1 flex-col items-center justify-center p-8 text-center bg-canvas-soft">
        <div className="rounded-full bg-canvas p-4 shadow-level-2 mb-3">
          <MessageSquare className="h-8 w-8 text-mute" />
        </div>
        <h3 className="text-base font-bold text-ink">Select a Conversation</h3>
        <p className="mt-1 text-xs text-body max-w-sm">
          Click any visitor session on the left to review the full live conversation transcript.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col bg-canvas-soft">
      {/* Top Bar */}
      <div className="p-3.5 md:p-4 bg-canvas border-b border-hairline flex items-center justify-between shrink-0 shadow-level-1">
        <div className="flex items-center gap-2.5">
          <button
            onClick={onBack}
            className="md:hidden p-1.5 rounded-sm hover:bg-canvas-soft text-body hover:text-ink cursor-pointer"
            title="Back to Inquiries"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>

          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-ink">
                {selectedConv.visitor ? `Visitor ${selectedConv.visitor}` : `Visitor Session #${selectedConv.id.slice(0, 8)}`}
              </h2>
              <span className="flex h-2 w-2 rounded-full bg-success" />
            </div>
            <p className="text-[10px] text-mute mt-0.5">
              Channel: {selectedConv.channel || "Web Widget"} • Locale: {selectedConv.locale || "en-US"}
            </p>
          </div>
        </div>

        <span className="rounded-full bg-canvas-soft px-2.5 py-1 text-xs font-semibold text-ink shadow-level-1">
          {messages.length} Messages
        </span>
      </div>

      {/* Messages Feed */}
      <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-4">
        {isLoadingMessages ? (
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-mute" />
          </div>
        ) : messages.length === 0 ? (
          <div className="p-8 text-center text-mute text-xs">
            No messages loaded for this conversation.
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
            >
              <div className="flex items-center gap-1.5 mb-1 text-[10px] text-mute">
                {msg.role === "user" ? (
                  <>
                    <span>Visitor</span>
                    <User className="h-3 w-3" />
                  </>
                ) : (
                  <>
                    <Bot className="h-3 w-3 text-primary" />
                    <span className="font-semibold text-ink">Vovrik Assistant</span>
                  </>
                )}
                <span>•</span>
                <span>{new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>
              </div>

              <div className="relative group max-w-[85%] md:max-w-[75%]">
                <div
                  className={`rounded-md p-3.5 text-xs leading-relaxed ${
                    msg.role === "user"
                      ? "bg-primary text-on-primary shadow-level-2 font-medium"
                      : "bg-canvas text-ink shadow-level-2"
                  }`}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>

                {msg.role === "assistant" && (
                  <button
                    onClick={() => onTeachAgent(msg)}
                    className="absolute -right-8 top-1/2 -translate-y-1/2 p-1.5 rounded-full bg-canvas shadow-level-2 opacity-0 group-hover:opacity-100 transition-opacity hover:text-primary text-mute cursor-pointer"
                    title="Improve this answer in knowledge base"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default TranscriptView;
