"use client";

import { useState } from "react";
import { 
  useConversationsQuery, 
  useMessagesQuery, 
  Conversation, 
  Message 
} from "../../../query/queries";
import { useSaveKnowledgeMutation } from "../../../query/mutations";

export type { Conversation, Message };

export function useConversationList() {
  const [filter, setFilter] = useState<"all" | "leads" | "low-rated">("all");
  const [search, setSearch] = useState("");
  const [selectedConv, setSelectedConv] = useState<Conversation | null>(null);
  
  const [improvingMsg, setImprovingMsg] = useState<Message | null>(null);
  const [improveText, setImproveText] = useState("");

  const { data: conversations = [], isLoading } = useConversationsQuery();
  const { data: messages = [], isLoading: isLoadingMessages } = useMessagesQuery(selectedConv?.id);

  const saveKnowledgeMutation = useSaveKnowledgeMutation(() => {
    setImprovingMsg(null);
    setImproveText("");
  });

  const handleImprove = () => {
    if (!improvingMsg || !improveText) return;
    saveKnowledgeMutation.mutate({
      title: `Learned Answer: ${improvingMsg.content.slice(0, 40)}`,
      text: improveText,
    });
  };

  const filteredConversations = conversations.filter((conv: Conversation) => {
    const matchesSearch = !search || (conv.visitor || conv.id).toLowerCase().includes(search.toLowerCase());
    if (!matchesSearch) return false;
    if (filter === "leads") return conv.messages > 3;
    if (filter === "low-rated") return conv.feedback_state === "thumbs_down";
    return true;
  });

  return {
    filter,
    setFilter,
    search,
    setSearch,
    selectedConv,
    setSelectedConv,
    improvingMsg,
    setImprovingMsg,
    improveText,
    setImproveText,
    conversations: filteredConversations,
    messages,
    isLoading,
    isLoadingMessages,
    handleImprove,
    isSavingKnowledge: saveKnowledgeMutation.isPending,
  };
}
