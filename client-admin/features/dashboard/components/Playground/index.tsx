"use client";

import { useState } from "react";
import { X, Send, Loader2 } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface PlaygroundProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function Playground({ isOpen, onClose }: PlaygroundProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMessage: Message = { role: "user", content: input };
    setMessages([...messages, userMessage]);
    setInput("");
    setIsLoading(true);

    // TODO: Replace with actual API call
    setTimeout(() => {
      const assistantMessage: Message = {
        role: "assistant",
        content: "This is a test response from the playground.",
      };
      setMessages((prev) => [...prev, assistantMessage]);
      setIsLoading(false);
    }, 1000);
  };

  const suggestedQuestions = [
    "What services do you offer?",
    "How can I contact you?",
    "What are your hours?",
    "Tell me about your pricing",
    "Do you have a catalog?",
  ];

  return (
    <Dialog.Root open={isOpen} onOpenChange={onClose}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-ink/20 backdrop-blur-sm" />
        <Dialog.Content className="fixed right-0 top-0 h-full w-[480px] bg-canvas shadow-2xl">
          <div className="flex h-full flex-col">
            {/* Header */}
            <div className="flex items-center justify-between border-b border-hairline p-lg">
              <div>
                <Dialog.Title className="text-lg font-semibold text-ink">
                  Playground
                </Dialog.Title>
                <Dialog.Description className="mt-xs text-sm text-body">
                  Test your agent with sample questions
                </Dialog.Description>
              </div>
              <Dialog.Close asChild>
                <button className="rounded-sm p-xs text-mute hover:bg-canvas-soft hover:text-ink">
                  <X className="h-5 w-5" />
                </button>
              </Dialog.Close>
            </div>

            {/* Suggested Questions */}
            {messages.length === 0 && (
              <div className="border-b border-hairline bg-canvas-soft p-md">
                <p className="text-xs font-medium text-mute">TRY ASKING:</p>
                <div className="mt-sm flex flex-wrap gap-xs">
                  {suggestedQuestions.map((q, idx) => (
                    <button
                      key={idx}
                      onClick={() => setInput(q)}
                      className="rounded-pill border border-hairline bg-canvas px-sm py-xxs text-xs text-body hover:border-ink hover:bg-canvas-soft"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-lg">
              {messages.length === 0 ? (
                <div className="flex h-full items-center justify-center text-center">
                  <div>
                    <p className="text-sm text-mute">No messages yet</p>
                    <p className="mt-xs text-xs text-mute">
                      Type a question or use a suggested prompt above
                    </p>
                  </div>
                </div>
              ) : (
                <div className="space-y-md">
                  {messages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={`flex ${
                        msg.role === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      <div
                        className={`max-w-[80%] rounded-lg p-md ${
                          msg.role === "user"
                            ? "bg-link text-white"
                            : "bg-canvas-soft text-ink"
                        }`}
                      >
                        <p className="text-sm">{msg.content}</p>
                      </div>
                    </div>
                  ))}
                  {isLoading && (
                    <div className="flex justify-start">
                      <div className="rounded-lg bg-canvas-soft p-md">
                        <Loader2 className="h-4 w-4 animate-spin text-mute" />
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Input */}
            <div className="border-t border-hairline bg-canvas p-md">
              <div className="flex gap-sm">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleSend()}
                  placeholder="Type your question..."
                  className="flex-1 rounded-pill border border-hairline bg-canvas px-md py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                />
                <button
                  onClick={handleSend}
                  disabled={!input.trim() || isLoading}
                  className="rounded-pill bg-ink px-md py-xs text-sm font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
              {messages.length > 0 && (
                <button
                  onClick={() => setMessages([])}
                  className="mt-sm text-xs text-mute hover:text-ink"
                >
                  Clear conversation
                </button>
              )}
            </div>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
