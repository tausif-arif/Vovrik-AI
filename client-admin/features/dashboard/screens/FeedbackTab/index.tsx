/**
 * Feedback tab — visitor ratings and comments after a conversation.
 *
 * Low ratings (1-2 stars) and "didn't find" tags are the signal to act on:
 * they show a client where their agent fell short. This screen surfaces that
 * review queue so the client can decide what knowledge to add or what to fix.
 */
"use client";

import { Card } from "../../../../shared/components/Button";
import type { Feedback } from "../../api/dashboardApi";
import { EmptyState, TableShell } from "../DashboardScreen";

type Props = {
  data: Feedback[] | null;
  loading: boolean;
  error: string | null;
};

export function FeedbackTab(props: Props) {
  return (
    <TableShell
      {...props}
      empty="No feedback yet. After conversations end, visitors can rate the agent. Their ratings appear here."
    >
      {(rows) => (
        <div className="flex flex-col gap-3">
          {rows.map((row) => (
            <FeedbackCard key={row.id} row={row} />
          ))}
        </div>
      )}
    </TableShell>
  );
}

function FeedbackCard({ row }: { row: Feedback }) {
  return (
    <Card soft className="flex flex-col gap-2">
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          {row.rating !== null ? (
            <StarRating value={row.rating} />
          ) : (
            <span className="text-sm text-mute">No rating</span>
          )}
          {row.tags && row.tags.length > 0 ? (
            <div className="flex flex-wrap gap-1">
              {row.tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full bg-canvas-soft px-2 py-0.5 text-xs text-body"
                >
                  {tag}
                </span>
              ))}
            </div>
          ) : null}
          {row.comment ? (
            <p className="text-sm text-ink">{row.comment}</p>
          ) : null}
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          <ReviewBadge status={row.review_status} />
          <span className="text-xs text-mute">{formatDate(row.created_at)}</span>
        </div>
      </div>
    </Card>
  );
}

function StarRating({ value }: { value: number }) {
  return (
    <div className="flex gap-0.5">
      {[1, 2, 3, 4, 5].map((star) => (
        <span
          key={star}
          className={`text-base ${star <= value ? "text-warning-deep" : "text-mute"}`}
        >
          ★
        </span>
      ))}
      <span className="ml-1 text-sm text-mute">{value}/5</span>
    </div>
  );
}

function ReviewBadge({ status }: { status: string }) {
  const classes =
    status === "pending"
      ? "bg-warning-soft text-warning-deep"
      : status === "reviewed"
        ? "bg-link-bg-soft text-link-deep"
        : "bg-canvas-soft text-mute";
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
