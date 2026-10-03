"use client";

import { useState } from "react";
import { Search, X, ArrowDown, ArrowUp, CornerDownLeft, MessageSquare, BookOpen, Palette, Settings, TestTube } from "lucide-react";

interface Command {
  id: string;
  name: string;
  description: string;
  icon: React.ReactNode;
  shortcut?: string;
  action: () => void;
}

const commands: Command[] = [
  {
    id: "1",
    name: "New conversation",
    description: "Start a fresh chat with your agent",
    icon: <MessageSquare className="h-4 w-4" />,
    shortcut: "Ctrl+N",
    action: () => {
      // TODO: Implement
    },
  },
  {
    id: "2",
    name: "Go to Training",
    description: "Manage your catalog and knowledge base",
    icon: <BookOpen className="h-4 w-4" />,
    shortcut: "Ctrl+T",
    action: () => {
      // TODO: Implement navigation
    },
  },
  {
    id: "3",
    name: "Customize Design",
    description: "Change colors, logo, and greeting",
    icon: <Palette className="h-4 w-4" />,
    shortcut: "Ctrl+D",
    action: () => {
      // TODO: Implement navigation
    },
  },
  {
    id: "4",
    name: "Open Settings",
    description: "Configure API keys, domains, and notifications",
    icon: <Settings className="h-4 w-4" />,
    shortcut: "Ctrl+S",
    action: () => {
      // TODO: Implement navigation
    },
  },
  {
    id: "5",
    name: "Open Playground",
    description: "Test your agent with sample questions",
    icon: <TestTube className="h-4 w-4" />,
    shortcut: "Ctrl+P",
    action: () => {
      // TODO: Implement
    },
  },
  {
    id: "6",
    name: "View Conversations",
    description: "See all customer chats",
    icon: <MessageSquare className="h-4 w-4" />,
    shortcut: "Ctrl+V",
    action: () => {
      // TODO: Implement navigation
    },
  },
];

export default function CommandPalette() {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);

  const filteredCommands = commands.filter((cmd) =>
    cmd.name.toLowerCase().includes(query.toLowerCase()) ||
    cmd.description.toLowerCase().includes(query.toLowerCase())
  );

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      setIsOpen(false);
    } else if (e.key === "ArrowDown") {
      setSelectedIndex(
        Math.min(selectedIndex + 1, Math.max(0, filteredCommands.length - 1))
      );
    } else if (e.key === "ArrowUp") {
      setSelectedIndex(
        Math.max(selectedIndex - 1, 0)
      );
    } else if (e.key === "Enter" && filteredCommands[selectedIndex]) {
      filteredCommands[selectedIndex].action();
      setIsOpen(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 flex items-center justify-center bg-ink/50 backdrop-blur-sm">
      <div className="relative w-full max-w-md">
        <div className="rounded-lg bg-canvas shadow-2xl border border-hairline">
          <div className="flex items-center justify-between border-b border-hairline p-lg">
            <div className="flex items-center gap-sm">
              <Search className="h-4 w-4 text-mute" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Type a command..."
                className="flex-1 rounded-none border-0 bg-transparent px-sm py-xs text-sm text-ink focus:outline-none"
              />
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="rounded-sm p-xs text-mute hover:bg-canvas-soft hover:text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto">
            {filteredCommands.length === 0 ? (
              <div className="flex h-full items-center justify-center p-lg">
                <p className="text-sm text-mute">No commands found</p>
                <p className="mt-xs text-xs text-mute">
                  Try a different search
                </p>
              </div>
            ) : (
              <div className="space-y-0">
                {filteredCommands.map((cmd, index) => (
                  <div
                    key={cmd.id}
                    className={`flex items-center gap-sm px-lg py-xs cursor-select-text ${
                      index === selectedIndex
                        ? "bg-link text-white"
                        : "text-body hover:bg-canvas-soft"
                    }`}
                    onClick={() => {
                      setSelectedIndex(index);
                      cmd.action();
                      setIsOpen(false);
                    }}
                    onKeyDown={handleKeyDown}
                    tabIndex={0}
                  >
                    <div className="flex items-center gap-sm">
                      {cmd.icon}
                      <div className="flex-1 space-y-xs">
                        <p className="text-sm font-medium">{cmd.name}</p>
                        <p className="text-xs text-body">{cmd.description}</p>
                      </div>
                      {cmd.shortcut && (
                        <span className="text-xs font-mono text-mute">
                          {cmd.shortcut}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="border-t border-hairline bg-canvas px-lg py-sm">
            <p className="text-xs text-mute">
              Esc to close • ↑↓ to navigate • Enter to execute
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
