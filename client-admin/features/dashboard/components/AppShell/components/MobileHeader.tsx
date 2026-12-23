"use client";

import { Sparkles } from "lucide-react";
import type { NavItem } from "./SidebarNav";

interface MobileHeaderProps {
  tenantName: string;
  onOpenPlayground: () => void;
}

export function MobileHeader({ tenantName, onOpenPlayground }: MobileHeaderProps) {
  return (
    <header className="md:hidden flex items-center justify-between bg-canvas px-4 py-3 border-b border-hairline shrink-0 z-30">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary text-on-primary font-bold text-xs">
          {tenantName ? tenantName.substring(0, 2).toUpperCase() : "·"}
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            {tenantName ? (
              <span className="text-sm font-bold text-ink leading-none">{tenantName}</span>
            ) : (
              <span className="h-3.5 w-20 rounded-sm bg-canvas-soft-2 animate-pulse" />
            )}
            <span className="flex h-2 w-2 rounded-full bg-success" />
          </div>
          <span className="text-[10px] text-mute font-medium leading-none">Autonomous Agent</span>
        </div>
      </div>

      <button
        onClick={onOpenPlayground}
        className="flex items-center gap-1 rounded-sm bg-primary text-on-primary px-2.5 py-1.5 text-xs font-semibold hover:bg-primary-hover transition-colors cursor-pointer"
      >
        <Sparkles className="h-3.5 w-3.5" />
        <span>Test Agent</span>
      </button>
    </header>
  );
}

interface MobileBottomNavProps {
  navItems: NavItem[];
  pathname: string | null;
  onNavigate: (path: string) => void;
}

export function MobileBottomNav({ navItems, pathname, onNavigate }: MobileBottomNavProps) {
  return (
    <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-canvas border-t border-hairline flex items-center justify-around px-2 py-1.5 z-40 pb-safe">
      {navItems.map((item) => {
        const isActive = pathname === item.path;
        return (
          <button
            key={item.path}
            onClick={() => onNavigate(item.path)}
            className={`flex flex-col items-center justify-center py-1 px-2 min-w-[56px] rounded-sm transition-all ${
              isActive ? "text-ink font-bold" : "text-mute hover:text-ink font-medium"
            }`}
          >
            <div className={`p-1 rounded-sm ${isActive ? "text-primary" : ""}`}>{item.icon}</div>
            <span className="text-[10px] leading-tight">{item.label}</span>
          </button>
        );
      })}
    </nav>
  );
}
