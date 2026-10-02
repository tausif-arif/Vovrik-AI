/**
 * Dashboard screen.
 *
 * Tab and selection state live here as local UI state (RULES.frontend 13) and data
 * comes from `useDashboard`, so this file is only composition and rendering.
 */
"use client";

import Link from "next/link";
import { useState } from "react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { useSession } from "../../../auth/hooks/useSession";
import type { ContentGap, Conversation, UsageRecord } from "../../api/dashboardApi";
import { useDashboard } from "../../hooks/useDashboard";
import { AgentTab } from "../AgentTab";
import { CatalogTab } from "../CatalogTab";
import { DomainsTab } from "../DomainsTab";
import { FeedbackTab } from "../FeedbackTab";
import { KnowledgeTab } from "../KnowledgeTab";
import { LeadsTab } from "../LeadsTab";
import { TracesTab } from "../TracesTab";
import { OnboardingFlow } from "../OnboardingFlow";

type Tab =
  | "agent"
  | "knowledge"
  | "traces"
  | "conversations"
  | "catalog"
  | "domains"
  | "leads"
  | "feedback"
  | "gaps"
  | "usage";

// Tabs in order of how often a client needs them during onboarding and daily use.
const tabs: { id: Tab; label: string }[] = [
  { id: "agent", label: "My agent" },
  { id: "knowledge", label: "Knowledge" },
  { id: "catalog", label: "Catalog" },
  { id: "domains", label: "Domains" },
  { id: "leads", label: "Leads" },
  { id: "feedback", label: "Feedback" },
  { id: "traces", label: "Traces" },
  { id: "conversations", label: "Conversations" },
  { id: "gaps", label: "Content gaps" },
  { id: "usage", label: "Usage" },
];

