"use client";

import { ReactNode, useState, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { 
  MessageSquare, 
  BookOpen, 
  Palette, 
  Settings, 
  LogOut, 
  Home, 
  Sparkles, 
  ChevronDown, 
  Plus, 
  Loader2, 
  ExternalLink,
  Bot,
  Activity,
  Smartphone
} from "lucide-react";
import { useSession } from "../../../auth/hooks/useSession";
import { fetchApi } from "../../../../lib/api";
import Playground from "../Playground";
import CommandPalette from "../CommandPalette";

interface NavItem {
  label: string;
  path: string;
  icon: ReactNode;
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", path: "/dashboard/home", icon: <Home className="h-4 w-4" /> },
  { label: "Conversations", path: "/dashboard/conversations", icon: <MessageSquare className="h-4 w-4" /> },
  { label: "WhatsApp", path: "/dashboard/whatsapp", icon: <Smartphone className="h-4 w-4 text-[#25D366]" /> },
  { label: "Train & Catalog", path: "/dashboard/train", icon: <BookOpen className="h-4 w-4" /> },
  { label: "Widget Studio", path: "/dashboard/design", icon: <Palette className="h-4 w-4" /> },
  { label: "Settings", path: "/dashboard/settings", icon: <Settings className="h-4 w-4" /> },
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
      const data = await fetchApi("/auth/switch", {
        method: "POST",
        body: JSON.stringify({ tenant_id: tenantId }),
      });
      if (data?.access_token && data?.user) {
        useSession.getState().setSession(data.user, data.access_token);
        localStorage.setItem("sa_access_token", data.access_token);
      }
      setIsDropdownOpen(false);
      window.location.href = "/dashboard/home";
    } catch (err) {
      alert("Failed to switch workspace.");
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

  const currentTenant = tenants.find(t => t.id === user?.tenant_id) || { name: "My Agent", slug: "" };

  return (
    <>
      <div className="flex h-screen overflow-hidden bg-canvas-soft flex-col md:flex-row text-ink font-sans">
        
        {/* Mobile Header (Top) */}
        <header className="md:hidden flex items-center justify-between bg-canvas px-4 py-3 border-b border-hairline shrink-0 z-30">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary text-on-primary font-bold text-xs border-b border-hairline">
              {currentTenant.name.substring(0, 2).toUpperCase()}
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-sm font-bold text-ink leading-none">{currentTenant.name}</span>
                <span className="flex h-2 w-2 rounded-full bg-success" title="Agent Live" />
              </div>
              <span className="text-[10px] text-mute font-medium leading-none">Autonomous Agent</span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button 
              onClick={() => setPlaygroundOpen(true)} 
              className="flex items-center gap-1 rounded-sm bg-primary text-on-primary px-2.5 py-1.5 text-xs font-semibold border-b border-hairline hover:bg-primary-hover transition-colors"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Test Agent</span>
            </button>
          </div>
        </header>

        {/* Desktop Sidebar */}
        <aside className="hidden md:flex w-64 flex-shrink-0 flex-col bg-canvas border-r border-hairline relative z-20">
          
          {/* Workspace Switcher */}
          <div className="p-3.5 shrink-0 relative">
            <button 
              onClick={() => setIsDropdownOpen(!isDropdownOpen)}
              className="flex items-center justify-between w-full p-2 hover:bg-canvas-soft rounded-md transition-colors text-left"
            >
              <div className="flex items-center gap-2.5 truncate">
                <div className="flex h-8 w-8 items-center justify-center rounded-sm bg-primary text-on-primary font-bold text-xs shrink-0 border-b border-hairline">
                  {currentTenant.name.substring(0, 2).toUpperCase()}
                </div>
                <div className="truncate">
                  <div className="flex items-center gap-1.5">
                    <span className="text-sm font-bold text-ink leading-none truncate">{currentTenant.name}</span>
                    <span className="flex h-1.5 w-1.5 rounded-full bg-success shrink-0" title="Online" />
                  </div>
                  <p className="mt-1 text-xs text-mute font-medium leading-none">AI Agent Workspace</p>
                </div>
              </div>
              <ChevronDown className="h-4 w-4 text-mute shrink-0" />
            </button>
            
            {/* Workspace Dropdown */}
            {isDropdownOpen && (
              <div className="absolute top-full left-3.5 right-3.5 mt-1 bg-canvas rounded-lg border border-hairline overflow-hidden z-[100] animate-in fade-in duration-150">
                <div className="p-2 border-b border-hairline">
                  <span className="text-[10px] font-semibold text-mute uppercase tracking-wider px-2">Workspaces</span>
                </div>
                <div className="max-h-56 overflow-y-auto p-1 space-y-0.5">
                  {tenants.map(t => (
                    <button
                      key={t.id}
                      onClick={() => switchTenant(t.id)}
                      className={`w-full text-left px-2.5 py-2 text-xs rounded-sm transition-colors flex items-center justify-between ${
                        t.id === user?.tenant_id ? 'bg-canvas-soft text-ink font-semibold' : 'hover:bg-canvas-soft text-body hover:text-ink'
                      }`}
                    >
                      <div className="flex items-center gap-2 truncate">
                        <span className="truncate">{t.name}</span>
                        {t.id === user?.tenant_id && (
                          <span className="rounded-full bg-success/15 px-1.5 py-0.2 text-[9px] font-medium text-success">Active</span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
                <div className="border-t border-hairline p-1">
                  <button 
                    onClick={() => { setIsDropdownOpen(false); setIsCreateModalOpen(true); }}
                    className="w-full text-left px-2.5 py-2 text-xs text-ink hover:bg-canvas-soft rounded-sm transition-colors flex items-center gap-1.5 font-medium"
                  >
                    <Plus className="h-3.5 w-3.5 text-primary" /> Create New Workspace
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="px-3.5 pb-2">
            <button
              onClick={() => setPlaygroundOpen(true)}
              className="w-full flex items-center justify-center gap-2 rounded-sm bg-primary text-on-primary py-2 text-xs font-semibold hover:bg-primary-hover active:scale-[0.99] transition-all cursor-pointer"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Test Live Agent</span>
            </button>
          </div>

          {/* Navigation Links */}
          <nav className="flex-1 overflow-y-auto px-2.5 py-2 space-y-1">
            {NAV_ITEMS.map((item) => {
              const isActive = pathname === item.path;
              return (
                <button
                  key={item.path}
                  onClick={() => router.push(item.path)}
                  className={`group flex w-full items-center justify-between rounded-sm px-3 py-2 text-left transition-all ${
                    isActive
                      ? "bg-canvas-soft text-ink font-semibold border-b border-hairline"
                      : "text-body hover:bg-canvas-soft-2 hover:text-ink font-medium"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <span className={isActive ? "text-primary" : "text-mute group-hover:text-ink transition-colors"}>
                      {item.icon}
                    </span>
                    <span className="text-xs">{item.label}</span>
                  </div>
                  {isActive && (
                    <span className="h-1.5 w-1.5 rounded-full bg-primary" />
                  )}
                </button>
              );
            })}

            <div className="pt-3 pb-1">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-mute px-3">Live Tools</span>
            </div>

            {/* Quick Links */}
            <a
              href="/preview"
              target="_blank"
              rel="noopener noreferrer"
              className="group flex w-full items-center justify-between rounded-sm px-3 py-2 text-left text-body hover:bg-canvas-soft-2 hover:text-ink transition-colors text-xs font-medium"
            >
              <div className="flex items-center gap-2.5">
                <ExternalLink className="h-4 w-4 text-mute group-hover:text-ink" />
                <span>Website Preview</span>
              </div>
              <span className="text-[10px] text-mute group-hover:text-ink">↗</span>
            </a>

            <button
              onClick={() => router.push("/onboarding")}
              className="group flex w-full items-center justify-between rounded-sm px-3 py-2 text-left text-body hover:bg-canvas-soft-2 hover:text-ink transition-colors text-xs font-medium"
            >
              <div className="flex items-center gap-2.5">
                <Bot className="h-4 w-4 text-mute group-hover:text-ink" />
                <span>Setup Wizard</span>
              </div>
            </button>
          </nav>

          {/* Sidebar Footer / User */}
          <div className="p-3 shrink-0 border-t border-hairline">
            <div className="rounded-md bg-canvas-soft p-2.5">
              <div className="flex items-center justify-between">
                <div className="truncate pr-2">
                  <p className="text-xs font-bold text-ink truncate">{user?.email}</p>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    <span className="flex h-1.5 w-1.5 rounded-full bg-success" />
                    <span className="text-[10px] text-mute">AI Model Ready</span>
                  </div>
                </div>
                <button
                  onClick={() => signOut()}
                  className="rounded p-1 text-mute hover:text-ink hover:bg-canvas-soft-2 transition-colors cursor-pointer"
                  title="Sign out"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>
        </aside>

        {/* Main Content Area */}
        <main className="flex-1 overflow-y-auto relative z-10 pb-[70px] md:pb-0 bg-canvas-soft">
          {children}
        </main>

        {/* Mobile-First Bottom Nav Bar */}
        <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-canvas border-t border-hairline flex items-center justify-around px-2 py-1.5 z-40 pb-safe">
          {NAV_ITEMS.map((item) => {
            const isActive = pathname === item.path;
            return (
              <button
                key={item.path}
                onClick={() => router.push(item.path)}
                className={`flex flex-col items-center justify-center py-1 px-2 min-w-[56px] rounded-sm transition-all ${
                  isActive ? "text-ink font-bold" : "text-mute hover:text-ink font-medium"
                }`}
              >
                <div className={`p-1 rounded-sm ${isActive ? "text-primary" : ""}`}>
                  {item.icon}
                </div>
                <span className="text-[10px] leading-tight">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <Playground isOpen={playgroundOpen} onClose={() => setPlaygroundOpen(false)} />
      <CommandPalette />
      
      {/* Create Workspace Modal */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/30 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="w-full max-w-md rounded-lg bg-canvas p-6 border border-hairline">
            <h2 className="text-lg font-bold text-ink">Create New Workspace</h2>
            <p className="mt-1 text-xs text-body">Provision an independent AI Agent for a new domain or product line.</p>
            
            <form onSubmit={createAgent} className="mt-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-body mb-1.5">Workspace / Business Name</label>
                <input
                  type="text"
                  value={newAgentName}
                  onChange={(e) => setNewAgentName(e.target.value)}
                  placeholder="e.g. Acme SaaS"
                  className="w-full rounded-sm bg-canvas px-3.5 py-2 text-sm text-ink border-b border-hairline placeholder:text-mute focus:outline-none focus:ring-2 focus:ring-primary/25"
                  autoFocus
                  disabled={isCreating}
                />
              </div>
              <div className="flex gap-2 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-3.5 py-2 text-xs font-semibold text-body hover:text-ink transition-colors cursor-pointer"
                  disabled={isCreating}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!newAgentName.trim() || isCreating}
                  className="flex items-center gap-1.5 rounded-sm bg-primary px-4 py-2 text-xs font-semibold text-on-primary hover:bg-primary-hover transition-all disabled:opacity-50 cursor-pointer"
                >
                  {isCreating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
                  Create Workspace
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
