"use client";

import { type FC, type FormEvent, useEffect, useState } from "react";

import {
  ActionBarPrimitive,
  AuiIf,
  BranchPickerPrimitive,
  ComposerPrimitive,
  ErrorPrimitive,
  MessagePrimitive,
  SuggestionPrimitive,
  ThreadPrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import {
  AlertCircleIcon,
  ArrowDownIcon,
  ArrowUpIcon,
  ArrowUpRightIcon,
  CheckIcon,
  ChevronDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ChevronUpIcon,
  CopyIcon,
  FileSearchIcon,
  FileTextIcon,
  LoaderIcon,
  SparklesIcon,
  SquareIcon,
  WrenchIcon,
} from "lucide-react";

import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import { Reasoning, ReasoningGroup } from "@/components/assistant-ui/reasoning";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { AgentAvatar } from "@/components/chat/agent-picker";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAgents } from "@/lib/chat/agent-context";
import type { AgentSummary } from "@/lib/chat/agents";
import {
  useFileSearchCapabilities,
  useMultimodal,
} from "@/lib/chat/capabilities-context";
import { useChatThreads } from "@/lib/chat/chat-threads-context";
import {
  getThreadFileItems,
  listThreadFiles,
  subscribeThreadFiles,
  type ThreadFileItem,
} from "@/lib/chat/thread-files";
import { cn } from "@/lib/utils";

const THREAD_MAX_WIDTH = "48rem";

type AgentCopy = {
  title: string;
  subtitle: string;
  placeholder: string;
};

function getAgentCopy(agent: string | null): AgentCopy {
  switch (agent) {
    case "business-analyst":
      return {
        title: "Turn prose into process",
        subtitle:
          "Describe a business process I should diagram, or a feature to break into user stories.",
        placeholder: "Describe a business process I should diagram…",
      };
    case "system-architect":
      return {
        title: "Design the system",
        subtitle:
          "Describe the flow or data model you want, and I'll produce sequence diagrams or ERDs.",
        placeholder: "What system should I design? Describe the flow.",
      };
    case "code-assistant":
      return {
        title: "Let's write some code",
        subtitle:
          "Paste code you want reviewed, or describe a function and I'll sketch it out.",
        placeholder:
          "Paste code you want me to review, or describe a function.",
      };
    case "researcher":
      return {
        title: "Let's research together",
        subtitle:
          "Ask a question, compare approaches, or explore any topic in depth.",
        placeholder: "What would you like me to research?",
      };
    default:
      return {
        title: "How can I help you today?",
        subtitle: "Ask a question, draft something, or explore an idea.",
        placeholder: "Send a message...",
      };
  }
}
type AgentPrompt = { title: string; prompt: string };

const AGENT_PROMPTS: Record<string, AgentPrompt[]> = {
  default: [
    {
      title: "Plan a sprint",
      prompt:
        "Create a Gantt chart for a 4-week sprint with tasks: design, development, testing, and deployment.",
    },
    {
      title: "SWOT analysis",
      prompt: "Generate a SWOT analysis for launching a new SaaS product.",
    },
    {
      title: "Risk matrix",
      prompt: "Build a risk matrix for a cloud migration project.",
    },
  ],
  "business-analyst": [
    {
      title: "User stories",
      prompt:
        "Break down a customer checkout flow into user stories with acceptance criteria.",
    },
    {
      title: "Process diagram",
      prompt: "Map out an employee onboarding process as a flowchart.",
    },
    {
      title: "Effort estimate",
      prompt:
        "Estimate effort for a mobile app MVP: auth, profile, feed, and notifications.",
    },
  ],
  "code-assistant": [
    {
      title: "Fetch wrapper",
      prompt:
        "Write a TypeScript fetch wrapper with automatic retries and timeout support.",
    },
    {
      title: "SQL review",
      prompt:
        "Review this SQL query for performance: SELECT * FROM orders o JOIN users u ON o.user_id = u.id WHERE u.country = 'US'",
    },
    {
      title: "Big-O explained",
      prompt: "Explain the time complexity of quicksort with a worked example.",
    },
  ],
  researcher: [
    {
      title: "Compare approaches",
      prompt:
        "Compare REST vs GraphQL vs gRPC: tradeoffs and when to use each.",
    },
    {
      title: "Mind map",
      prompt: "Create a mind map of the CAP theorem and its key implications.",
    },
    {
      title: "Deep dive",
      prompt:
        "Summarize the key advances in transformer architecture since 2020.",
    },
  ],
  "system-architect": [
    {
      title: "Auth sequence",
      prompt:
        "Design a sequence diagram for user authentication with JWT refresh tokens.",
    },
    {
      title: "E-commerce ERD",
      prompt:
        "Model a database schema for an e-commerce system: users, products, orders, payments.",
    },
    {
      title: "K8s deployment",
      prompt:
        "Show the deployment flow for a containerized microservices app on Kubernetes.",
    },
  ],
};

