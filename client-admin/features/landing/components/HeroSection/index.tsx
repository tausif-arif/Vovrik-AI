"use client";

import Link from "next/link";
import { ArrowRight, Send, ChevronRight, Bot, Car, Building, ShoppingBag, Stethoscope } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useState, useEffect } from "react";

const EXAMPLES = [
  {
    id: "medical",
    icon: Stethoscope,
    visitor: "I need to book a doctor appointment for this weekend.",
    agent: "Dr. Sharma has open slots this Saturday morning. Would you like me to hold a spot for 10:30 AM?",
    card: { title: "Dr. A. Sharma (Cardiology)", subtitle: "Saturday, 10:30 AM", action: "Confirm Booking" }
  },
  {
    id: "ecommerce",
    icon: ShoppingBag,
    visitor: "Do you have the ErgoPro Office Chair in black?",
    agent: "Yes, the ErgoPro is in stock in Matte Black and ships within 24 hours. Free delivery included.",
    card: { title: "ErgoPro Office Chair", subtitle: "Matte Black · In Stock", action: "Add to Cart" }
  },
  {
    id: "hotels",
    icon: Building,
    visitor: "Need a hotel room for 2 people this weekend.",
    agent: "I found 3 rooms available. The Standard Double room includes free breakfast and wifi.",
    card: { title: "Standard Double Room", subtitle: "2 Guests · Breakfast Inc.", action: "Check Availability" }
  },
  {
    id: "auto",
    icon: Car,
    visitor: "Can I book a test drive for the X-Series SUV?",
    agent: "Yes, we have the X-Series available this Saturday. Would you prefer morning or afternoon at our Westside branch?",
    card: { title: "Test Drive: X-Series SUV", subtitle: "Westside Branch · Saturday", action: "Confirm Booking" }
  }
];

function ChatSequence({ example }: { example: typeof EXAMPLES[0] }) {
  const [step, setStep] = useState(0);
  const ActiveIcon = example.icon;

  useEffect(() => {
    setStep(0);
    // 0: Visitor message
    // 1: Agent typing...
    // 2: Agent text
    // 3: Agent text + Card
    const t1 = setTimeout(() => setStep(1), 600);
    const t2 = setTimeout(() => setStep(2), 2200);
    const t3 = setTimeout(() => setStep(3), 2800);
    return () => { clearTimeout(t1); clearTimeout(t2); clearTimeout(t3); };
  }, [example.id]);

  return (
    <div className="space-y-5 w-full flex flex-col justify-end">
      {/* Visitor Bubble */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex justify-end"
      >
        <div className="bg-ink text-canvas text-[14px] px-5 py-3.5 rounded-lg rounded-tr-sm max-w-[85%] font-medium">
          {example.visitor}
        </div>
      </motion.div>

      {/* Typing Indicator */}
      {step === 1 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          className="flex justify-start items-end gap-2"
        >
          <div className="h-6 w-6 rounded-full bg-primary flex items-center justify-center shrink-0 mb-1">
            <Bot className="h-3 w-3 text-canvas" />
          </div>
          <div className="bg-canvas-soft-2 text-ink px-4 py-3.5 rounded-lg rounded-tl-sm flex items-center gap-1.5 h-12">
            <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce" />
            <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce delay-75" />
            <span className="h-1.5 w-1.5 bg-mute rounded-full animate-bounce delay-150" />
          </div>
        </motion.div>
      )}

      {/* Agent Response */}
      {step >= 2 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex justify-start items-end gap-2"
        >
          <div className="h-6 w-6 rounded-full bg-primary flex items-center justify-center shrink-0 mb-1">
            <Bot className="h-3 w-3 text-canvas" />
          </div>

          <div className="flex flex-col gap-2 max-w-[85%] w-full">
            <div className="bg-canvas-soft-2 text-ink text-[14px] px-5 py-3.5 rounded-lg rounded-tl-sm leading-relaxed">
              {example.agent}
            </div>

            {/* Action Card */}
            {step === 3 && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="bg-canvas-soft-2 rounded-lg p-4 group cursor-pointer w-full"
              >
                <div className="flex gap-3 items-center mb-3">
                  <div className="h-10 w-10 rounded-lg bg-canvas-soft flex items-center justify-center shrink-0">
                    <ActiveIcon className="h-5 w-5 text-primary" />
                  </div>
                  <div>
                    <p className="font-bold text-ink text-[14px]">{example.card.title}</p>
                    <p className="text-[12px] text-body font-medium mt-0.5">{example.card.subtitle}</p>
                  </div>
                </div>
                <div className="flex items-center justify-end pt-3 mt-3">
                  <span className="text-primary font-semibold text-[13px] flex items-center gap-1">
                    {example.card.action}
                    <ChevronRight className="h-3.5 w-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </span>
                </div>
              </motion.div>
            )}
          </div>
        </motion.div>
      )}
    </div>
  );
}

