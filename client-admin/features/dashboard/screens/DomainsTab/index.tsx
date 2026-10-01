/**
 * Domains tab — origin allowlist management.
 *
 * The widget will refuse to load on any origin not in this list, so this screen
 * is part of the go-live checklist. Self-contained: fetches and writes its own
 * data rather than relying on the dashboard hook, so the table stays fresh after
 * an add or remove without refreshing the whole page.
 */
"use client";

import { useEffect, useState } from "react";

import { ApiError } from "../../../../shared/api/client";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import {
  addDomain,
  fetchDomains,
  removeDomain,
  type TenantDomain,
} from "../../api/dashboardApi";

export function DomainsTab() {
  const [domains, setDomains] = useState<TenantDomain[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [origin, setOrigin] = useState("");
  const [adding, setAdding] = useState(false);
  const [note, setNote] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  async function reload() {
    const rows = await fetchDomains();
    setDomains(rows);
  }

  useEffect(() => {
    let cancelled = false;
    fetchDomains()
      .then((rows) => {
        if (!cancelled) { setDomains(rows); setLoading(false); }
      })
      .catch((caught) => {
        if (!cancelled) {
          setError(caught instanceof ApiError ? caught.message : "Could not load domains.");
          setLoading(false);
        }
      });
    return () => { cancelled = true; };
  }, []);

  async function handleAdd() {
    const trimmed = origin.trim();
    if (!trimmed) return;
    setAdding(true);
    setNote(null);
    try {
      await addDomain(trimmed);
      setOrigin("");
      setNote({ tone: "ok", text: `${trimmed} added to the allowlist.` });
      await reload();
    } catch (caught) {
      setNote({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Could not add that domain.",
      });
    } finally {
      setAdding(false);
    }
  }

  async function handleRemove(domainId: string, domainOrigin: string) {
    try {
      await removeDomain(domainId);
      setNote({ tone: "ok", text: `${domainOrigin} removed.` });
      await reload();
    } catch (caught) {
      setNote({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Could not remove that domain.",
      });
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <Card className="flex flex-col gap-4">
        <div>
          <h2 className="text-base font-semibold text-ink">Allowed origins</h2>
          <p className="text-sm text-mute">
            The widget only loads on origins listed here. Add your site's exact
            origin, e.g.{" "}
            <code className="font-mono text-xs">https://example.com</code>. No
            trailing slash.
          </p>
        </div>

        {note ? (
          <p className={note.tone === "ok" ? "text-sm text-ink" : "text-sm text-error-deep"}>
            {note.text}
          </p>
        ) : null}

        <div className="flex flex-wrap gap-2">
          <input
            className="h-10 min-w-64 flex-1 rounded-sm border border-hairline bg-canvas px-3 font-mono text-sm"
            placeholder="https://yoursite.com"
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") handleAdd(); }}
          />
          <Button onClick={handleAdd} loading={adding} disabled={!origin.trim()}>
            Add domain
          </Button>
        </div>
      </Card>

      <Card className="overflow-hidden !p-0">
        <div className="border-b border-hairline px-6 py-4">
          <Eyebrow>Allowed origins</Eyebrow>
        </div>

        {loading ? (
          <p className="px-6 py-6 text-sm text-mute">Loading...</p>
        ) : error ? (
          <p className="px-6 py-6 text-sm text-error-deep">{error}</p>
        ) : !domains || domains.length === 0 ? (
          <p className="px-6 py-10 text-center text-sm text-mute">
            No origins yet. The widget will refuse to load on any site until you add
            one.
          </p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-canvas-soft">
              <tr>
                <Th>Origin</Th>
                <Th>Widget access</Th>
                <Th>Added</Th>
                <Th></Th>
              </tr>
            </thead>
            <tbody>
              {domains.map((row) => (
                <tr key={row.id} className="border-t border-hairline">
                  <td className="px-4 py-3 font-mono text-xs font-medium text-ink">
                    {row.origin}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-xs ${
                        row.is_widget_origin
                          ? "bg-link-bg-soft text-link-deep"
                          : "bg-canvas-soft text-mute"
                      }`}
                    >
                      {row.is_widget_origin ? "Allowed" : "Denied"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-body">
                    {new Date(row.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleRemove(row.id, row.origin)}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}

function Th({ children }: { children?: React.ReactNode }) {
  return (
    <th className="px-4 py-2.5 text-left text-xs font-normal uppercase tracking-wide text-mute">
      {children}
    </th>
  );
}
