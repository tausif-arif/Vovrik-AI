/**
 * Traces tab: how the agent is actually performing.
 *
 * Every visitor turn writes one row (app.md L20). This tab is where that becomes
 * reviewable: the question, the answer, how long it took, what it cost, and whether
 * retrieval found anything. A turn with `zero_result` is the product telling you what
 * content to add next, so it is flagged rather than buried.
 *
 * Latency is split into time-to-first-token and total because they fail for different
 * reasons: a slow TTFB is retrieval or provider queueing, a slow total with a fast
 * TTFB is generation length. Collapsing them into one number hides which.
 */
"use client";

import { useEffect, useState } from "react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { ApiError } from "../../../../shared/api/client";
import { fetchTrace, fetchTraces, type Trace, type TraceDetail } from "../../api/dashboardApi";

type Filter = "all" | "completed" | "failed";

export function TracesTab() {
  const [traces, setTraces] = useState<Trace[] | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [selected, setSelected] = useState<TraceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    // Async callback rather than setState-then-fetch: clearing synchronously in the
    // effect body triggers a cascading render flagged by the React lint rules.
    (async () => {
      try {
        const rows = await fetchTraces(filter === "all" ? undefined : filter);
        if (!cancelled) setTraces(rows);
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiError ? caught.message : "Could not load traces.");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [filter]);

  async function open(traceId: string) {
    const detail = await fetchTrace(traceId).catch(() => null);
    if (detail) setSelected(detail);
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2">
        {(["all", "completed", "failed"] as Filter[]).map((option) => (
          <Button
            key={option}
            size="sm"
            variant={filter === option ? "primary" : "secondary"}
            onClick={() => setFilter(option)}
          >
            {option === "all" ? "All" : option === "completed" ? "Answered" : "Failed"}
          </Button>
        ))}
      </div>

      {error ? <p className="text-sm text-error-deep">{error}</p> : null}

      {!traces ? (
        <p className="text-sm text-mute">Loading traces...</p>
      ) : traces.length === 0 ? (
        <Card soft className="py-16 text-center">
          <p className="text-sm text-mute">
            No turns recorded yet. Traces appear here as soon as a visitor messages your
            agent.
          </p>
        </Card>
      ) : (
        <div className="flex flex-col gap-3">
          {traces.map((trace) => (
            <button
              key={trace.id}
              type="button"
              onClick={() => open(trace.id)}
              className="flex flex-col gap-2 rounded-lg bg-canvas px-5 py-4 text-left shadow-level-2 transition-colors hover:bg-canvas-soft"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-ink">
                  {trace.user_message ?? "(no message)"}
                </span>
                {trace.status !== "completed" ? (
                  <Badge tone="bad">{trace.error_code ?? trace.status}</Badge>
                ) : null}
                {trace.zero_result ? <Badge tone="warn">nothing found</Badge> : null}
              </div>
              {trace.response ? (
                <p className="line-clamp-2 text-sm text-body">{trace.response}</p>
              ) : null}
              <div className="flex flex-wrap gap-4 text-xs text-mute">
                <span>{trace.model ?? trace.provider}</span>
                <span>{trace.retrieval_hits} passage(s)</span>
                <span>first token {trace.ttfb_ms ?? 0}ms</span>
                <span>total {trace.latency_ms_total ?? 0}ms</span>
                <span>
                  {trace.input_tokens + trace.output_tokens} tokens
                </span>
                <span>${trace.cost_usd.toFixed(5)}</span>
              </div>
            </button>
          ))}
        </div>
      )}

      {selected ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4">
          <Card className="flex max-h-[85vh] w-full max-w-2xl flex-col gap-4 overflow-y-auto">
            <div className="flex items-start justify-between gap-4">
              <Eyebrow>Turn detail</Eyebrow>
              <Button size="sm" variant="ghost" onClick={() => setSelected(null)}>
                Close
              </Button>
            </div>

            <div className="flex flex-col gap-1">
              <p className="text-sm text-mute">Visitor asked</p>
              <p className="text-sm text-ink">{selected.user_message ?? "(none)"}</p>
            </div>
            <div className="flex flex-col gap-1">
              <p className="text-sm text-mute">Agent answered</p>
              <p className="text-sm text-ink">{selected.response ?? "(no answer)"}</p>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs text-mute sm:grid-cols-4">
              <Stat label="Provider" value={selected.provider} />
              <Stat label="Model" value={selected.model ?? "—"} />
              <Stat label="Passages" value={String(selected.retrieval_hits)} />
              <Stat label="Total latency" value={`${selected.latency_ms_total ?? 0}ms`} />
              <Stat label="First token" value={`${selected.ttfb_ms ?? 0}ms`} />
              <Stat label="Input tokens" value={String(selected.input_tokens)} />
              <Stat label="Output tokens" value={String(selected.output_tokens)} />
              <Stat label="Cost" value={`$${selected.cost_usd.toFixed(5)}`} />
            </div>

            <div className="flex flex-col gap-2">
              <p className="text-sm font-medium text-ink">Tool calls</p>
              {selected.tool_calls.length === 0 ? (
                <p className="text-sm text-mute">
                  None recorded. The agent currently retrieves and answers directly rather
                  than through the tool runtime.
                </p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {selected.tool_calls.map((call) => (
                    <li key={call.id} className="rounded-sm bg-canvas-soft px-3 py-2 text-xs">
                      <span className="font-medium text-ink">
                        {call.step}. {call.tool}
                      </span>
                      <span className="ml-2 text-mute">
                        {call.result_count ?? 0} result(s) · {call.latency_ms ?? 0}ms ·{" "}
                        {call.ok ? "ok" : (call.error_code ?? "failed")}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </Card>
        </div>
      ) : null}
    </div>
  );
}

function Badge({ tone, children }: { tone: "bad" | "warn"; children: React.ReactNode }) {
  const styles =
    tone === "bad" ? "bg-error-soft text-error-deep" : "bg-warning-soft text-warning-deep";
  return <span className={`rounded-full px-2 py-0.5 text-xs ${styles}`}>{children}</span>;
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-mute">{label}</p>
      <p className="font-medium text-ink">{value}</p>
    </div>
  );
}
