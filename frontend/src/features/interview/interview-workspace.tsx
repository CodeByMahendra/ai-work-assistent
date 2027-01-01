"use client";

import { useState } from "react";
import {
  CheckCircle2,
  GraduationCap,
  HelpCircle,
  Loader2,
  Send,
  Sparkles,
  TrendingUp,
} from "lucide-react";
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
import { apiService } from "@/services/api";
import type {
  InterviewDifficulty,
  InterviewEvaluateResponse,
  InterviewQuestionItem,
  InterviewTechnology,
} from "@/types/api";

const TECHNOLOGIES: InterviewTechnology[] = [
  "Python",
  "JavaScript",
  "React",
  "Node.js",
  "Express.js",
  "SQL",
  "FastAPI",
  "LLM Engineering",
];

const DIFFICULTIES: InterviewDifficulty[] = ["beginner", "intermediate", "advanced", "senior"];

export function InterviewWorkspace() {
  const { preferences, refreshBackendStatus } = useAppContext();
  const [technology, setTechnology] = useState<InterviewTechnology>("Python");
  const [difficulty, setDifficulty] = useState<InterviewDifficulty>("intermediate");
  const [numQuestions, setNumQuestions] = useState(3);
  const [topic, setTopic] = useState("");

  const [genLoading, setGenLoading] = useState(false);
  const [questions, setQuestions] = useState<InterviewQuestionItem[]>([]);
  const [selectedQuestion, setSelectedQuestion] = useState("");
  const [answer, setAnswer] = useState("");

  const [evalLoading, setEvalLoading] = useState(false);
  const [evaluation, setEvaluation] = useState<InterviewEvaluateResponse | null>(null);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenLoading(true);
    setError(null);
    setEvaluation(null);
    try {
      const res = await apiService.generateInterviewQuestions({
        technology,
        difficulty,
        num_questions: numQuestions,
        topic: topic.trim() || undefined,
        model: preferences.selectedModel || undefined,
      });
      setQuestions(res.questions);
      if (res.questions.length > 0) {
        setSelectedQuestion(res.questions[0].question);
      }
      toast.success(`Generated ${res.questions.length} question(s)`);
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to generate questions.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setGenLoading(false);
    }
  };

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedQuestion.trim() || !answer.trim()) {
      setError({ message: "Select or enter a question and write your answer first." });
      return;
    }
    setEvalLoading(true);
    setError(null);
    try {
      const res = await apiService.evaluateInterviewAnswer({
        technology,
        difficulty,
        question: selectedQuestion.trim(),
        candidate_answer: answer.trim(),
        model: preferences.selectedModel || undefined,
      });
      setEvaluation(res);
      toast.success(`Evaluated — Score: ${res.overall_score}/100`);
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to evaluate answer.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setEvalLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5 px-3.5 py-5 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
      {/* Generate Questions Panel */}
      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <GraduationCap className="h-4 w-4 text-muted-foreground" />
            Generate Interview Questions
          </CardTitle>
          <CardDescription>
            Practice technical questions across 8 tracks with transparent 100-point rubric evaluation.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleGenerate} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="int-tech">Technology</Label>
              <NativeSelect
                id="int-tech"
                value={technology}
                onChange={(e) => setTechnology(e.target.value as InterviewTechnology)}
              >
                {TECHNOLOGIES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </NativeSelect>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="int-diff">Difficulty</Label>
              <NativeSelect
                id="int-diff"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as InterviewDifficulty)}
              >
                {DIFFICULTIES.map((d) => (
                  <option key={d} value={d} className="capitalize">
                    {d.charAt(0).toUpperCase() + d.slice(1)}
                  </option>
                ))}
              </NativeSelect>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="int-count">Count</Label>
              <Input
                id="int-count"
                type="number"
                min={1}
                max={10}
                value={numQuestions}
                onChange={(e) => setNumQuestions(Math.min(10, Math.max(1, Number(e.target.value) || 1)))}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="int-topic">Topic (optional)</Label>
              <Input
                id="int-topic"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g., async, indexing"
              />
            </div>

            <Button type="submit" disabled={genLoading}>
              {genLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Generate
            </Button>
          </form>
        </CardContent>
      </Card>

      {error ? <ErrorState message={error.message} code={error.code} /> : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Questions + Answer Form */}
        <div className="space-y-4">
          {genLoading ? (
            <ResultSkeleton lines={5} />
          ) : questions.length > 0 ? (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm">Generated Questions</CardTitle>
                <CardDescription>Click a question to practice answering it.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {questions.map((q, idx) => {
                  const active = selectedQuestion === q.question;
                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => {
                        setSelectedQuestion(q.question);
                        setEvaluation(null);
                      }}
                      className={`w-full rounded-xl border p-3 text-left transition-colors ${
                        active
                          ? "border-foreground/40 bg-accent/50"
                          : "border-border bg-card hover:bg-muted/40"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-medium leading-relaxed text-foreground">
                          {idx + 1}. {q.question}
                        </p>
                        <Badge variant="outline" className="shrink-0 text-[10px] capitalize">
                          {q.difficulty}
                        </Badge>
                      </div>
                      {q.hint ? (
                        <p className="mt-1.5 flex items-center gap-1 text-[11px] text-muted-foreground">
                          <HelpCircle className="h-3 w-3 shrink-0" />
                          Hint: {q.hint}
                        </p>
                      ) : null}
                    </button>
                  );
                })}
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">Submit Your Answer</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleEvaluate} className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="eval-q">Question</Label>
                  <Textarea
                    id="eval-q"
                    rows={2}
                    value={selectedQuestion}
                    onChange={(e) => setSelectedQuestion(e.target.value)}
                    placeholder="Select a generated question above or paste your own..."
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="eval-a">Your Answer</Label>
                  <Textarea
                    id="eval-a"
                    rows={7}
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    placeholder="Write your technical explanation, trade-offs, and examples..."
                  />
                </div>
                <Button type="submit" disabled={evalLoading || !selectedQuestion.trim() || !answer.trim()} className="w-full">
                  {evalLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  {evalLoading ? "Evaluating..." : "Evaluate Answer"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        {/* Evaluation Output */}
        <div>
          {evalLoading ? (
            <ResultSkeleton lines={8} />
          ) : evaluation ? (
            <Card className="animate-fade-in">
              <CardHeader className="flex flex-col gap-2 pb-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <CardTitle className="text-base">Evaluation Report</CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">{evaluation.verdict}</p>
                </div>
                <div className="flex flex-col items-end">
                  <span className="text-2xl font-bold tracking-tight">
                    {evaluation.overall_score}
                    <span className="text-sm font-normal text-muted-foreground">/100</span>
                  </span>
                  <Badge variant="outline" className="mt-1 font-mono text-[10px]">
                    {evaluation.model}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Transparent Rubric Breakdown */}
                <div className="space-y-2 rounded-xl border border-border bg-muted/25 p-3.5">
                  <p className="text-xs font-semibold">Rubric Breakdown</p>
                  {[
                    { label: "Technical Accuracy", val: evaluation.rubric.technical_accuracy, max: 30 },
                    { label: "Completeness", val: evaluation.rubric.completeness, max: 25 },
                    { label: "Clarity & Structure", val: evaluation.rubric.clarity_and_structure, max: 20 },
                    { label: "Practical Depth", val: evaluation.rubric.practical_depth, max: 25 },
                  ].map((item) => (
                    <div key={item.label} className="space-y-1">
                      <div className="flex justify-between text-[11px]">
                        <span className="text-muted-foreground">{item.label}</span>
                        <span className="font-mono font-medium">
                          {item.val}/{item.max}
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                        <div
                          className="h-full rounded-full bg-primary transition-all"
                          style={{ width: `${Math.min(100, (item.val / item.max) * 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="space-y-1.5 rounded-lg border border-emerald-500/20 bg-emerald-500/[0.04] p-3">
                    <p className="flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Strengths
                    </p>
                    <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                      {evaluation.strengths.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="space-y-1.5 rounded-lg border border-amber-500/20 bg-amber-500/[0.04] p-3">
                    <p className="flex items-center gap-1 text-xs font-medium text-amber-600 dark:text-amber-400">
                      <TrendingUp className="h-3.5 w-3.5" />
                      Weaknesses
                    </p>
                    <ul className="list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                      {evaluation.weaknesses.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <p className="text-xs font-semibold">Improvement Suggestions</p>
                  <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
                    {evaluation.improvement_suggestions.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-2 rounded-xl border border-border bg-muted/20 p-3.5">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold">Model Answer</p>
                    <CopyButton text={evaluation.model_answer} className="h-6 px-1.5" />
                  </div>
                  <MarkdownRenderer content={evaluation.model_answer} className="text-xs" />
                </div>
              </CardContent>
            </Card>
          ) : (
            <EmptyState
              icon={GraduationCap}
              title="Answer feedback appears here"
              description="Generate interview questions, write your answer, and receive a rubric score, strengths, weaknesses, improvement tips, and a strong model answer."
            />
          )}
        </div>
      </div>
    </div>
  );
}
