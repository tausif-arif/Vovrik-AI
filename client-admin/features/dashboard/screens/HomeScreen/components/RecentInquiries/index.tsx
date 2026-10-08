"use client";

import { ChevronRight, Clock, MessageSquare } from "lucide-react";
import type { Conversation } from "../../../../../conversations/query/queries";

interface RecentInquiriesProps {
  conversations?: Conversation[];
  onViewAll: () => void;
  onSelectConversation: (id: string) => void;
}

export function RecentInquiries({
  conversations = [],
  onViewAll,
  onSelectConversation,
}: RecentInquiriesProps) {
  return (
    <div className="rounded-lg bg-canvas p-5 md:p-6 shadow-level-2">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-base font-bold text-ink">Recent Visitor Inquiries</h2>
          <p className="text-xs text-mute mt-0.5">Real-time interactions handled autonomously on your site</p>
        </div>
        {conversations.length > 0 && (
          <button
            onClick={onViewAll}
            className="flex items-center gap-1 text-xs font-semibold text-ink hover:text-body transition-colors cursor-pointer"
          >
            <span>View All</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {conversations.length === 0 ? (
        <div className="py-8 px-4 text-center rounded-md bg-canvas-soft border border-dashed border-border/60 flex flex-col items-center justify-center">
          <div className="h-9 w-9 rounded-full bg-canvas flex items-center justify-center mb-2 text-mute shadow-level-1">
            <MessageSquare className="h-4 w-4" />
          </div>
          <p className="text-sm font-semibold text-ink">No visitor inquiries yet</p>
          <p className="text-xs text-mute mt-1 max-w-sm">
            When visitors chat with your AI assistant on your website, their questions and leads will appear here in real time.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {conversations.slice(0, 5).map((item) => (
            <div
              key={item.id}
              onClick={() => onSelectConversation(item.id)}
              className="p-4 rounded-md bg-canvas-soft hover:bg-canvas-soft-2 transition-all cursor-pointer shadow-level-1 group"
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-ink">
                    {item.visitor ? `Visitor #${item.visitor}` : "Visitor"}
                  </span>
                  <span className="rounded-full bg-canvas px-2 py-0.5 text-[10px] font-medium text-body shadow-level-1 capitalize">
                    {item.channel || "widget"}
                  </span>
                  {item.feedback_state === "submitted" && (
                    <span className="rounded-full bg-success-subtle text-success px-2 py-0.5 text-[10px] font-semibold">
                      Feedback
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-mute flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  {item.last_activity_at
                    ? new Date(item.last_activity_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
                    : "Recently"}
                </span>
              </div>

              <p className="text-xs font-medium text-ink leading-relaxed">
                {item.messages ? `${item.messages} message${item.messages > 1 ? "s" : ""}` : "New conversation"}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default RecentInquiries;
