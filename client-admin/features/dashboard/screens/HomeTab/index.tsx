import { Card } from "../../../../shared/components/Button";

export function HomeTab({ dashboard }: { dashboard: any }) {
  const isSetupIncomplete = !dashboard.agent.data?.ready;

  if (isSetupIncomplete) {
    return (
      <div className="flex flex-col gap-6 animate-in fade-in">
        <h1 className="text-2xl font-semibold text-ink">Welcome to Smart Agent</h1>
        <p className="text-body">Complete these steps to get your agent ready.</p>
        <div className="flex flex-col gap-3">
          <Card className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="h-6 w-6 rounded-full border border-hairline flex items-center justify-center bg-primary text-canvas text-xs">✓</div>
              <span className="font-medium text-ink">Connect Website</span>
            </div>
          </Card>
          <Card className="flex items-center justify-between border-primary border">
            <div className="flex items-center gap-3">
              <div className="h-6 w-6 rounded-full border border-primary flex items-center justify-center text-primary text-xs">2</div>
              <span className="font-medium text-ink">Review Training Data</span>
            </div>
            <button className="text-sm font-medium text-primary hover:underline">Resume</button>
          </Card>
          <Card className="flex items-center justify-between opacity-50">
            <div className="flex items-center gap-3">
              <div className="h-6 w-6 rounded-full border border-hairline flex items-center justify-center text-mute text-xs">3</div>
              <span className="font-medium text-ink">Add Contacts</span>
            </div>
          </Card>
        </div>
      </div>
    );
  }

  // Once complete, show "Needs attention" and metrics.
  return (
    <div className="flex flex-col gap-8 animate-in fade-in">
      {/* 3-4 metrics */}
      <div className="grid grid-cols-3 gap-4">
        <Card>
          <p className="text-sm text-mute">Active Leads</p>
          <p className="text-2xl font-semibold text-ink">{dashboard.leads.data?.length || 0}</p>
        </Card>
        <Card>
          <p className="text-sm text-mute">Conversations (Today)</p>
          <p className="text-2xl font-semibold text-ink">{dashboard.overview.data?.conversations || 0}</p>
        </Card>
        <Card>
          <p className="text-sm text-mute">Avg Rating</p>
          <p className="text-2xl font-semibold text-ink">4.8</p>
        </Card>
      </div>

      <div className="flex flex-col gap-4">
        <h2 className="text-lg font-semibold text-ink">Needs Attention</h2>
        <div className="flex flex-col gap-3">
          {dashboard.contentGaps.data?.slice(0, 2).map((gap: any) => (
            <Card key={gap.id} className="flex flex-col gap-2 border-l-4 border-l-warning">
              <div className="flex justify-between">
                <span className="font-medium text-ink">Unanswered Question</span>
                <span className="text-xs bg-canvas-soft px-2 py-1 rounded-full">{gap.occurrences} occurrences</span>
              </div>
              <p className="text-sm text-body">"{gap.query}"</p>
              <div className="flex justify-end">
                <button className="text-sm font-medium text-primary hover:underline">Teach Agent</button>
              </div>
            </Card>
          ))}
          {dashboard.feedback.data?.filter((f: any) => f.rating && f.rating <= 3).slice(0, 1).map((feedback: any) => (
            <Card key={feedback.id} className="flex flex-col gap-2 border-l-4 border-l-error">
              <div className="flex justify-between">
                <span className="font-medium text-ink">Low-Rated Chat</span>
                <span className="text-xs text-error-deep font-medium">Rating: {feedback.rating}/5</span>
              </div>
              <p className="text-sm text-body italic">"{feedback.comment || "No comment"}"</p>
              <div className="flex justify-end">
                <button className="text-sm font-medium text-primary hover:underline">Review Chat</button>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
