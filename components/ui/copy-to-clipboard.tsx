"use client";

import * as React from "react";

import { Check, Copy } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa copy button: transparent 36px control (44px hit area) with a sand
  hover fill; the icon swaps to a teal check for two seconds after copying.
*/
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
        "relative inline-flex min-h-9 min-w-9 items-center justify-center gap-1.5 rounded-sm px-2 text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr before:absolute before:-inset-1 before:content-[''] hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        className,
      )}
      aria-label="Copy to clipboard"
    >
      {children}
      {copied ? (
        <Check
          className="size-[18px] animate-fade-in text-status-success-fg"
          strokeWidth={ICON_STROKE}
        />
      ) : (
        <Copy className="size-[18px]" strokeWidth={ICON_STROKE} />
      )}
    </button>
  );
}
