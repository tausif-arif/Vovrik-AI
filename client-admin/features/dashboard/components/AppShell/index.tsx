"use client";

import { ReactNode, useState, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquare, BookOpen, Palette, Settings, LogOut, Home, TestTube } from "lucide-react";
import { useSession } from "../../../auth/hooks/useSession";
import Playground from "../Playground";
import CommandPalette from "../CommandPalette";

interface NavItem {
  label: string;
  path: string;
  icon: ReactNode;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Home", path: "/dashboard/home", icon: <Home className="h-5 w-5" /> },
  { label: "Conversations", path: "/dashboard/conversations", icon: <MessageSquare className="h-5 w-5" /> },
  { label: "Train", path: "/dashboard/train", icon: <BookOpen className="h-5 w-5" /> },
  { label: "Design", path: "/dashboard/design", icon: <Palette className="h-5 w-5" /> },
  { label: "Settings", path: "/dashboard/settings", icon: <Settings className="h-5 w-5" /> },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useSession();
  const [playgroundOpen, setPlaygroundOpen] = useState(false);

  return (
    <>
      <div className="flex h-screen overflow-hidden bg-canvas-soft">
        {/* Sidebar */}
        <aside className="flex w-64 flex-shrink-0 flex-col border-r border-hairline bg-canvas">
          {/* Logo */}
          <div className="border-b border-hairline p-lg">
            <h1 className="text-lg font-semibold text-ink">Smart Agent</h1>
            <p className="mt-xxs text-xs text-mute">Admin Dashboard</p>
          </div>

          {/* Navigation */}
          <nav className="flex-1 overflow-y-auto p-sm">
            {NAV_ITEMS.map((item) => {
              const isActive = pathname === item.path;
              return (
                <button
                  key={item.path}
                  onClick={() => router.push(item.path)}
                  className={`group relative mb-xxs flex w-full items-center gap-sm rounded-sm px-sm py-xs text-left transition-colors ${
                    isActive
                      ? "bg-canvas-soft text-ink"
                      : "text-body hover:bg-canvas-soft hover:text-ink"
                  }`}
                >
                  {isActive && (
                    <div className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r bg-ink" />
                  )}
                  <div className={isActive ? "ml-xs" : ""}>{item.icon}</div>
                  <span className="text-sm font-medium">{item.label}</span>
                </button>
              );
            })}

            {/* Playground Button */}
            <button
              onClick={() => setPlaygroundOpen(true)}
              className="group relative mb-xxs mt-md flex w-full items-center gap-sm rounded-sm border border-dashed border-hairline-strong px-sm py-xs text-left text-body transition-colors hover:border-ink hover:bg-canvas-soft hover:text-ink"
            >
              <TestTube className="h-5 w-5" />
              <span className="text-sm font-medium">Playground</span>
            </button>
          </nav>

          {/* User */}
          <div className="border-t border-hairline p-sm">
            <div className="rounded-sm bg-canvas-soft p-sm">
              <p className="text-sm font-medium text-ink">{user?.email}</p>
              <button
                onClick={() => signOut()}
                className="mt-xs flex items-center gap-xs text-xs text-body hover:text-ink"
              >
                <LogOut className="h-3 w-3" />
                Sign out
              </button>
            </div>
          </div>
        </aside>

        {/* Main content */}
        <main className="flex flex-1 overflow-hidden">{children}</main>
      </div>

      <Playground isOpen={playgroundOpen} onClose={() => setPlaygroundOpen(false)} />
      <CommandPalette isOpen={commandPaletteOpen} onClose={() => setCommandPaletteOpen(false)} />
    </>
  );
}
