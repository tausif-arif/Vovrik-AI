"use client";

import { Loader2, Send } from "lucide-react";

interface SimulatorChatViewProps {
  effectiveColor: string;
  chips: string[];
  chatMessages: Array<{ role: "assistant" | "user"; text: string }>;
  inputText: string;
  setInputText: (val: string) => void;
  isSendingMessage: boolean;
  onChipClick: (chip: string) => void;
  onSend: (e?: React.FormEvent) => void;
}

export function SimulatorChatView({
  effectiveColor,
  chips,
  chatMessages,
  inputText,
  setInputText,
  isSendingMessage,
  onChipClick,
  onSend,
}: SimulatorChatViewProps) {
  return (
    <div className="flex-1 flex flex-col justify-between overflow-hidden">
      <div className="flex-1 p-3.5 overflow-y-auto space-y-2.5">
        {chatMessages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div
              className={`max-w-[85%] px-3 py-2 text-xs leading-relaxed ${
                msg.role === "user"
                  ? "rounded-2xl rounded-br-xs text-white"
                  : "rounded-2xl rounded-bl-xs bg-white text-ink border border-hairline"
              }`}
              style={msg.role === "user" ? { backgroundColor: effectiveColor } : undefined}
            >
              {msg.text}
            </div>
          </div>
        ))}
        {isSendingMessage ? (
          <div className="flex justify-start">
            <div className="px-3 py-2 rounded-2xl rounded-bl-xs bg-white border border-hairline text-xs text-mute flex items-center gap-1.5">
              <Loader2 className="w-3 h-3 animate-spin text-ink" />
              <span>Typing...</span>
            </div>
          </div>
        ) : null}
      </div>

      {chips.length > 0 ? (
        <div className="px-3 py-1.5 flex gap-1.5 overflow-x-auto border-t border-hairline bg-white/80">
          {chips.slice(0, 4).map((chip, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => onChipClick(chip)}
              className="whitespace-nowrap px-2.5 py-1 rounded-full bg-canvas-soft hover:bg-canvas-soft-2 text-[11px] font-medium text-ink transition cursor-pointer"
            >
              {chip}
            </button>
          ))}
        </div>
      ) : null}

      <form onSubmit={onSend} className="p-2.5 border-t border-hairline bg-white flex items-center gap-2">
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder="Type a message..."
          className="flex-1 bg-canvas border border-hairline rounded-full px-3 py-1.5 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
        />
        <button
          type="submit"
          disabled={!inputText.trim() || isSendingMessage}
          className="w-8 h-8 rounded-full flex items-center justify-center text-white disabled:opacity-40 cursor-pointer shrink-0"
          style={{ backgroundColor: effectiveColor }}
          aria-label="Send message"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </form>
    </div>
  );
}
