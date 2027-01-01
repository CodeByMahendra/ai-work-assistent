"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Bot,
  Eraser,
  ExternalLink,
  Globe,
  Loader2,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  User,
} from "lucide-react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { CopyButton } from "@/components/shared/copy-button";
import { MarkdownRenderer } from "@/components/shared/markdown-renderer";
import { ErrorState } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import type { StoredMessage } from "@/lib/storage";
import { generateId } from "@/lib/utils";
import { apiService } from "@/services/api";

const STARTER_PROMPTS = [
  "Create a concise sprint retrospective template for my engineering team.",
  "Explain the difference between async/await and threads in Python with code.",
  "Help me structure a product launch announcement for Slack.",
];

export function ChatWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const {
    preferences,
    updatePreferences,
    conversations,
    upsertConversation,
    refreshBackendStatus,
  } = useAppContext();

  const [conversationId, setConversationId] = useState<string>(() => generateId());
  const [messages, setMessages] = useState<StoredMessage[]>([]);
  const [input, setInput] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [contextNote, setContextNote] = useState<string | null>(null);
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const initialPromptHandledRef = useRef<string | null>(null);
  const newChatHandledRef = useRef<boolean>(false);
  const loadedConversationIdRef = useRef<string | null>(null);
  const sendMessageRef = useRef<((rawText: string, overrideHistory?: StoredMessage[]) => Promise<void>) | null>(null);

  // Scroll smoothly to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isGenerating]);

  const persist = useCallback(
    (id: string, nextMessages: StoredMessage[]) => {
      if (nextMessages.length === 0) return;
      const firstUser = nextMessages.find((m) => m.role === "user");
      const title = (firstUser?.content || "New Chat").slice(0, 48);
      upsertConversation({
        id,
        title,
        updatedAt: new Date().toISOString(),
        messages: nextMessages,
      });
    },
    [upsertConversation]
  );

  const sendMessage = useCallback(
    async (rawText: string, overrideHistory?: StoredMessage[]) => {
      const text = rawText.trim();
      if (!text || isGenerating) return;

      setError(null);
      setInput("");
      const baseMessages = overrideHistory ?? messages;

      const userMsg: StoredMessage = {
        id: generateId(),
        role: "user",
        content: text,
        createdAt: new Date().toISOString(),
      };
      const assistantPlaceholderId = generateId();
      const assistantPlaceholder: StoredMessage = {
        id: assistantPlaceholderId,
        role: "model",
        content: "",
        createdAt: new Date().toISOString(),
      };

      const historyPayload = baseMessages
        .filter((m) => !m.error && m.content.trim().length > 0)
        .map((m) => ({ role: m.role, content: m.content }));

      const withUser = [...baseMessages, userMsg];
      setMessages([...withUser, assistantPlaceholder]);
      setIsGenerating(true);

      const controller = new AbortController();
      abortRef.current = controller;

      const payload = {
        message: text,
        conversation_history: historyPayload,
        conversation_id: conversationId,
        model: preferences.selectedModel || undefined,
        summarize_history: true,
        use_web_search: useWebSearch,
      };

      try {
        if (preferences.useStreaming) {
          let streamedText = "";
          let usedModel = preferences.selectedModel || "";
          let totalTokens: number | null = null;
          let isEstimated = false;
          let estCost: number | null = null;
          let webSources: Array<{ title: string; url: string }> = [];
          let streamErrored: { message: string; code?: string } | null = null;

          await apiService.streamChat(
            payload,
            (evt) => {
              if (evt.event === "meta") {
                if (typeof evt.data.model === "string") usedModel = evt.data.model;
                if (typeof evt.data.context_note === "string") setContextNote(evt.data.context_note);
              } else if (evt.event === "delta") {
                const delta = typeof evt.data.text === "string" ? evt.data.text : "";
                streamedText += delta;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantPlaceholderId
                      ? { ...m, content: streamedText, model: usedModel || undefined }
                      : m
                  )
                );
              } else if (evt.event === "done") {
                if (typeof evt.data.model === "string") usedModel = evt.data.model;
                const usageObj = evt.data.usage as { total_tokens?: number | null } | null;
                totalTokens = usageObj?.total_tokens ?? null;
                isEstimated = Boolean(evt.data.usage_is_estimated);
                estCost =
                  typeof evt.data.estimated_cost_usd === "number"
                    ? evt.data.estimated_cost_usd
                    : null;
                if (Array.isArray(evt.data.web_sources)) {
                  webSources = evt.data.web_sources.filter(
                    (s): s is { title: string; url: string } =>
                      typeof s === "object" &&
                      s !== null &&
                      typeof (s as { url?: unknown }).url === "string"
                  );
                }
              } else if (evt.event === "error") {
                streamErrored = {
                  code: typeof evt.data.code === "string" ? evt.data.code : "STREAM_ERROR",
                  message:
                    typeof evt.data.message === "string"
                      ? evt.data.message
                      : "Streaming error occurred.",
                };
              }
            },
            controller.signal
          );

          if (streamErrored) {
            const errInfo = streamErrored as { message: string; code?: string };
            setError(errInfo);
            setMessages((prev) => prev.filter((m) => m.id !== assistantPlaceholderId));
            return;
          }

          const finalMessages: StoredMessage[] = [
            ...withUser,
            {
              id: assistantPlaceholderId,
              role: "model",
              content: streamedText || "No response received.",
              model: usedModel || undefined,
              usageTotal: totalTokens,
              usageIsEstimated: isEstimated,
              estimatedCostUsd: estCost,
              webSources: webSources.length > 0 ? webSources : undefined,
              createdAt: new Date().toISOString(),
            },
          ];
          setMessages(finalMessages);
          persist(conversationId, finalMessages);
        } else {
          const res = await apiService.sendChat(payload, controller.signal);
          if (res.context_note) setContextNote(res.context_note);
          const finalMessages: StoredMessage[] = [
            ...withUser,
            {
              id: assistantPlaceholderId,
              role: "model",
              content: res.response,
              model: res.model,
              usageTotal: res.usage?.total_tokens ?? null,
              usageIsEstimated: res.usage_is_estimated,
              webSources: res.web_sources && res.web_sources.length > 0 ? res.web_sources : undefined,
              createdAt: new Date().toISOString(),
            },
          ];
          setMessages(finalMessages);
          persist(conversationId, finalMessages);
        }
        void refreshBackendStatus();
      } catch (err) {
        if (err instanceof ApiClientError && err.code === "ABORTED") {
          setMessages((prev) => {
            const kept = prev.filter((m) => !(m.id === assistantPlaceholderId && !m.content));
            persist(conversationId, kept);
            return kept;
          });
          toast.info("Generation stopped");
        } else {
          const apiErr = err instanceof ApiClientError ? err : null;
          setError({
            message: err instanceof Error ? err.message : "Failed to generate response.",
            code: apiErr?.code,
          });
          setMessages((prev) => prev.filter((m) => m.id !== assistantPlaceholderId));
        }
      } finally {
        setIsGenerating(false);
        abortRef.current = null;
      }
    },
    [
      conversationId,
      isGenerating,
      messages,
      persist,
      preferences.selectedModel,
      preferences.useStreaming,
      refreshBackendStatus,
      useWebSearch,
    ]
  );

  // Keep latest sendMessage reference without triggering query-param effect loops.
  sendMessageRef.current = sendMessage;

  // Handle query params: ?new=1, ?id=..., ?prompt=...
  useEffect(() => {
    const isNew = searchParams.get("new");
    const targetId = searchParams.get("id");
    const initialPrompt = searchParams.get("prompt");

    if (isNew !== "1") {
      newChatHandledRef.current = false;
    }
    if (!targetId) {
      loadedConversationIdRef.current = null;
    }
    if (!initialPrompt) {
      initialPromptHandledRef.current = null;
    }

    if (isNew === "1" && !newChatHandledRef.current) {
      newChatHandledRef.current = true;
      abortRef.current?.abort();
      setConversationId(generateId());
      setMessages([]);
      setError(null);
      setContextNote(null);
      loadedConversationIdRef.current = null;
      router.replace("/chat");
      return;
    }

    if (targetId && loadedConversationIdRef.current !== targetId) {
      const found = conversations.find((c) => c.id === targetId);
      if (found) {
        loadedConversationIdRef.current = targetId;
        setConversationId(found.id);
        setMessages(found.messages);
        setError(null);
      }
      return;
    }

    if (initialPrompt && initialPromptHandledRef.current !== initialPrompt) {
      initialPromptHandledRef.current = initialPrompt;
      router.replace("/chat");
      void sendMessageRef.current?.(initialPrompt, []);
    }
  }, [conversations, router, searchParams]);

  const handleStop = () => {
    abortRef.current?.abort();
  };

  const handleClear = () => {
    abortRef.current?.abort();
    setConversationId(generateId());
    setMessages([]);
    setError(null);
    setContextNote(null);
    toast.success("Started a clean conversation");
  };

  const handleRegenerate = () => {
    if (isGenerating || messages.length === 0) return;
    const lastUserIndex = [...messages].map((m) => m.role).lastIndexOf("user");
    if (lastUserIndex === -1) return;
    const lastUserMsg = messages[lastUserIndex];
    const priorHistory = messages.slice(0, lastUserIndex);
    void sendMessage(lastUserMsg.content, priorHistory);
  };

  const lastMessage = messages[messages.length - 1];

  return (
    <div className="flex h-[calc(100dvh-3.5rem)] min-h-0 flex-col">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-background/70 px-3 py-2 sm:px-4 lg:px-6">
        <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
          <Badge variant="outline" className="font-mono text-[10px]">
            {preferences.useStreaming ? "SSE Streaming" : "Standard"}
          </Badge>
          {useWebSearch ? (
            <Badge variant="info" className="gap-1 text-[10px]">
              <Globe className="h-2.5 w-2.5" />
              Google Search
            </Badge>
          ) : null}
          {contextNote ? (
            <Badge variant="warning" className="text-[10px]">
              History summarized
            </Badge>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <label
            className="flex min-h-[34px] cursor-pointer items-center gap-1.5 text-xs text-muted-foreground sm:gap-2"
            title="Enable Gemini Google Search grounding for live info (requires quota/billing on your Gemini API key)"
          >
            <Globe className="h-3.5 w-3.5 shrink-0" />
            <span className="whitespace-nowrap">Web</span>
            <Switch
              checked={useWebSearch}
              onCheckedChange={setUseWebSearch}
              aria-label="Toggle Google Search grounding"
            />
          </label>
          <label className="flex min-h-[34px] cursor-pointer items-center gap-1.5 text-xs text-muted-foreground sm:gap-2">
            <span>Stream</span>
            <Switch
              checked={preferences.useStreaming}
              onCheckedChange={(checked) => updatePreferences({ useStreaming: checked })}
              aria-label="Toggle SSE streaming responses"
            />
          </label>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setConfirmClearOpen(true)}
            disabled={messages.length === 0 && !isGenerating}
            className="h-8 px-2 text-xs text-muted-foreground"
          >
            <Eraser className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Clear</span>
          </Button>
        </div>
      </div>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto overscroll-contain px-3 py-4 sm:px-4 sm:py-6 lg:px-6">
        <div className="mx-auto max-w-3xl space-y-4 sm:space-y-5">
          {contextNote ? (
            <div className="rounded-xl border border-amber-500/25 bg-amber-500/5 px-3.5 py-2 text-[11px] text-amber-600 dark:text-amber-400">
              {contextNote}
            </div>
          ) : null}

          {messages.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-14 text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-border bg-card shadow-sm">
                <Sparkles className="h-6 w-6 text-foreground" />
              </div>
              <h2 className="text-lg font-semibold tracking-tight">How can I help you today?</h2>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
                Ask questions, debug code, brainstorm ideas, or refine documents. Responses stream live from your Gemini-powered FastAPI backend.
              </p>
              <div className="mt-6 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-3">
                {STARTER_PROMPTS.map((sp) => (
                  <button
                    key={sp}
                    type="button"
                    onClick={() => void sendMessage(sp)}
                    className="rounded-xl border border-border bg-card p-3 text-left text-xs leading-relaxed text-muted-foreground transition-colors hover:border-foreground/25 hover:bg-accent/40 hover:text-foreground"
                  >
                    {sp}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg, idx) => {
              const isUser = msg.role === "user";
              const isLastAssistant = !isUser && idx === messages.length - 1;
              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 animate-fade-in ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser ? (
                    <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-border bg-card text-foreground">
                      <Bot className="h-4 w-4" />
                    </div>
                  ) : null}

                  <div
                    className={`min-w-0 max-w-[calc(100%-2.5rem)] space-y-1.5 sm:max-w-[85%] ${
                      isUser ? "items-end" : "flex-1 items-start"
                    }`}
                  >
                    <div
                      className={
                        isUser
                          ? "rounded-2xl rounded-tr-sm bg-primary px-3.5 py-2.5 text-sm leading-relaxed text-primary-foreground sm:px-4"
                          : "overflow-hidden rounded-2xl rounded-tl-sm border border-border bg-card px-3.5 py-3 text-sm sm:px-4"
                      }
                    >
                      {isUser ? (
                        <p className="whitespace-pre-wrap break-words">{msg.content}</p>
                      ) : msg.content ? (
                        <div>
                          <MarkdownRenderer content={msg.content} />
                          {isGenerating && isLastAssistant ? (
                            <span
                              className="ml-0.5 inline-block h-3.5 w-1.5 animate-pulse rounded-sm bg-foreground/70 align-middle"
                              aria-hidden="true"
                            />
                          ) : null}
                        </div>
                      ) : (
                        <div className="flex items-center gap-2 text-xs text-muted-foreground">
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          <span>Thinking...</span>
                        </div>
                      )}
                    </div>

                    {!isUser && msg.content ? (
                      <div className="space-y-2 px-1">
                        {msg.webSources && msg.webSources.length > 0 ? (
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="inline-flex items-center gap-1 text-[10px] font-medium text-muted-foreground">
                              <Globe className="h-3 w-3" />
                              Sources:
                            </span>
                            {msg.webSources.map((src, sIdx) => (
                              <a
                                key={`${src.url}-${sIdx}`}
                                href={src.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex max-w-full items-center gap-1 rounded-full border border-border bg-muted/40 px-2 py-0.5 text-[10px] text-foreground transition-colors hover:bg-accent sm:max-w-[220px]"
                              >
                                <span className="truncate">{src.title}</span>
                                <ExternalLink className="h-2.5 w-2.5 shrink-0 opacity-70" />
                              </a>
                            ))}
                          </div>
                        ) : null}
                        <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                        {msg.model ? <span className="font-mono">{msg.model}</span> : null}
                        {msg.usageTotal != null ? (
                          <span>
                            {msg.usageTotal} tok{msg.usageIsEstimated ? " (est.)" : ""}
                          </span>
                        ) : null}
                        {msg.estimatedCostUsd != null ? (
                          <span>${msg.estimatedCostUsd.toFixed(6)}</span>
                        ) : null}
                        <CopyButton text={msg.content} className="h-6 px-1.5" />
                        {isLastAssistant && !isGenerating ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={handleRegenerate}
                            className="h-6 gap-1 px-1.5 text-[11px] text-muted-foreground hover:text-foreground"
                          >
                            <RotateCcw className="h-3 w-3" />
                            Regenerate
                          </Button>
                        ) : null}
                        </div>
                      </div>
                    ) : null}
                  </div>

                  {isUser ? (
                    <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-secondary text-foreground">
                      <User className="h-4 w-4" />
                    </div>
                  ) : null}
                </div>
              );
            })
          )}

          {error ? (
            <ErrorState
              message={error.message}
              code={error.code}
              onRetry={lastMessage?.role === "user" ? () => void sendMessage(lastMessage.content, messages.slice(0, -1)) : handleRegenerate}
            />
          ) : null}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* Composer */}
      <div className="shrink-0 border-t border-border bg-background/95 px-3 py-2.5 pb-[max(0.625rem,env(safe-area-inset-bottom))] backdrop-blur sm:px-4 sm:py-3 lg:px-6">
        <div className="mx-auto max-w-3xl">
          <div className="flex items-end gap-2 rounded-2xl border border-border bg-card p-1.5 shadow-sm transition-colors focus-within:border-ring sm:p-2">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  void sendMessage(input);
                }
              }}
              placeholder="Message AI Work Assistant..."
              rows={1}
              aria-label="Chat message input"
              className="max-h-36 min-h-[42px] min-w-0 flex-1 resize-none bg-transparent px-2.5 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none sm:max-h-40 sm:min-h-[40px]"
            />
            {isGenerating ? (
              <Button
                type="button"
                variant="destructive"
                size="icon"
                onClick={handleStop}
                aria-label="Stop generating"
                className="h-10 w-10 shrink-0 rounded-xl sm:h-9 sm:w-9"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </Button>
            ) : (
              <Button
                type="button"
                size="icon"
                disabled={!input.trim()}
                onClick={() => void sendMessage(input)}
                aria-label="Send message"
                className="h-10 w-10 shrink-0 rounded-xl sm:h-9 sm:w-9"
              >
                <Send className="h-4 w-4" />
              </Button>
            )}
          </div>
          <p className="mt-1.5 hidden text-center text-[10px] text-muted-foreground sm:block">
            Enter to send · Shift+Enter for newline · <code className="font-mono">{preferences.useStreaming ? "POST /api/v1/chat/stream" : "POST /api/v1/chat"}</code>
          </p>
        </div>
      </div>

      <ConfirmDialog
        open={confirmClearOpen}
        onOpenChange={setConfirmClearOpen}
        title="Clear current conversation?"
        description="This starts a new blank chat session. Previous messages saved in your sidebar remain available unless deleted."
        confirmLabel="Clear Chat"
        destructive={false}
        onConfirm={handleClear}
      />
    </div>
  );
}