export function HeroSection() {
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setActiveIndex((current) => (current + 1) % EXAMPLES.length);
    }, 8000); // 8s rotation for better reading time
    return () => clearInterval(timer);
  }, [activeIndex]);

  return (
    <section className="pt-20 pb-16 sm:pt-28 sm:pb-24 max-w-7xl mx-auto px-6 relative">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">

        {/* LEFT COLUMN: Hero Copy */}
        <div className="lg:col-span-7 flex flex-col items-start text-left">
          <motion.span
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="text-xs font-mono font-bold uppercase tracking-widest text-primary mb-6 block"
          >
            Universal Conversational Agent
          </motion.span>

          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-ink leading-[1.05]"
          >
            Turn every conversation into{" "}
            <span className="text-primary">customers.</span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            className="mt-6 text-base sm:text-lg text-body max-w-lg leading-relaxed"
          >
            Vovrik AI is the intelligent conversational agent for your business. It understands customer intent,
            answers from your verified catalog, and guides conversations to direct inquiries and sales.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mt-10 flex flex-wrap items-center gap-4"
          >
            <Link
              href="/signup"
              className="flex items-center gap-2 rounded-md bg-primary hover:bg-primary-hover active:bg-primary text-canvas text-sm font-semibold px-7 py-3.5 transition-colors cursor-pointer"
            >
              <span>Deploy Your Agent Free</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/login"
              className="flex items-center gap-2 rounded-md bg-canvas-soft hover:bg-canvas-soft-2 text-ink text-sm font-semibold px-6 py-3.5 transition-colors cursor-pointer"
            >
              <span>Sign In to Workspace</span>
            </Link>
          </motion.div>
        </div>

        {/* RIGHT COLUMN: Flat Agent Widget */}
        <div className="lg:col-span-5 flex justify-center lg:justify-end">
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.4 }}
            className="w-full max-w-[380px] h-[540px] bg-canvas-soft-2 rounded-xl flex flex-col overflow-hidden relative"
          >
            {/* Widget Header */}
            <div className="bg-canvas-soft-2 px-6 py-4 flex items-center justify-between shrink-0 z-10 sticky top-0">
              <div className="flex items-center gap-3">
                <div className="relative">
                  <div className="h-10 w-10 rounded-full bg-primary flex items-center justify-center">
                    <Bot className="h-5 w-5 text-canvas" />
                  </div>
                  <span className="absolute bottom-0 right-0 h-3 w-3 rounded-full bg-emerald-500 border-2 border-canvas-soft-2" />
                </div>
                <div>
                  <h3 className="text-[15px] font-bold text-ink leading-tight">Vovrik AI</h3>
                  <p className="text-[11px] text-body font-medium">Replies instantly</p>
                </div>
              </div>
            </div>

            {/* Widget Chat Area */}
            <div className="flex-1 bg-canvas-soft p-5 relative overflow-y-auto overflow-x-hidden flex flex-col justify-end">
              <AnimatePresence mode="wait">
                <motion.div
                  key={EXAMPLES[activeIndex].id}
                  initial={{ opacity: 0, x: 20 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0, x: -20 }}
                  transition={{ duration: 0.4, ease: "easeOut" }}
                  className="w-full"
                >
                  <ChatSequence example={EXAMPLES[activeIndex]} />
                </motion.div>
              </AnimatePresence>
            </div>

            {/* Widget Input Box */}
            <div className="bg-canvas-soft-2 p-4 shrink-0 z-10">
              <div className="flex items-center gap-2 bg-canvas-soft rounded-lg pl-4 pr-1.5 py-1.5">
                <input
                  type="text"
                  placeholder="Type your message..."
                  className="bg-transparent flex-1 outline-none text-[14px] text-ink placeholder:text-mute"
                  disabled
                />
                <button className="h-8 w-8 rounded-md bg-primary flex items-center justify-center shrink-0">
                  <Send className="h-3.5 w-3.5 text-canvas ml-0.5" />
                </button>
              </div>

              <div className="flex items-center justify-center gap-2 mt-3">
                {EXAMPLES.map((_, i) => (
                  <button
                    key={i}
                    onClick={() => setActiveIndex(i)}
                    className="p-2 -m-2 focus:outline-none group"
                    aria-label={`View example ${i + 1}`}
                  >
                    <span
                      className={`block h-1.5 rounded-full transition-all duration-300 group-hover:bg-primary/80 ${i === activeIndex ? 'w-5 bg-primary' : 'w-1.5 bg-mute'}`}
                    />
                  </button>
                ))}
              </div>
            </div>
          </motion.div>
        </div>

      </div>

    </section>
  );
}
