"use client";

export function BrandHeroPanel() {
  return (
    <div className="hidden lg:flex lg:w-1/2 min-h-screen flex-col justify-center items-center bg-black p-12 xl:p-16 text-white relative select-none overflow-hidden">
      <div className="max-w-lg space-y-5 relative z-10">
        <div className="flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-primary" />
          <p className="text-xs font-semibold tracking-[0.2em] uppercase text-white/60">
            Autonomous AI Agent
          </p>
        </div>

        <h2 className="text-4xl xl:text-5xl font-extrabold tracking-tight leading-[1.12] text-white">
          The AI agent built to turn visitors into <span className="text-primary">customers</span>.
        </h2>

        <p className="text-base text-white/70 font-normal leading-relaxed pt-1">
          Vovrik AI grounds conversations in your documentation and catalog, recommends relevant offerings, and captures leads 24/7.
        </p>
      </div>
    </div>
  );
}
