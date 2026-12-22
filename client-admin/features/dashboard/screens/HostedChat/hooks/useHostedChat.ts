"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch, getSession, setSession } from "../../../../../shared/api/client";
import { useSession } from "../../../../auth/hooks/useSession";
import { fetchAgent } from "../../../api/dashboardApi";

export type OfferingItem = {
  id: string;
  name: string;
  entity_type?: string;
  description?: string;
  image_url?: string | null;
  image?: string | null;
  price_min?: number | null;
  currency?: string;
};

export type ChipOption = { id: string; label: string };
export type ContactAction = { label: string; value?: string; kind?: string };

export type Turn = {
  role: "visitor" | "agent";
  text: string;
  offerings?: OfferingItem[];
  chips?: ChipOption[];
  contact?: ContactAction[];
  failed?: boolean;
};

function readToken(): string | null {
  const token = useSession.getState().token ?? getSession()?.accessToken;
  if (token) return token;
  return typeof window !== "undefined" ? window.localStorage.getItem("sa_access_token") : null;
}

export function useHostedChat(previewSettings?: any) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [businessName, setBusinessName] = useState<string>("AI Agent");
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [starterChips, setStarterChips] = useState<ChipOption[]>([]);
  const logRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (previewSettings) {
      const saved = previewSettings.chips;
      setStarterChips(
        Array.isArray(saved)
          ? saved.map((s: any, i: number) => ({
              id: `chip-${i}`,
              label: typeof s === "string" ? s : s.label || String(s),
            }))
          : []
      );
      if (previewSettings.business_name) setBusinessName(previewSettings.business_name);
      if (previewSettings.greeting) {
        setTurns((prev) => (prev.length === 0 ? [{ role: "agent", text: previewSettings.greeting }] : prev));
      }
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const agent = await fetchAgent();
        if (cancelled) return;
        const s = agent.settings || {};
        if (s.business_name) setBusinessName(String(s.business_name));
        setStarterChips(
          Array.isArray(s.chips)
            ? s.chips.map((c: any, i: number) => ({
                id: `chip-${i}`,
                label: typeof c === "string" ? c : c.label || String(c),
              }))
            : []
        );
        if (s.greeting) {
          setTurns((prev) => (prev.length === 0 ? [{ role: "agent", text: String(s.greeting) }] : prev));
        }
      } catch {
        // Agent settings may not exist before onboarding
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [previewSettings]);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, statusText]);

  const sendMessage = useCallback(
    async (rawText: string, offeringContext?: OfferingItem) => {
      const message = rawText.trim();
      if (!message || streaming) return;

      setInput("");
      setError(null);
      setStatusText("Thinking...");
      setStreaming(true);
      setTurns((prev) => [...prev, { role: "visitor", text: message }, { role: "agent", text: "" }]);

      try {
        let accessToken = readToken();
        if (!accessToken) {
          const refreshed = await apiFetch<{ access_token: string }>("/v1/auth/refresh", {
            method: "POST",
            anonymous: true,
          }).catch(() => null);
          if (refreshed?.access_token) {
            accessToken = refreshed.access_token;
            const current = getSession();
            if (current) setSession({ ...current, accessToken: refreshed.access_token });
          }
        }

        const response = await fetch("/v1/admin/playground/stream", {
          method: "POST",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
            ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
          },
          body: JSON.stringify({
            message,
            ...(conversationId ? { conversation_id: conversationId } : {}),
            ...(offeringContext ? { offering_context: offeringContext } : {}),
          }),
        });

        if (!response.ok || !response.body) {
          const detail = await response.json().catch(() => null);
          throw new Error(detail?.detail ?? `Request failed (${response.status})`);
        }

        let nextConversationId = conversationId;
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let currentEvent = "";
        let receivedBlocks = false;

        const handleLine = (rawLine: string) => {
          const line = rawLine.trimEnd();
          if (!line) {
            currentEvent = "";
            return;
          }
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
            return;
          }
          if (!line.startsWith("data:")) return;
          const dataStr = line.slice(5).trim();
          if (!dataStr) return;

          let payload: Record<string, any>;
          try {
            payload = JSON.parse(dataStr);
          } catch {
            return;
          }

          if (currentEvent === "status") {
            setStatusText(String(payload.text || payload.node || "Thinking..."));
          } else if (currentEvent === "delta" && typeof payload.text === "string" && !receivedBlocks) {
            setStatusText("");
            setTurns((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "agent") next[next.length - 1] = { ...last, text: last.text + payload.text };
              return next;
            });
          } else if (currentEvent === "blocks" && Array.isArray(payload.blocks)) {
            receivedBlocks = true;
            setStatusText("");
            const blocks = payload.blocks as any[];
            const prose = blocks
              .filter((b) => b.type === "text" || b.type === "summary_confirm")
              .map((b) => String(b.content || ""))
              .filter(Boolean)
              .join("\n\n");
            const offeringsBlock = blocks.find((b) => ["offerings", "products", "services", "cards"].includes(b.type));
            const chipsBlock = blocks.find((b) => b.type === "chips");
            const contactBlock = blocks.find((b) => b.type === "contact_actions");
            setTurns((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "agent") {
                next[next.length - 1] = {
                  ...last,
                  text: prose || last.text,
                  offerings: Array.isArray(offeringsBlock?.items) ? offeringsBlock.items : undefined,
                  chips: Array.isArray(chipsBlock?.options) ? chipsBlock.options : undefined,
                  contact: Array.isArray(contactBlock?.actions) ? contactBlock.actions : undefined,
                };
              }
              return next;
            });
          } else if (currentEvent === "done" && typeof payload.conversation_id === "string") {
            nextConversationId = payload.conversation_id;
          } else if (currentEvent === "error") {
            setStatusText("");
            setTurns((prev) => {
              const next = [...prev];
              const last = next[next.length - 1];
              if (last?.role === "agent") {
                next[next.length - 1] = { ...last, text: String(payload.message || "Request failed"), failed: true };
              }
              return next;
            });
          }
        };

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() ?? "";
          for (const line of lines) handleLine(line);
        }
        if (buffer.trim()) handleLine(buffer);
        if (nextConversationId) setConversationId(nextConversationId);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Something went wrong");
      } finally {
        setStatusText("");
        setStreaming(false);
      }
    },
    [conversationId, streaming]
  );

  const restart = useCallback(() => {
    setTurns([]);
    setConversationId(null);
    setError(null);
    setStatusText("");
  }, []);

  const lastAgentTurn = [...turns].reverse().find((t) => t.role === "agent");
  const activeChips = turns.length <= 1 ? starterChips : lastAgentTurn?.chips || [];

  return { turns, businessName, input, setInput, streaming, statusText, error, activeChips, logRef, sendMessage, restart };
}
