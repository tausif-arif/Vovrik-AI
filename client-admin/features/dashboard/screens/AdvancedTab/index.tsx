import { useState } from "react";
import { Card } from "../../../../shared/components/Button";
import { TableShell, Th, Td, formatDate } from "../DashboardScreen";

export function AdvancedTab({ dashboard }: { dashboard: any }) {
  const [filter, setFilter] = useState<"traces" | "usage">("traces");

  return (
    <div className="flex flex-col gap-6 h-full">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-ink">Advanced</h1>
        <div className="flex bg-canvas-soft border border-hairline rounded-md p-1 gap-1">
          <button 
            className={`px-3 py-1.5 text-sm font-medium rounded-sm transition-colors ${filter === "traces" ? "bg-canvas text-ink shadow-sm" : "text-mute hover:text-ink"}`}
            onClick={() => setFilter("traces")}
          >
            Traces
          </button>
          <button 
            className={`px-3 py-1.5 text-sm font-medium rounded-sm transition-colors ${filter === "usage" ? "bg-canvas text-ink shadow-sm" : "text-mute hover:text-ink"}`}
            onClick={() => setFilter("usage")}
          >
            Usage
          </button>
        </div>
      </div>

      <Card className="flex-1 overflow-hidden flex flex-col p-0">
        <div className="overflow-auto flex-1">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-canvas border-b border-hairline z-10">
              <tr>
                {filter === "traces" && (
                  <>
                    <Th>Time</Th>
                    <Th>Status</Th>
                    <Th>Tokens</Th>
                    <Th>Latency</Th>
                    <Th>Cost</Th>
                  </>
                )}
                {filter === "usage" && (
                  <>
                    <Th>Date</Th>
                    <Th>Model</Th>
                    <Th>Tokens (In/Out)</Th>
                    <Th>Cost</Th>
                  </>
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {filter === "traces" && (
                <TableShell data={dashboard.traces.data} loading={dashboard.traces.loading} error={dashboard.traces.error} empty="No traces found.">
                  {(rows: any[]) => rows.map((row) => (
                    <tr key={row.id} className="hover:bg-canvas-soft transition-colors cursor-pointer group">
                      <Td>{formatDate(row.created_at)}</Td>
                      <Td>
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${row.status === "ok" ? "bg-success-soft text-success-deep" : "bg-error-soft text-error-deep"}`}>
                          {row.status}
                        </span>
                      </Td>
                      <Td>{row.input_tokens + row.output_tokens}</Td>
                      <Td>{row.latency_ms_total ? `${row.latency_ms_total}ms` : "-"}</Td>
                      <Td>${row.cost_usd.toFixed(4)}</Td>
                    </tr>
                  ))}
                </TableShell>
              )}

              {filter === "usage" && (
                <TableShell data={dashboard.usage.data} loading={dashboard.usage.loading} error={dashboard.usage.error} empty="No usage records found.">
                  {(rows: any[]) => rows.map((row) => (
                    <tr key={row.id} className="hover:bg-canvas-soft transition-colors cursor-pointer group">
                      <Td>{formatDate(row.created_at)}</Td>
                      <Td>{row.model || row.provider}</Td>
                      <Td>{row.input_tokens} / {row.output_tokens}</Td>
                      <Td>${row.cost_usd.toFixed(4)}</Td>
                    </tr>
                  ))}
                </TableShell>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
