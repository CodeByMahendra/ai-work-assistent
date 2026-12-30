"use client";

import { useEffect } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Log sanitized client error without exposing credentials
    console.error("Workspace render error:", error.message);
  }, [error]);

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] flex-col items-center justify-center px-4 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-red-500/30 bg-red-500/10 text-red-500">
        <AlertTriangle className="h-6 w-6" />
      </div>
      <h2 className="text-lg font-semibold tracking-tight text-foreground">Something went wrong</h2>
      <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-muted-foreground">
        An unexpected error occurred while rendering this workspace. Try reloading the view.
      </p>
      <Button size="sm" onClick={reset} className="mt-5">
        <RotateCcw className="h-3.5 w-3.5" />
        Reload Workspace
      </Button>
    </div>
  );
}
