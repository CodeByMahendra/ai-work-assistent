"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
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

  const handleNewChat = () => {
    setSidebarOpen(false);
    router.push("/chat?new=1");
  };

  const navContent = (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-foreground">
      {/* Brand header */}
      <div className="flex h-14 items-center justify-between border-b border-sidebar-border px-3">
        <Link
          href="/"
          onClick={() => setSidebarOpen(false)}
          className={cn(
            "flex min-w-0 items-center gap-2.5 rounded-lg px-1.5 py-1 transition-colors hover:bg-sidebar-accent",
            sidebarCollapsed && "justify-center px-0"
          )}
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Sparkles className="h-4 w-4" />
          </div>
          {!sidebarCollapsed ? (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold leading-none tracking-tight">
                AI Work Assistant
              </p>
              <p className="mt-0.5 truncate text-[10px] text-muted-foreground">Workspace</p>
            </div>
          ) : null}
        </Link>

        {/* Desktop collapse button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="hidden h-7 w-7 text-muted-foreground hover:text-foreground lg:inline-flex"
        >
          {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </Button>

        {/* Mobile close button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation menu"
          className="h-7 w-7 lg:hidden"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* New Chat CTA */}
      <div className="p-3 pb-2">
        <Button
          onClick={handleNewChat}
          variant="outline"
          className={cn(
            "w-full justify-start border-border bg-card text-foreground shadow-sm hover:bg-accent",
            sidebarCollapsed && "justify-center px-0"
          )}
          title="New Chat"
        >
          <Plus className="h-4 w-4 shrink-0" />
          {!sidebarCollapsed ? <span>New Chat</span> : null}
        </Button>
      </div>

      {/* Nav links */}
      <nav className="flex-1 overflow-y-auto px-2 py-1" aria-label="Primary Navigation">
        <div className="space-y-0.5">
          <Link
            href={PRIMARY_NAV.href}
            onClick={() => setSidebarOpen(false)}
            title={PRIMARY_NAV.label}
            className={cn(
              "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors",
              pathname === "/"
                ? "bg-sidebar-accent font-medium text-foreground"
                : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
              sidebarCollapsed && "justify-center px-2"
            )}
          >
            <PRIMARY_NAV.icon className="h-4 w-4 shrink-0" />
            {!sidebarCollapsed ? <span className="truncate">{PRIMARY_NAV.label}</span> : null}
          </Link>
        </div>

        <div className="mt-4">
          {!sidebarCollapsed ? (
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
                    "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors",
                    active
                      ? "bg-sidebar-accent font-medium text-foreground"
                      : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
                    sidebarCollapsed && "justify-center px-2"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {!sidebarCollapsed ? <span className="truncate">{mod.label}</span> : null}
                </Link>
              );
            })}
          </div>
        </div>

        {/* Recent Conversations */}
        {!sidebarCollapsed ? (
          <div className="mt-5">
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
                      className="flex min-w-0 flex-1 items-center gap-2"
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
                      className="rounded p-1 opacity-0 transition-opacity hover:bg-background hover:text-destructive group-hover:opacity-100"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : null}
      </nav>

      {/* Footer: Settings + User Profile */}
      <div className="border-t border-sidebar-border p-2 space-y-1">
        <Link
          href={SETTINGS_NAV.href}
          onClick={() => setSidebarOpen(false)}
          title="Settings"
          className={cn(
            "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors",
            pathname.startsWith("/settings")
              ? "bg-sidebar-accent font-medium text-foreground"
              : "text-muted-foreground hover:bg-sidebar-accent/70 hover:text-foreground",
            sidebarCollapsed && "justify-center px-2"
          )}
        >
          <SETTINGS_NAV.icon className="h-4 w-4 shrink-0" />
          {!sidebarCollapsed ? <span>Settings</span> : null}
        </Link>

        <Link
          href="/settings#profile"
          onClick={() => setSidebarOpen(false)}
          title={preferences.userName}
          className={cn(
            "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs transition-colors hover:bg-sidebar-accent/70",
            sidebarCollapsed && "justify-center px-2"
          )}
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-border bg-card text-muted-foreground">
            <User className="h-3.5 w-3.5" />
          </div>
          {!sidebarCollapsed ? (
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

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-sidebar-border transition-all duration-200 lg:block",
          sidebarCollapsed ? "w-[64px]" : "w-[260px]"
        )}
      >
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {/* Mobile slide-over drawer */}
      {sidebarOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-xs"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 h-full w-[272px] border-r border-sidebar-border shadow-xl">
            {navContent}
          </aside>
        </div>
      ) : null}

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
