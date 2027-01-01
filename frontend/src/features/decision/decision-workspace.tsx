"use client";

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
  Loader2,
  Plus,
  Scale,
  ThumbsDown,
  ThumbsUp,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { CopyButton } from "@/components/shared/copy-button";
import { EmptyState, ErrorState, ResultSkeleton } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { apiService } from "@/services/api";
import type { DecisionAnalyzeResponse } from "@/types/api";

export function DecisionWorkspace() {
  const { preferences, refreshBackendStatus } = useAppContext();
  const [question, setQuestion] = useState("");
  const [options, setOptions] = useState<string[]>(["", ""]);
  const [factors, setFactors] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [result, setResult] = useState<DecisionAnalyzeResponse | null>(null);

  const updateOption = (index: number, value: string) => {
    setOptions((prev) => prev.map((opt, idx) => (idx === index ? value : opt)));
  };

  const addOption = () => {
    if (options.length >= 8) return;
    setOptions((prev) => [...prev, ""]);
  };

  const removeOption = (index: number) => {
    if (options.length <= 2) return;
    setOptions((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleAnalyze = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const cleanedOptions = options.map((o) => o.trim()).filter(Boolean);
    if (!question.trim()) {
      setError({ message: "Enter a decision title or question." });
      return;
    }
    if (cleanedOptions.length < 2) {
      setError({ message: "Add at least two options to compare." });
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const criteria = factors
        .split(",")
        .map((c) => c.trim())
        .filter(Boolean);
      const res = await apiService.analyzeDecision({
        question: question.trim(),
        options: cleanedOptions,
        criteria: criteria.length > 0 ? criteria : undefined,
        context: context.trim() || undefined,
        model: preferences.selectedModel || undefined,
      });
      setResult(res);
      toast.success("Comparison complete");
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to analyze decision.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-3.5 py-5 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Scale className="h-4 w-4 text-muted-foreground" />
            Decision Setup
          </CardTitle>
          <CardDescription>
            Compare two or more options with structured pros, cons, risks, and reasoned recommendations.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleAnalyze} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="dec-question">Decision Title / Question</Label>
              <Input
                id="dec-question"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="e.g., Which cloud database should we choose for our SaaS MVP?"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label>Options to Compare ({options.length})</Label>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={addOption}
                  disabled={options.length >= 8}
                  className="h-7 gap-1 text-xs"
                >
                  <Plus className="h-3 w-3" />
                  Add Option
                </Button>
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {options.map((opt, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <Input
                      value={opt}
                      onChange={(e) => updateOption(idx, e.target.value)}
                      placeholder={`Option ${idx + 1}`}
                    />
                    {options.length > 2 ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => removeOption(idx)}
                        aria-label={`Remove option ${idx + 1}`}
                        className="h-9 w-9 shrink-0 text-muted-foreground hover:text-destructive"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="dec-factors">Important Factors (comma-separated, optional)</Label>
                <Input
                  id="dec-factors"
                  value={factors}
                  onChange={(e) => setFactors(e.target.value)}
                  placeholder="cost, scalability, team familiarity, security"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="dec-context">Context / Constraints (optional)</Label>
                <Textarea
                  id="dec-context"
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  rows={2}
                  placeholder="e.g., Small team of 3 engineers launching within 6 weeks."
                />
              </div>
            </div>

            <Button type="submit" disabled={loading} className="h-10 w-full sm:h-9 sm:w-auto">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Scale className="h-4 w-4" />}
              {loading ? "Analyzing Options..." : "Analyze Decision"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {error ? <ErrorState message={error.message} code={error.code} onRetry={() => void handleAnalyze()} /> : null}

      {loading ? (
        <ResultSkeleton lines={8} />
      ) : result ? (
        <div className="space-y-5 animate-fade-in">
          {/* Summary + Recommendation */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-wrap items-start justify-between gap-2 pb-2 sm:flex-row">
                <CardTitle className="text-sm">Summary</CardTitle>
                <CopyButton text={JSON.stringify(result, null, 2)} label="Copy JSON" />
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="text-sm leading-relaxed text-foreground/90">{result.summary}</p>
                <Badge variant="outline" className="font-mono text-[10px]">
                  {result.model}
                </Badge>
              </CardContent>
            </Card>

            <Card className="border-emerald-500/30 bg-emerald-500/[0.04]">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2 text-sm text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  Recommendation
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                <p className="text-sm leading-relaxed text-foreground">{result.recommendation}</p>
                <p className="text-[11px] leading-relaxed text-muted-foreground">
                  {result.uncertainty_note}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Per-option Pros / Cons Comparison Grid */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {result.options.map((opt) => {
              const findList = (record: Record<string, string[]>, key: string): string[] => {
                if (record[key]) return record[key];
                const found = Object.entries(record).find(
                  ([k]) => k.toLowerCase() === key.toLowerCase()
                );
                return found ? found[1] : [];
              };
              const prosList = findList(result.pros, opt);
              const consList = findList(result.cons, opt);
              return (
                <Card key={opt}>
                  <CardHeader className="pb-3">
                    <CardTitle className="text-base">{opt}</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <div className="space-y-1.5">
                      <p className="flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                        <ThumbsUp className="h-3.5 w-3.5" />
                        Pros
                      </p>
                      {prosList.length > 0 ? (
                        <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
                          {prosList.map((p, i) => (
                            <li key={i}>{p}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs text-muted-foreground/70">None listed</p>
                      )}
                    </div>

                    <div className="space-y-1.5">
                      <p className="flex items-center gap-1.5 text-xs font-medium text-red-600 dark:text-red-400">
                        <ThumbsDown className="h-3.5 w-3.5" />
                        Cons
                      </p>
                      {consList.length > 0 ? (
                        <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
                          {consList.map((c, i) => (
                            <li key={i}>{c}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs text-muted-foreground/70">None listed</p>
                      )}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {/* Risks & Considerations */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2 text-sm text-amber-600 dark:text-amber-400">
                  <AlertTriangle className="h-4 w-4" />
                  Risks
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-muted-foreground">
                  {result.risks.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Lightbulb className="h-4 w-4 text-sky-500" />
                  Key Considerations
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-muted-foreground">
                  {result.considerations.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </div>
        </div>
      ) : (
        <EmptyState
          icon={Scale}
          title="Compare your options clearly"
          description="Enter a decision, add two or more options, and optionally list evaluation factors. You will get side-by-side pros, cons, risks, and caveats."
        />
      )}
    </div>
  );
}
