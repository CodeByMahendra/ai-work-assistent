"use client";

import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useMemo, useState } from "react";
import { MessageSquare, Moon, Plus, Search, Sun } from "lucide-react";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useAppContext } from "@/hooks/use-app-context";
import { PRIMARY_NAV, SETTINGS_NAV, WORKSPACE_MODULES } from "@/lib/navigation";
import { cn } from "@/lib/utils";

interface CommandItem {
  id: string;
  group: string;
  label: string;
  subtitle?: string;
  icon: React.ComponentType<{ className?: string }>;
  onSelect: () => void;
}

export function CommandPalette() {
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const { commandOpen, setCommandOpen, conversations } = useAppContext();
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    if (commandOpen) {
      setQuery("");
      setActiveIndex(0);
    }
  }, [commandOpen]);

  const items = useMemo<CommandItem[]>(() => {
    const go = (href: string) => {
      setCommandOpen(false);
      router.push(href);
    };

    const all: CommandItem[] = [
      {
        id: "new-chat",
        group: "Actions",
        label: "New Chat",
        subtitle: "Start a fresh AI conversation",
        icon: Plus,
        onSelect: () => go("/chat?new=1"),
      },
      {
        id: "toggle-theme",
        group: "Actions",
        label: theme === "dark" ? "Switch to Light Theme" : "Switch to Dark Theme",
        subtitle: "Toggle interface appearance",
        icon: theme === "dark" ? Sun : Moon,
        onSelect: () => {
          setTheme(theme === "dark" ? "light" : "dark");
          setCommandOpen(false);
        },
      },
      {
        id: "nav-home",
        group: "Navigation",
        label: PRIMARY_NAV.label,
        subtitle: PRIMARY_NAV.description,
        icon: PRIMARY_NAV.icon,
        onSelect: () => go(PRIMARY_NAV.href),
      },
      ...WORKSPACE_MODULES.map((m) => ({
        id: `nav-${m.id}`,
        group: "Modules",
        label: m.label,
        subtitle: m.description,
        icon: m.icon,
        onSelect: () => go(m.href),
      })),
      {
        id: "nav-settings",
        group: "Navigation",
        label: SETTINGS_NAV.label,
        subtitle: SETTINGS_NAV.description,
        icon: SETTINGS_NAV.icon,
        onSelect: () => go(SETTINGS_NAV.href),
      },
      ...conversations.slice(0, 5).map((c) => ({
        id: `conv-${c.id}`,
        group: "Recent Conversations",
        label: c.title,
        subtitle: `${c.messages.length} message(s)`,
        icon: MessageSquare,
        onSelect: () => go(`/chat?id=${encodeURIComponent(c.id)}`),
      })),
    ];

    const q = query.trim().toLowerCase();
    if (!q) return all;
    return all.filter(
      (i) =>
        i.label.toLowerCase().includes(q) ||
        (i.subtitle?.toLowerCase().includes(q) ?? false) ||
        i.group.toLowerCase().includes(q)
    );
  }, [conversations, query, router, setCommandOpen, setTheme, theme]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (items.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % items.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev - 1 + items.length) % items.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      items[activeIndex]?.onSelect();
    }
  };

  return (
    <Dialog open={commandOpen} onOpenChange={setCommandOpen}>
      <DialogContent className="max-w-lg gap-0 overflow-hidden p-0">
        <DialogTitle className="sr-only">Quick Command Palette</DialogTitle>
        <div className="flex items-center gap-2.5 border-b border-border px-3.5 py-2.5">
          <Search className="h-4 w-4 shrink-0 text-muted-foreground" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Jump to module, conversation, or action..."
            className="w-full bg-transparent text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
          />
          <kbd className="hidden rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground sm:inline">
            ESC
          </kbd>
        </div>

        <div className="max-h-[340px] overflow-y-auto p-1.5">
          {items.length === 0 ? (
            <p className="py-8 text-center text-xs text-muted-foreground">No matching commands found.</p>
          ) : (
            items.map((item, idx) => {
              const Icon = item.icon;
              const isSelected = idx === activeIndex;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setActiveIndex(idx)}
                  onClick={item.onSelect}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left transition-colors",
                    isSelected ? "bg-accent text-foreground" : "text-muted-foreground hover:bg-accent/60"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-medium text-foreground">{item.label}</p>
                    {item.subtitle ? (
                      <p className="truncate text-[11px] text-muted-foreground">{item.subtitle}</p>
                    ) : null}
                  </div>
                  <span className="shrink-0 text-[10px] text-muted-foreground/80">{item.group}</span>
                </button>
              );
            })
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
