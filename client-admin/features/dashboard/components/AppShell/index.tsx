"use client";

import { ReactNode, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquare, BookOpen, Palette, Settings, LogOut, Home, TestTube, Sparkles } from "lucide-react";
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
      <div className="flex h-screen overflow-hidden bg-canvas-soft flex-col md:flex-row">
        
        {/* Mobile Header (Top) */}
        <div className="md:hidden flex items-center justify-between border-b border-hairline bg-canvas p-md shrink-0 z-20">
          <div className="flex items-center gap-sm">
            <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-link text-white font-bold">
              SA
            </div>
            <h1 className="text-lg font-semibold text-ink">Smart Agent</h1>
          </div>
          <button 
            onClick={() => setPlaygroundOpen(true)} 
            className="flex items-center justify-center rounded-full bg-canvas-soft p-xs text-ink transition-colors hover:bg-canvas-soft-2"
          >
            <TestTube className="h-5 w-5" />
          </button>
        </div>

        {/* Desktop Sidebar */}
        <aside className="hidden md:flex w-64 flex-shrink-0 flex-col border-r border-hairline bg-canvas relative z-20">
          {/* Logo */}
          <div className="border-b border-hairline p-lg shrink-0 flex items-center gap-sm">
            <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-link text-white font-bold">
              SA
            </div>
            <div>
              <h1 className="text-lg font-semibold text-ink leading-none">Smart Agent</h1>
              <p className="mt-xxs text-xs text-mute">Admin Dashboard</p>
            </div>
          </div>

          {/* Navigation */}
          <nav className="flex-1 overflow-y-auto p-sm space-y-xxs">
            {NAV_ITEMS.map((item) => {
              const isActive = pathname === item.path;
              return (
                <button
                  key={item.path}
                  onClick={() => router.push(item.path)}
                  className={`group relative flex w-full items-center gap-sm rounded-sm px-sm py-xs text-left transition-colors ${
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

            <div className="pt-md pb-xs">
              <div className="h-px w-full bg-hairline"></div>
            </div>

            {/* Setup Wizard Button */}
            <button
              onClick={() => router.push("/onboarding")}
              className="group flex w-full items-center gap-sm rounded-sm bg-canvas px-sm py-xs text-left text-ink transition-colors border border-hairline hover:bg-canvas-soft"
            >
              <Sparkles className="h-5 w-5 text-link" />
              <span className="text-sm font-medium">Setup Wizard</span>
            </button>

            {/* Playground Button */}
            <button
              onClick={() => setPlaygroundOpen(true)}
              className="group flex w-full items-center gap-sm rounded-sm border border-dashed border-hairline-strong bg-canvas px-sm py-xs text-left text-body transition-colors hover:border-ink hover:text-ink mt-xs"
            >
              <TestTube className="h-5 w-5" />
              <span className="text-sm font-medium">Playground</span>
            </button>

            {/* Live Preview Button */}
            <a
              href="/preview"
              target="_blank"
              rel="noopener noreferrer"
              className="group flex w-full items-center gap-sm rounded-sm border border-dashed border-hairline-strong bg-canvas px-sm py-xs text-left text-body transition-colors hover:border-ink hover:text-ink mt-xs"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
              </svg>
              <span className="text-sm font-medium">Live Preview</span>
            </a>
          </nav>

          {/* User */}
          <div className="border-t border-hairline p-sm shrink-0">
            <div className="rounded-sm bg-canvas-soft p-sm border border-transparent hover:border-hairline transition-colors">
              <p className="text-sm font-medium text-ink truncate">{user?.email}</p>
              <button
                onClick={() => signOut()}
                className="mt-xs flex items-center gap-xs text-xs text-body hover:text-ink transition-colors"
              >
                <LogOut className="h-3 w-3" />
                Sign out
              </button>
            </div>
          </div>
        </aside>

        {/* Main content */}
        <main className="flex-1 overflow-y-auto relative z-10 pb-[65px] md:pb-0 bg-canvas-soft">
          {children}
        </main>

        {/* Mobile Bottom Nav */}
        <nav className="md:hidden fixed bottom-0 left-0 right-0 border-t border-hairline bg-canvas flex items-center justify-around px-sm py-xs z-30 pb-safe">
            {NAV_ITEMS.map(item => {
               const isActive = pathname === item.path;
               return (
                 <button 
                   key={item.path}
                   onClick={() => router.push(item.path)} 
                   className={`flex flex-col items-center justify-center p-xs min-w-[64px] rounded-sm transition-colors ${
                     isActive ? "text-link" : "text-body hover:text-ink"
                   }`}
                 >
                   {item.icon}
                   <span className="text-[10px] mt-1 font-medium">{item.label}</span>
                 </button>
               )
            })}
        </nav>
      </div>

      <Playground isOpen={playgroundOpen} onClose={() => setPlaygroundOpen(false)} />
      <CommandPalette />
    </>
  );
}
