"use client";

import { useState } from "react";
import { ShoppingBag, AlertCircle, BookOpen } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";
import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "../../../../lib/api";
import KnowledgeManager from "../../components/KnowledgeManager";
import CatalogManager from "../../components/CatalogManager";
import UnansweredGaps from "../../components/UnansweredGaps";

export function TrainScreen() {
  const [activeTab, setActiveTab] = useState("documents");

  const { data: gaps = [] } = useQuery<any[]>({
    queryKey: ["content-gaps"],
    queryFn: () => fetchApi("/admin/content-gaps").catch(() => []),
  });

  return (
    <div className="flex h-full flex-col overflow-hidden bg-canvas-soft text-ink font-sans">
      <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="flex h-full flex-col">
        
        {/* Navigation Tabs Header */}
        <div className="bg-canvas border-b border-hairline px-4 md:px-8 pt-3 shrink-0 shadow-level-1">
          <div className="max-w-7xl mx-auto">
            <div className="mb-2">
              <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">
                AI Knowledge & Offerings Studio
              </h1>
              <p className="text-xs text-body">
                Train your autonomous agent on documentation, policies, and products to sell and support on autopilot.
              </p>
            </div>

            <Tabs.List className="flex gap-2 pt-2">
              {[
                { id: "documents", label: "Documentation & FAQ", icon: <BookOpen className="h-3.5 w-3.5" /> },
                { id: "catalog", label: "Product & Service Catalog", icon: <ShoppingBag className="h-3.5 w-3.5" /> },
                { 
                  id: "gaps", 
                  label: "Unanswered Inquiries", 
                  icon: <AlertCircle className="h-3.5 w-3.5" />,
                  count: gaps.length 
                },
              ].map((tab) => {
                const isActive = activeTab === tab.id;
                return (
                  <Tabs.Trigger
                    key={tab.id}
                    value={tab.id}
                    className={`relative flex items-center gap-2 px-3.5 py-2.5 text-xs font-semibold transition-all cursor-pointer border-b-2 ${
                      isActive
                        ? "border-primary text-ink"
                        : "border-transparent text-mute hover:text-ink hover:border-hairline"
                    }`}
                  >
                    <span>{tab.icon}</span>
                    <span>{tab.label}</span>
                    {tab.count !== undefined && tab.count > 0 && (
                      <span className="rounded-full bg-error-soft text-error-deep px-1.5 py-0.2 text-[10px] font-bold">
                        {tab.count}
                      </span>
                    )}
                  </Tabs.Trigger>
                );
              })}
            </Tabs.List>
          </div>
        </div>

        {/* Tab 1: Documents */}
        <Tabs.Content value="documents" className="flex-1 overflow-hidden">
          <KnowledgeManager />
        </Tabs.Content>

        {/* Tab 2: Catalog */}
        <Tabs.Content value="catalog" className="flex-1 overflow-hidden">
          <CatalogManager />
        </Tabs.Content>

        {/* Tab 3: Unanswered Gaps */}
        <Tabs.Content value="gaps" className="flex-1 overflow-y-auto">
          <UnansweredGaps />
        </Tabs.Content>

      </Tabs.Root>
    </div>
  );
}

export default TrainScreen;
