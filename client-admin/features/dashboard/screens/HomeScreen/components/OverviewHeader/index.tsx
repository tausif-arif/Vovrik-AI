"use client";

export function OverviewHeader() {
  return (
    <div className="border-b border-hairline bg-canvas px-6 py-6 md:px-8">
      <div className="max-w-5xl mx-auto">
        <h1 className="text-xl md:text-2xl font-bold tracking-tight text-ink">Overview</h1>
        <p className="mt-1 text-xs md:text-sm text-body">
          Monitor your agent&apos;s live conversations, resolution metrics, and visitor insights.
        </p>
      </div>
    </div>
  );
}

export default OverviewHeader;
