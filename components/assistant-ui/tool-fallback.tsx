"use client";

import { memo, useCallback, useRef, useState } from "react";

import {
  type ToolCallMessagePartComponent,
  type ToolCallMessagePartStatus,
  useScrollLock,
} from "@assistant-ui/react";
import {
  AlertCircleIcon,
  CheckIcon,
  ChevronDownIcon,
  LoaderIcon,
  WrenchIcon,
  XCircleIcon,
} from "lucide-react";

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";

const ANIMATION_DURATION = 200;
const TOOL_FALLBACK_TEXT_SIZE = "text-caption";

export type ToolFallbackRootProps = Omit<
  React.ComponentProps<typeof Collapsible>,
  "open" | "onOpenChange"
> & {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  defaultOpen?: boolean;
};

function ToolFallbackRoot({
  className,
  open: controlledOpen,
  onOpenChange: controlledOnOpenChange,
  defaultOpen = false,
  children,
  ...props
}: ToolFallbackRootProps) {
  const collapsibleRef = useRef<HTMLDivElement>(null);
  const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);

  const isControlled = controlledOpen !== undefined;
  const isOpen = isControlled ? controlledOpen : uncontrolledOpen;

  const handleOpenChange = useCallback(
    (open: boolean) => {
      if (!open) {
        lockScroll();
      }
      if (!isControlled) {
        setUncontrolledOpen(open);
      }
      controlledOnOpenChange?.(open);
    },
    [lockScroll, isControlled, controlledOnOpenChange],
  );

  return (
    <Collapsible
      ref={collapsibleRef}
      data-slot="tool-fallback-root"
      open={isOpen}
      onOpenChange={handleOpenChange}
      className={cn(
        "aui-tool-fallback-root group/tool-fallback-root mb-3 w-full animate-fade-in overflow-hidden rounded-lg border border-neutral-stroke1 bg-card",
        className,
      )}
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
      {...props}
    >
      {children}
    </Collapsible>
  );
}

type ToolStatus = ToolCallMessagePartStatus["type"];

const statusIconMap: Record<ToolStatus, React.ElementType> = {
  running: LoaderIcon,
  complete: CheckIcon,
  incomplete: XCircleIcon,
  "requires-action": AlertCircleIcon,
};

function ToolFallbackTrigger({
  toolName,
  status,
  className,
  ...props
}: React.ComponentProps<typeof CollapsibleTrigger> & {
  toolName: string;
  status?: ToolCallMessagePartStatus;
}) {
  const statusType = status?.type ?? "complete";
  const isRunning = statusType === "running";
  const isCancelled =
    status?.type === "incomplete" && status.reason === "cancelled";

  const Icon = statusIconMap[statusType];
  const label = isCancelled
    ? "Cancelled tool"
    : isRunning
      ? "Running tool"
      : "Used tool";

  return (
    <CollapsibleTrigger
      data-slot="tool-fallback-trigger"
      className={cn(
        "aui-tool-fallback-trigger group/trigger flex min-h-9 w-full items-center gap-2 px-3 py-1.5 text-muted-foreground focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover hover:text-foreground",
        TOOL_FALLBACK_TEXT_SIZE,
        className,
      )}
      {...props}
    >
      <span className="flex size-6 shrink-0 items-center justify-center rounded-sm bg-brand-subtle text-brand-subtle-foreground">
        <Icon
          data-slot="tool-fallback-trigger-icon"
          strokeWidth={1.5}
          className={cn(
            "aui-tool-fallback-trigger-icon size-4 shrink-0",
            isCancelled && "text-muted-foreground",
            isRunning && "animate-spin",
          )}
        />
      </span>
      <span
        data-slot="tool-fallback-trigger-label"
        className={cn(
          "aui-tool-fallback-trigger-label-wrapper relative inline-block grow text-left leading-none",
          isCancelled && "text-muted-foreground line-through",
        )}
      >
        <span>
          {label}:{" "}
          <b className="font-mono font-medium text-foreground">{toolName}</b>
        </span>
        {isRunning && (
          <span
            aria-hidden
            data-slot="tool-fallback-trigger-shimmer"
            className="aui-tool-fallback-trigger-shimmer pointer-events-none absolute inset-0 shimmer motion-reduce:animate-none"
          >
            {label}:{" "}
            <b className="font-mono font-medium text-foreground">{toolName}</b>
          </span>
        )}
      </span>
      <ChevronDownIcon
        data-slot="tool-fallback-trigger-chevron"
        strokeWidth={1.5}
        className={cn(
          "aui-tool-fallback-trigger-chevron size-4 shrink-0",
          "transition-transform duration-(--animation-duration) ease-fluent",
          "group-data-[state=closed]/trigger:-rotate-90",
          "group-data-[state=open]/trigger:rotate-0",
        )}
      />
    </CollapsibleTrigger>
  );
}

function ToolFallbackContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CollapsibleContent>) {
  return (
    <CollapsibleContent
      data-slot="tool-fallback-content"
      className={cn(
        "aui-tool-fallback-content relative overflow-hidden outline-hidden",
        "group/collapsible-content ease-fluent",
        "data-[state=closed]:animate-collapsible-up",
        "data-[state=open]:animate-collapsible-down",
        "data-[state=closed]:fill-mode-forwards",
        "data-[state=closed]:pointer-events-none",
        "data-[state=open]:duration-(--animation-duration)",
        "data-[state=closed]:duration-(--animation-duration)",
        TOOL_FALLBACK_TEXT_SIZE,
        className,
      )}
      {...props}
    >
      <div className="flex flex-col gap-2 border-t border-neutral-stroke2 py-2.5">
        {children}
      </div>
    </CollapsibleContent>
  );
}

function ToolFallbackArgs({
  argsText,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  argsText?: string;
}) {
  if (!argsText) return null;

  return (
    <div
      data-slot="tool-fallback-args"
      className={cn(
        "aui-tool-fallback-args px-3",
        TOOL_FALLBACK_TEXT_SIZE,
        className,
      )}
      {...props}
    >
      <pre
        className={cn(
          "aui-tool-fallback-args-value max-h-48 scrollbar-thin overflow-auto rounded-md border border-neutral-stroke2 bg-neutral-bg3 p-2.5 font-mono whitespace-pre-wrap text-muted-foreground",
          TOOL_FALLBACK_TEXT_SIZE,
        )}
      >
        {argsText}
      </pre>
    </div>
  );
}

function ToolFallbackResult({
  result,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  result?: unknown;
}) {
  if (result === undefined) return null;

  return (
    <div
      data-slot="tool-fallback-result"
      className={cn(
        "aui-tool-fallback-result px-3",
        TOOL_FALLBACK_TEXT_SIZE,
        className,
      )}
      {...props}
    >
      <p
        className={cn(
          "aui-tool-fallback-result-header mb-1 font-semibold text-foreground",
          TOOL_FALLBACK_TEXT_SIZE,
        )}
      >
        Result
      </p>
      <pre
        className={cn(
          "aui-tool-fallback-result-content max-h-48 scrollbar-thin overflow-auto rounded-md border border-neutral-stroke2 bg-neutral-bg3 p-2.5 font-mono whitespace-pre-wrap",
          TOOL_FALLBACK_TEXT_SIZE,
        )}
      >
        {typeof result === "string" ? result : JSON.stringify(result, null, 2)}
      </pre>
    </div>
  );
}

function ToolFallbackError({
  status,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  status?: ToolCallMessagePartStatus;
}) {
  if (status?.type !== "incomplete") return null;

  const error = status.error;
  const errorText = error
    ? typeof error === "string"
      ? error
      : JSON.stringify(error)
    : null;

  if (!errorText) return null;

  const isCancelled = status.reason === "cancelled";
  const headerText = isCancelled ? "Cancelled reason:" : "Error:";

  return (
    <div
      data-slot="tool-fallback-error"
      className={cn(
        "aui-tool-fallback-error px-3",
        TOOL_FALLBACK_TEXT_SIZE,
        className,
      )}
      {...props}
    >
      <p
        className={cn(
          "aui-tool-fallback-error-header font-semibold text-muted-foreground",
          TOOL_FALLBACK_TEXT_SIZE,
        )}
      >
        {headerText}
      </p>
      <p
        className={cn(
          "aui-tool-fallback-error-reason text-muted-foreground",
          TOOL_FALLBACK_TEXT_SIZE,
        )}
      >
        {errorText}
      </p>
    </div>
  );
}

