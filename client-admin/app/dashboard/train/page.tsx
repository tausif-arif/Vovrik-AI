"use client";

import { useState } from "react";
import { Plus, Search, Upload, Trash2, FileText } from "lucide-react";
import * as Tabs from "@radix-ui/react-tabs";

interface Document {
  id: string;
  title: string;
  type: "page" | "document";
  url?: string;
  created_at: string;
}

interface CatalogItem {
  id: string;
  name: string;
  description: string;
  price?: number;
  category: string;
}

interface Gap {
  id: string;
  question: string;
  count: number;
  created_at: string;
}

export default function TrainPage() {
  const [activeTab, setActiveTab] = useState("documents");
  const [documents, setDocuments] = useState<Document[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [search, setSearch] = useState("");

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="flex h-full flex-col">
        <div className="border-b border-hairline bg-canvas">
          <div className="p-lg">
            <h1 className="text-display-md text-ink">Train</h1>
            <p className="mt-xs text-sm text-body">Teach your agent about your business</p>
          </div>

          <Tabs.List className="flex px-lg">
            <Tabs.Trigger
              value="documents"
              className="relative px-md pb-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Documents & Pages
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
            <Tabs.Trigger
              value="catalog"
              className="relative px-md pb-sm text-sm font-medium text-body transition-colors hover:text-ink data-[state=active]:text-ink"
            >
              Catalog
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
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
              <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-ink transition-opacity data-[state=inactive]:opacity-0" />
            </Tabs.Trigger>
          </Tabs.List>
        </div>

        <Tabs.Content value="documents" className="flex-1 overflow-hidden">
          <div className="flex h-full flex-col">
            <div className="border-b border-hairline bg-canvas p-md">
              <div className="flex gap-sm">
                <div className="relative flex-1">
                  <Search className="absolute left-sm top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search documents..."
                    className="w-full rounded-pill border border-hairline bg-canvas py-xs pl-xl pr-md text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                  />
                </div>
                <button className="flex items-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                  <Upload className="h-4 w-4" />
                  Upload
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-md">
              {documents.length === 0 ? (
                <div className="flex h-full items-center justify-center">
                  <div className="rounded-lg bg-canvas-soft p-3xl text-center">
                    <FileText className="mx-auto mb-md h-12 w-12 text-mute" />
                    <p className="text-base font-medium text-ink">No documents yet</p>
                    <p className="mt-xs text-sm text-body">
                      Upload documents or add website pages to train your agent
                    </p>
                  </div>
                </div>
              ) : (
                <div className="grid gap-sm">
                  {documents.map((doc) => (
                    <div
                      key={doc.id}
                      className="flex items-center justify-between rounded-sm border border-hairline bg-canvas p-md"
                    >
                      <div className="flex items-center gap-sm">
                        <FileText className="h-5 w-5 text-mute" />
                        <div>
                          <p className="text-sm font-medium text-ink">{doc.title}</p>
                          <p className="text-xs text-mute">{doc.type}</p>
                        </div>
                      </div>
                      <button className="rounded-sm p-xs text-body hover:text-error">
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Tabs.Content>

        <Tabs.Content value="catalog" className="flex-1 overflow-hidden">
          <div className="flex h-full flex-col">
            <div className="border-b border-hairline bg-canvas p-md">
              <div className="flex gap-sm">
                <div className="relative flex-1">
                  <Search className="absolute left-sm top-1/2 h-4 w-4 -translate-y-1/2 text-mute" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search catalog..."
                    className="w-full rounded-pill border border-hairline bg-canvas py-xs pl-xl pr-md text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                  />
                </div>
                <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
                  Import
                </button>
                <button className="flex items-center gap-xs rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                  <Plus className="h-4 w-4" />
                  Add Item
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto">
              {catalog.length === 0 ? (
                <div className="flex h-full items-center justify-center p-md">
                  <div className="rounded-lg bg-canvas-soft p-3xl text-center">
                    <div className="mx-auto mb-md flex h-12 w-12 items-center justify-center rounded-full bg-canvas">
                      <Plus className="h-6 w-6 text-mute" />
                    </div>
                    <p className="text-base font-medium text-ink">No catalog items yet</p>
                    <p className="mt-xs text-sm text-body">
                      Add your products or services to get started
                    </p>
                  </div>
                </div>
              ) : (
                <table className="w-full">
                  <thead className="sticky top-0 border-b border-hairline bg-canvas-soft">
                    <tr>
                      <th className="px-md py-sm text-left text-xs font-medium text-mute">Name</th>
                      <th className="px-md py-sm text-left text-xs font-medium text-mute">Description</th>
                      <th className="px-md py-sm text-left text-xs font-medium text-mute">Category</th>
                      <th className="px-md py-sm text-left text-xs font-medium text-mute">Price</th>
                      <th className="px-md py-sm text-right text-xs font-medium text-mute">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {catalog.map((item) => (
                      <tr key={item.id} className="border-b border-hairline hover:bg-canvas-soft">
                        <td className="px-md py-sm">
                          <input
                            type="text"
                            defaultValue={item.name}
                            className="w-full border-0 bg-transparent text-sm text-ink focus:outline-none"
                          />
                        </td>
                        <td className="px-md py-sm">
                          <input
                            type="text"
                            defaultValue={item.description}
                            className="w-full border-0 bg-transparent text-sm text-body focus:outline-none"
                          />
                        </td>
                        <td className="px-md py-sm">
                          <input
                            type="text"
                            defaultValue={item.category}
                            className="w-full border-0 bg-transparent text-sm text-body focus:outline-none"
                          />
                        </td>
                        <td className="px-md py-sm">
                          <input
                            type="number"
                            defaultValue={item.price}
                            className="w-full border-0 bg-transparent text-sm text-body focus:outline-none"
                          />
                        </td>
                        <td className="px-md py-sm text-right">
                          <button className="rounded-sm p-xs text-body hover:text-error">
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </Tabs.Content>

        <Tabs.Content value="gaps" className="flex-1 overflow-hidden">
          <div className="flex h-full flex-col">
            <div className="border-b border-hairline bg-canvas p-md">
              <p className="text-sm text-body">
                Questions your agent couldn't answer. Add answers to improve responses.
              </p>
            </div>

            <div className="flex-1 overflow-y-auto p-md">
              {gaps.length === 0 ? (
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
                          <p className="text-sm font-medium text-ink">{gap.question}</p>
                          <p className="mt-xxs text-xs text-mute">
                            Asked {gap.count} time{gap.count > 1 ? "s" : ""}
                          </p>
                        </div>
                      </div>

                      <div className="mt-md">
                        <textarea
                          placeholder="Add an answer..."
                          rows={2}
                          className="w-full rounded-sm border border-hairline bg-canvas px-sm py-xs text-sm text-ink placeholder:text-mute focus:border-ink focus:outline-none"
                        />
                        <div className="mt-sm flex gap-sm">
                          <button className="rounded-pill bg-ink px-md py-xs text-sm font-medium text-white hover:opacity-90">
                            Save & Re-test
                          </button>
                          <button className="rounded-pill bg-canvas-soft px-md py-xs text-sm font-medium text-ink hover:bg-canvas-soft-2">
                            Dismiss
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
