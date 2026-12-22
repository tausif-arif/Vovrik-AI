"use client";

import { MessageCircle, Database, ArrowUpRight, TrendingUp } from "lucide-react";

const STEPS = [
  {
    num: "01",
    title: "Chats like a real human",
    description: "No frustrating menus or rigid buttons. Vovrik chats naturally with your visitors, remembers context, and guides them directly to the right answer.",
    icon: MessageCircle
  },
  {
    num: "02",
    title: "Knows your products & prices",
    description: "The agent instantly reads your uploaded documents, price lists, and business rules. It never makes up facts, and it's incredibly easy to update.",
    icon: Database
  },
  {
    num: "03",
    title: "Gets leads & bookings",
    description: "Instead of just answering questions, Vovrik pushes for the sale and collects contact details automatically straight to your WhatsApp.",
    icon: ArrowUpRight
  },
  {
    num: "04",
    title: "Learns from customers",
    description: "See the exact questions Vovrik couldn't answer, and teach it with one click so it gets smarter every single day.",
    icon: TrendingUp
  }
];

export function ProductStage() {
  return (
    <section id="capabilities" className="py-24 max-w-4xl mx-auto px-6">
      <div className="mb-16">
        <span className="text-[11px] font-mono font-bold uppercase tracking-widest text-primary block mb-3">
          How it works
        </span>
        <h2 className="text-3xl sm:text-5xl font-black tracking-tight text-ink uppercase">
          Built to turn your visitors into customers.
        </h2>
      </div>

      <div className="flex flex-col gap-4 sm:gap-6">
        {STEPS.map((step) => (
          <div key={step.num} className="bg-canvas-soft rounded-2xl p-8 sm:p-10 flex flex-col sm:flex-row gap-6 sm:gap-10 items-start sm:items-center transition-colors hover:bg-canvas-soft-2">
            <div className="shrink-0 h-16 w-16 bg-canvas flex items-center justify-center rounded-xl">
              <step.icon className="h-7 w-7 text-primary" />
            </div>
            
            <div className="flex-1">
              <span className="text-primary font-mono font-bold text-[12px] mb-2 block">
                STEP {step.num}
              </span>
              <h3 className="text-2xl font-bold tracking-tight text-ink mb-2">
                {step.title}
              </h3>
              <p className="text-body text-[16px] leading-relaxed max-w-2xl">
                {step.description}
              </p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
