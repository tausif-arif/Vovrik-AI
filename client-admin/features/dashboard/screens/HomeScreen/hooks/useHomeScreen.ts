"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  useOverviewQuery,
  useContentGapsQuery,
  useCatalogOfferingsQuery,
} from "../../../query/queries";
import { useConversationsQuery } from "../../../../conversations/query/queries";

export function useHomeScreen() {
  const router = useRouter();

  const {
    data: statsData,
    isLoading: isStatsLoading,
    isFetchedAfterMount: isStatsFresh,
  } = useOverviewQuery();
  const { data: gapsData = [] } = useContentGapsQuery();
  const { data: offeringsData = [] } = useCatalogOfferingsQuery();
  const { data: conversationsData = [], isLoading: isConversationsLoading } = useConversationsQuery();

  const needsSetup =
    isStatsFresh &&
    typeof statsData?.documents === "number" &&
    statsData.documents === 0;

  useEffect(() => {
    if (needsSetup) {
      router.replace("/onboarding");
    }
  }, [needsSetup, router]);

  const totalConversations = statsData?.conversations ?? 0;
  const conversationsLast7d = statsData?.conversations_last_7d ?? 0;
  const conversationsPrev7d = statsData?.conversations_prev_7d ?? 0;
  const totalDocs = statsData?.documents ?? 0;
  const totalOfferings = statsData?.offerings ?? offeringsData?.length ?? 0;
  const resolutionRate = statsData?.resolution_rate ?? "0%";
  const leadsCaptured = statsData?.leads ?? 0;

  const navigateTo = (path: string) => {
    router.push(path);
  };

  return {
    stats: {
      totalConversations,
      conversationsLast7d,
      conversationsPrev7d,
      totalDocs,
      totalOfferings,
      resolutionRate,
      leadsCaptured,
    },
    conversations: conversationsData,
    gaps: gapsData,
    navigateTo,
    isLoading: isStatsLoading || isConversationsLoading,
    isCheckingSetup: !isStatsFresh || needsSetup,
  };
}
