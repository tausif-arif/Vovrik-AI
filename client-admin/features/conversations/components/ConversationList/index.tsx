"use client";

import { useState } from "react";
import { MessageSquare, Star, Filter } from "lucide-react";

interface Conversation {
  id: string;
  visitor_name?: string;
  last_message: string;
  rating?: number;
  created_at: string;
  message_count: number;
}

export default function ConversationList() {
  const [filter, setFilter] = useState<"all" | "leads" | "low-rated">("all");

  // TODO: Replace with real API call
  const conversations: Conversation[] = [];

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="border-b border-hairline bg-canvas p-lg">
        <h1 className="text-display-md text-ink">Conversations</h1>
        <p className="mt-xs text-sm text-body">View and manage customer conversations</p>

        {/* Filters */}
        <div className="mt-lg flex gap-sm">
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
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto">
        {conversations.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center p-4xl">
            <div className="rounded-lg bg-canvas-soft p-3xl text-center">
              <MessageSquare className="mx-auto mb-md h-12 w-12 text-mute" />
              <p className="text-base font-medium text-ink">No conversations yet</p>
              <p className="mt-xs text-sm text-body">
                Conversations will appear here once visitors start chatting
              </p>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-hairline">
            {conversations.map((conv) => (
              <div
                key={conv.id}
                className="cursor-pointer p-lg transition-colors hover:bg-canvas-soft"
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
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
