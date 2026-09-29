"use client";

import type { FC } from "react";

import type { SyntaxHighlighterProps as AUIProps } from "@assistant-ui/react-markdown";
import ShikiHighlighter, { type ShikiHighlighterProps } from "react-shiki";

import { cn } from "@/lib/utils";

export type HighlighterProps = Omit<
  ShikiHighlighterProps,
  "children" | "theme"
> & {
  theme?: ShikiHighlighterProps["theme"];
} & Pick<AUIProps, "node" | "components" | "language" | "code">;

export const SyntaxHighlighter: FC<HighlighterProps> = ({
  code,
  language,
  theme = { dark: "github-dark", light: "github-light" },
  className,
  addDefaultStyles = false,
  showLanguage = false,
  node: _node,
  components: _components,
  ...props
}) => {
  const baseStyles =
    "scrollbar-thin mb-3 [color-scheme:light] dark:[color-scheme:dark] [&_pre]:overflow-x-auto [&_pre]:rounded-b-lg [&_pre]:border [&_pre]:border-neutral-stroke1 [&_pre]:bg-neutral-bg3! [&_pre]:p-3 [&_pre]:font-mono [&_pre]:text-[13px] [&_pre]:leading-5 [&_code]:font-mono [&_code]:text-[13px]";

  return (
    <ShikiHighlighter
      {...props}
      language={language === "unknown" ? "plaintext" : language}
      theme={theme}
      addDefaultStyles={addDefaultStyles}
      showLanguage={showLanguage}
      defaultColor="light-dark()"
      className={cn(baseStyles, className)}
    >
      {code.trim()}
    </ShikiHighlighter>
  );
};

SyntaxHighlighter.displayName = "SyntaxHighlighter";
