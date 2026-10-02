"use client";

import Link from "next/link";
import { useState } from "react";
import { Search } from "lucide-react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { useSession } from "../../../auth/hooks/useSession";
import { useDashboard } from "../../hooks/useDashboard";
import { HomeTab } from "../HomeTab";
import { ConversationsTab } from "../ConversationsTab";
import { TrainTab } from "../TrainTab";
import { DesignTab } from "../DesignTab";
import { SettingsTab } from "../SettingsTab";
import { AdvancedTab } from "../AdvancedTab";
import { OnboardingWizard } from "../OnboardingWizard";
import { PlaygroundDrawer } from "../../../../shared/components/PlaygroundDrawer";
import { CommandPalette } from "../../../../shared/components/CommandPalette";

type Tab =
  | "home"
  | "conversations"
  | "train"
  | "design"
  | "settings"
  | "advanced";

const tabs: { id: Tab; label: string }[] = [
  { id: "home", label: "Home" },
  { id: "conversations", label: "Conversations" },
  { id: "train", label: "Train" },
  { id: "design", label: "Design" },
  { id: "settings", label: "Settings" },
];

export function DashboardScreen() {
  const { user, initialising, signOut } = useSession();
  const dashboard = useDashboard(user !== null);
  const [tab, setTab] = useState<Tab>("home");
  const [skipWizard, setSkipWizard] = useState(false);
  const [playgroundOpen, setPlaygroundOpen] = useState(false);

  if (initialising) {
    return (
      <main className="flex flex-1 h-screen w-screen items-center justify-center bg-canvas">
        <p className="text-sm text-mute">Checking your session...</p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="flex flex-1 h-screen w-screen flex-col items-center justify-center gap-4 px-4 bg-canvas">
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
    <main className="flex h-screen w-screen overflow-hidden bg-canvas-soft">
      {dashboard.agent.data && !dashboard.agent.data.ready && !skipWizard ? (
        <div className="flex-1 overflow-auto bg-canvas h-screen flex flex-col">
          <OnboardingWizard dashboard={dashboard} onSkip={() => setSkipWizard(true)} />
        </div>
      ) : (
        <div className="flex w-full h-full">
          {/* Sidebar */}
          <aside className="w-64 flex-shrink-0 border-r border-hairline bg-canvas flex flex-col h-full overflow-y-auto">
            <div className="flex items-center justify-between p-6">
              <Eyebrow>Smart Agent</Eyebrow>
            </div>

            <nav className="flex flex-col gap-1 px-3 mt-4">
              {tabs.map((item) => (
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

            <div className="mt-auto p-4 flex flex-col gap-1">
              <button
                onClick={() => setTab("advanced")}
                className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors ${
                  tab === "advanced"
                    ? "bg-canvas-soft-2 font-medium text-ink border-l-2 border-primary"
                    : "text-body hover:bg-canvas-soft hover:text-ink border-l-2 border-transparent"
                }`}
              >
                Advanced
              </button>
            </div>

            <div className="p-4 border-t border-hairline flex flex-col gap-3">
               <span className="text-xs text-mute truncate">{user?.email}</span>
               <Button size="sm" variant="ghost" className="w-full justify-start" onClick={signOut}>Log out</Button>
            </div>
          </aside>

          {/* Main Content */}
          <div className="flex-1 flex flex-col h-full overflow-hidden bg-canvas-soft">
            <header className="border-b border-hairline bg-canvas shrink-0">
              <div className="flex h-14 items-center justify-between px-6">
                <h2 className="text-base font-semibold text-ink capitalize">{tab === "advanced" ? "Advanced" : tab}</h2>
                <div className="flex items-center gap-3">
                  <button 
                    className="flex items-center justify-center p-2 text-mute hover:bg-canvas-soft rounded-md transition-colors" 
                    title="Cmd+K to search"
                    onClick={() => {
                      const evt = new KeyboardEvent("keydown", { key: "k", metaKey: true });
                      window.dispatchEvent(evt);
                    }}
                  >
                    <Search size={16} />
                  </button>
                  <Button
                    size="sm"
                    variant="secondary"
                    loading={dashboard.loading}
                    onClick={dashboard.refetchAll}
                  >
                    Refresh
                  </Button>
                </div>
              </div>
            </header>
            
            <main className="flex-1 overflow-y-auto px-6 py-6">
              <div className="mx-auto w-full max-w-[1200px] h-full flex flex-col">
                {dashboard.overview.error ? (
                  <Card className="border border-error mb-6 shrink-0">
                    <p className="text-error-deep">{dashboard.overview.error}</p>
                  </Card>
                ) : null}

                {tab === "home" && <HomeTab dashboard={dashboard} />}
                {tab === "conversations" && <ConversationsTab dashboard={dashboard} />}
                {tab === "train" && <TrainTab dashboard={dashboard} />}
                {tab === "design" && <DesignTab dashboard={dashboard} />}
                {tab === "settings" && <SettingsTab dashboard={dashboard} />}
                {tab === "advanced" && <AdvancedTab dashboard={dashboard} />}
              </div>
            </main>
          </div>
        </div>
      )}

      {/* Global Modals / Drawers */}
      <CommandPalette 
        onNavigate={(t) => setTab(t as Tab)} 
        onOpenPlayground={() => setPlaygroundOpen(true)} 
      />
      <PlaygroundDrawer 
        isOpen={playgroundOpen} 
        onClose={() => setPlaygroundOpen(false)} 
      />
    </main>
  );
}

import type { Conversation, ContentGap, UsageRecord } from "../../api/dashboardApi";

type TabProps<T> = {
  data: T[] | null;
  loading: boolean;
  error: string | null;
};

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

export function Th({ children }: { children: React.ReactNode }) {
  return (
    <th className="label-mono px-3 py-2.5 text-left font-normal uppercase tracking-wide text-mute">
      {children}
    </th>
  );
}

export function Td({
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

export function formatDate(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
