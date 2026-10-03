"use client";

import { useState } from "react";
import { MessageSquare, Star, Loader2, ThumbsDown, Search, Wrench, X } from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";
import * as Dialog from "@radix-ui/react-dialog";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

interface Conversation {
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

export default function ConversationList() {
  const [filter, setFilter] = useState<"all" | "leads" | "low-rated">("all");
  const [search, setSearch] = useState("");
  const [selectedConv, setSelectedConv] = useState<Conversation | null>(null);
  
  const [improvingMsg, setImprovingMsg] = useState<Message | null>(null);
  const [improveText, setImproveText] = useState("");

  const queryClient = useQueryClient();

  const { data: conversations = [], isLoading } = useQuery<Conversation[]>({
    queryKey: ["conversations"],
    queryFn: () => fetchApi("/admin/conversations"),
  });

  const { data: messages = [], isLoading: isLoadingMessages } = useQuery<Message[]>({
    queryKey: ["messages", selectedConv?.id],
    queryFn: () => fetchApi(`/admin/conversations/${selectedConv?.id}/messages`),
    enabled: !!selectedConv,
  });

  const saveKnowledgeMutation = useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      setImprovingMsg(null);
      setImproveText("");
      alert("Answer saved to knowledge base! The agent will use this for future queries.");
    },
  });

  const handleImprove = () => {
    if (!improvingMsg || !improveText) return;
    saveKnowledgeMutation.mutate({
      title: `Improved answer for: ${improvingMsg.content.slice(0, 30)}...`,
      text: improveText,
    });
  };

  const filteredConversations = conversations.filter(conv => {
    if (filter === "leads") return conv.messages > 5;
    if (filter === "low-rated") return conv.feedback_state === "thumbs_down";
    return true;
  });

  return (
    <div className="flex h-full overflow-hidden">
      {/* List Panel */}
      <div className="flex w-96 flex-col border-r border-hairline bg-canvas">
        {/* Header */}
        <div className="border-b border-hairline p-lg shrink-0">
          <h1 className="text-display-md text-ink">Conversations</h1>
          <p className="mt-xs text-sm text-body">View and manage customer conversations</p>

          {/* Filters */}
          <div className="mt-lg flex gap-sm">
            <button
              onClick={() => setFilter("all")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "all"
                  ? "bg-link text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              All
            </button>
            <button
              onClick={() => setFilter("leads")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "leads"
                  ? "bg-link text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              Engaged
            </button>
            <button
              onClick={() => setFilter("low-rated")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "low-rated"
                  ? "bg-link text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              Low Rated
            </button>
          </div>
        </div>

        {/* List */}
        <div className="flex-1 overflow-y-auto">
          {isLoading ? (
            <div className="flex h-full flex-col items-center justify-center p-4xl">
               <Loader2 className="h-8 w-8 text-link animate-spin" />
            </div>
          ) : filteredConversations.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center p-4xl">
              <div className="rounded-lg bg-canvas-soft p-3xl text-center">
                <MessageSquare className="mx-auto mb-md h-12 w-12 text-mute" />
                <p className="text-base font-medium text-ink">No conversations</p>
                <p className="mt-xs text-sm text-body">
                  Conversations will appear here once visitors start chatting
                </p>
              </div>
            </div>
          ) : (
            <div className="divide-y divide-hairline">
              {filteredConversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => setSelectedConv(conv)}
                  className={`w-full p-lg text-left transition-colors hover:bg-canvas-soft ${
                    selectedConv?.id === conv.id ? "bg-canvas-soft" : ""
                  }`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <p className="font-medium text-ink">
                        Visitor {conv.visitor || conv.id.slice(0, 8)}
                      </p>
                      <p className="mt-xxs line-clamp-2 text-sm text-body capitalize">
                        State: {conv.state?.task_state?.active_task || "Idle"} • Feedback: {conv.feedback_state}
                      </p>
                      <div className="mt-xs flex items-center gap-md text-xs text-mute">
                        <span>{conv.messages} messages</span>
                        <span>·</span>
                        <span>{new Date(conv.last_activity_at || conv.created_at).toLocaleString()}</span>
                      </div>
                    </div>
                    {conv.feedback_state === "thumbs_down" && (
                      <div className="ml-md flex items-center gap-xxs">
                        <Star className="h-4 w-4 fill-current text-warning" />
                      </div>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Detail Panel */}
      <div className="flex flex-1 flex-col bg-canvas-soft relative">
        {selectedConv ? (
          <>
            <div className="border-b border-hairline bg-canvas p-md shrink-0 z-10 relative">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium text-ink">
                    Visitor {selectedConv.visitor || selectedConv.id.slice(0, 8)}
                  </p>
                  <p className="text-xs text-mute">
                    {new Date(selectedConv.last_activity_at || selectedConv.created_at).toLocaleString()}
                  </p>
                </div>
                {selectedConv.feedback_state === "thumbs_down" && (
                  <div className="flex items-center gap-xs">
                    <span className="rounded-pill bg-error-soft px-sm py-xxs text-xs font-medium text-error-deep">
                      Low rated
                    </span>
                  </div>
                )}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-md relative z-0">
              {isLoadingMessages ? (
                <div className="flex h-full items-center justify-center">
                  <Loader2 className="h-8 w-8 animate-spin text-link" />
                </div>
              ) : messages.length === 0 ? (
                <div className="flex h-full items-center justify-center text-mute">No messages found</div>
              ) : (
                <div className="space-y-md">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                    >
                      <div className="group relative max-w-[70%]">
                        <div
                          className={`rounded-lg p-md relative ${
                            msg.role === "user"
                              ? "bg-link text-white"
                              : "bg-canvas text-ink border border-hairline"
                          }`}
                        >
                          <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                          <p className="mt-xs text-xs opacity-70">
                            {new Date(msg.created_at).toLocaleTimeString()}
                          </p>
                          
                          {msg.role === "assistant" && (
                            <button
                              onClick={() => setImprovingMsg(msg)}
                              className="absolute top-1/2 -right-10 -translate-y-1/2 rounded-full bg-canvas p-2 shadow-sm border border-hairline opacity-0 transition-opacity group-hover:opacity-100 text-mute hover:text-link"
                              title="Improve this answer"
                            >
                              <Wrench className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center relative z-0">
            <div className="text-center">
              <MessageSquare className="mx-auto mb-md h-12 w-12 text-mute" />
              <p className="text-base font-medium text-ink">Select a conversation</p>
              <p className="mt-xs text-sm text-body">
                Choose a conversation from the list to view details
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Improve Answer Dialog */}
      <Dialog.Root open={!!improvingMsg} onOpenChange={(open) => !open && setImprovingMsg(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 bg-ink/30 backdrop-blur-sm z-40" />
          <Dialog.Content className="fixed left-1/2 top-1/2 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl bg-canvas p-lg shadow-2xl z-50">
            <div className="flex items-center justify-between border-b border-hairline pb-md">
              <Dialog.Title className="text-lg font-semibold text-ink">Improve Answer</Dialog.Title>
              <Dialog.Close asChild>
                <button className="rounded-sm p-xs text-mute hover:bg-canvas-soft hover:text-ink">
                  <X className="h-5 w-5" />
                </button>
              </Dialog.Close>
            </div>
            
            <div className="py-md space-y-md">
              <div className="rounded-sm bg-canvas-soft p-sm border border-hairline">
                <p className="text-xs text-mute font-medium mb-1">Agent answered:</p>
                <p className="text-sm text-ink line-clamp-3">{improvingMsg?.content}</p>
              </div>
              <div>
                <label className="block text-sm font-medium text-ink mb-xs">What is the correct answer?</label>
                <textarea
                  value={improveText}
                  onChange={e => setImproveText(e.target.value)}
                  className="w-full rounded-sm border border-hairline bg-canvas p-sm text-sm"
                  rows={4}
                  placeholder="Type the correct facts here. This will be saved to the knowledge base."
                />
              </div>
            </div>

            <div className="flex justify-end gap-sm border-t border-hairline pt-md">
              <Dialog.Close asChild>
                <button className="rounded-sm px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft">
                  Cancel
                </button>
              </Dialog.Close>
              <button
                onClick={handleImprove}
                disabled={!improveText || saveKnowledgeMutation.isPending}
                className="flex items-center gap-xs rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
              >
                {saveKnowledgeMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                Save to Knowledge
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