const THREAD_TEXT_SIZES = {
  title: "text-title3",
  subtitle: "text-subtitle",
  body: "text-body",
  message: "text-body",
  caption: "text-caption",
  finePrint: "text-caption",
} as const;

function hasPendingThreadUploads(threadId: string | null): boolean {
  if (!threadId) return false;
  return getThreadFileItems(threadId).some(
    (file) => file.status === "uploading" || file.status === "processing",
  );
}

export const Thread: FC<{ isHistoryLoading?: boolean }> = ({
  isHistoryLoading = false,
}) => {
  return (
    <ThreadPrimitive.Root
      className="aui-root aui-thread-root flex h-full flex-col bg-transparent"
      style={{
        ["--thread-max-width" as string]: THREAD_MAX_WIDTH,
      }}
    >
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        className="aui-thread-viewport relative flex flex-1 scrollbar-thin flex-col overflow-x-hidden overflow-y-scroll scroll-smooth px-3 pt-4 sm:px-4"
      >
        {isHistoryLoading ? (
          <ThreadHistorySkeleton />
        ) : (
          <>
            <AuiIf condition={(s) => s.thread.isEmpty}>
              <ThreadWelcome />
            </AuiIf>

            <ThreadPrimitive.Messages
              components={{
                UserMessage,
                AssistantMessage,
              }}
            />
          </>
        )}

        <ThreadPrimitive.ViewportFooter className="aui-thread-viewport-footer sticky bottom-0 mx-auto mt-auto flex w-full max-w-(--thread-max-width) flex-col gap-3 overflow-visible bg-background pt-3 pb-3 md:pb-4">
          <ThreadScrollToBottom />
          <div className="flex flex-col gap-2">
            <ThreadFilesBar />
            <Composer />
            <p
              className={cn(
                "px-2 text-center text-muted-foreground",
                THREAD_TEXT_SIZES.finePrint,
              )}
            >
              AI can make mistakes. Check the sources and use responses with
              discretion.
            </p>
          </div>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
};

const ThreadHistorySkeleton: FC = () => {
  return (
    <div
      role="status"
      aria-label="Loading conversation"
      className="mx-auto flex w-full max-w-(--thread-max-width) flex-1 flex-col gap-8 py-8"
    >
      <div className="flex justify-end">
        <Skeleton className="h-10 w-3/5 max-w-md rounded-lg" />
      </div>
      <div className="flex gap-3">
        <Skeleton className="size-7 shrink-0 rounded-full" />
        <div className="flex-1 space-y-2.5">
          <Skeleton className="h-3.5 w-1/3 rounded-sm" />
          <Skeleton className="h-3.5 w-full rounded-sm" />
          <Skeleton className="h-3.5 w-5/6 rounded-sm" />
          <Skeleton className="h-3.5 w-2/3 rounded-sm" />
        </div>
      </div>
      <div className="flex justify-end">
        <Skeleton className="h-10 w-2/5 max-w-sm rounded-lg" />
      </div>
      <div className="flex gap-3">
        <Skeleton className="size-7 shrink-0 rounded-full" />
        <div className="flex-1 space-y-2.5">
          <Skeleton className="h-3.5 w-full rounded-sm" />
          <Skeleton className="h-3.5 w-3/4 rounded-sm" />
        </div>
      </div>
    </div>
  );
};

const ThreadScrollToBottom: FC = () => {
  return (
    <ThreadPrimitive.ScrollToBottom asChild>
      <TooltipIconButton
        tooltip="Scroll to bottom"
        variant="outline"
        className="aui-thread-scroll-to-bottom absolute -top-11 left-1/2 z-10 size-8 -translate-x-1/2 animate-fade-in rounded-full border-neutral-stroke1 bg-card p-2 text-foreground disabled:invisible"
      >
        <ArrowDownIcon />
      </TooltipIconButton>
    </ThreadPrimitive.ScrollToBottom>
  );
};

const ThreadWelcome: FC = () => {
  const { selectedAgent, agents, selectAgent, isLoading } = useAgents();
  const copy = getAgentCopy(selectedAgent);
  const activeAgent = agents.find((a) => a.name === selectedAgent) ?? null;

  return (
    <div className="aui-thread-welcome-root mx-auto my-auto flex w-full max-w-(--thread-max-width) grow flex-col">
      <div className="flex w-full grow flex-col items-center justify-center py-8 sm:py-12">
        <div className="flex w-full animate-fade-in flex-col items-center text-center">
          <div className="mb-4 flex size-12 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <SparklesIcon className="size-6" strokeWidth={1.5} />
          </div>
          <h1
            className={cn(
              "max-w-xl text-balance text-foreground",
              THREAD_TEXT_SIZES.title,
            )}
          >
            {selectedAgent ? copy.title : "Choose an agent to get started"}
          </h1>
          <p
            className={cn(
              "mt-1 max-w-md text-balance text-muted-foreground",
              THREAD_TEXT_SIZES.body,
            )}
          >
            {selectedAgent
              ? copy.subtitle
              : "Each agent is specialized with different tools and expertise"}
          </p>
          {activeAgent ? (
            <p className="mt-2 text-caption text-muted-foreground">
              Chatting with {activeAgent.displayName ?? activeAgent.name}
            </p>
          ) : null}
        </div>

        {isLoading ? (
          <div className="mt-8 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-24 rounded-lg" />
            ))}
          </div>
        ) : agents.length > 0 ? (
          <div className="mt-8 w-full">
            <h2 className="mb-2 px-0.5 text-body font-semibold text-foreground">
              Agents
            </h2>
            <div className="grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {agents.map((agent) => (
                <AgentShowcaseCard
                  key={agent.name}
                  agent={agent}
                  isSelected={agent.name === selectedAgent}
                  onClick={() => selectAgent(agent.name)}
                />
              ))}
            </div>
          </div>
        ) : null}

        {selectedAgent && (
          <AgentStarterPrompts
            key={selectedAgent}
            agentName={selectedAgent}
            className="mt-6 w-full"
          />
        )}
      </div>

      <ThreadSuggestions />
    </div>
  );
};

