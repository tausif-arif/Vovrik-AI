"use client";

import { Search, Clock, MessageSquare, Loader2 } from "lucide-react";
import { Conversation } from "../../hooks/useConversationList";

interface ConversationSidebarProps {
  conversations: Conversation[];
  selectedConv: Conversation | null;
  onSelectConv: (conv: Conversation) => void;
  filter: "all" | "leads" | "low-rated";
  onFilterChange: (filter: "all" | "leads" | "low-rated") => void;
  search: string;
  onSearchChange: (search: string) => void;
  isLoading: boolean;
}

export function ConversationSidebar({
  conversations,
  selectedConv,
  onSelectConv,
  filter,
  onFilterChange,
  search,
  onSearchChange,
  isLoading,
}: ConversationSidebarProps) {
  return (
    <div
      className={`flex flex-col bg-canvas border-r border-hairline shrink-0 transition-all ${
        selectedConv ? "hidden md:flex md:w-80 lg:w-96" : "w-full md:w-80 lg:w-96"
      }`}
    >
      <div className="p-4 border-b border-hairline space-y-3 shrink-0">
        <div className="flex items-center justify-between">
          <h1 className="text-lg font-bold text-ink">Visitor Inquiries</h1>
          <span className="rounded-full bg-canvas-soft-2 px-2 py-0.5 text-xs font-semibold text-mute">
            {conversations.length}
          </span>
        </div>

        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-mute" />
          <input
            type="text"
            placeholder="Search visitor ID or session..."
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            className="w-full h-9 rounded-sm bg-canvas-soft pl-9 pr-3 text-xs text-ink placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/20 shadow-level-2 transition-all"
          />
        </div>

        <div className="flex gap-1.5 pt-1">
          {[
            { id: "all", label: "All Sessions" },
            { id: "leads", label: "Leads" },
            { id: "low-rated", label: "Needs Review" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => onFilterChange(tab.id as any)}
              className={`rounded-sm px-2.5 py-1 text-xs font-semibold transition-all cursor-pointer ${
                filter === tab.id
                  ? "bg-primary text-on-primary shadow-level-2"
                  : "bg-canvas-soft text-body hover:text-ink hover:bg-canvas-soft-2"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto divide-y divide-hairline">
        {isLoading ? (
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-mute" />
          </div>
        ) : conversations.length === 0 ? (
          <div className="p-8 text-center">
            <MessageSquare className="h-8 w-8 text-mute mx-auto mb-2" />
            <p className="text-xs font-bold text-ink">No sessions found</p>
            <p className="text-[11px] text-body mt-1">
              Conversations will appear here as visitors chat with your agent.
            </p>
          </div>
        ) : (
          conversations.map((conv) => {
            const isSelected = selectedConv?.id === conv.id;
            return (
              <div
                key={conv.id}
                onClick={() => onSelectConv(conv)}
                className={`p-3.5 cursor-pointer transition-colors ${
                  isSelected ? "bg-primary-subtle/50" : "hover:bg-canvas-soft"
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs font-bold text-ink">
                      {conv.visitor ? `Visitor ${conv.visitor}` : `Visitor #${conv.id.slice(0, 6)}`}
                    </span>
                    {conv.messages > 3 && (
                      <span className="rounded-full bg-success-subtle text-success px-1.5 py-0.2 text-[9px] font-bold">
                        Lead
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] text-mute flex items-center gap-0.5">
                    <Clock className="h-2.5 w-2.5" />
                    {new Date(conv.created_at || Date.now()).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </span>
                </div>

                <p className="text-[11px] text-body line-clamp-1">
                  {conv.messages} messages exchanged with Autonomous Assistant
                </p>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

export default ConversationSidebar;
