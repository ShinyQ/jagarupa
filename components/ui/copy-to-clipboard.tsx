"use client";

import * as React from "react";

import { Check, Copy } from "lucide-react";

import { cn } from "@/lib/utils";

export type CopyToClipboardProps = {
  text: string;
  children?: React.ReactNode;
  className?: string;
};

export function CopyToClipboard({
  text,
  children,
  className,
}: CopyToClipboardProps) {
  const [copied, setCopied] = React.useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-sm p-1.5 text-neutral-fg2 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        className,
      )}
      aria-label="Copy to clipboard"
    >
      {children}
      {copied ? (
        <Check
          className="size-4 animate-fade-in text-status-success-fg"
          strokeWidth={1.5}
        />
      ) : (
        <Copy className="size-4" strokeWidth={1.5} />
      )}
    </button>
  );
}
