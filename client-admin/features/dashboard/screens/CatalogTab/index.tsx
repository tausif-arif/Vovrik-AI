/**
 * Catalog tab — the items the agent can search and recommend.
 *
 * Two ways to populate: type in a single item manually (quick add) or import a
 * spreadsheet with the import wizard (bulk, LLM-assisted column mapping).
 * The agent can only answer from what is in this catalog, so getting data in
 * here is the core onboarding step.
 */
"use client";

import { useState } from "react";

import { ApiError } from "../../../../shared/api/client";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import {
  createCatalogItem,
  deleteCatalogItem,
  fetchCatalog,
  type CatalogItem,
  type CatalogItemWrite,
} from "../../api/dashboardApi";
import { EmptyState, Td, Th } from "../DashboardScreen";
import { ImportWizard } from "./ImportWizard";

type Props = {
  data: CatalogItem[] | null;
  loading: boolean;
  error: string | null;
  onChanged: () => void;
};

export function CatalogTab({ data, loading, error, onChanged }: Props) {
  const [showImport, setShowImport] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [note, setNote] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  async function handleDelete(item: CatalogItem) {
    try {
      await deleteCatalogItem(item.id);
      setNote({ tone: "ok", text: `"${item.name}" deleted.` });
      onChanged();
    } catch (caught) {
      setNote({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Could not delete that item.",
      });
    }
  }

  return (
    <div className="flex flex-col gap-6">
      {showImport ? (
        <ImportWizard
          onDone={() => { setShowImport(false); onChanged(); }}
          onCancel={() => setShowImport(false)}
        />
      ) : null}

      {note ? (
        <p className={note.tone === "ok" ? "text-sm text-ink" : "text-sm text-error-deep"}>
          {note.text}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Catalog items</h2>
          <p className="text-sm text-mute">
            Everything your agent can search and recommend. Add items here or import from a
            spreadsheet.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" onClick={() => setShowAdd((v) => !v)}>
            {showAdd ? "Cancel" : "Add item"}
          </Button>
          <Button size="sm" onClick={() => setShowImport(true)}>
            Import CSV / Excel
          </Button>
        </div>
      </div>

      {showAdd ? (
        <AddItemForm
          onSaved={() => { setShowAdd(false); onChanged(); }}
          onCancel={() => setShowAdd(false)}
          onError={(msg) => setNote({ tone: "bad", text: msg })}
        />
      ) : null}

      {error ? (
        <p className="text-sm text-error-deep">{error}</p>
      ) : loading ? (
        <p className="text-sm text-mute">Loading...</p>
      ) : !data || data.length === 0 ? (
        <EmptyState message="No catalog items yet. Add an item above or import a spreadsheet to get started." />
      ) : (
        <Card className="overflow-hidden !p-0">
          <table className="w-full text-sm">
            <thead className="bg-canvas-soft">
              <tr>
                <Th>Name</Th>
                <Th>Type</Th>
                <Th>Price</Th>
                <Th>Availability</Th>
                <Th>Status</Th>
                <th className="px-3 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {data.map((row) => (
                <tr key={row.id} className="border-t border-hairline">
                  <Td strong>{row.name}</Td>
                  <Td>{row.entity_type}</Td>
                  <Td>
                    <PriceBadge state={row.price_state} />
                  </Td>
                  <Td>
                    <AvailBadge state={row.availability_state} />
                  </Td>
                  <Td>
                    <span
                      className={`rounded-full px-2 py-1 text-xs ${
                        row.is_published
                          ? "bg-link-bg-soft text-link-deep"
                          : "bg-canvas-soft text-mute"
                      }`}
                    >
                      {row.is_published ? "Live" : "Draft"}
                    </span>
                  </Td>
                  <td className="px-3 py-2 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDelete(row)}
                    >
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

// --- Add item inline form ---

type AddFormProps = {
  onSaved: () => void;
  onCancel: () => void;
  onError: (msg: string) => void;
};

const ENTITY_TYPES = [
  "stay", "restaurant", "place", "shop", "experience",
  "product", "doctor", "service", "item",
];

function AddItemForm({ onSaved, onCancel, onError }: AddFormProps) {
  const [saving, setSaving] = useState(false);
  const [draft, setDraft] = useState<CatalogItemWrite>({
    entity_type: "item",
    name: "",
    headline: "",
    description: "",
    tags: [],
    is_published: true,
  });

  function set<K extends keyof CatalogItemWrite>(key: K, value: CatalogItemWrite[K]) {
    setDraft((prev) => ({ ...prev, [key]: value }));
  }

  async function save() {
    if (!draft.name.trim()) { onError("Name is required."); return; }
    setSaving(true);
    try {
      await createCatalogItem({
        ...draft,
        name: draft.name.trim(),
        headline: draft.headline?.trim() || undefined,
        description: draft.description?.trim() || undefined,
      });
      onSaved();
    } catch (caught) {
      onError(caught instanceof ApiError ? caught.message : "Could not save item.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="flex flex-col gap-4 border border-hairline">
      <Eyebrow>New item</Eyebrow>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-mute">Type</span>
          <input
            list="entity-types"
            className="h-9 rounded-sm border border-hairline bg-canvas px-2 text-sm"
            value={draft.entity_type}
            onChange={(e) => set("entity_type", e.target.value)}
          />
          <datalist id="entity-types">
            {ENTITY_TYPES.map((t) => (
              <option key={t} value={t} />
            ))}
          </datalist>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-mute">Name *</span>
          <input
            className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
            placeholder="e.g. Product, Service, or Suite"
            value={draft.name}
            onChange={(e) => set("name", e.target.value)}
          />
        </label>
      </div>
      <label className="flex flex-col gap-1">
        <span className="text-xs font-medium text-mute">One-line headline</span>
        <input
          className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
          placeholder="Shown on the result card"
          value={draft.headline ?? ""}
          onChange={(e) => set("headline", e.target.value)}
        />
      </label>
      <label className="flex flex-col gap-1">
        <span className="text-xs font-medium text-mute">Description</span>
        <textarea
          className="min-h-20 rounded-sm border border-hairline bg-canvas px-3 py-2 text-sm"
          placeholder="Full details the agent can answer from"
          value={draft.description ?? ""}
          onChange={(e) => set("description", e.target.value)}
        />
      </label>
      <div className="grid grid-cols-2 gap-3">
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-mute">Price from</span>
          <input
            type="number"
            className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
            placeholder="Leave blank for on-request"
            value={draft.price_min ?? ""}
            onChange={(e) => set("price_min", e.target.value ? Number(e.target.value) : null)}
          />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs font-medium text-mute">Price to</span>
          <input
            type="number"
            className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
            placeholder="Leave blank if same as from"
            value={draft.price_max ?? ""}
            onChange={(e) => set("price_max", e.target.value ? Number(e.target.value) : null)}
          />
        </label>
      </div>
      <label className="flex flex-col gap-1">
        <span className="text-xs font-medium text-mute">Tags (comma-separated)</span>
        <input
          className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
          placeholder="e.g. premium, discount, urgent, delivery"
          value={(draft.tags ?? []).join(", ")}
          onChange={(e) =>
            set("tags", e.target.value.split(",").map((t) => t.trim()).filter(Boolean))
          }
        />
      </label>
      <div className="flex items-center gap-3">
        <label className="flex cursor-pointer items-center gap-2 text-sm text-body">
          <input
            type="checkbox"
            className="h-4 w-4"
            checked={draft.is_published ?? true}
            onChange={(e) => set("is_published", e.target.checked)}
          />
          Publish immediately (visible to the agent and visitors)
        </label>
      </div>
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onCancel}>Cancel</Button>
        <Button onClick={save} loading={saving} disabled={!draft.name.trim()}>
          Save item
        </Button>
      </div>
    </Card>
  );
}

function PriceBadge({ state }: { state: string }) {
  const label = state === "live" ? "Priced" : state === "on_request" ? "On request" : "Unknown";
  return (
    <span className="rounded-full bg-canvas-soft px-2 py-1 text-xs text-body">{label}</span>
  );
}

function AvailBadge({ state }: { state: string }) {
  const classes =
    state === "available"
      ? "bg-link-bg-soft text-link-deep"
      : state === "limited"
        ? "bg-warning-soft text-warning-deep"
        : state === "unavailable"
          ? "bg-error-soft text-error-deep"
          : "bg-canvas-soft text-mute";
  return (
    <span className={`rounded-full px-2 py-1 text-xs capitalize ${classes}`}>
      {state}
    </span>
  );
}
