/**
 * Dashboard server state.
 *
 * This hook owns fetch, loading and error state for the dashboard. The screen
 * renders; it does not orchestrate. Refetch is exposed because every tab is
 * read-only and a manual refresh is the expected behaviour for data that changes
 * as visitors talk to the widget.
 */
"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError } from "../../../shared/api/client";
import {
  fetchApiKeys,
  fetchCatalog,
  fetchContentGaps,
  fetchConversations,
  fetchDomains,
  fetchFeedback,
  fetchKnowledge,
  fetchLeads,
  fetchOverview,
  fetchAgent,
  fetchUsage,
  type ApiKey,
  type CatalogItem,
  type ContentGap,
  type Conversation,
  type Document,
  type Feedback,
  type Lead,
  type Overview,
  type AgentConfig,
  type TenantDomain,
  type UsageRecord,
} from "../api/dashboardApi";

type Async<T> = { data: T | null; loading: boolean; error: string | null };

function useAsyncResource<T>(load: () => Promise<T>, enabled: boolean = true) {
  const [state, setState] = useState<Async<T>>({
    data: null,
    loading: enabled,
    error: null,
  });
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    if (!enabled) {
      setState({ data: null, loading: false, error: null });
      return;
    }
    let cancelled = false;
    setState((prev) => ({ ...prev, loading: true, error: null }));
    load()
      .then((data) => {
        if (!cancelled) setState({ data, loading: false, error: null });
      })
      .catch((caught) => {
        if (cancelled) return;
        setState({
          data: null,
          loading: false,
          error: caught instanceof ApiError ? caught.message : "Could not load this data.",
        });
      });
    return () => {
      cancelled = true;
    };
  }, [load, reloadToken, enabled]);

  const refetch = useCallback(() => {
    if (!enabled) return;
    setState((prev) => ({ ...prev, loading: true, error: null }));
    setReloadToken((t) => t + 1);
  }, [enabled]);

  return { ...state, refetch };
}

export function useDashboard(enabled: boolean = true) {
  const overview = useAsyncResource<Overview>(fetchOverview, enabled);
  const conversations = useAsyncResource<Conversation[]>(fetchConversations, enabled);
  const knowledge = useAsyncResource<Document[]>(fetchKnowledge, enabled);
  const contentGaps = useAsyncResource<ContentGap[]>(fetchContentGaps, enabled);
  const usage = useAsyncResource<UsageRecord[]>(fetchUsage, enabled);
  const apiKeys = useAsyncResource<ApiKey[]>(fetchApiKeys, enabled);
  const catalog = useAsyncResource<CatalogItem[]>(fetchCatalog, enabled);
  const domains = useAsyncResource<TenantDomain[]>(fetchDomains, enabled);
  const leads = useAsyncResource<Lead[]>(fetchLeads, enabled);
  const feedback = useAsyncResource<Feedback[]>(fetchFeedback, enabled);
  const agent = useAsyncResource<AgentConfig>(fetchAgent, enabled);

  const refetchAll = useCallback(() => {
    overview.refetch();
    conversations.refetch();
    knowledge.refetch();
    contentGaps.refetch();
    usage.refetch();
    apiKeys.refetch();
    catalog.refetch();
    domains.refetch();
    leads.refetch();
    feedback.refetch();
    agent.refetch();
  }, [overview, conversations, knowledge, contentGaps, usage, apiKeys, catalog, domains, leads, feedback, agent]);

  return {
    overview,
    agent,
    conversations,
    knowledge,
    contentGaps,
    usage,
    apiKeys,
    catalog,
    domains,
    leads,
    feedback,
    refetchAll,
    loading: overview.loading,
  };
}
