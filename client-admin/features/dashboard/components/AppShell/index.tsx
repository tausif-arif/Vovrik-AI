"use client";

import { ReactNode, useState, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { MessageSquare, BookOpen, Palette, Settings, LogOut, Home, TestTube, Sparkles, ChevronDown, Plus, Loader2 } from "lucide-react";
import { useSession } from "../../../auth/hooks/useSession";
import { fetchApi } from "../../../../lib/api";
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

interface Tenant {
  id: string;
  name: string;
  slug: string;
  role: string;
}

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, signOut } = useSession();
  const [playgroundOpen, setPlaygroundOpen] = useState(false);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newAgentName, setNewAgentName] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  useEffect(() => {
    async function fetchTenants() {
      try {
        const data = await fetchApi("/auth/my-tenants");
        setTenants(data);
      } catch (err) {
        console.error("Failed to load tenants", err);
      }
    }
    if (user) fetchTenants();
  }, [user]);

  const switchTenant = async (tenantId: string) => {
    try {
      await fetchApi("/auth/switch", {
        method: "POST",
        body: JSON.stringify({ tenant_id: tenantId }),
      });
      setIsDropdownOpen(false);
      // Reload page to re-fetch all tenant-scoped data
      window.location.href = "/dashboard/home";
    } catch (err) {
      alert("Failed to switch agent workspace.");
    }
  };

  const createAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAgentName.trim()) return;
    setIsCreating(true);
    try {
      const data = await fetchApi("/auth/my-tenants", {
        method: "POST",
        body: JSON.stringify({ tenant_name: newAgentName })
      });
      setTenants([...tenants, data]);
      await switchTenant(data.id);
    } catch (err) {
      alert("Failed to create agent");
      setIsCreating(false);
    }
  };

  const currentTenant = tenants.find(t => t.id === user?.tenant_id) || { name: "Smart Agent", slug: "" };

  return (
    <>
      <div className="flex h-screen overflow-hidden bg-canvas-soft flex-col md:flex-row">
        
        {/* Mobile Header (Top) */}
        <div className="md:hidden flex items-center justify-between border-b border-hairline bg-canvas p-md shrink-0 z-20">
          <div className="flex items-center gap-sm">
            <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-link text-white font-bold">
              {currentTenant.name.substring(0, 2).toUpperCase()}
            </div>
            <h1 className="text-lg font-semibold text-ink">{currentTenant.name}</h1>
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
          {/* Logo / Tenant Switcher */}
          <div className="border-b border-hairline p-md shrink-0 relative">
            <button 
              onClick={() => setIsDropdownOpen(!isDropdownOpen)}
              className="flex items-center justify-between w-full p-xs hover:bg-canvas-soft rounded-sm transition-colors text-left"
            >
              <div className="flex items-center gap-sm truncate">
                <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-link text-white font-bold shrink-0">
                  {currentTenant.name.substring(0, 2).toUpperCase()}
                </div>
                <div className="truncate">
                  <h1 className="text-sm font-semibold text-ink leading-none truncate">{currentTenant.name}</h1>
                  <p className="mt-xxs text-xs text-mute truncate">Admin Dashboard</p>
                </div>
              </div>
              <ChevronDown className="h-4 w-4 text-mute shrink-0" />
            </button>
            
            {/* Dropdown Menu */}
            {isDropdownOpen && (
              <div className="absolute top-full left-md right-md mt-1 bg-white rounded-lg shadow-xl border border-hairline overflow-hidden z-[100]">
                <div className="max-h-60 overflow-y-auto p-1">
                  {tenants.map(t => (
                    <button
                      key={t.id}
                      onClick={() => switchTenant(t.id)}
                      className={`w-full text-left px-sm py-2 text-sm rounded-sm transition-colors flex items-center justify-between ${
                        t.id === user?.tenant_id ? 'bg-link/10 text-link font-medium' : 'hover:bg-canvas-soft text-ink'
                      }`}
                    >
                      <span className="truncate">{t.name}</span>
                      {t.id === user?.tenant_id && <Sparkles className="h-3 w-3" />}
                    </button>
                  ))}
                </div>
                <div className="border-t border-hairline p-1">
                  <button 
                    onClick={() => { setIsDropdownOpen(false); setIsCreateModalOpen(true); }}
                    className="w-full text-left px-sm py-2 text-sm text-link hover:bg-canvas-soft rounded-sm transition-colors flex items-center gap-xs font-medium"
                  >
                    <Plus className="h-4 w-4" /> Create New Agent
                  </button>
                </div>
              </div>
            )}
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
      
      {/* Create Agent Modal */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-ink/50 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl bg-canvas p-6 shadow-2xl">
            <h2 className="text-xl font-bold text-ink mb-2">Create New Agent</h2>
            <p className="text-sm text-body mb-6">Create a new workspace for another business or website.</p>
            
            <form onSubmit={createAgent}>
              <div className="mb-6">
                <label className="block text-sm font-semibold text-ink mb-1">Business Name</label>
                <input
                  type="text"
                  value={newAgentName}
                  onChange={(e) => setNewAgentName(e.target.value)}
                  placeholder="e.g. Acme Corp"
                  className="w-full rounded-md border border-hairline px-3 py-2 text-ink focus:border-link focus:outline-none"
                  autoFocus
                  disabled={isCreating}
                />
              </div>
              <div className="flex gap-3 justify-end">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-body hover:text-ink"
                  disabled={isCreating}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!newAgentName.trim() || isCreating}
                  className="flex items-center gap-2 rounded-full bg-link px-4 py-2 text-sm font-semibold text-white hover:bg-link-deep disabled:opacity-50"
                >
                  {isCreating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                  Create Agent
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
