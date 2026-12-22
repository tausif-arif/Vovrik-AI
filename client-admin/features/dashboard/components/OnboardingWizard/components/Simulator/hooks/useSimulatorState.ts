"use client";

import { useState } from "react";
import type { OfferingItem } from "../../../types";

export function useSimulatorState(onSendMessage: (text: string) => void) {
  const [activeTab, setActiveTab] = useState<"home" | "chat">("home");
  const [isOpen, setIsOpen] = useState(true);
  const [viewMode, setViewMode] = useState<"website" | "standalone">("standalone");
  const [inputText, setInputText] = useState("");

  const handleSend = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inputText.trim()) return;
    onSendMessage(inputText.trim());
    setInputText("");
  };

  const handleChipClick = (chip: string) => {
    setActiveTab("chat");
    setIsOpen(true);
    onSendMessage(chip);
  };

  const handleOfferingClick = (item: OfferingItem) => {
    setActiveTab("chat");
    setIsOpen(true);
    onSendMessage(`Tell me more about ${item.name}`);
  };

  return {
    activeTab,
    setActiveTab,
    isOpen,
    setIsOpen,
    viewMode,
    setViewMode,
    inputText,
    setInputText,
    handleSend,
    handleChipClick,
    handleOfferingClick,
  };
}
