"use client";

import { CheckCircle2, Circle, ArrowRight, MessageSquare, BookOpen, Palette, Globe, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";

interface ChecklistItem {
  id: string;
  title: string;
  description: string;
  completed: boolean;
  path: string;
  icon: React.ReactNode;
}

interface AttentionItem {
  id: string;
  type: "unanswered" | "low-rated" | "lead";
  title: string;
  description: string;
  count: number;
  path: string;
}

export default function HomeScreen() {
  const router = useRouter();

  const { data: statsData, isLoading: isStatsLoading } = useQuery({
    queryKey: ["overview"],
    queryFn: () => fetchApi("/admin/overview"),
  });
  
  const { data: insights, isLoading: isInsightsLoading } = useQuery({
    queryKey: ["insights"],
    queryFn: () => fetchApi("/admin/insights"),
  });
  
  const isLoading = isStatsLoading || isInsightsLoading;

  const checklist: ChecklistItem[] = [
    {
      id: "1",
      title: "Add catalog items",
      description: "Upload your products or services",
      completed: statsData?.documents > 0 || false,
      path: "/dashboard/train",
      icon: <BookOpen className="h-5 w-5" />,
    },
    {
      id: "2",
      title: "Customize your agent",
      description: "Set colors, logo, and greeting",
      completed: true,
      path: "/dashboard/design",
      icon: <Palette className="h-5 w-5" />,
    },
    {
      id: "3",
      title: "Configure domains",
      description: "Add allowed domains for your widget",
      completed: statsData?.domains > 0 || false,
      path: "/dashboard/settings",
      icon: <Globe className="h-5 w-5" />,
    },
  ];



  const stats = [
    { label: "Conversations", value: statsData?.conversations?.toString() || "0", change: "Total chats" },
    { label: "Documents", value: statsData?.documents?.toString() || "0", change: "Indexed documents" },
    { label: "Tokens Used", value: statsData?.tokens?.toLocaleString() || "0", change: "Total usage" },
  ];

  const allComplete = checklist.every((item) => item.completed);

  return (
    <div className="flex h-full flex-col overflow-hidden">
      {/* Header */}
      <div className="border-b border-hairline bg-canvas p-lg">
        <h1 className="text-display-md text-ink">Home</h1>
        <p className="mt-xs text-sm text-body">Welcome to your Smart Agent dashboard</p>
      </div>

      {/* Content - scrollable */}
      <div className="flex-1 overflow-y-auto p-lg">
        {isLoading ? (
          <div className="flex justify-center p-4xl"><Loader2 className="w-8 h-8 animate-spin text-link" /></div>
        ) : (
          <div className="mx-auto max-w-4xl space-y-lg">
            {/* Setup Checklist */}
            {!allComplete && (
              <div className="rounded-lg border border-hairline bg-canvas p-lg">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg font-semibold text-ink">Get started</h2>
                    <p className="mt-xs text-sm text-body">
                      Complete these steps to go live
                    </p>
                  </div>
                  <span className="text-sm text-mute">
                    {checklist.filter((i) => i.completed).length}/{checklist.length}
                  </span>
                </div>

                <div className="mt-lg space-y-sm">
                  {checklist.map((item) => (
                    <button
                      key={item.id}
                      onClick={() => router.push(item.path)}
                      className="group flex w-full items-center gap-md rounded-sm border border-hairline bg-canvas p-md transition-colors hover:border-hairline-strong hover:bg-canvas-soft"
                    >
                      {item.completed ? (
                        <CheckCircle2 className="h-5 w-5 flex-shrink-0 text-link" />
                      ) : (
                        <Circle className="h-5 w-5 flex-shrink-0 text-mute" />
                      )}
                      <div className="flex-shrink-0 text-mute">{item.icon}</div>
                      <div className="flex-1 text-left">
                        <p className="text-sm font-medium text-ink">{item.title}</p>
                        <p className="text-xs text-body">{item.description}</p>
                      </div>
                      <ArrowRight className="h-4 w-4 flex-shrink-0 text-mute transition-transform group-hover:translate-x-1" />
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Stats */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-md">
              {stats.map((stat, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-hairline bg-canvas p-md"
                >
                  <p className="text-xs text-mute">{stat.label}</p>
                  <p className="mt-xs text-display-sm text-ink">{stat.value}</p>
                  <p className="mt-xxs text-xs text-body">{stat.change}</p>
                </div>
              ))}
            </div>

            {/* Needs Attention (Insights) */}
            {insights && insights.length > 0 && (
              <div className="rounded-lg border border-hairline bg-canvas p-lg">
                <div className="flex items-center gap-sm">
                  <h2 className="text-lg font-semibold text-ink">Smart Insights</h2>
                  <span className="rounded bg-link/10 px-xs py-xxs text-[10px] font-bold text-link uppercase tracking-wider">AI Generated</span>
                </div>
                <p className="mt-xs text-sm text-body">
                  Computed from your conversation data
                </p>

                <div className="mt-lg space-y-sm">
                  {insights.map((item: any) => (
                      <button
                        key={item.id}
                        onClick={() => router.push(item.path)}
                        className="group flex w-full items-center gap-md rounded-sm border border-hairline bg-canvas p-md transition-colors hover:border-hairline-strong hover:bg-canvas-soft"
                      >
                        <div className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full ${item.severity === 'high' ? 'bg-error-soft' : 'bg-warning-soft'}`}>
                          <span className={`text-sm font-semibold ${item.severity === 'high' ? 'text-error-deep' : 'text-warning-deep'}`}>
                            {item.count}
                          </span>
                        </div>
                        <div className="flex-1 text-left">
                          <p className="text-sm font-medium text-ink">{item.title}</p>
                          <p className="text-xs text-body">{item.description}</p>
                        </div>
                        <ArrowRight className="h-4 w-4 flex-shrink-0 text-mute transition-transform group-hover:translate-x-1" />
                      </button>
                    ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
