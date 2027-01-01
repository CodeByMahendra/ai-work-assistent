"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  MessageSquare,
  Plus,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { useAppContext } from "@/hooks/use-app-context";
import { PRIMARY_NAV, SETTINGS_NAV, WORKSPACE_MODULES } from "@/lib/navigation";
import { cn, formatRelativeTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const {
    preferences,
    conversations,
    deleteConversation,
    sidebarOpen,
    setSidebarOpen,
    sidebarCollapsed,
    setSidebarCollapsed,
  } = useAppContext();
  const [pendingDelete, setPendingDelete] = useState<{ id: string; title: string } | null>(null);

  // Prevent background scrolling and support Escape key while mobile drawer is open
  useEffect(() => {
    if (!sidebarOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSidebarOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [sidebarOpen, setSidebarOpen]);

  const handleNewChat = () => {
    setSidebarOpen(false);
    router.push("/chat?new=1");
  };

  const renderNavContent = (isMobileDrawer: boolean) => {
    // Always show full labels inside the mobile drawer, even if desktop sidebar is collapsed.
    const collapsed = isMobileDrawer ? false : sidebarCollapsed;

    return (
      <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
        {/* Brand header */}
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-sidebar-border px-3">
          <Link
            href="/"
            onClick={() => setSidebarOpen(false)}
            className={cn(
              "flex min-w-0 items-center gap-2.5 rounded-lg px-1.5 py-1 transition-colors hover:bg-sidebar-accent",
              collapsed && "justify-center px-0"
            )}
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Sparkles className="h-4 w-4" />
            </div>
            {!collapsed ? (
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold leading-none tracking-tight">
                  AI Work Assistant
                </p>
                <p className="mt-0.5 truncate text-[10px] text-muted-foreground">Workspace</p>
              </div>
            ) : null}
          </Link>

          {!isMobileDrawer ? (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
              aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="hidden h-8 w-8 text-muted-foreground hover:text-foreground lg:inline-flex"
            >
              {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </Button>
          ) : (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close navigation menu"
              className="h-10 w-10 text-muted-foreground hover:text-foreground"
            >
              <X className="h-5 w-5" />
            </Button>
          )}
        </div>

        {/* New Chat CTA */}
        <div className="shrink-0 p-3 pb-2">
          <Button
            onClick={handleNewChat}
            variant="outline"
            className={cn(
              "h-10 w-full justify-start border-border bg-card text-foreground shadow-sm hover:bg-accent lg:h-9",
              collapsed && "justify-center px-0"
            )}
            title="New Chat"
          >
            <Plus className="h-4 w-4 shrink-0" />
            {!collapsed ? <span>New Chat</span> : null}
          </Button>
        </div>

        {/* Nav links */}
        <nav
          className="flex-1 overflow-y-auto overscroll-contain px-2 py-1"
          aria-label="Primary Navigation"
        >
          <div className="space-y-0.5">
            <Link
              href={PRIMARY_NAV.href}
              onClick={() => setSidebarOpen(false)}
              title={PRIMARY_NAV.label}
              className={cn(
                "flex min-h-[42px] items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors lg:min-h-0",
                pathname === "/"
                  ? "bg-sidebar-accent font-medium text-foreground"
                  : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
                collapsed && "justify-center px-2"
              )}
            >
              <PRIMARY_NAV.icon className="h-4 w-4 shrink-0" />
              {!collapsed ? <span className="truncate">{PRIMARY_NAV.label}</span> : null}
            </Link>
          </div>

          <div className="mt-4">
            {!collapsed ? (
              <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                Modules
              </p>
            ) : null}
            <div className="space-y-0.5">
              {WORKSPACE_MODULES.map((mod) => {
                const active = pathname === mod.href || pathname.startsWith(`${mod.href}/`);
                const Icon = mod.icon;
                return (
                  <Link
                    key={mod.id}
                    href={mod.href}
                    onClick={() => setSidebarOpen(false)}
                    title={mod.label}
                    className={cn(
                      "flex min-h-[42px] items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors lg:min-h-0",
                      active
                        ? "bg-sidebar-accent font-medium text-foreground"
                        : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
                      collapsed && "justify-center px-2"
                    )}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    {!collapsed ? <span className="truncate">{mod.label}</span> : null}
                  </Link>
                );
              })}
            </div>
          </div>

          {/* Recent Conversations */}
          {!collapsed ? (
            <div className="mt-5 pb-2">
              <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                Recent Conversations
              </p>
              {conversations.length === 0 ? (
                <p className="px-2.5 py-1.5 text-xs text-muted-foreground/75">
                  No conversations yet
                </p>
              ) : (
                <div className="space-y-0.5">
                  {conversations.slice(0, 6).map((conv) => (
                    <div
                      key={conv.id}
                      className="group flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-muted-foreground transition-colors hover:bg-sidebar-accent/70 hover:text-foreground"
                    >
                      <Link
                        href={`/chat?id=${encodeURIComponent(conv.id)}`}
                        onClick={() => setSidebarOpen(false)}
                        className="flex min-w-0 flex-1 items-center gap-2 py-0.5"
                      >
                        <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-70" />
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-medium leading-tight">{conv.title}</p>
                          <p className="text-[10px] text-muted-foreground/70">
                            {formatRelativeTime(conv.updatedAt)}
                          </p>
                        </div>
                      </Link>
                      <button
                        type="button"
                        onClick={() => setPendingDelete({ id: conv.id, title: conv.title })}
                        aria-label={`Delete conversation ${conv.title}`}
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded text-muted-foreground opacity-80 transition-opacity hover:bg-background hover:text-destructive lg:h-6 lg:w-6 lg:opacity-0 lg:group-hover:opacity-100"
                      >
                        <Trash2 className="h-3.5 w-3.5 lg:h-3 lg:w-3" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : null}
        </nav>

        {/* Footer: Settings + User Profile */}
        <div className="shrink-0 space-y-1 border-t border-sidebar-border p-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
          <Link
            href={SETTINGS_NAV.href}
            onClick={() => setSidebarOpen(false)}
            title="Settings"
            className={cn(
              "flex min-h-[42px] items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors lg:min-h-0",
              pathname.startsWith("/settings")
                ? "bg-sidebar-accent font-medium text-foreground"
                : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
              collapsed && "justify-center px-2"
            )}
          >
            <SETTINGS_NAV.icon className="h-4 w-4 shrink-0" />
            {!collapsed ? <span>Settings</span> : null}
          </Link>

          <Link
            href="/settings#profile"
            onClick={() => setSidebarOpen(false)}
            title={preferences.userName}
            className={cn(
              "flex min-h-[44px] items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs transition-colors hover:bg-sidebar-accent/70 lg:min-h-0",
              collapsed && "justify-center px-2"
            )}
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-border bg-card text-muted-foreground">
              <User className="h-3.5 w-3.5" />
            </div>
            {!collapsed ? (
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-foreground">{preferences.userName}</p>
                <p className="truncate font-mono text-[10px] text-muted-foreground">
                  ID: {preferences.userId}
                </p>
              </div>
            ) : null}
          </Link>
        </div>
      </div>
    );
  };

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-sidebar-border transition-[width] duration-200 lg:block",
          sidebarCollapsed ? "w-[64px]" : "w-[260px]"
        )}
      >
        <div className="sticky top-0 h-[100dvh]">{renderNavContent(false)}</div>
      </aside>

      {/* Mobile slide-over drawer with smooth transition & theme-aware overlay */}
      <div
        className={cn(
          "fixed inset-0 z-50 lg:hidden",
          sidebarOpen ? "pointer-events-auto" : "pointer-events-none"
        )}
        aria-hidden={!sidebarOpen}
      >
        <div
          className={cn(
            "fixed inset-0 bg-background/70 backdrop-blur-[2px] transition-opacity duration-200 dark:bg-black/65",
            sidebarOpen ? "opacity-100" : "opacity-0"
          )}
          onClick={() => setSidebarOpen(false)}
        />
        <aside
          role="dialog"
          aria-modal={sidebarOpen}
          aria-label="Navigation menu"
          className={cn(
            "fixed inset-y-0 left-0 z-10 h-[100dvh] w-[min(288px,85vw)] border-r border-sidebar-border shadow-2xl transition-transform duration-200 ease-out",
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          )}
        >
          {renderNavContent(true)}
        </aside>
      </div>

      <ConfirmDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open) setPendingDelete(null);
        }}
        title="Delete conversation?"
        description={`Remove "${pendingDelete?.title ?? ""}" from your local recent conversations list?`}
        confirmLabel="Delete"
        onConfirm={() => {
          if (pendingDelete) deleteConversation(pendingDelete.id);
        }}
      />
    </>
  );
}
