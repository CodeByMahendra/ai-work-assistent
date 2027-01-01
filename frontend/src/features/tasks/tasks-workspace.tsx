"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Calendar,
  CheckCircle2,
  Circle,
  Loader2,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { EmptyState, ErrorState } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { apiService } from "@/services/api";
import type { TaskItem, TaskPriority, TaskStatus, ToolActionRecord } from "@/types/api";

export function TasksWorkspace() {
  const { preferences } = useAppContext();
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  // Filters
  const [priorityFilter, setPriorityFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");

  // Natural language AI planner
  const [nlInstruction, setNlInstruction] = useState("");
  const [nlLoading, setNlLoading] = useState(false);
  const [nlSummary, setNlSummary] = useState<{ message: string; actions: ToolActionRecord[] } | null>(null);

  // Manual create form
  const [showManualForm, setShowManualForm] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [deadline, setDeadline] = useState("");
  const [creating, setCreating] = useState(false);

  // Inline editing
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editPriority, setEditPriority] = useState<TaskPriority>("medium");
  const [editStatus, setEditStatus] = useState<TaskStatus>("todo");
  const [editDeadline, setEditDeadline] = useState("");
  const [pendingDeleteTask, setPendingDeleteTask] = useState<TaskItem | null>(null);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.listTasks({
        priority: (priorityFilter || undefined) as TaskPriority | undefined,
        status: (statusFilter || undefined) as TaskStatus | undefined,
        limit: 100,
      });
      setTasks(res.tasks);
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to load tasks.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  }, [priorityFilter, statusFilter]);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks, preferences.userId]);

  const handleNaturalLanguage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nlInstruction.trim()) return;
    setNlLoading(true);
    setError(null);
    setNlSummary(null);
    try {
      const res = await apiService.createOrPlanTask({
        instruction: nlInstruction.trim(),
        model: preferences.selectedModel || undefined,
      });
      setNlSummary({ message: res.message, actions: res.tool_actions });
      setNlInstruction("");
      toast.success("Task planner finished");
      await loadTasks();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Natural language task request failed.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setNlLoading(false);
    }
  };

  const handleManualCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await apiService.createOrPlanTask({
        title: title.trim(),
        description: description.trim() || undefined,
        priority,
        status: "todo",
        deadline: deadline || undefined,
      });
      setTitle("");
      setDescription("");
      setDeadline("");
      setPriority("medium");
      setShowManualForm(false);
      toast.success("Task created");
      await loadTasks();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to create task.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setCreating(false);
    }
  };

  const handleToggleComplete = async (task: TaskItem) => {
    const nextStatus: TaskStatus = task.status === "completed" ? "todo" : "completed";
    try {
      const updated = await apiService.updateTask(task.id, { status: nextStatus });
      setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      toast.success(nextStatus === "completed" ? "Marked completed" : "Reopened task");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update task");
    }
  };

  const startEdit = (task: TaskItem) => {
    setEditingId(task.id);
    setEditTitle(task.title);
    setEditPriority(task.priority);
    setEditStatus(task.status);
    setEditDeadline(task.deadline || "");
  };

  const saveEdit = async (taskId: string) => {
    try {
      const updated = await apiService.updateTask(taskId, {
        title: editTitle.trim(),
        priority: editPriority,
        status: editStatus,
        deadline: editDeadline || null,
      });
      setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setEditingId(null);
      toast.success("Task updated");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update task");
    }
  };

  const handleDelete = async (taskId: string) => {
    try {
      await apiService.deleteTask(taskId);
      setTasks((prev) => prev.filter((t) => t.id !== taskId));
      toast.success("Task deleted");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to delete task");
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5 px-3.5 py-5 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
      {/* Natural Language Gemini Function Calling Bar */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="h-4 w-4 text-muted-foreground" />
            Smart Natural-Language Task Planner
          </CardTitle>
          <CardDescription>
            Uses Gemini function calling (<code className="font-mono text-[11px]">POST /api/v1/tasks</code>) with backend-validated CRUD tools.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <form onSubmit={handleNaturalLanguage} className="flex flex-col gap-2 sm:flex-row">
            <Input
              value={nlInstruction}
              onChange={(e) => setNlInstruction(e.target.value)}
              placeholder='e.g., "Create a high priority task to prepare for my Python interview tomorrow."'
              className="flex-1"
            />
            <Button type="submit" disabled={nlLoading || !nlInstruction.trim()} className="shrink-0">
              {nlLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Plan Task
            </Button>
          </form>

          {nlSummary ? (
            <div className="space-y-2 rounded-xl border border-border bg-muted/30 p-3.5 text-xs">
              <p className="text-foreground">{nlSummary.message}</p>
              {nlSummary.actions.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {nlSummary.actions.map((act, idx) => (
                    <Badge
                      key={idx}
                      variant={act.succeeded ? "success" : "destructive"}
                      className="gap-1 font-mono text-[10px]"
                    >
                      <Wrench className="h-2.5 w-2.5" />
                      {act.tool_name}: {act.summary}
                    </Badge>
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Toolbar: Filters + Manual Add */}
      <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-3">
        <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
          <NativeSelect
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            aria-label="Filter by priority"
            className="h-10 w-full text-xs sm:h-8 sm:w-[140px]"
          >
            <option value="">All priorities</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </NativeSelect>

          <NativeSelect
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="h-10 w-full text-xs sm:h-8 sm:w-[145px]"
          >
            <option value="">All statuses</option>
            <option value="todo">To Do</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </NativeSelect>
        </div>

        <Button
          size="sm"
          onClick={() => setShowManualForm((v) => !v)}
          className="h-10 w-full text-xs sm:h-8 sm:w-auto"
        >
          {showManualForm ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
          {showManualForm ? "Close Form" : "New Task"}
        </Button>
      </div>

      {/* Direct CRUD Create Form */}
      {showManualForm ? (
        <Card className="animate-fade-in">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Create Task Directly</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleManualCreate} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="task-title">Title</Label>
                  <Input
                    id="task-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g., Ship API rate limiting"
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="task-priority">Priority</Label>
                  <NativeSelect
                    id="task-priority"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as TaskPriority)}
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </NativeSelect>
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-2">
                  <Label htmlFor="task-desc">Description (optional)</Label>
                  <Textarea
                    id="task-desc"
                    rows={2}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Additional details..."
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="task-deadline">Deadline (optional)</Label>
                  <Input
                    id="task-deadline"
                    type="date"
                    value={deadline}
                    onChange={(e) => setDeadline(e.target.value)}
                  />
                </div>
              </div>
              <Button type="submit" size="sm" disabled={creating || !title.trim()}>
                {creating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
                Save Task
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {error ? <ErrorState message={error.message} code={error.code} onRetry={() => void loadTasks()} /> : null}

      {/* Task List */}
      {loading ? (
        <div className="space-y-2.5">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No tasks found"
          description="Create a task using the form above or ask the natural-language planner to turn your ideas into structured tasks."
        />
      ) : (
        <div className="space-y-2.5">
          {tasks.map((task) => {
            const isEditing = editingId === task.id;
            return (
              <Card key={task.id} className="transition-colors hover:border-foreground/20">
                <CardContent className="p-4">
                  {isEditing ? (
                    <div className="space-y-3">
                      <Input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                      <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap sm:items-center">
                        <NativeSelect
                          value={editPriority}
                          onChange={(e) => setEditPriority(e.target.value as TaskPriority)}
                          className="h-10 w-full text-xs sm:h-8 sm:w-[125px]"
                        >
                          <option value="low">Low</option>
                          <option value="medium">Medium</option>
                          <option value="high">High</option>
                          <option value="urgent">Urgent</option>
                        </NativeSelect>
                        <NativeSelect
                          value={editStatus}
                          onChange={(e) => setEditStatus(e.target.value as TaskStatus)}
                          className="h-10 w-full text-xs sm:h-8 sm:w-[135px]"
                        >
                          <option value="todo">To Do</option>
                          <option value="in_progress">In Progress</option>
                          <option value="completed">Completed</option>
                          <option value="cancelled">Cancelled</option>
                        </NativeSelect>
                        <Input
                          type="date"
                          value={editDeadline}
                          onChange={(e) => setEditDeadline(e.target.value)}
                          className="h-10 w-full text-xs sm:h-8 sm:w-[155px]"
                        />
                        <div className="flex gap-2 sm:contents">
                          <Button size="sm" className="h-10 flex-1 text-xs sm:h-8 sm:flex-none" onClick={() => void saveEdit(task.id)}>
                            Save
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-10 flex-1 text-xs sm:h-8 sm:flex-none"
                            onClick={() => setEditingId(null)}
                          >
                            Cancel
                          </Button>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex min-w-0 flex-1 items-start gap-3">
                        <button
                          type="button"
                          onClick={() => void handleToggleComplete(task)}
                          aria-label={task.status === "completed" ? "Mark incomplete" : "Mark completed"}
                          className="mt-0.5 text-muted-foreground transition-colors hover:text-foreground"
                        >
                          {task.status === "completed" ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                          ) : (
                            <Circle className="h-4 w-4" />
                          )}
                        </button>
                        <div className="min-w-0 flex-1 space-y-1">
                          <p
                            className={`text-sm font-medium ${
                              task.status === "completed"
                                ? "line-through text-muted-foreground"
                                : "text-foreground"
                            }`}
                          >
                            {task.title}
                          </p>
                          {task.description ? (
                            <p className="text-xs leading-relaxed text-muted-foreground">
                              {task.description}
                            </p>
                          ) : null}
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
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
                            <Badge
                              variant={task.status === "completed" ? "success" : "secondary"}
                              className="text-[10px]"
                            >
                              {task.status.replace("_", " ")}
                            </Badge>
                            {task.deadline ? (
                              <span className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                                <Calendar className="h-3 w-3" />
                                {task.deadline}
                              </span>
                            ) : null}
                          </div>
                        </div>
                      </div>

                      <div className="flex shrink-0 items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => startEdit(task)}
                          aria-label="Edit task"
                          className="h-8 w-8 text-muted-foreground hover:text-foreground"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => setPendingDeleteTask(task)}
                          aria-label="Delete task"
                          className="h-8 w-8 text-muted-foreground hover:text-destructive"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        open={pendingDeleteTask !== null}
        onOpenChange={(open) => {
          if (!open) setPendingDeleteTask(null);
        }}
        title="Delete task?"
        description={`Permanently delete "${pendingDeleteTask?.title ?? ""}" from the database? This cannot be undone.`}
        confirmLabel="Delete Task"
        onConfirm={async () => {
          if (pendingDeleteTask) await handleDelete(pendingDeleteTask.id);
        }}
      />
    </div>
  );
}
