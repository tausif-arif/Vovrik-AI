"use client";

import { HelpCircle, CheckCircle2 } from "lucide-react";

interface KnowledgeGapAlertProps {
  gaps: any[];
  onManageKnowledge: () => void;
  onTeachAgent: (gapId: string) => void;
}

export function KnowledgeGapAlert({
  gaps,
  onManageKnowledge,
  onTeachAgent,
}: KnowledgeGapAlertProps) {
  return (
    <div className="rounded-lg bg-canvas p-5 md:p-6 shadow-level-2">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className="rounded-sm bg-primary-subtle p-1.5 text-primary">
            <HelpCircle className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-bold text-ink">Autonomous Training Desk</h2>
            <p className="text-xs text-mute">Questions your visitors asked that need verified answers</p>
          </div>
        </div>
        <button
          onClick={onManageKnowledge}
          className="text-xs font-semibold text-ink hover:text-body transition-colors cursor-pointer"
        >
          Manage Knowledge →
        </button>
      </div>

      {gaps.length > 0 ? (
        <div className="space-y-3 mt-4">
          {gaps.slice(0, 3).map((gap: any) => (
            <div key={gap.id} className="p-3.5 rounded-md bg-canvas-soft shadow-level-1 flex items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold text-ink">{gap.asked_question || gap.query}</p>
                <p className="mt-1 text-[11px] text-mute">Asked {gap.occurrences} time(s)</p>
              </div>
              <button
                onClick={() => onTeachAgent(gap.id)}
                className="rounded-sm bg-primary px-3 py-1.5 text-xs font-semibold text-on-primary shadow-level-1 hover:bg-primary-hover transition-colors shrink-0 cursor-pointer"
              >
                Teach Agent
              </button>
            </div>
          ))}
        </div>
      ) : (
        <div className="p-5 rounded-md bg-canvas-soft text-center shadow-level-1 mt-4">
          <CheckCircle2 className="h-5 w-5 text-success mx-auto mb-1.5" />
          <p className="text-xs font-semibold text-ink">Zero Knowledge Gaps</p>
          <p className="mt-0.5 text-[11px] text-body">
            Your AI Agent has answered 100% of visitor inquiries with verified confidence.
          </p>
        </div>
      )}
    </div>
  );
}

export default KnowledgeGapAlert;
