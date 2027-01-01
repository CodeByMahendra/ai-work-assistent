"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Loader2, Mail, RotateCcw, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { CopyButton } from "@/components/shared/copy-button";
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
import type { EmailAction, EmailResponse, EmailTone } from "@/types/api";

const emailFormSchema = z
  .object({
    action: z.enum(["generate", "rewrite", "improve_grammar", "shorten", "expand", "change_tone"]),
    tone: z.enum(["professional", "friendly", "formal", "casual"]),
    recipient: z.string().max(200).optional(),
    senderName: z.string().max(200).optional(),
    subjectHint: z.string().max(300).optional(),
    purpose: z.string().max(5000).optional(),
    context: z.string().max(1500).optional(),
    existingEmail: z.string().max(5000).optional(),
  })
  .superRefine((vals, ctx) => {
    if (vals.action === "generate" && !vals.purpose?.trim()) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["purpose"],
        message: "Describe the purpose or key points of the email.",
      });
    }
    if (vals.action !== "generate" && !vals.existingEmail?.trim()) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["existingEmail"],
        message: "Paste the existing email to rewrite, improve, shorten, or expand.",
      });
    }
  });

type EmailFormValues = z.infer<typeof emailFormSchema>;

const ACTION_OPTIONS: { value: EmailAction; label: string }[] = [
  { value: "generate", label: "Generate new email" },
  { value: "rewrite", label: "Rewrite" },
  { value: "improve_grammar", label: "Improve grammar" },
  { value: "shorten", label: "Shorten" },
  { value: "expand", label: "Expand" },
  { value: "change_tone", label: "Change tone" },
];

const TONE_OPTIONS: { value: EmailTone; label: string }[] = [
  { value: "professional", label: "Professional" },
  { value: "friendly", label: "Friendly" },
  { value: "formal", label: "Formal" },
  { value: "casual", label: "Casual" },
];

