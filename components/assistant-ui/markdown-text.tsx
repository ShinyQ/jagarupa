"use client";

import { type FC, memo, useState } from "react";

import {
  type CodeHeaderProps,
  MarkdownTextPrimitive,
  unstable_memoizeMarkdownComponents as memoizeMarkdownComponents,
  useIsMarkdownCodeBlock,
} from "@assistant-ui/react-markdown";
import { CheckIcon, CopyIcon } from "lucide-react";
import rehypeKatex from "rehype-katex";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

import { MermaidDiagram } from "@/components/assistant-ui/mermaid-diagram";
import { SyntaxHighlighter } from "@/components/assistant-ui/shiki-highlighter";
import { cn } from "@/lib/utils";

function normalizeCustomMathTags(input: string): string {
  return input
    .replaceAll(/^[ \t]*[─\u2500]{2,}[ \t]*$/gm, "\n---\n")
    .replaceAll(
      /\[\/math\]([\s\S]*?)\[\/math\]/g,
      (_match, content: string) => {
        return `$$${content.trim()}$$`;
      },
    )
    .replaceAll(
      /\[\/inline\]([\s\S]*?)\[\/inline\]/g,
      (_match, content: string) => {
        return `$${content.trim()}$`;
      },
    )
    .replaceAll(/\\{1,2}\(([\s\S]*?)\\{1,2}\)/g, (_match, content: string) => {
      return `$${content.trim()}$`;
    })
    .replaceAll(/\\{1,2}\[([\s\S]*?)\\{1,2}\]/g, (_match, content: string) => {
      return `$$${content.trim()}$$`;
    });
}

const MarkdownTextImpl = () => {
  return (
    <MarkdownTextPrimitive
      remarkPlugins={[remarkGfm, remarkMath]}
      rehypePlugins={[rehypeRaw, rehypeKatex]}
      preprocess={normalizeCustomMathTags}
      className="aui-md text-body leading-6"
      components={defaultComponents}
      componentsByLanguage={{
        mermaid: {
          SyntaxHighlighter: MermaidDiagram,
        },
      }}
    />
  );
};

export const MarkdownText = memo(MarkdownTextImpl);

const CodeHeader: FC<CodeHeaderProps> = ({ language, code }) => {
  const { isCopied, handleCopyClick } = useCopyToClipboard();

  const handleCopy = () => {
    if (!code || isCopied) {
      return;
    }

    handleCopyClick(code);
  };

  return (
    <div className="aui-code-header mt-4 flex items-center justify-between gap-4 rounded-t-lg border border-b-0 border-neutral-stroke1 bg-neutral-bg4 py-1 pr-1 pl-3">
      <span className="font-mono text-caption text-muted-foreground lowercase">
        {language || "text"}
      </span>
      <button
        type="button"
        onClick={handleCopy}
        aria-label={isCopied ? "Copied" : "Copy code"}
        className="inline-flex h-6 items-center gap-1.5 rounded-sm px-2 text-caption text-muted-foreground focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover hover:text-foreground active:bg-subtle-pressed"
      >
        {isCopied ? (
          <CheckIcon className="size-4 text-success" strokeWidth={1.5} />
        ) : (
          <CopyIcon className="size-4" strokeWidth={1.5} />
        )}
        <span>{isCopied ? "Copied" : "Copy"}</span>
      </button>
    </div>
  );
};

function useCopyToClipboard({ copiedDuration = 3000 } = {}) {
  const [isCopied, setIsCopied] = useState(false);

  const handleCopyClick = (value: string) => {
    if (!value) {
      return;
    }

    navigator.clipboard.writeText(value).then(() => {
      setIsCopied(true);
      setTimeout(() => setIsCopied(false), copiedDuration);
    });
  };

  return { isCopied, handleCopyClick };
}

