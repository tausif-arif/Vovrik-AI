/**
 * In-dashboard playground (app.md L83: "test in playground").
 *
 * The onboarding test for a client's own agent. It deliberately does *not* reuse the
 * embeddable widget path: a widget key is shown exactly once at creation, so a client
 * who reloads this page has no key to test with, and asking them to paste a secret they
 * cannot get back is how agents ship untested.
 *
 * Instead this calls the operator-scoped playground stream. It runs the exact same
 * retrieval, prompt assembly, provider and trace recording as a real visitor turn, so
 * what passes here is what a visitor gets. The only difference is authentication: an
 * operator session instead of a widget key. Conversation continuity is handled by the
 * server via `conversation_id`, so follow-ups keep context.
 */
"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { apiFetch, getSession, setSession } from "../../../../shared/api/client";
import { fetchAgent } from "../../api/dashboardApi";

type Turn = {
  role: "visitor" | "agent";
  text: string;
  contact?: string[];
  /** Failed turns stay visible instead of vanishing, so the operator sees the error. */
  failed?: boolean;
};

export function HostedChat({
  variant = "inline",
  previewSettings,
  onPreviewClick,
}: {
  variant?: "inline" | "floating";
  previewSettings?: any;
  onPreviewClick?: (element: string) => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chips, setChips] = useState<{ id: string; label: string }[]>([]);
  const [isOpen, setIsOpen] = useState(variant === "inline");
  const logRef = useRef<HTMLDivElement>(null);

  // Greeting and chips come from the tenant's saved agent config, so the playground
  // shows the same opener a visitor will see.
  useEffect(() => {
    if (previewSettings) {
      const saved = previewSettings.chips;
      setChips(Array.isArray(saved) ? saved.map((s, i) => ({ id: `chip-${i}`, label: typeof s === 'string' ? s : s.label || String(s) })) : []);
      // Preload greeting from settings if we don't have turns yet
      if (turns.length === 0 && previewSettings.greeting) {
        setTurns([{ role: "agent", text: previewSettings.greeting }]);
      } else if (turns.length > 0 && turns[0].role === "agent" && previewSettings.greeting) {
        const newTurns = [...turns];
        newTurns[0].text = previewSettings.greeting;
        setTurns(newTurns);
      }
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const agent = await fetchAgent();
        const saved = agent.settings.chips;
        if (!cancelled) setChips(Array.isArray(saved) ? saved.map((s, i) => ({ id: `chip-${i}`, label: typeof s === 'string' ? s : s.label || String(s) })) : []);
        if (!cancelled && turns.length === 0 && agent.settings.greeting) {
          setTurns([{ role: "agent", text: agent.settings.greeting }]);
        }
      } catch {
        // A missing chip list is cosmetic.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [previewSettings]);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [turns]);

  const send = useCallback(async () => {
    const message = input.trim();
    if (!message || streaming) return;

    setInput("");
    setError(null);
    setStreaming(true);
    setTurns((prev) => [
      ...prev,
      { role: "visitor", text: message },
      { role: "agent", text: "" },
    ]);

    try {
      // Ensure we have a fresh access token before opening the SSE stream.
      // The access token is short-lived (30 min); if it has expired the backend
      // returns 401 immediately. We call /auth/refresh (which uses the HttpOnly
      // refresh cookie the browser already holds) to silently get a new one.
      let accessToken = getSession()?.accessToken ?? null;
      try {
        const refreshed = await apiFetch<{ access_token: string }>("/v1/auth/refresh", {
          method: "POST",
          anonymous: true, // uses the cookie, not the Authorization header
        });
        if (refreshed?.access_token) {
          accessToken = refreshed.access_token;
          // Persist so subsequent calls inside this tab also use the fresh token
          const current = getSession();
          if (current) {
            setSession({ ...current, accessToken: refreshed.access_token });
          }
        }
      } catch {
        // Refresh failed (user genuinely logged out or cookie gone).
        // Fall through with whatever token we have; if it is also gone the
        // backend will return 401 and the error handler below will show it.
      }

      const response = await fetch("/v1/admin/playground/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
        body: JSON.stringify({
          message,
          ...(conversationId ? { conversation_id: conversationId } : {}),
        }),
      });

      if (!response.ok || !response.body) {
        const detail = await response.json().catch(() => null);
        throw new Error(detail?.detail ?? `Request failed (${response.status})`);
      }

      // The `done` frame carries the conversation id; there is no separate conversation
      // event. Kept so the next message continues this thread instead of starting a
      // fresh one with no memory.
      let nextConversationId = conversationId;
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      // SSE frames are `event: <name>` then `data: <json>`, separated by a blank line.
      // The event name is on its own line and is NOT repeated inside the JSON, so it has
      // to be tracked across lines; reading it out of the payload yields nothing.
      let event = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";

        for (const frame of frames) {
          event = "";
          let dataJson: string | null = null;
          for (const line of frame.split("\n")) {
            if (line.startsWith("event:")) event = line.slice(6).trim();
            else if (line.startsWith("data:")) dataJson = line.slice(5).trim();
          }
          if (dataJson === null) continue;

          let payload: Record<string, unknown>;
          try {
            payload = JSON.parse(dataJson) as Record<string, unknown>;
          } catch {
            continue;
          }

          if (event === "done") {
            if (typeof payload.conversation_id === "string") {
              nextConversationId = payload.conversation_id;
            }
            if (typeof payload.text_content === "string" && payload.text_content) {
              setTurns((prev) => {
                const next = [...prev];
                const last = next[next.length - 1];
                if (!last.text) {
                  next[next.length - 1] = { ...last, text: payload.text_content as string };
                }
                return next;
              });
            }
          }

          if (event === "blocks" && Array.isArray(payload.blocks)) {
            const textBlock = (payload.blocks as any[]).find((b: any) => b.type === "text");
            const offeringsBlock = (payload.blocks as any[]).find((b: any) => ["offerings", "products", "services", "cards"].includes(b.type));
            let blockText = textBlock?.content || "";
            if (offeringsBlock?.items && Array.isArray(offeringsBlock.items)) {
              const itemNames = offeringsBlock.items.map((it: any) => `• ${it.name}${it.price_min ? ` (${it.currency || '₹'} ${it.price_min})` : ''}`).join('\n');
              if (itemNames) {
                blockText = blockText ? `${blockText}\n\n${itemNames}` : itemNames;
              }
            }
            if (blockText) {
              setTurns((prev) => {
                const next = [...prev];
                const last = next[next.length - 1];
                next[next.length - 1] = { ...last, text: blockText };
                return next;
              });
            }
          }

          if (event === "delta" && typeof payload.text === "string") {
            const chunk = payload.text;
            setTurns((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (!last.text) {
                next[next.length - 1] = { ...last, text: chunk };
              } else if (!last.text.includes(chunk)) {
                next[next.length - 1] = { ...last, text: last.text + chunk };
              }
              return next;
            });
          }

          if (event === "contact_actions" && Array.isArray(payload.actions)) {
            const labels = (payload.actions as { label: string }[]).map((a) => a.label);
            const reason = String(payload.reason ?? "");
            setTurns((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              next[next.length - 1] = {
                ...last,
                contact: labels,
                text: last.text || reasonMessage(reason),
              };
              return next;
            });
          }
        }
      }

      if (nextConversationId) setConversationId(nextConversationId);

      // A stream that ends with an empty agent turn means the provider failed after the
      // headers were sent. Silently leaving a blank bubble reads as "the agent had
      // nothing to say", which is the opposite of what happened.
      setTurns((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "agent" && !last.text.trim() && !last.contact) {
          next[next.length - 1] = {
            ...last,
            text: "The agent did not return an answer. Try again, or check Traces for the error.",
            failed: true,
          };
        }
        return next;
      });
    } catch (cause) {
      const message2 = cause instanceof Error ? cause.message : "Something went wrong";
      setError(message2);
      setTurns((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "agent" && !last.text.trim()) {
          next[next.length - 1] = { ...last, text: message2, failed: true };
        }
        return next;
      });
    } finally {
      setStreaming(false);
    }
  }, [conversationId, input, streaming]);

  const restart = useCallback(() => {
    setTurns([]);
    setConversationId(null);
    setError(null);
  }, []);

  if (variant === "floating" && !isOpen) {
    return (
      <button
        onClick={() => setIsOpen(true)}
        className="fixed bottom-6 right-6 flex h-14 w-14 items-center justify-center rounded-full bg-primary text-on-primary shadow-level-4 hover:scale-105 transition-transform"
      >
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
        </svg>
      </button>
    );
  }

  const containerClasses = variant === "floating"
    ? "fixed bottom-6 right-6 w-96 max-w-[calc(100vw-3rem)] shadow-level-5 flex flex-col z-50 rounded-xl overflow-hidden bg-canvas border border-hairline"
    : "rounded-lg p-6 shadow-level-2 bg-canvas";

  return (
    <div className={containerClasses}>
      {variant === "inline" ? (
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Eyebrow>Trial run</Eyebrow>
            <h2 className="text-lg font-semibold text-ink">Playground</h2>
          </div>
          <a
            href="/dashboard/preview"
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-link hover:text-link-deep flex items-center gap-1"
          >
            Open Preview <span aria-hidden>↗</span>
          </a>
        </div>
      ) : (
        <div className="flex items-center justify-between bg-primary p-4 text-on-primary">
          <h2 className="text-base font-medium">Chat with us</h2>
          <button onClick={() => setIsOpen(false)} className="text-on-primary hover:opacity-75">
            ✕
          </button>
        </div>
      )}
      {variant === "inline" && (
        <p className="mt-2 text-sm text-muted text-mute">
          Test your agent with real questions. Answers come from the same retrieval and model
          your visitors will use, and every turn is recorded in Traces.
        </p>
      )}

      <div className={variant === "floating" ? "p-4" : ""}>
        <div
          ref={logRef}
          className={`overflow-y-auto rounded-xl border border-hairline bg-canvas-soft-2 p-4 space-y-3 ${
            variant === "floating" ? "h-96" : "mt-4 max-h-96"
          }`}
        >
        {turns.length === 0 && (
          <p className="text-sm text-mute">
            Ask something your customers would ask. If the agent answers it is wrong or
            vague, add the missing detail to Knowledge first.
          </p>
        )}
        {turns.map((turn, index) => (
          <div
            key={`${turn.role}-${index}`}
            className={turn.role === "visitor" ? "flex justify-end" : "flex justify-start"}
          >
            <div
              className={
                turn.role === "visitor"
                  ? "max-w-[85%] rounded-2xl rounded-br-sm bg-ink px-4 py-2 text-sm text-canvas"
                  : `max-w-[85%] rounded-2xl rounded-bl-sm px-4 py-2 text-sm ${
                      turn.failed
                        ? "border border-error bg-error-soft text-error-deep"
                        : "bg-canvas border border-hairline text-ink"
                    } ${onPreviewClick && index === 0 ? 'cursor-pointer ring-1 ring-transparent hover:border-primary hover:ring-primary/20 transition-all' : ''}`
              }
              onClick={() => { if (onPreviewClick && turn.role === "agent" && index === 0) onPreviewClick("greeting"); }}
            >
              <p className="whitespace-pre-wrap">{turn.text}</p>
              {turn.contact && turn.contact.length > 0 && (
                <p className="mt-2 text-xs font-medium opacity-70">
                  Offers: {turn.contact.join(" · ")}
                </p>
              )}
            </div>
          </div>
        ))}
        {streaming && turns[turns.length - 1]?.role === "agent" && !turns[turns.length - 1]?.text && (
          <p className="text-sm text-mute">Thinking…</p>
        )}
      </div>

      {chips.length > 0 && turns.length === 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {chips.map((chip) => (
            <button
              key={chip.id || chip.label}
              type="button"
              onClick={() => {
                if (onPreviewClick) {
                  onPreviewClick("chips");
                } else {
                  setInput(chip.label);
                  setTimeout(() => send(), 0);
                }
              }}
              className={`rounded-full border border-hairline px-3 py-1 text-xs text-mute transition hover:border-ink hover:text-ink bg-canvas hover:shadow-level-2 ${onPreviewClick ? 'hover:border-primary ring-1 ring-transparent hover:ring-primary/20' : ''}`}
            >
              {chip.label}
            </button>
          ))}
        </div>
      )}

      {error && (
        <p className="mt-3 text-sm text-error-deep">{error}</p>
      )}

      <form
        className="mt-4 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void send();
        }}
      >
        <input
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="Ask your agent something…"
          aria-label="Message"
          className="min-w-0 flex-1 rounded-sm border border-hairline px-4 py-2 text-sm outline-none focus:border-ink bg-canvas"
        />
        <Button type="submit" disabled={streaming || !input.trim()}>
          {streaming ? "Sending…" : "Send"}
        </Button>
        {turns.length > 0 && (
          <Button type="button" variant="ghost" onClick={restart} disabled={streaming}>
            Reset
          </Button>
        )}
      </form>
      </div>
    </div>
  );
}

function reasonMessage(reason: string): string {
  switch (reason) {
    case "no_answer":
      return "I don't have that information. Try asking about our products or services.";
    case "no_context":
      return "I don't have enough detail to answer that yet.";
    case "budget_exceeded":
      return "I've hit my usage limit for now. Please try again later.";
    case "llm_unavailable":
      return "I'm temporarily unable to respond. Please try again in a moment.";
    default:
      return "I couldn't answer that. Please contact us directly and we'll help.";
  }
}