export function DashboardScreen() {
  const { user, initialising, signOut } = useSession();
  const dashboard = useDashboard(user !== null);
  const [tab, setTab] = useState<Tab>("agent");

  // Gate before the data hooks fire. Rendering the dashboard while signed out used to
  // fire six API calls that all 401'd, so the page filled with "an access token is
  // required" instead of offering a way to sign in.
  if (initialising) {
    return (
      <main className="flex flex-1 items-center justify-center">
        <p className="text-sm text-mute">Checking your session...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-4 px-4">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">
          You are signed out
        </h1>
        <p className="text-sm text-mute">
          Sign in with the account your agency set up for you.
        </p>
        <Link href="/login">
          <Button>Sign in</Button>
        </Link>
      </main>
    );
  }

  return (
    <main className="flex min-h-screen bg-canvas-soft">
      {dashboard.agent.data && !dashboard.agent.data.ready ? (
        <div className="flex-1 overflow-auto bg-canvas">
          <header className="border-b border-hairline bg-canvas flex justify-between items-center px-6 py-4">
            <Eyebrow>Setup Agent</Eyebrow>
            <div className="flex gap-4 items-center">
               <span className="text-sm text-mute">{user?.email}</span>
               <Button size="sm" variant="ghost" onClick={signOut}>Log out</Button>
            </div>
          </header>
          <OnboardingFlow />
        </div>
      ) : (
        <div className="flex w-full">
          {/* Sidebar */}
          <aside className="w-64 flex-shrink-0 border-r border-hairline bg-canvas flex flex-col h-screen overflow-y-auto">
            <div className="flex items-center justify-between p-6">
              <Eyebrow>Smart Agent</Eyebrow>
            </div>
            
            <nav className="flex flex-col gap-1 px-3">
              <p className="px-3 pb-2 pt-4 text-xs font-medium text-mute tracking-widest uppercase">Agent</p>
              {tabs.filter(t => ["agent", "knowledge", "catalog", "domains"].includes(t.id)).map((item) => (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors ${
                    tab === item.id
                      ? "bg-canvas-soft-2 font-medium text-ink border-l-2 border-primary"
                      : "text-body hover:bg-canvas-soft hover:text-ink border-l-2 border-transparent"
                  }`}
                >
                  {item.label}
                </button>
              ))}

              <p className="px-3 pb-2 pt-6 text-xs font-medium text-mute tracking-widest uppercase">Inbox</p>
              {tabs.filter(t => ["leads", "feedback", "conversations"].includes(t.id)).map((item) => (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors ${
                    tab === item.id
                      ? "bg-canvas-soft-2 font-medium text-ink border-l-2 border-primary"
                      : "text-body hover:bg-canvas-soft hover:text-ink border-l-2 border-transparent"
                  }`}
                >
                  {item.label}
                </button>
              ))}

              <p className="px-3 pb-2 pt-6 text-xs font-medium text-mute tracking-widest uppercase">Analytics</p>
              {tabs.filter(t => ["traces", "gaps", "usage"].includes(t.id)).map((item) => (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors ${
                    tab === item.id
                      ? "bg-canvas-soft-2 font-medium text-ink border-l-2 border-primary"
                      : "text-body hover:bg-canvas-soft hover:text-ink border-l-2 border-transparent"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </nav>

            <div className="mt-auto p-6 flex flex-col gap-3">
               <span className="text-xs text-mute truncate">{user?.email}</span>
               <Button size="sm" variant="ghost" className="w-full justify-start" onClick={signOut}>Log out</Button>
            </div>
          </aside>

          {/* Main Content */}
          <div className="flex-1 flex flex-col h-screen overflow-hidden">
            <header className="border-b border-hairline bg-canvas shrink-0">
              <div className="flex h-16 items-center justify-between px-8">
                <h2 className="text-lg font-semibold text-ink">{tabs.find(t => t.id === tab)?.label}</h2>
                <Button
                  size="sm"
                  variant="secondary"
                  loading={dashboard.loading}
                  onClick={dashboard.refetchAll}
                >
                  Refresh
                </Button>
              </div>
            </header>
            
            <main className="flex-1 overflow-y-auto px-8 py-8">
              <div className="mx-auto w-full max-w-5xl">
                {dashboard.overview.error ? (
                  <Card className="border border-error mb-6">
                    <p className="text-error-deep">{dashboard.overview.error}</p>
                  </Card>
                ) : null}

                {tab === "agent" ? (
                  <AgentTab onSaved={dashboard.refetchAll} />
                ) : null}
                {tab === "knowledge" ? (
                  <KnowledgeTab onChanged={dashboard.refetchAll} />
                ) : null}
                {tab === "traces" ? <TracesTab /> : null}
                {tab === "conversations" ? (
                  <ConversationsTab
                    data={dashboard.conversations.data}
                    loading={dashboard.conversations.loading}
                    error={dashboard.conversations.error}
                  />
                ) : null}
                {tab === "catalog" ? (
                  <CatalogTab
                    data={dashboard.catalog.data}
                    loading={dashboard.catalog.loading}
                    error={dashboard.catalog.error}
                    onChanged={dashboard.catalog.refetch}
                  />
                ) : null}
                {tab === "domains" ? <DomainsTab /> : null}
                {tab === "leads" ? (
                  <LeadsTab
                    data={dashboard.leads.data}
                    loading={dashboard.leads.loading}
                    error={dashboard.leads.error}
                  />
                ) : null}
                {tab === "feedback" ? (
                  <FeedbackTab
                    data={dashboard.feedback.data}
                    loading={dashboard.feedback.loading}
                    error={dashboard.feedback.error}
                  />
                ) : null}
                {tab === "gaps" ? (
                  <GapsTab
                    data={dashboard.contentGaps.data}
                    loading={dashboard.contentGaps.loading}
                    error={dashboard.contentGaps.error}
                  />
                ) : null}
                {tab === "usage" ? (
                  <UsageTab
                    data={dashboard.usage.data}
                    loading={dashboard.usage.loading}
                    error={dashboard.usage.error}
                  />
                ) : null}
              </div>
            </main>
          </div>
        </div>
      )}
    </main>
  );
}

/* ── tabs ──────────────────────────────────────────────────────────────────
   Kept in this file rather than extracted per RULES.frontend 7: they share the
   loading/empty/error contract and none has independent state or reuse yet. */

type TabProps<T> = {
  data: T[] | null;
  loading: boolean;
  error: string | null;
};

/** Shared loading / empty / error contract, so every tab behaves the same way. */
export function TableShell<T>({
  data,
  loading,
  error,
  empty,
  children,
}: TabProps<T> & { empty: string; children: (rows: T[]) => React.ReactNode }) {
  if (error) return <p className="text-sm text-error-deep">{error}</p>;
  if (loading) return <p className="text-sm text-mute">Loading…</p>;
  if (!data || data.length === 0) {
    return <EmptyState message={empty} />;
  }
  return <>{children(data)}</>;
}

export function EmptyState({ message }: { message: string }) {
  return (
    <Card soft className="flex flex-col items-center gap-2 py-16 text-center">
      <p className="text-base text-body">{message}</p>
    </Card>
  );
}


function ConversationsTab(props: TabProps<Conversation>) {
  return (
    <TableShell {...props} empty="No conversations yet. They appear here once a visitor messages your widget.">
      {(rows) => (
        <Card className="overflow-hidden !p-0">
          <table className="w-full text-sm">
            <thead className="bg-canvas-soft">
              <tr>
                <Th>Conversation</Th>
                <Th>Visitor</Th>
                <Th>Messages</Th>
                <Th>Status</Th>
                <Th>Last activity</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-t border-hairline">
                  <Td mono>{row.id.slice(0, 8)}</Td>
                  <Td mono>{row.visitor ?? "—"}</Td>
                  <Td>{row.messages}</Td>
                  <Td>
                    <span className="rounded-full bg-canvas-soft px-2 py-1 text-xs text-body">
                      {row.locale}
                    </span>
                  </Td>
                  <Td>{formatDate(row.last_activity_at ?? row.created_at)}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </TableShell>
  );
}


function GapsTab(props: TabProps<ContentGap>) {
  return (
    <TableShell {...props} empty="No content gaps. Every question so far has been answered from your knowledge base.">
      {(rows) => (
        <div className="flex flex-col gap-3">
          {rows.map((row) => (
            <Card key={row.id} soft>
              <div className="flex items-start justify-between gap-4">
                <p className="text-base text-ink">{row.query}</p>
                {/* Sorted by occurrence count on the server */}
                <span className="shrink-0 rounded-full bg-link-bg-soft px-3 py-1 text-sm text-link-deep">
                  {row.occurrences}×
                </span>
              </div>
              <p className="mt-2 text-sm text-mute">
                Last asked {formatDate(row.last_seen_at)}
              </p>
              
              {/* Dynamic recommendation based on simple heuristic */}
              <div className="mt-4 pt-4 border-t border-hairline flex items-center justify-between">
                <p className="text-sm font-medium text-ink">
                  <span className="text-primary mr-2">💡 Suggestion:</span>
                  {(row.query.toLowerCase().includes("cost") || row.query.toLowerCase().includes("price") || row.query.toLowerCase().includes("how much")) 
                    ? "Add pricing information to your Catalog."
                    : (row.query.toLowerCase().includes("hour") || row.query.toLowerCase().includes("open") || row.query.toLowerCase().includes("when"))
                    ? "Create a Knowledge document with your visiting hours."
                    : "Add this topic to your Knowledge base."}
                </p>
                <Button size="sm" variant="secondary" onClick={() => window.location.hash = "#knowledge"}>
                  {(row.query.toLowerCase().includes("cost") || row.query.toLowerCase().includes("price") || row.query.toLowerCase().includes("how much")) 
                    ? "+ Update Catalog"
                    : "+ Add Knowledge"}
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </TableShell>
  );
}

function UsageTab(props: TabProps<UsageRecord>) {
  return (
    <TableShell {...props} empty="No model calls yet.">
      {(rows) => (
        <Card className="overflow-hidden !p-0">
          <table className="w-full text-sm">
            <thead className="bg-canvas-soft">
              <tr>
                <Th>Model</Th>
                <Th>Input</Th>
                <Th>Output</Th>
                <Th>Cost</Th>
                <Th>Latency</Th>
                <Th>When</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-t border-hairline">
                  <Td mono>{row.model}</Td>
                  <Td>{row.input_tokens.toLocaleString()}</Td>
                  <Td>{row.output_tokens.toLocaleString()}</Td>
                  <Td>${row.cost_usd.toFixed(5)}</Td>
                  <Td>{row.latency_ms ? `${row.latency_ms} ms` : "—"}</Td>
                  <Td>{formatDate(row.created_at)}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </TableShell>
  );
}


/* ── table chrome ────────────────────────────────────────────────────────────
   `ex-data-table-cell`: mono-caps header on canvas-soft, body-sm cells, hairline
   row borders. */

function Th({ children }: { children: React.ReactNode }) {
  return (
    <th className="label-mono px-3 py-2.5 text-left font-normal uppercase tracking-wide text-mute">
      {children}
    </th>
  );
}

export { Th };

function Td({
  children,
  mono,
  strong,
}: {
  children: React.ReactNode;
  mono?: boolean;
  strong?: boolean;
}) {
  return (
    <td
      className={`px-3 py-2.5 ${mono ? "font-mono text-xs" : ""} ${strong ? "font-medium text-ink" : "text-body"}`}
    >
      {children}
    </td>
  );
}

export { Td };

function formatDate(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
