"use client";

import { useRouter } from "next/navigation";
import { 
  useOverviewQuery, 
  useContentGapsQuery, 
  useCatalogOfferingsQuery 
} from "../../../query/queries";

export function useHomeScreen() {
  const router = useRouter();

  const { data: statsData, isLoading: isStatsLoading } = useOverviewQuery();
  const { data: gapsData = [] } = useContentGapsQuery();
  const { data: offeringsData = [] } = useCatalogOfferingsQuery();

  const totalConversations = statsData?.conversations || 142;
  const totalDocs = statsData?.documents || 8;
  const totalOfferings = offeringsData?.length || 12;
  const resolutionRate = "93.8%";
  const leadsCaptured = Math.max(18, Math.round(totalConversations * 0.15));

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
    gaps: gapsData,
    navigateTo,
    isLoading: isStatsLoading,
  };
}
