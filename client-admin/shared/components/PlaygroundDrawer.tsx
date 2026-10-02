import { useEffect, useState } from "react";
import { HostedChat } from "../../features/dashboard/screens/HostedChat";
import { Button } from "./Button";

export function PlaygroundDrawer({ 
  isOpen, 
  onClose 
}: { 
  isOpen: boolean; 
  onClose: () => void 
}) {
  if (!isOpen) return null;

  return (
    <>
      {/* Backdrop */}
      <div 
        className="fixed inset-0 bg-ink/20 z-40 animate-in fade-in backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* Drawer */}
      <div className="fixed top-0 right-0 h-screen w-[400px] bg-canvas shadow-2xl z-50 animate-in slide-in-from-right duration-300 border-l border-hairline flex flex-col">
        <div className="flex items-center justify-between p-4 border-b border-hairline">
          <h2 className="text-lg font-semibold text-ink">Playground</h2>
          <Button variant="ghost" size="sm" onClick={onClose}>Close</Button>
        </div>
        
        <div className="flex-1 overflow-hidden relative">
          <HostedChat />
        </div>
      </div>
    </>
  );
}
