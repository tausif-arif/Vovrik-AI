"use client";

import { MessageSquare, Zap, Users, ShoppingBag, ArrowUpRight, ArrowDownRight } from "lucide-react";

interface KpiGridProps {
  conversations: number;
  conversationsLast7d?: number;
  conversationsPrev7d?: number;
  resolutionRate: string;
  leads: number;
  offerings: number;
  docs: number;
}

export function KpiGrid({
  conversations,
  conversationsLast7d = 0,
  conversationsPrev7d = 0,
  resolutionRate,
  leads,
  offerings,
  docs,
}: KpiGridProps) {
  let trendLabel = "No sessions yet";
  let trendClass = "text-mute";
  let TrendIcon: typeof ArrowUpRight | null = null;

  if (conversations > 0) {
    if (conversationsPrev7d > 0) {
      const pct = Math.round(((conversationsLast7d - conversationsPrev7d) / conversationsPrev7d) * 100);
      trendLabel = `${pct >= 0 ? "+" : ""}${pct}% vs last week`;
      trendClass = pct >= 0 ? "text-success" : "text-body";
      TrendIcon = pct >= 0 ? ArrowUpRight : ArrowDownRight;
    } else if (conversationsLast7d > 0) {
      trendLabel = `${conversationsLast7d} this week`;
      trendClass = "text-success";
      TrendIcon = ArrowUpRight;
    } else {
      trendLabel = "0 this week";
    }
  }

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 md:gap-5">
      <div className="rounded-lg bg-canvas p-4 md:p-5 shadow-level-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-mute">Visitor Sessions</span>
          <div className="rounded-sm bg-primary-subtle p-1.5 text-primary">
            <MessageSquare className="h-4 w-4" />
          </div>
        </div>
        <div className="mt-3">
          <div className="text-2xl md:text-3xl font-bold text-ink">{conversations}</div>
          <div className={`mt-1 flex items-center gap-1 text-[11px] font-medium ${trendClass}`}>
            {TrendIcon ? <TrendIcon className="h-3 w-3" /> : null}
            <span>{trendLabel}</span>
          </div>
        </div>
      </div>

      <div className="rounded-lg bg-canvas p-4 md:p-5 shadow-level-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-mute">Resolution Rate</span>
          <div className="rounded-sm bg-success-subtle p-1.5 text-success">
            <Zap className="h-4 w-4" />
          </div>
        </div>
        <div className="mt-3">
          <div className="text-2xl md:text-3xl font-bold text-ink">{resolutionRate}</div>
          <p className="mt-1 text-[11px] font-medium text-body">Autonomous resolution</p>
        </div>
      </div>

      <div className="rounded-lg bg-canvas p-4 md:p-5 shadow-level-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-mute">High-Intent Leads</span>
          <div className="rounded-sm bg-canvas-soft-2 p-1.5 text-ink">
            <Users className="h-4 w-4" />
          </div>
        </div>
        <div className="mt-3">
          <div className="text-2xl md:text-3xl font-bold text-ink">{leads}</div>
          <p className="mt-1 text-[11px] font-medium text-body">Captured in live dialogue</p>
        </div>
      </div>

      <div className="rounded-lg bg-canvas p-4 md:p-5 shadow-level-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-mute">Catalog Synced</span>
          <div className="rounded-sm bg-canvas-soft-2 p-1.5 text-ink">
            <ShoppingBag className="h-4 w-4" />
          </div>
        </div>
        <div className="mt-3">
          <div className="text-2xl md:text-3xl font-bold text-ink">{offerings}</div>
          <p className="mt-1 text-[11px] font-medium text-body">{docs} knowledge documents</p>
        </div>
      </div>
    </div>
  );
}

export default KpiGrid;
