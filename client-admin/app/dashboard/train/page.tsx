"use client";

import { useState } from "react";
import { FileText, Loader2 } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { fetchApi } from "../../../lib/api";

import KnowledgeManager from "../../../features/train/components/KnowledgeManager";
import CatalogManager from "../../../features/train/components/CatalogManager";

interface Gap {
  id: string;
  query: string;
  occurrences: number;
  last_seen_at: string;
  asked_question: string;
}

export default function TrainPage() {
  const [activeTab, setActiveTab] = useState("documents");
  const queryClient = useQueryClient();
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const { data: gaps = [], isLoading } = useQuery<Gap[]>({
    queryKey: ["content-gaps"],
    queryFn: () => fetchApi("/admin/content-gaps"),
  });

  const saveKnowledgeMutation = useMutation({
    mutationFn: (data: { title: string; text: string }) =>
      fetchApi("/admin/knowledge", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      queryClient.invalidateQueries({ queryKey: ["content-gaps"] }); // Optionally invalidate gaps
      alert("Answer saved to knowledge base. Test it in the playground!");
    },
  });

  const handleSaveAnswer = (gap: Gap) => {
    const text = answers[gap.id];
    if (!text) return;
    saveKnowledgeMutation.mutate({
      title: `Answer for: ${gap.query}`,
      text: `Question: ${gap.asked_question}\nAnswer: ${text}`,
    });
  };

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="flex h-full flex-col">
        <div className="border-b border-hairline bg-canvas">
          <Tabs.List className="flex px-lg pt-sm">
            <Tabs.Trigger
              value="documents"
              className="relative px-md pb-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Documents & Pages
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-link transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
            <Tabs.Trigger
              value="catalog"
              className="relative px-md pb-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Catalog
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-link transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
            <Tabs.Trigger
              value="gaps"
              className="relative px-md pb-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Gaps
              {gaps.length > 0 && (
                <span className="ml-xs rounded-pill bg-error-soft px-xs py-xxs text-xs font-semibold text-error-deep">
                  {gaps.length}
                </span>
              )}
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-link transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
          </Tabs.List>
        </div>

        <Tabs.Content value="documents" className="flex-1 overflow-hidden">
          <KnowledgeManager />
        </Tabs.Content>

        <Tabs.Content value="catalog" className="flex-1 overflow-hidden">
          <CatalogManager />
        </Tabs.Content>

        <Tabs.Content value="gaps" className="flex-1 overflow-hidden">
          <div className="flex h-full flex-col">
            <div className="border-b border-hairline bg-canvas p-md">
              <p className="text-sm text-body">
                Questions your agent couldn't answer. Add answers to improve responses.
              </p>
            </div>

            <div className="flex-1 overflow-y-auto p-md">
              {isLoading ? (
                <div className="flex h-full items-center justify-center p-4xl">
                  <Loader2 className="h-8 w-8 text-link animate-spin" />
                </div>
              ) : gaps.length === 0 ? (
                <div className="flex h-full items-center justify-center">
                  <div className="rounded-lg bg-canvas-soft p-3xl text-center">
                    <div className="mx-auto mb-md flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
                      <FileText className="h-6 w-6 text-mute" />
                    </div>
                    <p className="text-base font-medium text-ink">No gaps found</p>
                    <p className="mt-xs text-sm text-body">
                      Your agent is answering all questions successfully
                    </p>
                  </div>
                </div>
              ) : (
                <div className="space-y-md">
                  {gaps.map((gap) => (
                    <div
                      key={gap.id}
                      className="rounded-sm border border-hairline bg-canvas p-md"
                    >
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <p className="text-sm font-medium text-ink">{gap.asked_question || gap.query}</p>
                          <p className="mt-xxs text-xs text-mute">
                            Asked {gap.occurrences} time{gap.occurrences > 1 ? "s" : ""}
                          </p>
                        </div>
                      </div>

                      <div className="mt-md">
                        <textarea
                          placeholder="Add an answer..."
                          rows={2}
                          value={answers[gap.id] || ""}
                          onChange={(e) => setAnswers(prev => ({ ...prev, [gap.id]: e.target.value }))}
                          className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                        />
                        <div className="mt-sm flex gap-sm">
                          <button
                            onClick={() => handleSaveAnswer(gap)}
                            disabled={!answers[gap.id] || saveKnowledgeMutation.isPending}
                            className="flex items-center gap-2 rounded-pill bg-link px-md py-xs text-sm font-medium text-white hover:opacity-90 disabled:opacity-50"
                          >
                            {saveKnowledgeMutation.isPending && <Loader2 className="w-4 h-4 animate-spin"/>}
                            Save & Re-test
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
}
