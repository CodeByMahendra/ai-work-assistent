"use client";

import { useState } from "react";
import { AlertTriangle, FileText, Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { CopyButton } from "@/components/shared/copy-button";
import { MarkdownRenderer } from "@/components/shared/markdown-renderer";
import { EmptyState, ErrorState, ResultSkeleton } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { countWords } from "@/lib/utils";
import { apiService } from "@/services/api";
import type { DocumentAnalyzeResponse, DocumentOperation } from "@/types/api";

const OPERATIONS: { value: DocumentOperation; label: string }[] = [
  { value: "summarize", label: "Summarize" },
  { value: "explain", label: "Explain" },
  { value: "key_points", label: "Key Points" },
  { value: "action_items", label: "Action Items" },
  { value: "extract_information", label: "Extract Information" },
  { value: "answer_questions", label: "Ask Questions" },
];

export function DocumentWorkspace() {
  const { preferences, refreshBackendStatus } = useAppContext();
  const [content, setContent] = useState("");
  const [operation, setOperation] = useState<DocumentOperation>("summarize");
  const [question, setQuestion] = useState("");
  const [instructions, setInstructions] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [result, setResult] = useState<DocumentAnalyzeResponse | null>(null);

  const charCount = content.length;
  const wordCount = countWords(content);

  const handleAnalyze = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!content.trim()) {
      setError({ message: "Paste or enter text to analyze." });
      return;
    }
    if (operation === "answer_questions" && !question.trim()) {
      setError({ message: "Enter a question to answer based on the text." });
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await apiService.analyzeDocument({
        content,
        operation,
        question: operation === "answer_questions" ? question.trim() : undefined,
        instructions: instructions.trim() || undefined,
        model: preferences.selectedModel || undefined,
      });
      setResult(res);
      toast.success("Document analyzed");
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to analyze document.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  };

  const copyPayload = result
    ? [
        result.result,
        result.items.length > 0 ? `\n\nItems:\n${result.items.map((i) => `- ${i}`).join("\n")}` : "",
      ].join("")
    : "";

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-4 px-3.5 py-5 sm:gap-6 sm:px-6 sm:py-6 lg:grid-cols-2 lg:px-8">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="h-4 w-4 text-muted-foreground" />
            Source Text
          </CardTitle>
          <CardDescription>
            Direct context-based analysis (not RAG). Oversized inputs are rejected cleanly rather than truncated.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleAnalyze} className="space-y-4">
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="doc-content">Paste text or notes</Label>
                <span className="font-mono text-[11px] text-muted-foreground">
                  {wordCount} words · {charCount} chars
                </span>
              </div>
              <Textarea
                id="doc-content"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={11}
                placeholder="Paste meeting notes, articles, specifications, or policies here..."
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="doc-operation">Operation</Label>
              <NativeSelect
                id="doc-operation"
                value={operation}
                onChange={(e) => setOperation(e.target.value as DocumentOperation)}
              >
                {OPERATIONS.map((op) => (
                  <option key={op.value} value={op.value}>
                    {op.label}
                  </option>
                ))}
              </NativeSelect>
            </div>

            {operation === "answer_questions" ? (
              <div className="space-y-1.5">
                <Label htmlFor="doc-question">Your Question</Label>
                <Input
                  id="doc-question"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="What is the delivery deadline mentioned in the text?"
                />
              </div>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="doc-instructions">Focus Instructions (optional)</Label>
              <Input
                id="doc-instructions"
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                placeholder="e.g., Focus on technical risks and timelines"
              />
            </div>

            <Button type="submit" disabled={loading || !content.trim()} className="w-full">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Analyzing..." : "Analyze Document"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {error ? <ErrorState message={error.message} code={error.code} onRetry={() => void handleAnalyze()} /> : null}

        {loading ? (
          <ResultSkeleton lines={7} />
        ) : result ? (
          <Card className="animate-fade-in">
            <CardHeader className="flex flex-wrap items-start justify-between gap-2 pb-3 sm:flex-row">
              <div className="space-y-1">
                <CardTitle className="text-base capitalize">
                  {result.operation.replace("_", " ")} Result
                </CardTitle>
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="outline" className="text-[10px]">
                    Direct Context
                  </Badge>
                  <Badge variant="secondary" className="font-mono text-[10px]">
                    ~{result.estimated_input_tokens} est. input tok
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {result.model}
                  </Badge>
                </div>
              </div>
              <CopyButton text={copyPayload} label="Copy" />
            </CardHeader>
            <CardContent className="space-y-4">
              <MarkdownRenderer content={result.result} />

              {result.items.length > 0 ? (
                <div className="space-y-2 rounded-lg border border-border bg-muted/30 p-3.5">
                  <h4 className="text-xs font-semibold text-foreground">Extracted Items</h4>
                  <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-foreground/90">
                    {result.items.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {result.limitations.length > 0 ? (
                <div className="space-y-1.5 rounded-lg border border-amber-500/25 bg-amber-500/5 p-3 text-xs">
                  <p className="flex items-center gap-1.5 font-medium text-amber-600 dark:text-amber-400">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Limitations &amp; Missing Info
                  </p>
                  <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                    {result.limitations.map((lim, idx) => (
                      <li key={idx}>{lim}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </CardContent>
          </Card>
        ) : (
          <EmptyState
            icon={FileText}
            title="Ready to analyze your text"
            description="Paste any document, notes, or article on the left, choose an operation, and get grounded structured analysis."
          />
        )}
      </div>
    </div>
  );
}
