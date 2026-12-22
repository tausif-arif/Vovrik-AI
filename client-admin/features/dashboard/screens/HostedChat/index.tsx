"use client";

import { RotateCcw, Send, Sparkles, X } from "lucide-react";
import { Button } from "../../../../shared/components/Button";
import { ChatMessageItem } from "./components/ChatMessageItem";
import { useHostedChat } from "./hooks/useHostedChat";

interface HostedChatProps {
  variant?: "inline" | "floating" | "modal";
  previewSettings?: any;
  onPreviewClick?: (element: string) => void;
  onClose?: () => void;
}

export function HostedChat({
  variant = "inline",
  previewSettings,
  onPreviewClick,
  onClose,
}: HostedChatProps) {
  const chat = useHostedChat(previewSettings);

  const wrapperClass =
    variant === "modal"
      ? "flex flex-col h-full bg-canvas border border-hairline"
      : "flex flex-col rounded-xl border border-hairline bg-canvas shadow-level-2 overflow-hidden h-[calc(100vh-8rem)] min-h-[540px]";

  return (
    <div className={wrapperClass}>
      <div className="flex items-center justify-between px-5 py-3.5 border-b border-hairline bg-canvas shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary/10 text-primary shrink-0">
            <Sparkles className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <h2 className="text-sm font-bold text-ink truncate">{chat.businessName}</h2>
            <p className="text-[11px] text-mute truncate">Live assistant</p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {chat.turns.length > 0 && (
            <button
              type="button"
              onClick={chat.restart}
              disabled={chat.streaming}
              className="inline-flex items-center gap-1 rounded-sm px-2.5 py-1.5 text-xs font-medium text-body hover:text-ink hover:bg-canvas-soft transition-colors cursor-pointer disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset</span>
            </button>
          )}
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-sm p-1.5 text-mute hover:text-ink hover:bg-canvas-soft transition-colors cursor-pointer"
              aria-label="Close"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      <div ref={chat.logRef} className="flex-1 overflow-y-auto p-4 md:p-5 space-y-3 bg-canvas-soft">
        {chat.turns.length === 0 && (
          <div className="rounded-lg border border-dashed border-hairline bg-canvas p-5 text-center text-xs text-mute">
            Ask a customer question below or tap a quick suggestion.
          </div>
        )}

        {chat.turns.map((turn, idx) => (
          <ChatMessageItem
            key={`${turn.role}-${idx}`}
            turn={turn}
            isLatestPending={chat.streaming && idx === chat.turns.length - 1 && turn.role === "agent"}
            statusText={chat.statusText}
            streaming={chat.streaming}
            clickableGreeting={Boolean(onPreviewClick && turn.role === "agent" && idx === 0)}
            onGreetingClick={() => onPreviewClick?.("greeting")}
            onSelectOffering={(item) => void chat.sendMessage(`Tell me more about ${item.name}`, item)}
          />
        ))}
      </div>

      <div className="border-t border-hairline bg-canvas p-3.5 space-y-2.5 shrink-0">
        {chat.activeChips.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {chat.activeChips.map((chip) => (
              <button
                key={chip.id || chip.label}
                type="button"
                disabled={chat.streaming}
                onClick={() => (onPreviewClick ? onPreviewClick("chips") : void chat.sendMessage(chip.label))}
                className="rounded-full border border-hairline bg-canvas-soft hover:bg-canvas hover:border-primary px-3 py-1 text-xs font-medium text-ink transition-colors cursor-pointer disabled:opacity-50"
              >
                {chip.label}
              </button>
            ))}
          </div>
        )}

        {chat.error && <p className="text-xs text-error-deep">{chat.error}</p>}

        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void chat.sendMessage(chat.input);
          }}
        >
          <input
            value={chat.input}
            onChange={(e) => chat.setInput(e.target.value)}
            placeholder="Ask your agent anything…"
            disabled={chat.streaming}
            className="min-w-0 flex-1 rounded-md border border-hairline px-3.5 py-2 text-sm outline-none focus:border-primary bg-canvas disabled:opacity-60"
          />
          <Button type="submit" disabled={chat.streaming || !chat.input.trim()}>
            <Send className="h-3.5 w-3.5 mr-1.5" />
            {chat.streaming ? "Sending…" : "Send"}
          </Button>
        </form>
      </div>
    </div>
  );
}
