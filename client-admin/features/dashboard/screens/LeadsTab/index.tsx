/**
 * Leads tab — enquiries and RFQs captured by the agent's capture_lead tool.
 *
 * Read-only list. A lead is created server-side when a visitor provides their
 * contact details through the widget. This screen is where a client sees who
 * has reached out and follows up.
 */
"use client";

import { Card } from "../../../../shared/components/Button";
import type { Lead } from "../../api/dashboardApi";
import { EmptyState, TableShell, Td, Th } from "../DashboardScreen";

type Props = {
  data: Lead[] | null;
  loading: boolean;
  error: string | null;
};

export function LeadsTab(props: Props) {
  return (
    <TableShell
      {...props}
      empty="No leads yet. When visitors enquire, request a quote, or book through your agent, they appear here."
    >
      {(rows) => (
        <Card className="overflow-hidden !p-0">
          <table className="w-full text-sm">
            <thead className="bg-canvas-soft">
              <tr>
                <Th>Type</Th>
                <Th>Name</Th>
                <Th>Phone</Th>
                <Th>Email</Th>
                <Th>Status</Th>
                <Th>Received</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-t border-hairline">
                  <Td>
                    <span className="rounded-full bg-canvas-soft px-2 py-1 text-xs text-body capitalize">
                      {row.lead_type.replace(/_/g, " ")}
                    </span>
                  </Td>
                  <Td strong>{row.contact_name ?? "—"}</Td>
                  <Td mono>{row.contact_phone ?? "—"}</Td>
                  <Td>{row.contact_email ?? "—"}</Td>
                  <Td>
                    <StatusBadge status={row.status} />
                  </Td>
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

function StatusBadge({ status }: { status: string }) {
  const classes =
    status === "new"
      ? "bg-link-bg-soft text-link-deep"
      : status === "forwarded"
        ? "bg-canvas-soft text-mute"
        : "bg-canvas-soft text-body";
  return (
    <span className={`rounded-full px-2 py-1 text-xs capitalize ${classes}`}>
      {status}
    </span>
  );
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
