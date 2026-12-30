"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import { CopyButton } from "@/components/shared/copy-button";
import { cn } from "@/lib/utils";

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

function extractText(node: React.ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (React.isValidElement<{ children?: React.ReactNode }>(node)) {
    return extractText(node.props.children);
  }
  return "";
}

function detectLanguage(children: React.ReactNode): string {
  const arr = React.Children.toArray(children);
  for (const child of arr) {
    if (React.isValidElement<{ className?: string }>(child)) {
      const cls = child.props.className || "";
      const match = /language-([\w-]+)/.exec(cls);
      if (match) return match[1];
    }
  }
  return "code";
}

export function MarkdownRenderer({ content, className }: MarkdownRendererProps) {
  return (
    <div className={cn("markdown-body", className)}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[rehypeHighlight]}
        components={{
          pre({ children }) {
            const rawCode = extractText(children).replace(/\n$/, "");
            const lang = detectLanguage(children);
            return (
              <div className="my-3 overflow-hidden rounded-xl border border-border bg-[#0d1117]">
                <div className="flex items-center justify-between border-b border-zinc-800/90 bg-zinc-900/70 px-3 py-1.5">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-zinc-400">
                    {lang}
                  </span>
                  <CopyButton
                    text={rawCode}
                    label="Copy"
                    className="h-6 px-1.5 text-[11px] text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100"
                  />
                </div>
                <pre className="!my-0 !rounded-none !border-0 overflow-x-auto p-3.5 text-xs leading-relaxed">
                  {children}
                </pre>
              </div>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
