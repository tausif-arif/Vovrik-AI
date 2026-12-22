"use client";

import { ReactNode } from "react";
import { Bot, LogOut, Sparkles } from "lucide-react";
import type { TenantItem } from "../hooks/useAppShell";
import { WorkspaceSwitcher } from "./WorkspaceSwitcher";

export interface NavItem {
  label: string;
  path: string;
  icon: ReactNode;
}

interface SidebarNavProps {
  navItems: NavItem[];
  pathname: string | null;
  tenants: TenantItem[];
  currentTenantName: string;
  activeTenantId?: string;
  userEmail?: string;
  isDropdownOpen: boolean;
  onToggleDropdown: () => void;
  onSelectTenant: (id: string) => void;
  onOpenCreateModal: () => void;
  onOpenPlayground: () => void;
  onNavigate: (path: string) => void;
  onSignOut: () => void;
}

export function SidebarNav({
  navItems,
  pathname,
  tenants,
  currentTenantName,
  activeTenantId,
  userEmail,
  isDropdownOpen,
  onToggleDropdown,
  onSelectTenant,
  onOpenCreateModal,
  onOpenPlayground,
  onNavigate,
  onSignOut,
}: SidebarNavProps) {
  return (
    <aside className="hidden md:flex w-64 shrink-0 flex-col bg-canvas border-r border-hairline relative z-20">
      <WorkspaceSwitcher
        tenants={tenants}
        currentTenantName={currentTenantName}
        activeTenantId={activeTenantId}
        isDropdownOpen={isDropdownOpen}
        onToggleDropdown={onToggleDropdown}
        onSelectTenant={onSelectTenant}
        onOpenCreateModal={onOpenCreateModal}
      />

      <div className="px-3.5 pb-2">
        <button
          onClick={onOpenPlayground}
          className="w-full flex items-center justify-center gap-2 rounded-sm bg-primary text-on-primary py-2 text-xs font-semibold hover:bg-primary-hover transition-all cursor-pointer"
        >
          <Sparkles className="h-3.5 w-3.5" />
          <span>Test Live Agent</span>
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-2.5 py-2 space-y-1">
        {navItems.map((item) => {
          const isActive = pathname === item.path;
          return (
            <button
              key={item.path}
              onClick={() => onNavigate(item.path)}
              className={`group flex w-full items-center justify-between rounded-sm px-3 py-2 text-left transition-all cursor-pointer ${
                isActive ? "bg-canvas-soft text-ink font-semibold border-b border-hairline" : "text-body hover:bg-canvas-soft-2 hover:text-ink font-medium"
              }`}
            >
              <div className="flex items-center gap-2.5">
                <span className={isActive ? "text-primary" : "text-mute group-hover:text-ink"}>{item.icon}</span>
                <span className="text-xs">{item.label}</span>
              </div>
              {isActive && <span className="h-1.5 w-1.5 rounded-full bg-primary" />}
            </button>
          );
        })}

        <div className="pt-3 pb-1">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-mute px-3">Setup</span>
        </div>
        <button
          onClick={() => onNavigate("/onboarding")}
          className="group flex w-full items-center gap-2.5 rounded-sm px-3 py-2 text-left text-body hover:bg-canvas-soft-2 hover:text-ink transition-colors text-xs font-medium cursor-pointer"
        >
          <Bot className="h-4 w-4 text-mute group-hover:text-ink" />
          <span>Setup Wizard</span>
        </button>
      </nav>

      <div className="p-3 shrink-0 border-t border-hairline">
        <div className="rounded-md bg-canvas-soft p-2.5 flex items-center justify-between">
          <div className="truncate pr-2">
            <p className="text-xs font-bold text-ink truncate">{userEmail}</p>
            <div className="flex items-center gap-1.5 mt-0.5">
              <span className="flex h-1.5 w-1.5 rounded-full bg-success" />
              <span className="text-[10px] text-mute">AI Model Ready</span>
            </div>
          </div>
          <button
            onClick={onSignOut}
            className="rounded p-1 text-mute hover:text-ink hover:bg-canvas-soft-2 transition-colors cursor-pointer"
            title="Sign out"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </aside>
  );
}
