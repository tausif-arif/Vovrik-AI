"use client";

import { useState } from "react";
import { Sparkles, Loader2, CheckCircle2 } from "lucide-react";
import { useContentGapsQuery } from "../../query/queries";
import { useSaveGapAnswerMutation } from "../../query/mutations";

export function UnansweredGaps() {
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const { data: gaps = [], isLoading } = useContentGapsQuery();
  const saveKnowledgeMutation = useSaveGapAnswerMutation();

  const handleSaveAnswer = (gap: any) => {
    const text = answers[gap.id];
    if (!text?.trim()) return;
    saveKnowledgeMutation.mutate({
      title: `Answer: ${gap.query}`,
      text: `Question: ${gap.asked_question}\nAnswer: ${text.trim()}`,
    });
  };

  if (isLoading) {
    return (
      <div className="flex justify-center p-12">
        <Loader2 className="h-6 w-6 animate-spin text-mute" />
      </div>
    );
  }

  if (gaps.length === 0) {
    return (
      <div className="max-w-5xl mx-auto p-4 md:p-8">
        <div className="rounded-lg bg-canvas border border-hairline p-10 text-center">
          <CheckCircle2 className="h-8 w-8 text-success mx-auto mb-2" />
          <h3 className="text-sm font-bold text-ink">Zero Unanswered Questions</h3>
          <p className="text-xs text-body mt-1 max-w-sm mx-auto">
            Your agent currently possesses verified knowledge for all visitor inquiries.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto p-4 md:p-8 space-y-4">
      <div className="rounded-lg bg-canvas border border-hairline p-5">
        <h2 className="text-sm font-bold text-ink">Visitor Questions Without Direct Answers</h2>
        <p className="text-xs text-body mt-0.5">
          When visitors ask questions that fall below high confidence, they appear here. Teach the agent once to index it permanently.
        </p>
      </div>

      <div className="space-y-4">
        {gaps.map((gap) => (
          <div key={gap.id} className="rounded-lg bg-canvas border border-hairline p-5 space-y-3">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-mute">Visitor Inquired:</span>
                <h4 className="text-sm font-bold text-ink mt-0.5">{gap.asked_question || gap.query}</h4>
              </div>
              <span className="rounded-full bg-canvas-soft border border-hairline px-2.5 py-0.5 text-[11px] font-semibold text-mute shrink-0">
                Asked {gap.occurrences} time(s)
              </span>
            </div>

            <div>
              <textarea
                rows={3}
                value={answers[gap.id] || ""}
                onChange={(e) => setAnswers(prev => ({ ...prev, [gap.id]: e.target.value }))}
                placeholder="Provide the verified authoritative answer..."
                className="w-full rounded-sm bg-canvas border border-hairline px-3.5 py-2 text-xs text-ink placeholder:text-mute focus:outline-none focus:border-ink"
              />
            </div>

            <div className="flex justify-end">
              <button
                onClick={() => handleSaveAnswer(gap)}
                disabled={!answers[gap.id]?.trim() || saveKnowledgeMutation.isPending}
                className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all disabled:opacity-50 cursor-pointer"
              >
                {saveKnowledgeMutation.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                Teach Agent & Save
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default UnansweredGaps;