export function EmailWorkspace() {
  const { refreshBackendStatus } = useAppContext();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ message: string; code?: string } | null>(null);
  const [result, setResult] = useState<EmailResponse | null>(null);
  const [editedSubject, setEditedSubject] = useState("");
  const [editedBody, setEditedBody] = useState("");

  const form = useForm<EmailFormValues>({
    resolver: zodResolver(emailFormSchema),
    defaultValues: {
      action: "generate",
      tone: "professional",
      recipient: "",
      senderName: "",
      subjectHint: "",
      purpose: "",
      context: "",
      existingEmail: "",
    },
  });

  const action = form.watch("action");

  const onSubmit = async (values: EmailFormValues) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.generateEmail({
        action: values.action,
        tone: values.tone,
        recipient: values.recipient?.trim() || undefined,
        sender_name: values.senderName?.trim() || undefined,
        subject_hint: values.subjectHint?.trim() || undefined,
        prompt: values.purpose?.trim() || undefined,
        additional_context: values.context?.trim() || undefined,
        existing_email: values.existingEmail?.trim() || undefined,
        include_subject: true,
      });
      setResult(res);
      setEditedSubject(res.subject);
      setEditedBody(res.body);
      toast.success("Email generated");
      void refreshBackendStatus();
    } catch (err) {
      setError({
        message: err instanceof Error ? err.message : "Failed to generate email.",
        code: err instanceof ApiClientError ? err.code : undefined,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto grid max-w-6xl grid-cols-1 gap-4 px-3.5 py-5 sm:gap-6 sm:px-6 sm:py-6 lg:grid-cols-2 lg:px-8">
      {/* Input Panel */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Mail className="h-4 w-4 text-muted-foreground" />
            Compose &amp; Configure
          </CardTitle>
          <CardDescription>
            Generate polished emails or rewrite existing drafts via <code className="font-mono text-[11px]">POST /api/v1/email/generate</code>.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="email-action">Action</Label>
                <NativeSelect id="email-action" {...form.register("action")}>
                  {ACTION_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="email-tone">Tone</Label>
                <NativeSelect id="email-tone" {...form.register("tone")}>
                  {TONE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="email-recipient">Recipient (optional)</Label>
                <Input
                  id="email-recipient"
                  placeholder="e.g., Hiring Manager, Priya"
                  {...form.register("recipient")}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="email-sender">Your Name (optional)</Label>
                <Input
                  id="email-sender"
                  placeholder="e.g., Arjun Mehta"
                  {...form.register("senderName")}
                />
              </div>
            </div>

            {action === "generate" ? (
              <div className="space-y-1.5">
                <Label htmlFor="email-purpose">Email Purpose / Key Points</Label>
                <Textarea
                  id="email-purpose"
                  rows={4}
                  placeholder="e.g., Follow up after Tuesday's product demo and ask about next steps for the pilot."
                  {...form.register("purpose")}
                />
                {form.formState.errors.purpose ? (
                  <p className="text-xs text-red-500">{form.formState.errors.purpose.message}</p>
                ) : null}
              </div>
            ) : (
              <div className="space-y-1.5">
                <Label htmlFor="email-existing">Existing Email</Label>
                <Textarea
                  id="email-existing"
                  rows={5}
                  placeholder="Paste the email draft you want to rewrite, improve, shorten, or expand..."
                  {...form.register("existingEmail")}
                />
                {form.formState.errors.existingEmail ? (
                  <p className="text-xs text-red-500">{form.formState.errors.existingEmail.message}</p>
                ) : null}
              </div>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="email-subject-hint">Subject Hint (optional)</Label>
              <Input
                id="email-subject-hint"
                placeholder="e.g., Follow-up on pilot timeline"
                {...form.register("subjectHint")}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="email-context">Additional Context (optional)</Label>
              <Textarea
                id="email-context"
                rows={2}
                placeholder="Any constraints, deadlines, or background details..."
                {...form.register("context")}
              />
            </div>

            <Button type="submit" disabled={loading} className="w-full">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Generating..." : action === "generate" ? "Generate Email" : "Transform Email"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Output Panel */}
      <div className="space-y-4">
        {error ? (
          <ErrorState message={error.message} code={error.code} onRetry={form.handleSubmit(onSubmit)} />
        ) : null}

        {loading ? (
          <ResultSkeleton lines={7} />
        ) : result ? (
          <Card className="animate-fade-in">
            <CardHeader className="flex flex-col gap-3 pb-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <CardTitle className="text-base">Generated Email</CardTitle>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <Badge variant="secondary" className="capitalize">
                    {result.tone}
                  </Badge>
                  <Badge variant="outline" className="font-mono text-[10px]">
                    {result.model}
                  </Badge>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={form.handleSubmit(onSubmit)}
                  className="h-7 gap-1 text-xs text-muted-foreground"
                >
                  <RotateCcw className="h-3 w-3" />
                  Regenerate
                </Button>
                <CopyButton text={`Subject: ${editedSubject}\n\n${editedBody}`} label="Copy All" />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="output-subject">Subject (editable)</Label>
                  <CopyButton text={editedSubject} className="h-6 px-1.5" />
                </div>
                <Input
                  id="output-subject"
                  value={editedSubject}
                  onChange={(e) => setEditedSubject(e.target.value)}
                  className="font-medium"
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="output-body">Body (editable)</Label>
                  <CopyButton text={editedBody} className="h-6 px-1.5" />
                </div>
                <Textarea
                  id="output-body"
                  value={editedBody}
                  onChange={(e) => setEditedBody(e.target.value)}
                  rows={12}
                  className="font-sans leading-relaxed"
                />
              </div>
            </CardContent>
          </Card>
        ) : (
          <EmptyState
            icon={Mail}
            title="Your email draft will appear here"
            description="Choose an action, pick your tone, and fill in your key points or existing draft. Generated subjects and bodies are fully editable before copying."
          />
        )}
      </div>
    </div>
  );
}
