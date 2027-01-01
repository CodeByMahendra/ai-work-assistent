"use client";

import { useState } from "react";
import { ArrowLeftRight, Languages, Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { CopyButton } from "@/components/shared/copy-button";
import { EmptyState, ErrorState, ResultSkeleton } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { apiService } from "@/services/api";
import type { LanguageOperation, LanguageTone, TranslationResponse } from "@/types/api";

const LANGUAGES = ["English", "Hindi", "Hinglish", "Spanish", "French", "German"];
const OPERATIONS: { value: LanguageOperation; label: string }[] = [
  { value: "translate", label: "Translate" },
  { value: "grammar_correction", label: "Grammar correction" },
  { value: "sentence_improvement", label: "Sentence improvement" },
  { value: "tone_conversion", label: "Tone conversion" },
];
const TONES: LanguageTone[] = ["professional", "friendly", "formal", "casual", "polite", "concise"];

export function LanguageWorkspace() {
  const { refreshBackendStatus } = useAppContext();
  const [operation, setOperation] = useState<LanguageOperation>("translate");
  const [sourceLang, setSourceLang] = useState("English");
  const [targetLang, setTargetLang] = useState("Hinglish");
  const [tone, setTone] = useState<LanguageTone>("professional");
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [result, setResult] = useState<TranslationResponse | null>(null);

  const handleSwap = () => {
    const prevSource = sourceLang;
    setSourceLang(targetLang);
    setTargetLang(prevSource);
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!text.trim()) {
      setError({ message: "Enter text to process." });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.processLanguage({
        text: text.trim(),
        operation,
        source_language: sourceLang,
        target_language: operation === "translate" ? targetLang : undefined,
        tone:
          operation === "tone_conversion" || operation === "sentence_improvement" ? tone : undefined,
        preserve_formatting: true,
      });
      setResult(res);
      toast.success("Language processing complete");
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Request failed.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5 px-3.5 py-5 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <Languages className="h-4 w-4 text-muted-foreground" />
            Language Assistant
          </CardTitle>
          <CardDescription>
            Translate English ↔ Hindi ↔ Hinglish, correct grammar, refine clarity, or convert tone via{" "}
            <code className="font-mono text-[11px]">POST /api/v1/translation</code>.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-4 md:items-end">
              <div className="space-y-1.5">
                <Label htmlFor="lang-op">Operation</Label>
                <NativeSelect
                  id="lang-op"
                  value={operation}
                  onChange={(e) => setOperation(e.target.value as LanguageOperation)}
                >
                  {OPERATIONS.map((op) => (
                    <option key={op.value} value={op.value}>
                      {op.label}
                    </option>
                  ))}
                </NativeSelect>
              </div>

              {operation === "translate" ? (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="lang-src">Source</Label>
                    <NativeSelect
                      id="lang-src"
                      value={sourceLang}
                      onChange={(e) => setSourceLang(e.target.value)}
                    >
                      {LANGUAGES.map((l) => (
                        <option key={l} value={l}>
                          {l}
                        </option>
                      ))}
                    </NativeSelect>
                  </div>

                  <div className="flex items-end gap-2 md:col-span-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      onClick={handleSwap}
                      title="Swap source and target languages"
                      aria-label="Swap languages"
                      className="h-9 w-9 shrink-0"
                    >
                      <ArrowLeftRight className="h-4 w-4" />
                    </Button>
                    <div className="flex-1 space-y-1.5">
                      <Label htmlFor="lang-tgt">Target</Label>
                      <NativeSelect
                        id="lang-tgt"
                        value={targetLang}
                        onChange={(e) => setTargetLang(e.target.value)}
                      >
                        {LANGUAGES.map((l) => (
                          <option key={l} value={l}>
                            {l}
                          </option>
                        ))}
                      </NativeSelect>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="lang-hint">Language Hint</Label>
                    <NativeSelect
                      id="lang-hint"
                      value={sourceLang}
                      onChange={(e) => setSourceLang(e.target.value)}
                    >
                      {LANGUAGES.map((l) => (
                        <option key={l} value={l}>
                          {l}
                        </option>
                      ))}
                    </NativeSelect>
                  </div>
                  {operation === "tone_conversion" || operation === "sentence_improvement" ? (
                    <div className="space-y-1.5 md:col-span-2">
                      <Label htmlFor="lang-tone">Target Tone</Label>
                      <NativeSelect
                        id="lang-tone"
                        value={tone}
                        onChange={(e) => setTone(e.target.value as LanguageTone)}
                      >
                        {TONES.map((t) => (
                          <option key={t} value={t} className="capitalize">
                            {t.charAt(0).toUpperCase() + t.slice(1)}
                          </option>
                        ))}
                      </NativeSelect>
                    </div>
                  ) : null}
                </>
              )}
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="lang-input">Input Text</Label>
                <Textarea
                  id="lang-input"
                  rows={9}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Enter or paste text here..."
                />
                <Button type="submit" disabled={loading || !text.trim()} className="w-full">
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  {loading ? "Processing..." : "Run Language Assistant"}
                </Button>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>Output</Label>
                  {result ? <CopyButton text={result.result} label="Copy Output" /> : null}
                </div>

                {error ? (
                  <ErrorState message={error.message} code={error.code} onRetry={() => void handleSubmit()} />
                ) : loading ? (
                  <ResultSkeleton lines={5} />
                ) : result ? (
                  <div className="space-y-3 rounded-xl border border-border bg-muted/25 p-4 animate-fade-in">
                    <p className="min-h-[156px] whitespace-pre-wrap text-sm leading-relaxed text-foreground">
                      {result.result}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5 border-t border-border pt-2.5">
                      {result.detected_language ? (
                        <Badge variant="secondary" className="text-[10px]">
                          Detected: {result.detected_language}
                        </Badge>
                      ) : null}
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {result.model}
                      </Badge>
                    </div>
                    {result.notes ? (
                      <p className="text-xs leading-relaxed text-muted-foreground">
                        <span className="font-medium text-foreground">Notes:</span> {result.notes}
                      </p>
                    ) : null}
                  </div>
                ) : (
                  <EmptyState
                    icon={Languages}
                    title="Output appears here"
                    description="Choose an operation, enter your text, and run to see the translated or refined output."
                  />
                )}
              </div>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
