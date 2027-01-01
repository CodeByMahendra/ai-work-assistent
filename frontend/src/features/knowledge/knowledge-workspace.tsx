"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Database,
  FileText,
  Loader2,
  Send,
  Trash2,
  Upload,
} from "lucide-react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { CopyButton } from "@/components/shared/copy-button";
import { MarkdownRenderer } from "@/components/shared/markdown-renderer";
import { EmptyState, ErrorState, ResultSkeleton } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { formatRelativeTime } from "@/lib/utils";
import { apiService } from "@/services/api";
import type { KnowledgeDocumentItem, RagQueryResponse } from "@/types/api";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function KnowledgeWorkspace() {
  const { preferences, refreshBackendStatus } = useAppContext();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [documents, setDocuments] = useState<KnowledgeDocumentItem[]>([]);
  const [vectorMode, setVectorMode] = useState<string>("qdrant_local");
  const [docsLoading, setDocsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<KnowledgeDocumentItem | null>(null);

  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(4);
  const [queryLoading, setQueryLoading] = useState(false);
  const [result, setResult] = useState<RagQueryResponse | null>(null);
  const [expandedSources, setExpandedSources] = useState(true);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  const loadDocuments = useCallback(async () => {
    setDocsLoading(true);
    try {
      const res = await apiService.listRagDocuments();
      setDocuments(res.documents);
      setVectorMode(res.vector_store_mode);
      setError(null);
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to load indexed documents.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setDocsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments, preferences.userId]);

  const handleUploadFile = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const res = await apiService.uploadRagDocument(file);
      toast.success(res.message);
      await loadDocuments();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Upload failed.";
      setError({ message: msg, code: err instanceof ApiClientError ? err.code : undefined });
      toast.error(msg);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDelete = async (doc: KnowledgeDocumentItem) => {
    try {
      await apiService.deleteRagDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
      setSelectedDocIds((prev) => prev.filter((id) => id !== doc.id));
      toast.success(`Deleted ${doc.filename}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to delete document");
    }
  };

  const toggleDocFilter = (id: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setQueryLoading(true);
    setError(null);
    try {
      const res = await apiService.queryRag({
        question: question.trim(),
        top_k: topK,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : undefined,
        model: preferences.selectedModel || undefined,
      });
      setResult(res);
      setExpandedSources(true);
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "RAG query failed.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setQueryLoading(false);
    }
  };

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-4 px-3.5 py-5 sm:gap-6 sm:px-6 sm:py-6 lg:grid-cols-12 lg:px-8">
      {/* Left column: Upload + Indexed Documents */}
      <div className="space-y-4 lg:col-span-5">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Database className="h-4 w-4 text-muted-foreground" />
                  Index Documents
                </CardTitle>
                <CardDescription className="mt-1">
                  LangChain chunking + Gemini embeddings stored in Qdrant.
                </CardDescription>
              </div>
              <Badge variant="outline" className="shrink-0 font-mono text-[10px]">
                {vectorMode === "qdrant_cloud" ? "Qdrant Cloud" : "Qdrant Local"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                void handleUploadFile(e.dataTransfer.files?.[0]);
              }}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
              }}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-4 py-8 text-center transition-colors ${
                dragActive
                  ? "border-primary bg-accent/60"
                  : "border-border bg-muted/20 hover:border-foreground/30 hover:bg-muted/35"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.txt,.md,.csv,.json"
                className="hidden"
                onChange={(e) => void handleUploadFile(e.target.files?.[0])}
              />
              {uploading ? (
                <>
                  <Loader2 className="mb-2 h-6 w-6 animate-spin text-foreground" />
                  <p className="text-xs font-medium text-foreground">Embedding &amp; indexing…</p>
                </>
              ) : (
                <>
                  <Upload className="mb-2 h-6 w-6 text-muted-foreground" />
                  <p className="text-xs font-medium text-foreground">
                    Drop a file here or click to upload
                  </p>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    PDF, TXT, MD, CSV, JSON (max 10 MB)
                  </p>
                </>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm">Indexed Documents ({documents.length})</CardTitle>
              {selectedDocIds.length > 0 ? (
                <button
                  type="button"
                  onClick={() => setSelectedDocIds([])}
                  className="text-[11px] text-muted-foreground hover:text-foreground"
                >
                  Clear filter ({selectedDocIds.length})
                </button>
              ) : null}
            </div>
            <CardDescription>Click a document to restrict retrieval scope.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {docsLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : documents.length === 0 ? (
              <p className="rounded-lg border border-dashed border-border py-6 text-center text-xs text-muted-foreground">
                No indexed documents yet. Upload one above to begin.
              </p>
            ) : (
              documents.map((doc) => {
                const selected = selectedDocIds.includes(doc.id);
                return (
                  <div
                    key={doc.id}
                    className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2.5 transition-colors ${
                      selected
                        ? "border-foreground/40 bg-accent/50"
                        : "border-border bg-card hover:bg-muted/30"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => toggleDocFilter(doc.id)}
                      className="flex min-w-0 flex-1 items-start gap-2.5 text-left"
                    >
                      <FileText className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-foreground">{doc.filename}</p>
                        <p className="mt-0.5 text-[10px] text-muted-foreground">
                          {doc.chunk_count} chunks · {formatBytes(doc.file_size_bytes)} ·{" "}
                          {formatRelativeTime(doc.created_at)}
                        </p>
                      </div>
                    </button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setPendingDelete(doc)}
                      aria-label={`Delete ${doc.filename}`}
                      className="h-9 w-9 shrink-0 text-muted-foreground hover:text-destructive sm:h-7 sm:w-7"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* Right column: RAG Query + Citations */}
      <div className="space-y-4 lg:col-span-7">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Ask Your Knowledge Base</CardTitle>
            <CardDescription>
              Retrieves top matching chunks from Qdrant and generates a grounded answer via LangChain.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleQuery} className="space-y-3">
              <div className="flex flex-col gap-2 sm:flex-row">
                <Input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask a question about your uploaded documents..."
                  className="flex-1"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <Label htmlFor="rag-topk" className="shrink-0 text-[11px] text-muted-foreground">
                    Top K
                  </Label>
                  <Input
                    id="rag-topk"
                    type="number"
                    min={1}
                    max={20}
                    value={topK}
                    onChange={(e) => setTopK(Math.min(20, Math.max(1, Number(e.target.value) || 4)))}
                    className="h-10 w-16 text-xs sm:h-9"
                  />
                  <Button
                    type="submit"
                    disabled={queryLoading || !question.trim()}
                    className="h-10 flex-1 shrink-0 sm:h-9 sm:flex-none"
                  >
                    {queryLoading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Send className="h-4 w-4" />
                    )}
                    Ask
                  </Button>
                </div>
              </div>
              {selectedDocIds.length > 0 ? (
                <p className="text-[11px] text-muted-foreground">
                  Filtering retrieval to {selectedDocIds.length} selected document(s).
                </p>
              ) : null}
            </form>
          </CardContent>
        </Card>

        {error ? <ErrorState message={error.message} code={error.code} /> : null}

        {queryLoading ? (
          <ResultSkeleton lines={6} />
        ) : result ? (
          <Card className="animate-fade-in">
            <CardHeader className="flex flex-wrap items-start justify-between gap-2 pb-3 sm:flex-row">
              <div className="space-y-1">
                <CardTitle className="text-sm">Grounded Answer</CardTitle>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="secondary" className="text-[10px]">
                    {result.retrieved_chunks} chunk(s) retrieved
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {result.model}
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {result.embedding_model}
                  </Badge>
                </div>
              </div>
              <CopyButton text={result.answer} label="Copy" />
            </CardHeader>
            <CardContent className="space-y-4">
              <MarkdownRenderer content={result.answer} />

              {result.sources.length > 0 ? (
                <div className="space-y-2 border-t border-border pt-3">
                  <button
                    type="button"
                    onClick={() => setExpandedSources((v) => !v)}
                    className="flex w-full items-center justify-between text-xs font-semibold text-foreground"
                  >
                    <span>Source Citations ({result.sources.length})</span>
                    {expandedSources ? (
                      <ChevronUp className="h-3.5 w-3.5 text-muted-foreground" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
                    )}
                  </button>
                  {expandedSources ? (
                    <div className="space-y-2">
                      {result.sources.map((src, idx) => (
                        <div
                          key={`${src.document_id}-${src.chunk_index}-${idx}`}
                          className="rounded-lg border border-border bg-muted/25 p-3 text-xs"
                        >
                          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-1.5">
                            <span className="font-medium text-foreground">
                              {src.filename}
                              {src.page != null ? ` · p.${src.page}` : ""} · chunk #{src.chunk_index}
                            </span>
                            <Badge variant="outline" className="font-mono text-[10px]">
                              score {src.score.toFixed(3)}
                            </Badge>
                          </div>
                          <p className="whitespace-pre-wrap leading-relaxed text-muted-foreground">
                            {src.excerpt}
                          </p>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </CardContent>
          </Card>
        ) : (
          <EmptyState
            icon={Database}
            title="Grounded answers with citations appear here"
            description="Upload one or more PDF, TXT, or Markdown documents on the left, then ask questions to retrieve relevant chunks and generate cited answers."
          />
        )}
      </div>

      <ConfirmDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open) setPendingDelete(null);
        }}
        title="Delete indexed document?"
        description={`Remove "${pendingDelete?.filename ?? ""}" and all its vector embeddings from Qdrant? This cannot be undone.`}
        confirmLabel="Delete Document"
        onConfirm={async () => {
          if (pendingDelete) await handleDelete(pendingDelete);
        }}
      />
    </div>
  );
}