const ThreadSuggestions: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestions grid w-full gap-2 pb-4 md:grid-cols-2">
      <ThreadPrimitive.Suggestions
        components={{
          Suggestion: ThreadSuggestionItem,
        }}
      />
    </div>
  );
};

const ThreadSuggestionItem: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestion-display animate-fade-in nth-[n+3]:hidden md:nth-[n+3]:block">
      <SuggestionPrimitive.Trigger send asChild>
        <Button
          variant="ghost"
          className={cn(
            "aui-thread-welcome-suggestion h-auto w-full flex-wrap items-start justify-start gap-1 rounded-lg border border-neutral-stroke1 bg-card px-4 py-3 text-left transition-colors duration-100 ease-fluent hover:bg-subtle-hover md:flex-col",
            THREAD_TEXT_SIZES.body,
          )}
        >
          <span className="aui-thread-welcome-suggestion-text-1 font-medium">
            <SuggestionPrimitive.Title />
          </span>
          <span className="aui-thread-welcome-suggestion-text-2 text-muted-foreground">
            <SuggestionPrimitive.Description />
          </span>
        </Button>
      </SuggestionPrimitive.Trigger>
    </div>
  );
};

const AgentShowcaseCard: FC<{
  agent: AgentSummary;
  isSelected: boolean;
  onClick: () => void;
}> = ({ agent, isSelected, onClick }) => {
  const toolCount = agent.tools?.length ?? 0;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={isSelected}
      className={cn(
        "group relative flex min-w-0 flex-col gap-2 rounded-lg border p-3 text-left focus-ring transition-colors duration-100 ease-fluent",
        isSelected
          ? "border-primary bg-brand-subtle"
          : "border-neutral-stroke1 bg-card hover:bg-subtle-hover",
      )}
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <AgentAvatar agent={agent} />
        <span
          className={cn(
            "min-w-0 flex-1 truncate font-semibold text-foreground",
            THREAD_TEXT_SIZES.body,
          )}
        >
          {agent.displayName ?? agent.name}
        </span>
        {isSelected ? (
          <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
            <CheckIcon className="size-3" strokeWidth={2} />
          </span>
        ) : null}
      </div>
      {agent.description && (
        <p
          className={cn(
            "line-clamp-2 leading-snug text-muted-foreground",
            THREAD_TEXT_SIZES.caption,
          )}
        >
          {agent.description}
        </p>
      )}
      {toolCount > 0 && (
        <span
          className={cn(
            "mt-auto inline-flex items-center gap-1 text-muted-foreground",
            THREAD_TEXT_SIZES.finePrint,
          )}
        >
          <WrenchIcon className="size-3" strokeWidth={1.5} />
          <span className="metric">
            {toolCount} tool{toolCount !== 1 ? "s" : ""}
          </span>
        </span>
      )}
    </button>
  );
};