function CompactToolFallback({
  toolName,
  argsText,
  result,
  status,
}: {
  toolName: string;
  argsText?: string;
  result?: unknown;
  status?: ToolCallMessagePartStatus;
}) {
  const collapsibleRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);

  const handleOpenChange = useCallback(
    (next: boolean) => {
      if (!next) lockScroll();
      setOpen(next);
    },
    [lockScroll],
  );

  const statusType = status?.type ?? "complete";
  const isCancelled =
    status?.type === "incomplete" && status.reason === "cancelled";
  const isError =
    status?.type === "incomplete" && status.reason !== "cancelled";

  const Icon = statusIconMap[statusType];
  const label = isCancelled
    ? "Cancelled"
    : isError
      ? "Tool failed"
      : "Used tool";

  const errorText =
    status?.type === "incomplete" && status.error
      ? typeof status.error === "string"
        ? status.error
        : JSON.stringify(status.error)
      : null;

  return (
    <Collapsible
      ref={collapsibleRef}
      open={open}
      onOpenChange={handleOpenChange}
      className="my-2 w-full overflow-hidden rounded-lg border border-neutral-stroke1 bg-card first:mt-0"
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
    >
      <CollapsibleTrigger className="group/compact-trigger flex min-h-9 w-full items-center gap-2 px-3 py-1.5 text-caption text-muted-foreground focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover hover:text-foreground">
        <span
          className={cn(
            "flex size-5 shrink-0 items-center justify-center rounded-sm",
            isError
              ? "bg-status-danger-bg text-status-danger-fg"
              : isCancelled
                ? "bg-neutral-bg3 text-muted-foreground"
                : "bg-status-success-bg text-status-success-fg",
          )}
        >
          <Icon className="size-3.5" strokeWidth={1.5} />
        </span>
        <WrenchIcon className="size-4 shrink-0" strokeWidth={1.5} />
        <span
          className={cn(
            "min-w-0 flex-1 truncate text-left",
            isCancelled && "line-through opacity-60",
          )}
        >
          {label}:{" "}
          <span className="font-mono font-medium text-foreground">
            {toolName}
          </span>
        </span>
        <ChevronDownIcon
          strokeWidth={1.5}
          className={cn(
            "size-4 shrink-0 transition-transform duration-(--animation-duration) ease-fluent",
            "group-data-[state=closed]/compact-trigger:-rotate-90",
            "group-data-[state=open]/compact-trigger:rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent
        className={cn(
          "overflow-hidden",
          "data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down",
          "data-[state=closed]:pointer-events-none data-[state=closed]:fill-mode-forwards",
          "data-[state=closed]:duration-(--animation-duration) data-[state=open]:duration-(--animation-duration)",
        )}
      >
        <div className="space-y-2 border-t border-neutral-stroke2 px-3 py-2.5 font-mono text-caption text-muted-foreground">
          {errorText && (
            <p className="font-sans text-status-danger-fg">{errorText}</p>
          )}
          {argsText && (
            <pre
              className={cn(
                "max-h-48 scrollbar-thin overflow-auto rounded-md border border-neutral-stroke2 bg-neutral-bg3 p-2 whitespace-pre-wrap",
                isCancelled && "opacity-60",
              )}
            >
              {argsText}
            </pre>
          )}
          {!isCancelled && result !== undefined && (
            <div>
              <p className="mb-1 font-sans font-semibold text-foreground">
                Result
              </p>
              <pre className="max-h-48 scrollbar-thin overflow-auto rounded-md border border-neutral-stroke2 bg-neutral-bg3 p-2 whitespace-pre-wrap">
                {typeof result === "string"
                  ? result
                  : JSON.stringify(result, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

const ToolFallbackImpl: ToolCallMessagePartComponent = ({
  toolName,
  argsText,
  result,
  status,
}) => {
  const isRunning = status?.type === "running";

  if (!isRunning) {
    return (
      <CompactToolFallback
        toolName={toolName}
        argsText={argsText}
        result={result}
        status={status}
      />
    );
  }

  return (
    <ToolFallbackRoot>
      <ToolFallbackTrigger toolName={toolName} status={status} />
      <ToolFallbackContent>
        <ToolFallbackArgs argsText={argsText} />
        <ToolFallbackResult result={result} />
      </ToolFallbackContent>
    </ToolFallbackRoot>
  );
};

const ToolFallback = memo(
  ToolFallbackImpl,
) as unknown as ToolCallMessagePartComponent & {
  Root: typeof ToolFallbackRoot;
  Trigger: typeof ToolFallbackTrigger;
  Content: typeof ToolFallbackContent;
  Args: typeof ToolFallbackArgs;
  Result: typeof ToolFallbackResult;
  Error: typeof ToolFallbackError;
};

ToolFallback.displayName = "ToolFallback";
ToolFallback.Root = ToolFallbackRoot;
ToolFallback.Trigger = ToolFallbackTrigger;
ToolFallback.Content = ToolFallbackContent;
ToolFallback.Args = ToolFallbackArgs;
ToolFallback.Result = ToolFallbackResult;
ToolFallback.Error = ToolFallbackError;

export {
  ToolFallback,
  ToolFallbackRoot,
  ToolFallbackTrigger,
  ToolFallbackContent,
  ToolFallbackArgs,
  ToolFallbackResult,
  ToolFallbackError,
};
