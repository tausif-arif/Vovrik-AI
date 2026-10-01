"use client";

import { HostedChat } from "../HostedChat";
import { Eyebrow } from "../../../../shared/components/Button";

export function PreviewScreen() {
  return (
    <div className="min-h-screen bg-canvas-soft-2 relative overflow-hidden">
      {/* Fake website header */}
      <header className="h-16 bg-canvas border-b border-hairline flex items-center justify-between px-8">
        <div className="font-semibold text-ink text-lg tracking-tight">Your Website</div>
        <nav className="flex gap-6 text-sm font-medium text-body">
          <a href="#" className="hover:text-ink transition-colors">Home</a>
          <a href="#" className="hover:text-ink transition-colors">Products</a>
          <a href="#" className="hover:text-ink transition-colors">About</a>
          <a href="#" className="hover:text-ink transition-colors">Contact</a>
        </nav>
      </header>

      {/* Fake hero section */}
      <main className="max-w-5xl mx-auto px-8 pt-24">
        <div className="max-w-2xl">
          <Eyebrow>Live Preview</Eyebrow>
          <h1 className="mt-4 text-display-lg font-bold text-ink tracking-tight leading-tight">
            See your agent in action
          </h1>
          <p className="mt-4 text-body-lg text-body">
            This is how your widget will appear to visitors. Click the floating button in the bottom right to interact with your newly trained assistant.
          </p>
          <div className="mt-8 flex gap-4">
            <div className="h-12 w-32 bg-hairline rounded-pill"></div>
            <div className="h-12 w-32 border border-hairline rounded-pill"></div>
          </div>
        </div>

        {/* Fake content grid */}
        <div className="mt-24 grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="h-64 bg-canvas rounded-lg border border-hairline shadow-level-2"></div>
          <div className="h-64 bg-canvas rounded-lg border border-hairline shadow-level-2"></div>
          <div className="h-64 bg-canvas rounded-lg border border-hairline shadow-level-2"></div>
        </div>
      </main>

      {/* The floating agent */}
      <HostedChat variant="floating" />
    </div>
  );
}
