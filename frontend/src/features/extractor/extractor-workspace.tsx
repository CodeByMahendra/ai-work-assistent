"use client";

import { useState } from "react";
import { AlertTriangle, Braces, Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { JsonViewer } from "@/components/shared/json-viewer";
import { EmptyState, ErrorState, ResultSkeleton } from "@/components/shared/state-views";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAppContext } from "@/hooks/use-app-context";
import { ApiClientError } from "@/lib/api-client";
import { apiService } from "@/services/api";
import type { ExtractionParseResponse } from "@/types/api";

const SAMPLE_TEXT =
  "Invoice #408 from NovaTech Pvt Ltd for $4,500 due 2026-12-30. Primary contact: Ananya Rao (ananya@novatech.example, +91-9876543210). Action: Confirm legal approval before payout.";

export function ExtractorWorkspace() {
  const { preferences, refreshBackendStatus } = useAppContext();
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [result, setResult] = useState<ExtractionParseResponse | null>(null);

  const handleExtract = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!text.trim()) {
      setError({ message: "Paste unstructured text to extract structured entities." });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.parseExtraction({
        text: text.trim(),
        model: preferences.selectedModel || undefined,
      });
      setResult(res);
      toast.success("Structured data extracted");
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Extraction failed.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  };

  const entityGroups = result
    ? [
        { label: "Names", values: result.data.names },
        { label: "Emails", values: result.data.emails },
        { label: "Phone Numbers", values: result.data.phone_numbers },
        { label: "Dates", values: result.data.dates },
        { label: "Amounts", values: result.data.amounts },
        { label: "Organizations", values: result.data.organizations },
        { label: "Tasks", values: result.data.tasks },
        { label: "Important Entities", values: result.data.important_entities },
      ].filter((g) => g.values.length > 0)
    : [];

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-4 px-3.5 py-5 sm:gap-6 sm:px-6 sm:py-6 lg:grid-cols-2 lg:px-8">
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Braces className="h-4 w-4 text-muted-foreground" />
                Unstructured Input
              </CardTitle>
              <CardDescription className="mt-1">
                Extracts validated JSON via <code className="font-mono text-[11px]">POST /api/v1/extraction/parse</code> without inventing missing fields.
              </CardDescription>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setText(SAMPLE_TEXT)}
              className="h-7 shrink-0 text-xs"
            >
              Load Sample
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleExtract} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="extract-text">Text to parse</Label>
              <Textarea
                id="extract-text"
                rows={12}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Paste emails, invoices, contracts, meeting notes, or CRM text..."
              />
            </div>
            <Button type="submit" disabled={loading || !text.trim()} className="w-full">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Extracting..." : "Extract Structured Data"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {error ? <ErrorState message={error.message} code={error.code} onRetry={() => void handleExtract()} /> : null}

        {loading ? (
          <ResultSkeleton lines={8} />
        ) : result ? (
          <div className="space-y-4 animate-fade-in">
            <JsonViewer data={result.data} title={`Extracted Entities (${result.model})`} />

            {entityGroups.length > 0 ? (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Detected Fields</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {entityGroups.map((group) => (
                    <div key={group.label} className="space-y-1.5">
                      <p className="text-[11px] font-medium text-muted-foreground">{group.label}</p>
                      <div className="flex flex-wrap gap-1.5">
                        {group.values.map((val, idx) => (
                          <Badge key={idx} variant="secondary" className="font-mono text-[11px]">
                            {val}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  ))}
                </CardContent>
              </Card>
            ) : null}

            {result.data.uncertainties.length > 0 ? (
              <div className="space-y-1.5 rounded-xl border border-amber-500/25 bg-amber-500/5 p-3.5 text-xs">
                <p className="flex items-center gap-1.5 font-medium text-amber-600 dark:text-amber-400">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Uncertainties / Missing Fields
                </p>
                <ul className="list-disc space-y-0.5 pl-4 text-muted-foreground">
                  {result.data.uncertainties.map((u, idx) => (
                    <li key={idx}>{u}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ) : (
          <EmptyState
            icon={Braces}
            title="Structured JSON output appears here"
            description="Paste unstructured text on the left to extract names, emails, phones, dates, amounts, organizations, and tasks."
          />
        )}
      </div>
    </div>
  );
}
