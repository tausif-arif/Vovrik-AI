"use client";

import { useState } from "react";
import { MessageSquare, Star, ThumbsDown, Search } from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
}

interface Conversation {
  id: string;
  visitor_name?: string;
  last_message: string;
  rating?: number;
  created_at: string;
  message_count: number;
  is_lead: boolean;
  has_unanswered: boolean;
  messages: Message[];
}

type FilterType = "all" | "leads" | "low-rated" | "unanswered";

export default function ConversationsPage() {
  const [filter, setFilter] = useState<FilterType>("all");
  const [search, setSearch] = useState("");
  const [selectedConv, setSelectedConv] = useState<Conversation | null>(null);
  const [improvePanelOpen, setImprovePanelOpen] = useState(false);
  const [selectedMessage, setSelectedMessage] = useState<Message | null>(null);

  // TODO: Replace with real API call
  const conversations: Conversation[] = [];

  const filteredConversations = conversations.filter((conv) => {
    if (filter === "leads" && !conv.is_lead) return false;
    if (filter === "low-rated" && (!conv.rating || conv.rating >= 3)) return false;
    if (filter === "unanswered" && !conv.has_unanswered) return false;
    return true;
  });

  return (
    <div className="flex h-full overflow-hidden">
      {/* List */}
      <div className="flex w-96 flex-col border-r border-hairline">
        <div className="border-b border-hairline bg-canvas p-lg">
          <h1 className="text-display-md text-ink">Conversations</h1>
          <p className="mt-xs text-sm text-body">View and manage customer conversations</p>

          <div className="mt-lg flex gap-xs">
            <button
              onClick={() => setFilter("all")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "all"
                  ? "bg-ink text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              All
            </button>
            <button
              onClick={() => setFilter("leads")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "leads"
                  ? "bg-ink text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              Leads
            </button>
            <button
              onClick={() => setFilter("low-rated")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "low-rated"
                  ? "bg-ink text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              Low Rated
            </button>
            <button
              onClick={() => setFilter("unanswered")}
              className={`rounded-pill px-md py-xs text-sm font-medium transition-colors ${
                filter === "unanswered"
                  ? "bg-ink text-white"
                  : "bg-canvas-soft text-body hover:bg-canvas-soft-2"
              }`}
            >
              Unanswered
            </button>
          </div>

          <div className="relative mt-md">
            <Search className="absolute left-sm top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search conversations..."
              className="w-full rounded-pill border border-hairline bg-canvas py-xs pl-xl pr-md text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
            />
          </div>
        </div>

        <div className="flex-1 overflow-y-auto">
          {filteredConversations.length === 0 ? (
            <div className="flex h-full items-center justify-center p-lg">
              <div className="text-center">
                <MessageSquare className="mx-auto mb-md h-12 w-12 text-mute" />
                <p className="text-base font-medium text-ink">No conversations</p>
                <p className="mt-xs text-sm text-body">
                  {filter !== "all"
                    ? `No ${filter} conversations found`
                    : "Conversations will appear here once visitors start chatting"}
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
                        {conv.visitor_name || "Anonymous"}
                      </p>
                      <p className="mt-xxs line-clamp-2 text-sm text-body">
                        {conv.last_message}
                      </p>
                      <div className="mt-xs flex items-center gap-md text-xs text-mute">
                        <span>{conv.message_count} messages</span>
                        <span>·</span>
                        <span>{new Date(conv.created_at).toLocaleDateString()}</span>
                      </div>
                    </div>
                    {conv.rating && (
                      <div className="ml-md flex items-center gap-xxs">
                        <Star className="h-4 w-4 fill-current text-warning" />
                        <span className="text-sm font-medium text-ink">{conv.rating}</span>
                      </div>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Detail */}
      <div className="flex flex-1 flex-col">
        {selectedConv ? (
          <>
            <div className="border-b border-hairline bg-canvas p-md">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium text-ink">
                    {selectedConv.visitor_name || "Anonymous"}
                  </p>
                  <p className="text-xs text-mute">
                    {new Date(selectedConv.created_at).toLocaleString()}
                  </p>
                </div>
                {selectedConv.rating && (
                  <div className="flex items-center gap-xs">
                    {selectedConv.rating <= 2 && (
                      <span className="rounded-pill bg-error-soft px-sm py-xxs text-xs font-medium text-error-deep">
                        Low rated
                      </span>
                    )}
                    <div className="flex items-center gap-xxs">
                      <Star className="h-4 w-4 fill-current text-warning" />
                      <span className="text-sm font-medium text-ink">{selectedConv.rating}</span>
                    </div>
                  </div>
                )}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-md">
              <div className="space-y-md">
                {selectedConv.messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    <div className="group relative max-w-[70%]">
                      <div
                        className={`rounded-lg p-md ${
                          msg.role === "user"
                            ? "bg-link text-white"
                            : "bg-canvas-soft text-ink"
                        }`}
                      >
                        <p className="text-sm">{msg.content}</p>
                        <p className="mt-xs text-xs opacity-70">
                          {new Date(msg.timestamp).toLocaleTimeString()}
                        </p>
                      </div>
                      {msg.role === "assistant" && (
                        <button
                          onClick={() => {
                            setSelectedMessage(msg);
                            setImprovePanelOpen(true);
                          }}
                          className="absolute -right-10 top-0 rounded-sm p-xs text-body opacity-0 transition-opacity hover:bg-canvas-soft hover:text-ink group-hover:opacity-100"
                        >
                          <ThumbsDown className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        ) : (
          <div className="flex flex-1 items-center justify-center">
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

      {/* Improve Answer Panel */}
      <Dialog.Root open={improvePanelOpen} onOpenChange={setImprovePanelOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 bg-ink/20" />
          <Dialog.Content className="fixed right-0 top-0 h-full w-96 bg-canvas shadow-lg">
            <div className="flex h-full flex-col">
              <div className="border-b border-hairline p-lg">
                <Dialog.Title className="text-lg font-semibold text-ink">
                  Improve this answer
                </Dialog.Title>
                <Dialog.Description className="mt-xs text-sm text-body">
                  Add missing information or correct the response
                </Dialog.Description>
              </div>

              <div className="flex-1 overflow-y-auto p-lg">
                {selectedMessage && (
                  <div className="space-y-lg">
                    <div>
                      <p className="text-sm font-medium text-ink">Original answer:</p>
                      <div className="mt-sm rounded-sm bg-canvas-soft p-md">
                        <p className="text-sm text-body">{selectedMessage.content}</p>
                      </div>
                    </div>

                    <div>
                      <label className="block text-sm font-medium text-ink">
                        What's missing or incorrect?
                      </label>
                      <textarea
                        rows={4}
                        placeholder="Describe what should be added or changed..."
                        className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                      />
                    </div>

                    <div>
                      <label className="block text-sm font-medium text-ink">
                        Improved answer:
                      </label>
                      <textarea
                        rows={6}
                        placeholder="Type the correct answer..."
                        className="mt-xs w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="border-t border-hairline p-lg">
                <div className="flex gap-sm">
                  <button className="flex-1 rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                    Save & Re-test
                  </button>
                  <Dialog.Close asChild>
                    <button className="rounded-pill px-md py-xs text-sm font-medium text-body hover:bg-canvas-soft">
                      Cancel
                    </button>
                  </Dialog.Close>
                </div>
              </div>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
