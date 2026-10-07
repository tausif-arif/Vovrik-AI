"use client";

import { ChevronRight, Clock } from "lucide-react";

interface RecentInquiriesProps {
  onViewAll: () => void;
  onSelectConversation: (id: string) => void;
}

const SAMPLE_INQUIRIES = [
  {
    id: "conv-1",
    visitor: "Visitor #4812",
    query: "Do you offer automated billing integration for Shopify stores?",
    response: "Yes! We support native one-click Shopify and Stripe billing hooks with real-time sync.",
    intent: "Feature / Sales",
    time: "3m ago",
    lead: true,
  },
  {
    id: "conv-2",
    visitor: "Visitor #4809",
    query: "What is your onboarding timeline for a team of 25 agents?",
    response: "Standard provisioning takes less than 5 minutes. You can crawl your site or upload PDF docs.",
    intent: "Pricing / Timing",
    time: "18m ago",
    lead: false,
  },
  {
    id: "conv-3",
    visitor: "Visitor #4801",
    query: "Can the widget be customized to match our dark navy brand palette?",
    response: "Absolutely. In Widget Studio you can customize colors, launcher icons, greeting chips, and positioning.",
    intent: "Branding",
    time: "42m ago",
    lead: false,
  },
];

export function RecentInquiries({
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
        <button
          onClick={onViewAll}
          className="flex items-center gap-1 text-xs font-semibold text-ink hover:text-body transition-colors cursor-pointer"
        >
          <span>View All</span>
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="space-y-3">
        {SAMPLE_INQUIRIES.map((item) => (
          <div
            key={item.id}
            onClick={() => onSelectConversation(item.id)}
            className="p-4 rounded-md bg-canvas-soft hover:bg-canvas-soft-2 transition-all cursor-pointer shadow-level-1 group"
          >
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-ink">{item.visitor}</span>
                <span className="rounded-full bg-canvas px-2 py-0.5 text-[10px] font-medium text-body shadow-level-1">
                  {item.intent}
                </span>
                {item.lead && (
                  <span className="rounded-full bg-success-subtle text-success px-2 py-0.5 text-[10px] font-semibold">
                    Lead Captured
                  </span>
                )}
              </div>
              <span className="text-[11px] text-mute flex items-center gap-1">
                <Clock className="h-3 w-3" /> {item.time}
              </span>
            </div>

            <p className="text-xs font-medium text-ink leading-relaxed">
              "{item.query}"
            </p>
            <p className="mt-1.5 text-xs text-body line-clamp-2 leading-relaxed">
              {item.response}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

export default RecentInquiries;
