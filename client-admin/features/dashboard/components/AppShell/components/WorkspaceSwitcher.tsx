"use client";

import { ChevronDown, Plus } from "lucide-react";
import type { TenantItem } from "../hooks/useAppShell";

interface WorkspaceSwitcherProps {
  tenants: TenantItem[];
  currentTenantName: string;
  activeTenantId?: string;
  isDropdownOpen: boolean;
  onToggleDropdown: () => void;
  onSelectTenant: (id: string) => void;
  onOpenCreateModal: () => void;
}

export function WorkspaceSwitcher({
  tenants,
  currentTenantName,
  activeTenantId,
  isDropdownOpen,
  onToggleDropdown,
  onSelectTenant,
  onOpenCreateModal,
}: WorkspaceSwitcherProps) {
  return (
    <div className="p-3.5 shrink-0 relative">
      <button
        onClick={onToggleDropdown}
        className="flex items-center justify-between w-full p-2 hover:bg-canvas-soft rounded-md transition-colors text-left cursor-pointer"
      >
        <div className="flex items-center gap-2.5 truncate">
          <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary text-on-primary font-bold text-xs shrink-0">
            {currentTenantName ? currentTenantName.substring(0, 2).toUpperCase() : "·"}
          </div>
          <div className="truncate">
            <div className="flex items-center gap-1.5">
              {currentTenantName ? (
                <span className="text-sm font-bold text-ink leading-none truncate">{currentTenantName}</span>
              ) : (
                <span className="h-3.5 w-24 rounded-sm bg-canvas-soft-2 animate-pulse" />
              )}
              <span className="flex h-1.5 w-1.5 rounded-full bg-success shrink-0" />
            </div>
            <p className="mt-1 text-xs text-mute font-medium leading-none">AI Agent Workspace</p>
          </div>
        </div>
        <ChevronDown className="h-4 w-4 text-mute shrink-0" />
      </button>

      {isDropdownOpen && (
        <div className="absolute top-full left-3.5 right-3.5 mt-1 bg-canvas rounded-lg border border-hairline overflow-hidden z-[100] shadow-level-3">
          <div className="p-2 border-b border-hairline">
            <span className="text-[10px] font-semibold text-mute uppercase tracking-wider px-2">Workspaces</span>
          </div>
          <div className="max-h-56 overflow-y-auto p-1 space-y-0.5">
            {tenants.map((t) => (
              <button
                key={t.id}
                onClick={() => onSelectTenant(t.id)}
                className={`w-full text-left px-2.5 py-2 text-xs rounded-sm transition-colors flex items-center justify-between cursor-pointer ${
                  t.id === activeTenantId ? "bg-canvas-soft text-ink font-semibold" : "hover:bg-canvas-soft text-body hover:text-ink"
                }`}
              >
                <span className="truncate">{t.name}</span>
                {t.id === activeTenantId && (
                  <span className="rounded-full bg-success/15 px-1.5 py-0.5 text-[9px] font-medium text-success">Active</span>
                )}
              </button>
            ))}
          </div>
          <div className="border-t border-hairline p-1">
            <button
              onClick={onOpenCreateModal}
              className="w-full text-left px-2.5 py-2 text-xs text-ink hover:bg-canvas-soft rounded-sm transition-colors flex items-center gap-1.5 font-medium cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5 text-primary" /> Create New Workspace
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
