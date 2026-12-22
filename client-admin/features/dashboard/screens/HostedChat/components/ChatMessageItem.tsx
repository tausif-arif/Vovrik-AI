"use client";

import { Fragment } from "react";
import type { OfferingItem, Turn } from "../hooks/useHostedChat";

function renderTextWithLinks(text: string) {
  return text.split(/(https?:\/\/[^\s<>"')]+[^\s<>"').,;!?])/g).map((part, idx) =>
    /^https?:\/\//i.test(part) ? (
      <a key={idx} href={part} target="_blank" rel="noopener noreferrer" className="underline break-all hover:opacity-80">
        {part}
      </a>
    ) : (
      <Fragment key={idx}>{part}</Fragment>
    )
  );
}

interface ChatMessageItemProps {
  turn: Turn;
  isLatestPending: boolean;
  statusText: string;
  streaming: boolean;
  clickableGreeting: boolean;
  onGreetingClick: () => void;
  onSelectOffering: (item: OfferingItem) => void;
}

export function ChatMessageItem({
  turn,
  isLatestPending,
  statusText,
  streaming,
  clickableGreeting,
  onGreetingClick,
  onSelectOffering,
}: ChatMessageItemProps) {
  return (
    <div className={turn.role === "visitor" ? "flex justify-end" : "flex flex-col items-start gap-2"}>
      {(turn.text || isLatestPending) && (
        <div
          onClick={() => clickableGreeting && onGreetingClick()}
          className={
            turn.role === "visitor"
              ? "max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 text-sm text-on-primary"
              : `max-w-[88%] rounded-2xl rounded-bl-sm px-4 py-2.5 text-sm ${
                  turn.failed ? "border border-error bg-error-soft text-error-deep" : "bg-canvas border border-hairline text-ink"
                } ${clickableGreeting ? "cursor-pointer hover:border-primary" : ""}`
          }
        >
          {turn.text ? (
            <p className="whitespace-pre-wrap leading-relaxed">{renderTextWithLinks(turn.text)}</p>
          ) : (
            <p className="text-xs text-mute italic">{statusText || "Thinking..."}</p>
          )}
        </div>
      )}

      {turn.offerings && turn.offerings.length > 0 && (
        <div className="w-full max-w-[88%] space-y-1.5">
          {turn.offerings.map((item) => {
            const thumb = item.image_url || item.image;
            return (
              <button
                key={item.id || item.name}
                type="button"
                disabled={streaming}
                onClick={() => onSelectOffering(item)}
                className="w-full flex items-start gap-3 rounded-lg border border-hairline bg-canvas p-2.5 text-left hover:border-primary transition-colors cursor-pointer disabled:opacity-60"
              >
                {thumb ? (
                  <img
                    src={thumb}
                    alt={item.name}
                    className="w-16 h-12 object-contain rounded bg-canvas-soft border border-hairline shrink-0"
                  />
                ) : null}
                <div className="min-w-0 flex-1">
                  {item.entity_type ? (
                    <span className="inline-block text-[9px] font-bold uppercase tracking-wider text-primary bg-primary/10 px-1.5 py-0.5 rounded">
                      {item.entity_type}
                    </span>
                  ) : null}
                  <div className="text-xs font-semibold text-ink truncate mt-0.5">{item.name}</div>
                  {item.description ? <p className="text-[11px] text-mute line-clamp-2 mt-0.5">{item.description}</p> : null}
                  {item.price_min ? (
                    <div className="text-[11px] font-semibold text-primary mt-0.5">
                      From {item.currency || "₹"} {item.price_min}
                    </div>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>
      )}

      {turn.contact && turn.contact.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {turn.contact.map((act, i) => (
            <span key={`${act.label}-${i}`} className="rounded-full border border-hairline bg-canvas px-3 py-1 text-xs font-medium text-ink">
              {act.label}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
