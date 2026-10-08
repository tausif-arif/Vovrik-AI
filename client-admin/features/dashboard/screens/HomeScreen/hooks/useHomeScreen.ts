"use client";

import { useRouter } from "next/navigation";
import { 
  useOverviewQuery, 
  useContentGapsQuery, 
  useCatalogOfferingsQuery 
} from "../../../query/queries";
import { useConversationsQuery } from "../../../../conversations/query/queries";

export function useHomeScreen() {
  const router = useRouter();

  const { data: statsData, isLoading: isStatsLoading } = useOverviewQuery();
  const { data: gapsData = [] } = useContentGapsQuery();
  const { data: offeringsData = [] } = useCatalogOfferingsQuery();
  const { data: conversationsData = [], isLoading: isConversationsLoading } = useConversationsQuery();

  const totalConversations = statsData?.conversations ?? 0;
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
      totalDocs,
      totalOfferings,
      resolutionRate,
      leadsCaptured,
    },
    conversations: conversationsData,
    gaps: gapsData,
    navigateTo,
    isLoading: isStatsLoading || isConversationsLoading,
  };
}
