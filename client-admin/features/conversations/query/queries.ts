"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";
import { conversationKeys } from "./keys";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  visitor?: string;
  channel: string;
  locale?: string;
  state: any;
  feedback_state: string;
  messages: number;
  last_activity_at?: string;
  created_at: string;
}

export function useConversationsQuery() {
  return useQuery<Conversation[]>({
    queryKey: conversationKeys.list(),
    queryFn: () => fetchApi("/admin/conversations").catch(() => []),
  });
}

export function useMessagesQuery(conversationId?: string) {
  return useQuery<Message[]>({
    queryKey: conversationKeys.messages(conversationId),
    queryFn: () => fetchApi(`/admin/conversations/${conversationId}/messages`),
    enabled: !!conversationId,
  });
}
