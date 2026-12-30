"use client";

import { useMemo } from "react";
import { CheckCircle2 } from "lucide-react";
import { CopyButton } from "@/components/shared/copy-button";
import { Badge } from "@/components/ui/badge";

interface JsonViewerProps {
  data: unknown;
  title?: string;
}

function highlightJson(json: string): React.ReactNode[] {
  const tokenRegex =
    /("(?:\\u[a-fA-F0-9]{4}|\\[^u]|[^\\"])*"(?:\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g;
  const parts: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = tokenRegex.exec(json)) !== null) {
    if (match.index > lastIndex) {
      parts.push(json.slice(lastIndex, match.index));
    }
    const token = match[0];
    let cls = "text-amber-300";
    if (token.startsWith('"')) {
      cls = token.endsWith(":") ? "text-sky-300" : "text-emerald-300";
    } else if (token === "true" || token === "false") {
      cls = "text-violet-300";
    } else if (token === "null") {
      cls = "text-zinc-500";
    }
    parts.push(
      <span key={key++} className={cls}>
        {token}
      </span>
    );
    lastIndex = tokenRegex.lastIndex;
  }
  if (lastIndex < json.length) {
    parts.push(json.slice(lastIndex));
  }
  return parts;
}

export function JsonViewer({ data, title = "JSON Output" }: JsonViewerProps) {
  const { formatted, isValid } = useMemo(() => {
    try {
      const str = JSON.stringify(data, null, 2);
      JSON.parse(str);
      return { formatted: str, isValid: true };
    } catch {
      return { formatted: String(data), isValid: false };
    }
  }, [data]);
  const highlighted = useMemo(() => highlightJson(formatted), [formatted]);

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-[#0d1117]">
      <div className="flex items-center justify-between border-b border-zinc-800 px-3.5 py-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-[11px] text-zinc-400">{title}</span>
          {isValid ? (
            <Badge variant="success" className="gap-1 border-emerald-500/30 bg-emerald-500/10 py-0 text-[10px] text-emerald-400">
              <CheckCircle2 className="h-2.5 w-2.5" />
              Valid JSON
            </Badge>
          ) : null}
        </div>
        <CopyButton
          text={formatted}
          label="Copy JSON"
          className="text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
        />
      </div>
      <pre className="max-h-[520px] overflow-auto p-4 font-mono text-xs leading-relaxed text-zinc-200">
        <code>{highlighted}</code>
      </pre>
    </div>
  );
}
