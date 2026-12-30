"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { Cpu, Menu, Moon, Search, Settings, Sun, User } from "lucide-react";
import { useEffect, useState } from "react";
import { useAppContext } from "@/hooks/use-app-context";
import { findModuleByPath } from "@/lib/navigation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function Header() {
  const pathname = usePathname();
  const activeModule = findModuleByPath(pathname);
  const { theme, setTheme } = useTheme();
  const { preferences, health, backendError, setSidebarOpen, setCommandOpen } = useAppContext();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  const activeModel = preferences.selectedModel || health?.gemini_model || "Unavailable";

  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-background/85 px-4 backdrop-blur-md lg:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setSidebarOpen(true)}
          aria-label="Open navigation menu"
          className="h-8 w-8 lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </Button>

        <div className="flex min-w-0 items-center gap-2.5">
          <activeModule.icon className="h-4 w-4 shrink-0 text-muted-foreground" />
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold tracking-tight text-foreground">
              {activeModule.label}
            </h1>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {/* Quick command palette trigger */}
        <Button
          variant="outline"
          size="sm"
          onClick={() => setCommandOpen(true)}
          aria-label="Open command palette"
          className="hidden h-8 gap-2 px-2.5 text-xs text-muted-foreground hover:text-foreground md:inline-flex"
        >
          <Search className="h-3.5 w-3.5" />
          <span>Search</span>
          <kbd className="rounded border border-border bg-muted px-1 py-0.5 font-mono text-[10px]">
            Ctrl+K
          </kbd>
        </Button>

        {/* Live model & backend health badge */}
        <Badge
          variant={backendError ? "destructive" : health?.gemini_configured ? "success" : "warning"}
          className="hidden items-center gap-1.5 px-2.5 py-1 sm:inline-flex"
          title={
            backendError
              ? backendError
              : health?.gemini_configured
              ? "Backend online & Gemini API key configured"
              : "Backend online — configure GEMINI_API_KEY in backend/.env for AI responses"
          }
        >
          <Cpu className="h-3 w-3" />
          <span className="font-mono text-[11px]">{backendError ? "Backend offline" : activeModel}</span>
        </Badge>

        {/* Theme switcher */}
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8 text-muted-foreground hover:text-foreground"
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          aria-label="Toggle theme"
          title="Switch light / dark theme"
        >
          {mounted && theme === "light" ? (
            <Moon className="h-4 w-4" />
          ) : (
            <Sun className="h-4 w-4" />
          )}
        </Button>

        {/* Settings shortcut */}
        <Button
          variant="ghost"
          size="icon"
          asChild
          className="h-8 w-8 text-muted-foreground hover:text-foreground"
          title="Settings"
        >
          <Link href="/settings" aria-label="Settings">
            <Settings className="h-4 w-4" />
          </Link>
        </Button>

        {/* User profile shortcut */}
        <Button
          variant="outline"
          size="sm"
          asChild
          className="hidden h-8 gap-1.5 px-2.5 text-xs md:inline-flex"
        >
          <Link href="/settings#profile">
            <User className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="max-w-[110px] truncate">{preferences.userName}</span>
          </Link>
        </Button>
      </div>
    </header>
  );
}
