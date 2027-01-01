"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  MessageSquare,
  Send,
  Zap,
} from "lucide-react";
import { useAppContext } from "@/hooks/use-app-context";
import { WORKSPACE_MODULES } from "@/lib/navigation";
import { formatRelativeTime } from "@/lib/utils";
import { apiService } from "@/services/api";
import type { TaskItem } from "@/types/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function DashboardHome() {
  const router = useRouter();
  const { preferences, conversations, usage, health, backendError } = useAppContext();
  const [prompt, setPrompt] = useState("");
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [tasksLoading, setTasksLoading] = useState(true);
  const [tasksError, setTasksError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadTasks = async () => {
      setTasksLoading(true);
      try {
        const res = await apiService.listTasks({ limit: 5 });
        if (active) {
          setTasks(res.tasks);
          setTasksError(null);
        }
      } catch (err) {
        if (active) {
          setTasksError(err instanceof Error ? err.message : "Could not load tasks.");
        }
      } finally {
        if (active) setTasksLoading(false);
      }
    };
    void loadTasks();
    return () => {
      active = false;
    };
  }, [preferences.userId]);

  const handlePromptSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = prompt.trim();
    if (!cleaned) return;
    router.push(`/chat?prompt=${encodeURIComponent(cleaned)}`);
  };

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  const overallUsage = usage?.usage.overall;
  const openTasksCount = tasks.filter((t) => t.status !== "completed" && t.status !== "cancelled").length;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-3.5 py-5 sm:space-y-8 sm:px-6 sm:py-8 lg:px-8">
      {/* Hero greeting + large prompt box */}
      <section className="space-y-4 animate-fade-in sm:space-y-5">
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">
            {health ? `Connected to ${health.app_name} v${health.version}` : "AI Productivity Workspace"}
          </p>
          <h2 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl lg:text-3xl">
            {greeting}, {preferences.userName.split(" ")[0]}.
          </h2>
          <p className="max-w-2xl text-xs leading-relaxed text-muted-foreground sm:text-sm">
            What would you like to accomplish today? Launch a quick prompt below or jump directly into any workspace module.
          </p>
        </div>

        <form
          onSubmit={handlePromptSubmit}
          className="group flex flex-col gap-2 rounded-2xl border border-border bg-card p-2 shadow-sm transition-colors focus-within:border-ring sm:flex-row sm:items-end"
        >
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handlePromptSubmit(e);
              }
            }}
            placeholder="Ask anything, summarize notes, draft an email, or plan your next task..."
            rows={2}
            aria-label="Quick AI prompt"
            className="min-h-[56px] w-full flex-1 resize-none bg-transparent px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
          />
          <Button
            type="submit"
            size="sm"
            disabled={!prompt.trim()}
            className="h-10 w-full shrink-0 rounded-xl px-4 sm:h-9 sm:w-auto"
          >
            <Send className="h-3.5 w-3.5" />
            Start Chat
          </Button>
        </form>

        {backendError ? (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 px-4 py-2.5 text-xs text-amber-600 dark:text-amber-400">
            Backend notice: {backendError}
          </div>
        ) : null}
      </section>

      {/* Usage stats strip */}
      <section className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">API Requests</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-semibold tracking-tight">
              {overallUsage ? overallUsage.requests : "—"}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {overallUsage ? `Avg latency ${overallUsage.avg_latency_ms} ms` : "Awaiting backend stats"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">Tokens Tracked</CardTitle>
            <Zap className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-semibold tracking-tight">
              {overallUsage ? overallUsage.total_tokens.toLocaleString() : "—"}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {overallUsage?.estimated_cost_usd != null
                ? `Est. $${overallUsage.estimated_cost_usd.toFixed(5)} USD`
                : "In-memory session total"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium text-muted-foreground">Open Tasks</CardTitle>
            <CheckCircle2 className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-semibold tracking-tight">
              {tasksLoading ? "…" : tasksError ? "—" : openTasksCount}
            </p>
            <p className="mt-1 text-[11px] text-muted-foreground">
              {tasksError ? "Backend offline" : `${tasks.length} recent task(s) loaded`}
            </p>
          </CardContent>
        </Card>
      </section>

      {/* Quick Action Cards for all 8 modules */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold tracking-tight text-foreground">Quick Actions</h3>
          <span className="text-xs text-muted-foreground">{WORKSPACE_MODULES.length} connected workspaces</span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {WORKSPACE_MODULES.map((mod) => {
            const Icon = mod.icon;
            return (
              <Link key={mod.id} href={mod.href} className="group focus:outline-none">
                <Card className="h-full transition-all duration-150 hover:border-foreground/25 hover:bg-accent/30">
                  <CardHeader className="space-y-2.5 p-4">
                    <div className="flex items-center justify-between">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-border bg-background text-foreground transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                        <Icon className="h-4 w-4" />
                      </div>
                      <ArrowRight className="h-3.5 w-3.5 text-muted-foreground opacity-0 transition-all group-hover:translate-x-0.5 group-hover:opacity-100" />
                    </div>
                    <div>
                      <CardTitle className="text-sm">{mod.label}</CardTitle>
                      <CardDescription className="mt-1 line-clamp-2">{mod.description}</CardDescription>
                    </div>
                  </CardHeader>
                </Card>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Recent Conversations + Task Overview */}
      <section className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div>
              <CardTitle>Recent Conversations</CardTitle>
              <CardDescription className="mt-0.5">Saved locally for quick resume</CardDescription>
            </div>
            <Button variant="ghost" size="sm" asChild className="h-7 text-xs">
              <Link href="/chat">Open Chat</Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-2">
            {conversations.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border py-6 text-center text-xs text-muted-foreground">
                Start a conversation in Smart Chat to see it here.
              </p>
            ) : (
              conversations.slice(0, 5).map((conv) => (
                <Link
                  key={conv.id}
                  href={`/chat?id=${encodeURIComponent(conv.id)}`}
                  className="flex items-center justify-between gap-3 rounded-lg border border-transparent px-3 py-2 text-sm transition-colors hover:border-border hover:bg-muted/40"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <MessageSquare className="h-4 w-4 shrink-0 text-muted-foreground" />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-foreground">{conv.title}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {conv.messages.length} message(s)
                      </p>
                    </div>
                  </div>
                  <span className="shrink-0 text-[11px] text-muted-foreground">
                    {formatRelativeTime(conv.updatedAt)}
                  </span>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-3">
            <div>
              <CardTitle>Task Overview</CardTitle>
              <CardDescription className="mt-0.5">Synced with /api/v1/tasks</CardDescription>
            </div>
            <Button variant="ghost" size="sm" asChild className="h-7 text-xs">
              <Link href="/tasks">Manage Tasks</Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-2">
            {tasksLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : tasksError ? (
              <p className="rounded-lg border border-dashed border-border py-6 text-center text-xs text-muted-foreground">
                Unable to load tasks: {tasksError}
              </p>
            ) : tasks.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border py-6 text-center text-xs text-muted-foreground">
                No tasks yet. Create one in Task Planner using natural language or a form.
              </p>
            ) : (
              tasks.map((task) => (
                <Link
                  key={task.id}
                  href="/tasks"
                  className="flex flex-col gap-2 rounded-lg border border-border/70 px-3 py-2.5 transition-colors hover:bg-muted/40 sm:flex-row sm:items-center sm:justify-between sm:gap-3"
                >
                  <div className="min-w-0">
                    <p
                      className={`truncate text-xs font-medium ${
                        task.status === "completed" ? "line-through text-muted-foreground" : "text-foreground"
                      }`}
                    >
                      {task.title}
                    </p>
                    {task.deadline ? (
                      <p className="mt-0.5 flex items-center gap-1 text-[10px] text-muted-foreground">
                        <Clock className="h-3 w-3" />
                        Due {task.deadline}
                      </p>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-1.5">
                    <Badge
                      variant={
                        task.priority === "urgent" || task.priority === "high"
                          ? "destructive"
                          : task.priority === "medium"
                          ? "warning"
                          : "outline"
                      }
                      className="text-[10px] capitalize"
                    >
                      {task.priority}
                    </Badge>
                    <Badge variant={task.status === "completed" ? "success" : "secondary"} className="text-[10px]">
                      {task.status.replace("_", " ")}
                    </Badge>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
