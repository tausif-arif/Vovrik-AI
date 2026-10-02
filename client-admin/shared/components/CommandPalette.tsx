import { useEffect, useState } from "react";

export function CommandPalette({ 
  onNavigate,
  onOpenPlayground
}: { 
  onNavigate: (tab: string) => void;
  onOpenPlayground: () => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState("");

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setIsOpen((prev) => !prev);
      }
      if (e.key === "Escape" && isOpen) {
        setIsOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen]);

  if (!isOpen) return null;

  const commands = [
    { id: "home", label: "Go to Home", action: () => onNavigate("home") },
    { id: "conversations", label: "Go to Inbox", action: () => onNavigate("conversations") },
    { id: "train", label: "Train Agent", action: () => onNavigate("train") },
    { id: "design", label: "Design Settings", action: () => onNavigate("design") },
    { id: "settings", label: "Manage Domains & Team", action: () => onNavigate("settings") },
    { id: "advanced", label: "Advanced (Traces)", action: () => onNavigate("advanced") },
    { id: "playground", label: "Open Playground", action: () => onOpenPlayground() },
  ];

  const filtered = commands.filter(c => c.label.toLowerCase().includes(search.toLowerCase()));

  return (
    <>
      <div 
        className="fixed inset-0 bg-ink/20 z-[60] backdrop-blur-sm"
        onClick={() => setIsOpen(false)}
      />
      <div className="fixed top-1/4 left-1/2 -translate-x-1/2 w-[500px] bg-canvas shadow-2xl rounded-xl z-[70] border border-hairline overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <input 
          autoFocus
          className="w-full bg-transparent p-4 outline-none text-ink text-lg placeholder:text-mute border-b border-hairline"
          placeholder="Type a command or search..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <div className="max-h-[300px] overflow-auto py-2">
          {filtered.length === 0 ? (
            <div className="p-4 text-center text-sm text-mute">No commands found.</div>
          ) : (
            filtered.map((cmd) => (
              <button
                key={cmd.id}
                className="w-full text-left px-4 py-3 text-sm text-ink hover:bg-canvas-soft hover:text-primary transition-colors flex items-center justify-between"
                onClick={() => {
                  cmd.action();
                  setIsOpen(false);
                  setSearch("");
                }}
              >
                {cmd.label}
              </button>
            ))
          )}
        </div>
      </div>
    </>
  );
}
