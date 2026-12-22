"use client";

import { ReactNode } from "react";
import { BookOpen, Home, MessageSquare, Palette, Settings, Smartphone } from "lucide-react";
import Playground from "../Playground";
import CommandPalette from "../CommandPalette";
import { CreateWorkspaceModal } from "./components/CreateWorkspaceModal";
import { MobileBottomNav, MobileHeader } from "./components/MobileHeader";
import { SidebarNav, type NavItem } from "./components/SidebarNav";
import { useAppShell } from "./hooks/useAppShell";

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", path: "/dashboard/home", icon: <Home className="h-4 w-4" /> },
  { label: "Conversations", path: "/dashboard/conversations", icon: <MessageSquare className="h-4 w-4" /> },
  { label: "WhatsApp", path: "/dashboard/whatsapp", icon: <Smartphone className="h-4 w-4 text-[#25D366]" /> },
  { label: "Train & Catalog", path: "/dashboard/train", icon: <BookOpen className="h-4 w-4" /> },
  { label: "Widget Studio", path: "/dashboard/design", icon: <Palette className="h-4 w-4" /> },
  { label: "Settings", path: "/dashboard/settings", icon: <Settings className="h-4 w-4" /> },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const shell = useAppShell();

  return (
    <>
      <div className="flex h-screen overflow-hidden bg-canvas-soft flex-col md:flex-row text-ink font-sans">
        <MobileHeader
          tenantName={shell.currentTenant.name}
          onOpenPlayground={() => shell.setPlaygroundOpen(true)}
        />

        <SidebarNav
          navItems={NAV_ITEMS}
          pathname={shell.pathname}
          tenants={shell.tenants}
          currentTenantName={shell.currentTenant.name}
          activeTenantId={shell.user?.tenant_id}
          userEmail={shell.user?.email}
          isDropdownOpen={shell.isDropdownOpen}
          onToggleDropdown={() => shell.setIsDropdownOpen(!shell.isDropdownOpen)}
          onSelectTenant={shell.switchTenant}
          onOpenCreateModal={() => {
            shell.setIsDropdownOpen(false);
            shell.setIsCreateModalOpen(true);
          }}
          onOpenPlayground={() => shell.setPlaygroundOpen(true)}
          onNavigate={shell.navigate}
          onSignOut={shell.signOut}
        />

        <main className="flex-1 overflow-y-auto relative z-10 pb-[70px] md:pb-0 bg-canvas-soft">
          {children}
        </main>

        <MobileBottomNav
          navItems={NAV_ITEMS}
          pathname={shell.pathname}
          onNavigate={shell.navigate}
        />
      </div>

      <Playground isOpen={shell.playgroundOpen} onClose={() => shell.setPlaygroundOpen(false)} />
      <CommandPalette />
      <CreateWorkspaceModal
        isOpen={shell.isCreateModalOpen}
        name={shell.newAgentName}
        isCreating={shell.isCreating}
        onNameChange={shell.setNewAgentName}
        onClose={() => shell.setIsCreateModalOpen(false)}
        onSubmit={shell.createAgent}
      />
    </>
  );
}
