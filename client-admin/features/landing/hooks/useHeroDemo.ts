"use client";

import { useEffect, useState } from "react";

export interface HeroExample {
  id: string;
  label: string;
  visitor: string;
  agent: string;
  cardTitle: string;
  cardSubtitle: string;
  cardAction: string;
}

export const HERO_EXAMPLES: HeroExample[] = [
  {
    id: "medical",
    label: "Clinics",
    visitor: "I need to book a doctor visit this weekend.",
    agent: "Dr. Sharma has morning slots open this Saturday. Share your phone number or tap below to visit our booking page.",
    cardTitle: "Dr. A. Sharma — Cardiology",
    cardSubtitle: "Saturday · 10:30 AM – 1:00 PM",
    cardAction: "View Booking Page",
  },
  {
    id: "ecommerce",
    label: "Retail",
    visitor: "Do you have the ErgoPro Chair in Matte Black?",
    agent: "Yes, the ErgoPro Office Chair is available in Matte Black with 24-hour dispatch and free shipping.",
    cardTitle: "ErgoPro Office Chair",
    cardSubtitle: "Matte Black · $299",
    cardAction: "View Product",
  },
  {
    id: "hotels",
    label: "Hotels",
    visitor: "Looking for a room for 2 guests this weekend.",
    agent: "Our Deluxe Double Room is available for Saturday check-in and includes breakfast and Wi-Fi.",
    cardTitle: "Deluxe Double Room",
    cardSubtitle: "2 Guests · Breakfast Included",
    cardAction: "Check Availability",
  },
  {
    id: "services",
    label: "Services",
    visitor: "What tools or plans do you offer for teams?",
    agent: "All core tools are free in the browser, and our Pro Team Plan includes shared workspaces and priority support.",
    cardTitle: "Pro Team Plan",
    cardSubtitle: "Shared Workspace · Priority Support",
    cardAction: "Compare Plans",
  },
];

export function useHeroDemo() {
  const [activeIndex, setActiveIndex] = useState(0);
  const [step, setStep] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setActiveIndex((current) => (current + 1) % HERO_EXAMPLES.length);
    }, 7000);
    return () => clearInterval(timer);
  }, []);

  const activeExample = HERO_EXAMPLES[activeIndex];

  useEffect(() => {
    setStep(0);
    const t1 = setTimeout(() => setStep(1), 450);
    const t2 = setTimeout(() => setStep(2), 1400);
    const t3 = setTimeout(() => setStep(3), 1950);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, [activeExample.id]);

  return {
    examples: HERO_EXAMPLES,
    activeIndex,
    activeExample,
    step,
    selectExample: setActiveIndex,
  };
}
