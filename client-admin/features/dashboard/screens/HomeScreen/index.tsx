"use client";

import { useHomeScreen } from "./hooks/useHomeScreen";
import { OverviewHeader } from "./components/OverviewHeader";
import { KpiGrid } from "./components/KpiGrid";
import { RecentInquiries } from "./components/RecentInquiries";
import { KnowledgeGapAlert } from "./components/KnowledgeGapAlert";

export function HomeScreen() {
  const {
    stats,
    conversations,
    gaps,
    navigateTo,
  } = useHomeScreen();

  return (
    <div className="min-h-full bg-canvas-soft text-ink font-sans">
      <OverviewHeader onTestAgent={() => navigateTo("/dashboard/playground")} />

      <div className="max-w-5xl mx-auto p-6 md:p-8 space-y-6">
        <KpiGrid
          conversations={stats.totalConversations}
          resolutionRate={stats.resolutionRate}
          leads={stats.leadsCaptured}
          offerings={stats.totalOfferings}
          docs={stats.totalDocs}
        />

        <RecentInquiries
          conversations={conversations}
          onViewAll={() => navigateTo("/dashboard/conversations")}
          onSelectConversation={() => navigateTo("/dashboard/conversations")}
        />

        <KnowledgeGapAlert
          gaps={gaps}
          onManageKnowledge={() => navigateTo("/dashboard/train")}
          onTeachAgent={() => navigateTo("/dashboard/train")}
        />
      </div>
    </div>
  );
}

export default HomeScreen;