const AgentStarterPrompts: FC<{ agentName: string; className?: string }> = ({
  agentName,
  className,
}) => {
  const aui = useAui();
  const prompts = AGENT_PROMPTS[agentName] ?? AGENT_PROMPTS.default;

  return (
    <div className={className}>
      <h2 className="mb-2 px-0.5 text-body font-semibold text-foreground">
        Try asking
      </h2>
      <div className="grid gap-2 sm:grid-cols-3">
        {prompts.map(({ title, prompt }) => (
          <button
            key={title}
            type="button"
            onClick={() => aui.composer().setText(prompt)}
            title={prompt}
            className={cn(
              "group flex min-w-0 flex-col gap-1 rounded-lg border border-neutral-stroke1 bg-card px-3 py-2.5 text-left focus-ring transition-colors duration-100 ease-fluent",
              "hover:bg-subtle-hover active:bg-subtle-pressed",
            )}
          >
            <span
              className={cn(
                "flex items-center gap-1.5 font-medium text-foreground",
                THREAD_TEXT_SIZES.body,
              )}
            >
              <span className="min-w-0 flex-1 truncate">{title}</span>
              <ArrowUpRightIcon
                className="size-4 shrink-0 text-muted-foreground transition-colors duration-100 group-hover:text-primary"
                strokeWidth={1.5}
              />
            </span>
            <span
              className={cn(
                "line-clamp-2 text-muted-foreground",
                THREAD_TEXT_SIZES.caption,
              )}
            >
              {prompt}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
};

function formatMimeLabel(mime: string): string {
  const [group, sub] = mime.split("/");
  if (!sub) return mime.toUpperCase();
  if (sub === "jpeg") return "JPEG";
  if (group === "application") return sub.toUpperCase();
  return sub.toUpperCase();
}

function formatAttachmentHint(maxSizeMb: number, types: string[]): string {
  const labels = Array.from(new Set(types.map(formatMimeLabel)));
  const head = labels.slice(0, 4).join(", ");
  const rest = labels.length > 4 ? ` +${labels.length - 4} more` : "";
  return `Attach up to ${maxSizeMb} MB · ${head}${rest}`;
}

const Composer: FC = () => {
  const { selectedAgent } = useAgents();
  const multimodal = useMultimodal();
  const fileSearch = useFileSearchCapabilities();
  const { activeThreadId } = useChatThreads();
  const [hasPendingUploads, setHasPendingUploads] = useState(false);
  const copy = getAgentCopy(selectedAgent);

  useEffect(() => {
    if (!activeThreadId) {
      setHasPendingUploads(false);
      return;
    }

    const sync = () => {
      setHasPendingUploads(hasPendingThreadUploads(activeThreadId));
    };
    sync();
    return subscribeThreadFiles(activeThreadId, sync);
  }, [activeThreadId]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    if (!activeThreadId || !hasPendingUploads) return;
    event.preventDefault();
    event.stopPropagation();
  };

  const showAttachmentHint =
    multimodal.enabled && multimodal.allowedMimeTypes.length > 0;
  const showFileSearchHint =
    fileSearch.enabled && fileSearch.allowedMimeTypes.length > 0;

  return (
    <ComposerPrimitive.Root
      className="aui-composer-root relative flex w-full flex-col"
      onSubmit={handleSubmit}
    >
      <div
        className={cn(
          "aui-composer-attachment-dropzone relative flex w-full flex-col overflow-hidden rounded-lg border border-neutral-stroke1 bg-card px-1.5 pt-1.5 transition-colors duration-100 ease-fluent focus-within:border-primary hover:border-neutral-stroke2",
          // Fluent input focus: 2px brand underline along the bottom edge.
          "after:pointer-events-none after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:origin-center after:scale-x-0 after:bg-primary after:transition-transform after:duration-200 after:ease-fluent-decelerate focus-within:after:scale-x-100",
        )}
      >
        {multimodal.enabled ? <ComposerAttachments /> : null}
        <ComposerPrimitive.Input
          placeholder={copy.placeholder}
          className={cn(
            "aui-composer-input mb-1 max-h-48 min-h-12 w-full resize-none bg-transparent px-3 py-2.5 outline-hidden placeholder:text-muted-foreground focus-visible:ring-0",
            THREAD_TEXT_SIZES.message,
          )}
          rows={1}
          autoFocus
          aria-label="Message input"
        />
        <ComposerAction hasPendingUploads={hasPendingUploads} />
      </div>
      {showAttachmentHint || showFileSearchHint || hasPendingUploads ? (
        <div
          className={cn(
            "mt-1.5 flex flex-col gap-0.5 px-2 text-muted-foreground",
            THREAD_TEXT_SIZES.finePrint,
          )}
        >
          {showAttachmentHint ? (
            <p className="aui-composer-attachment-hint">
              {formatAttachmentHint(
                multimodal.maxSizeMb,
                multimodal.allowedMimeTypes,
              )}
            </p>
          ) : null}
          {showFileSearchHint ? (
            <p className="hidden sm:block">
              Thread file search supports PDF, DOCX, PPT, TXT, and MD only. Up
              to <span className="metric">{fileSearch.maxFilesPerThread}</span>{" "}
              files per thread, max{" "}
              <span className="metric">{fileSearch.maxSizeMb}</span> MB per
              file.
            </p>
          ) : null}
          {hasPendingUploads ? (
            <p className="text-warning">
              Document is preparing. You can keep typing, but sending is
              disabled until it is ready.
            </p>
          ) : null}
        </div>
      ) : null}
    </ComposerPrimitive.Root>
  );
};

function fileStatusLabel(status: ThreadFileItem["status"]): string {
  switch (status) {
    case "uploading":
      return "Uploading";
    case "processing":
      return "Preparing";
    case "failed":
      return "Failed";
    default:
      return "Ready";
  }
}

const ThreadFilesBar: FC = () => {
  const { activeThreadId } = useChatThreads();
  const fileSearch = useFileSearchCapabilities();
  const [files, setFiles] = useState<ThreadFileItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    if (!activeThreadId || !fileSearch.enabled) {
      setFiles([]);
      return;
    }

    let cancelled = false;
    const load = async () => {
      if (!cancelled) setFiles(getThreadFileItems(activeThreadId));
      setLoading(true);
      try {
        const next = await listThreadFiles(activeThreadId);
        if (!cancelled) setFiles(next);
      } catch {
        if (!cancelled) setFiles([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void load();
    const unsubscribe = subscribeThreadFiles(activeThreadId, () => {
      void load();
    });
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [activeThreadId, fileSearch.enabled]);

  if (!fileSearch.enabled) return null;
  if (!loading && files.length === 0) return null;

  const pendingCount = files.filter(
    (file) => file.status === "uploading" || file.status === "processing",
  ).length;

  return (
    <div className="animate-fade-in rounded-lg border border-neutral-stroke1 bg-card px-3 py-2">
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <span className="flex size-6 shrink-0 items-center justify-center rounded-sm bg-brand-subtle text-brand-subtle-foreground">
            <FileSearchIcon className="size-4" strokeWidth={1.5} />
          </span>
          <div className="min-w-0">
            <p className="text-caption font-semibold text-foreground">
              Thread files
              <span className="ml-1.5 metric font-normal text-muted-foreground">
                {files.length}
                {pendingCount > 0 ? ` · ${pendingCount} preparing` : " · ready"}
              </span>
            </p>
            {!collapsed ? (
              <p className="truncate text-caption text-muted-foreground">
                These files are searchable only in this thread.
              </p>
            ) : null}
          </div>
        </div>
        {collapsed ? (
          <TooltipIconButton
            tooltip="Expand thread files"
            variant="ghost"
            size="icon"
            className="size-7 rounded-sm text-muted-foreground hover:text-foreground"
            onClick={() => setCollapsed(false)}
          >
            <ChevronDownIcon className="size-4" strokeWidth={1.5} />
          </TooltipIconButton>
        ) : (
          <TooltipIconButton
            tooltip="Minimize thread files"
            variant="ghost"
            size="icon"
            className="size-7 rounded-sm text-muted-foreground hover:text-foreground"
            onClick={() => setCollapsed(true)}
          >
            <ChevronUpIcon className="size-4" strokeWidth={1.5} />
          </TooltipIconButton>
        )}
      </div>
      {!collapsed ? (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {loading && files.length === 0 ? (
            <span className="h-6 w-32 skeleton-shimmer rounded-sm" />
          ) : null}
          {files.map((file) => {
            const pending =
              file.status === "uploading" || file.status === "processing";
            const failed = file.status === "failed";
            return (
              <div
                key={file.localId}
                title={file.filename}
                className={cn(
                  "flex max-w-full items-center gap-1.5 rounded-sm border py-0.5 pr-2 pl-1.5 text-caption",
                  failed
                    ? "border-status-danger-border bg-status-danger-bg text-status-danger-fg"
                    : "border-neutral-stroke1 bg-neutral-bg2 text-foreground",
                )}
              >
                {pending ? (
                  <LoaderIcon className="size-3.5 shrink-0 animate-spin text-muted-foreground" />
                ) : failed ? (
                  <AlertCircleIcon className="size-3.5 shrink-0" />
                ) : (
                  <FileTextIcon className="size-3.5 shrink-0 text-primary" />
                )}
                <span className="max-w-48 min-w-0 truncate">
                  {file.filename}
                </span>
                <span
                  className={cn(
                    "shrink-0",
                    failed
                      ? "text-status-danger-fg"
                      : pending
                        ? "shimmer text-muted-foreground"
                        : "text-success",
                  )}
                >
                  {fileStatusLabel(file.status)}
                </span>
              </div>
            );
          })}
        </div>
      ) : null}
    </div>
  );
};

const ComposerAction: FC<{
  hasPendingUploads: boolean;
}> = ({ hasPendingUploads }) => {
  const multimodal = useMultimodal();
  return (
    <div className="aui-composer-action-wrapper relative mx-1 mb-1.5 flex items-center justify-between gap-2">
      <div className="flex min-w-0 items-center gap-2">
        {multimodal.enabled ? <ComposerAddAttachment /> : null}
        {hasPendingUploads ? (
          <span className="inline-flex items-center gap-1.5 text-caption text-muted-foreground">
            <LoaderIcon className="size-3 animate-spin" />
            Uploading document...
          </span>
        ) : null}
      </div>
      <div className="flex shrink-0 items-center">
        <AuiIf condition={(s) => !s.thread.isRunning}>
          <ComposerPrimitive.Send asChild>
            <TooltipIconButton
              tooltip="Send message"
              side="top"
              type="submit"
              variant="default"
              size="icon"
              className="aui-composer-send size-8 rounded-md p-1 disabled:bg-neutral-bg4 disabled:text-muted-foreground disabled:opacity-100"
              aria-label="Send message"
              disabled={hasPendingUploads}
            >
              <ArrowUpIcon
                className="aui-composer-send-icon size-4"
                strokeWidth={1.5}
              />
            </TooltipIconButton>
          </ComposerPrimitive.Send>
        </AuiIf>
        <AuiIf condition={(s) => s.thread.isRunning}>
          <ComposerPrimitive.Cancel asChild>
            <Button
              type="button"
              variant="outline"
              size="icon"
              className="aui-composer-cancel size-8 animate-fade-in rounded-md"
              aria-label="Stop generating"
              title="Stop generating"
            >
              <SquareIcon className="aui-composer-cancel-icon size-3 fill-current text-primary" />
            </Button>
          </ComposerPrimitive.Cancel>
        </AuiIf>
      </div>
    </div>
  );
};

const MessageError: FC = () => {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root
        className={cn(
          "aui-message-error-root mt-2 flex items-start gap-2 rounded-md border border-status-danger-border bg-status-danger-bg px-3 py-2 text-status-danger-fg",
          THREAD_TEXT_SIZES.body,
        )}
      >
        <AlertCircleIcon className="mt-0.5 size-4 shrink-0" strokeWidth={1.5} />
        <ErrorPrimitive.Message className="aui-message-error-message line-clamp-2" />
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
};

const LoadingDots: FC = () => (
  <span
    className="inline-flex items-end gap-1"
    aria-label="Loading"
    role="status"
  >
    <span className="chat-loading-dot" style={{ animationDelay: "0ms" }} />
    <span className="chat-loading-dot" style={{ animationDelay: "160ms" }} />
    <span className="chat-loading-dot" style={{ animationDelay: "320ms" }} />
  </span>
);

const AssistantRunningIndicator: FC = () => {
  const message = useAuiState((s) => s.message);
  const { agents, selectedAgent } = useAgents();

  if (message.role !== "assistant") return null;
  if (message.status?.type !== "running") return null;

  const parts = message.content ?? [];
  const hasStreamedText = parts.some(
    (p) => p.type === "text" && typeof p.text === "string" && p.text.length > 0,
  );
  if (hasStreamedText) return null;

  const runningTool = [...parts]
    .reverse()
    .find((p) => p.type === "tool-call" && p.result === undefined) as
    { type: "tool-call"; toolName: string } | undefined;

  const agentMeta = agents.find((a) => a.name === selectedAgent);
  const agentLabel =
    agentMeta?.displayName ?? agentMeta?.name ?? selectedAgent ?? "Assistant";

  const statusText = runningTool
    ? `${agentLabel} is running ${runningTool.toolName}`
    : `${agentLabel} is thinking`;

  return (
    <div
      className={cn(
        "flex items-center gap-2 py-1.5 text-muted-foreground",
        THREAD_TEXT_SIZES.caption,
      )}
      data-slot="assistant-running-indicator"
    >
      <LoadingDots />
      <span className="shimmer">{statusText}…</span>
    </div>
  );
};

const AssistantMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      className="aui-assistant-message-root group/assistant relative mx-auto grid w-full max-w-(--thread-max-width) animate-fade-in auto-rows-auto grid-cols-[auto_minmax(0,1fr)] gap-x-3 py-3"
      data-role="assistant"
    >
      <div
        aria-hidden
        className="aui-assistant-avatar mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground"
      >
        <SparklesIcon className="size-4" strokeWidth={1.5} />
      </div>
      <div className="min-w-0">
        <div
          className={cn(
            "aui-assistant-message-content pt-1 leading-6 wrap-break-word text-foreground",
            THREAD_TEXT_SIZES.message,
          )}
        >
          <MessagePrimitive.Parts
            components={{
              Text: MarkdownText,
              Reasoning,
              ReasoningGroup,
              tools: { Fallback: ToolFallback },
            }}
          />
          <AssistantRunningIndicator />
          <MessageError />
        </div>

        <div className="aui-assistant-message-footer mt-1.5 -ml-1 flex items-center opacity-70 transition-opacity duration-100 group-hover/assistant:opacity-100 focus-within:opacity-100">
          <BranchPicker />
          <AssistantActionBar />
        </div>
      </div>
    </MessagePrimitive.Root>
  );
};

const AssistantActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="never"
      autohideFloat="never"
      className="aui-assistant-action-bar-root col-start-3 row-start-2 flex gap-1 text-muted-foreground data-data-floating:absolute data-data-floating:rounded-md data-data-floating:border data-data-floating:border-border-strong data-data-floating:bg-popover data-data-floating:p-1"
    >
      <ActionBarPrimitive.Copy asChild>
        <TooltipIconButton
          tooltip="Copy"
          className="size-7 rounded-sm p-1.5 hover:text-foreground"
        >
          <AuiIf condition={(s) => s.message.isCopied}>
            <CheckIcon className="text-success" />
          </AuiIf>
          <AuiIf condition={(s) => !s.message.isCopied}>
            <CopyIcon />
          </AuiIf>
        </TooltipIconButton>
      </ActionBarPrimitive.Copy>
    </ActionBarPrimitive.Root>
  );
};

const UserMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      className="aui-user-message-root mx-auto grid w-full max-w-(--thread-max-width) animate-fade-in auto-rows-auto grid-cols-[minmax(48px,1fr)_auto] content-start gap-y-2 py-3 sm:grid-cols-[minmax(72px,1fr)_auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />
      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0">
        <div
          className={cn(
            "aui-user-message-content rounded-lg bg-brand-subtle px-3.5 py-2 wrap-break-word whitespace-pre-wrap text-foreground",
            THREAD_TEXT_SIZES.message,
          )}
        >
          <MessagePrimitive.Parts />
        </div>
      </div>

      <BranchPicker className="aui-user-branch-picker col-span-full col-start-1 row-start-3 -mr-1 justify-end" />
    </MessagePrimitive.Root>
  );
};

const BranchPicker: FC<BranchPickerPrimitive.Root.Props> = ({
  className,
  ...rest
}) => {
  return (
    <BranchPickerPrimitive.Root
      hideWhenSingleBranch
      className={cn(
        "aui-branch-picker-root mr-1 inline-flex items-center text-muted-foreground",
        THREAD_TEXT_SIZES.caption,
        className,
      )}
      {...rest}
    >
      <BranchPickerPrimitive.Previous asChild>
        <TooltipIconButton tooltip="Previous" className="size-7 p-1.5">
          <ChevronLeftIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Previous>
      <span className="aui-branch-picker-state metric font-medium">
        <BranchPickerPrimitive.Number /> / <BranchPickerPrimitive.Count />
      </span>
      <BranchPickerPrimitive.Next asChild>
        <TooltipIconButton tooltip="Next" className="size-7 p-1.5">
          <ChevronRightIcon />
        </TooltipIconButton>
      </BranchPickerPrimitive.Next>
    </BranchPickerPrimitive.Root>
  );
};