const defaultComponents = memoizeMarkdownComponents({
  SyntaxHighlighter,
  h1: ({ className, children, ...props }) => (
    <h1
      className={cn(
        "mt-5 mb-3 scroll-m-20 text-title3 text-foreground first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h1>
  ),
  h2: ({ className, children, ...props }) => (
    <h2
      className={cn(
        "mt-4 mb-2 scroll-m-20 text-subtitle text-foreground first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h2>
  ),
  h3: ({ className, children, ...props }) => (
    <h3
      className={cn(
        "mt-3 mb-1.5 scroll-m-20 text-body font-semibold text-foreground first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h3>
  ),
  h4: ({ className, children, ...props }) => (
    <h4
      className={cn(
        "mt-2.5 mb-1.5 scroll-m-20 text-body font-semibold first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h4>
  ),
  h5: ({ className, children, ...props }) => (
    <h5
      className={cn(
        "my-1.5 text-body font-semibold first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h5>
  ),
  h6: ({ className, children, ...props }) => (
    <h6
      className={cn(
        "my-1.5 text-body font-semibold first:mt-0 last:mb-0",
        className,
      )}
      {...props}
    >
      {children}
    </h6>
  ),
  p: ({ className, ...props }) => (
    <p
      className={cn("mb-3 leading-6 first:mt-0 last:mb-0", className)}
      {...props}
    />
  ),
  a: ({ className, children, ...props }) => (
    <a
      className={cn(
        "text-primary underline-offset-2 hover:text-primary-hover hover:underline",
        className,
      )}
      {...props}
    >
      {children}
    </a>
  ),
  blockquote: ({ className, ...props }) => (
    <blockquote
      className={cn(
        "my-3 border-l-4 border-neutral-stroke1 py-1 pr-3 pl-3.5 text-muted-foreground",
        className,
      )}
      {...props}
    />
  ),
  ul: ({ className, ...props }) => (
    <ul
      className={cn(
        "my-3 list-disc space-y-1 pl-5 marker:text-muted-foreground [&>li]:pl-0.5 [&>li]:leading-6",
        className,
      )}
      {...props}
    />
  ),
  ol: ({ className, ...props }) => (
    <ol
      className={cn(
        "my-3 list-decimal space-y-1 pl-5 marker:text-muted-foreground [&>li]:pl-0.5 [&>li]:leading-6",
        className,
      )}
      {...props}
    />
  ),
  hr: ({ className, ...props }) => (
    <hr className={cn("my-5 border-neutral-stroke2", className)} {...props} />
  ),
  table: ({ className, ...props }) => (
    <div className="my-3 max-w-(--thread-max-width) scrollbar-thin overflow-x-auto rounded-lg border border-neutral-stroke1">
      <table
        className={cn("w-full border-collapse text-body", className)}
        {...props}
      />
    </div>
  ),
  th: ({ className, ...props }) => (
    <th
      className={cn(
        "h-9 border-b border-neutral-stroke1 bg-neutral-bg2 px-3 py-2 text-left font-semibold text-foreground [[align=center]]:text-center [[align=right]]:text-right",
        className,
      )}
      {...props}
    />
  ),
  td: ({ className, ...props }) => (
    <td
      className={cn(
        "px-3 py-2 text-left text-foreground tabular-nums [[align=center]]:text-center [[align=right]]:text-right",
        className,
      )}
      {...props}
    />
  ),
  tr: ({ className, ...props }) => (
    <tr
      className={cn(
        "m-0 border-b border-neutral-stroke2 p-0 last:border-b-0",
        className,
      )}
      {...props}
    />
  ),
  sup: ({ className, ...props }) => (
    <sup
      className={cn("[&>a]:text-xs [&>a]:no-underline", className)}
      {...props}
    />
  ),
  pre: ({ className, ...props }) => (
    <pre
      className={cn(
        "overflow-x-auto rounded-t-none! rounded-b-lg border border-neutral-stroke1 bg-neutral-bg3 p-3 font-mono text-[13px] leading-5 text-foreground",
        className,
      )}
      {...props}
    />
  ),
  code: function Code({ className, ...props }) {
    const isCodeBlock = useIsMarkdownCodeBlock();

    return (
      <code
        className={cn(
          !isCodeBlock &&
            "rounded-sm bg-neutral-bg3 px-1 py-0.5 font-mono text-[0.9em] text-foreground",
          className,
        )}
        {...props}
      />
    );
  },
  CodeHeader,
});
