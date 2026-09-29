"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  Bot,
  Check,
  Code2,
  Copy,
  Eraser,
  Loader2,
  MessageSquareText,
  Play,
  RotateCcw,
  SendHorizontal,
  User,
  Wrench,
} from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { TextArea } from "@/components/ui/textarea";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
} from "@/components/ui/toolbar";
import { sendChatMessageResultAction } from "@/lib/actions/playground/playground.actions";
import type { AgentSummary } from "@/lib/chat/agents";
import { cn } from "@/lib/utils";

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: Date;
  tokens?: number;
  latency?: number;
  agent?: string;
}

const presetPrompts = [
  {
    label: "Summarize",
    prompt: "Summarize the following text in 3 bullet points:",
  },
  {
    label: "Code review",
    prompt:
      "Review this code for bugs, performance issues, and best practices:",
  },
  {
    label: "Explain",
    prompt: "Explain this concept in simple terms, suitable for a beginner:",
  },
  {
    label: "Translate",
    prompt: "Translate the following to professional English:",
  },
];

/** Rough client-side token estimate (playground display only). */
function estimateTokens(text: string) {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.ceil(words * 1.3);
}

function MetaItem({ label, value }: { label: string; value: string }) {
  return (
    <span className="inline-flex min-w-0 items-baseline gap-1">
      <span className="shrink-0 text-neutral-fg3">{label}</span>
      <span className="truncate text-neutral-fg1 tabular-nums">{value}</span>
    </span>
  );
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex h-5 items-center rounded-sm border border-neutral-stroke1 bg-neutral-bg2 px-1.5 font-mono text-caption text-neutral-fg2">
      {children}
    </kbd>
  );
}

export default function PlaygroundPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<AgentSummary | null>(null);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsError, setAgentsError] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [systemPrompt, setSystemPrompt] = useState("");
  const [keepContext, setKeepContext] = useState(true);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [totalTokens, setTotalTokens] = useState(0);
  const [totalCost, setTotalCost] = useState(0);
  const [isMac, setIsMac] = useState(true);
  const promptRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setIsMac(/mac|iphone|ipad/i.test(navigator.userAgent));
  }, []);

  // Load the real agents (same source the main Chat uses) so selections map to
  // something the backend can actually run.
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await fetch("/api/v1/agents", { cache: "no-store" });
        if (!res.ok) throw new Error(String(res.status));
        const data = (await res.json()) as AgentSummary[];
        if (!active) return;
        setAgents(data);
        setSelectedAgent(
          data.find((a) => a.name === "default") ?? data[0] ?? null,
        );
      } catch {
        if (active) {
          setAgents([]);
          setAgentsError(true);
        }
      } finally {
        if (active) setAgentsLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const agentLabel = (a: AgentSummary) => a.displayName || a.name;

  const handleSend = useCallback(async () => {
    const prompt = input.trim();
    if (!prompt || isGenerating || !selectedAgent) return;

    const userMsg: Message = {
      id: `msg-${Date.now()}`,
      role: "user",
      content: prompt,
      timestamp: new Date(),
      tokens: estimateTokens(prompt),
    };

    const history = keepContext ? [...messages, userMsg] : [userMsg];
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setError(null);
    setCopied(false);
    setIsGenerating(true);

    const res = await sendChatMessageResultAction({
      agent: selectedAgent.name,
      messages: history.map((m) => ({ role: m.role, content: m.content })),
      systemPrompt,
    });

    if (res.ok) {
      const content = res.data.message.content;
      const latency = res.data.message.latencyMs ?? 0;
      const responseTokens = estimateTokens(content);
      const assistantMsg: Message = {
        id: `msg-${Date.now()}-ai`,
        role: "assistant",
        content,
        timestamp: new Date(),
        tokens: responseTokens,
        latency,
        agent: selectedAgent.name,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setTotalTokens((prev) => prev + (userMsg.tokens ?? 0) + responseTokens);
      setTotalCost(
        (prev) => prev + ((userMsg.tokens ?? 0) + responseTokens) * 0.003,
      );
    } else {
      // Roll back the failed turn so it is not replayed as context, and
      // restore the prompt so the user can retry in one click.
      setMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
      setInput(prompt);
      setError("The assistant could not respond. Please try again.");
    }

    setIsGenerating(false);
  }, [input, isGenerating, messages, selectedAgent, systemPrompt, keepContext]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      handleSend();
    }
  };

  const lastAssistant = [...messages]
    .reverse()
    .find((m) => m.role === "assistant");
  const lastUser = [...messages].reverse().find((m) => m.role === "user");
  const earlierTurns = lastAssistant
    ? messages.slice(0, messages.indexOf(lastAssistant) - 1)
    : [];

  const handleCopy = () => {
    if (!lastAssistant) return;
    navigator.clipboard.writeText(lastAssistant.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleReset = () => {
    setMessages([]);
    setTotalTokens(0);
    setTotalCost(0);
    setError(null);
  };

  const canRun = !!input.trim() && !isGenerating && !!selectedAgent;
  const shortcut = isMac ? "\u2318" : "Ctrl";

  return (
    <PageContainer>
      <PageHeader
        title="Playground"
        description="Test and iterate on prompts against your live agents."
        commandBar={
          <Toolbar aria-label="Playground commands" iconOnlyBelow="sm">
            <ToolbarButton
              appearance="primary"
              icon={
                isGenerating ? (
                  <Loader2 className="animate-spin" strokeWidth={1.5} />
                ) : (
                  <Play strokeWidth={1.5} />
                )
              }
              onClick={handleSend}
              disabled={!canRun}
              aria-keyshortcuts={isMac ? "Meta+Enter" : "Control+Enter"}
              title={`Run (${shortcut}+Enter)`}
            >
              {isGenerating ? "Running" : "Run"}
            </ToolbarButton>
            <span className="hidden px-1 font-mono text-caption text-neutral-fg3 sm:inline">
              {shortcut}+Enter
            </span>
            <ToolbarDivider />
            <ToolbarButton
              icon={<Eraser strokeWidth={1.5} />}
              onClick={handleReset}
              disabled={messages.length === 0 && !error}
            >
              Clear chat
            </ToolbarButton>
            <ToolbarButton
              icon={
                copied ? (
                  <Check strokeWidth={1.5} />
                ) : (
                  <Copy strokeWidth={1.5} />
                )
              }
              onClick={handleCopy}
              disabled={!lastAssistant || isGenerating}
            >
              {copied ? "Copied" : "Copy output"}
            </ToolbarButton>
            <ToolbarDivider />
            <ToolbarButton
              icon={<Code2 strokeWidth={1.5} />}
              disabled
              title="View code is not available yet"
            >
              View code
            </ToolbarButton>
          </Toolbar>
        }
      />

      <div className="mb-8 grid gap-4 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)] lg:gap-6">
        {/* Setup pane */}
        <Card className="h-fit min-w-0">
          <CardHeader>
            <CardTitle>Setup</CardTitle>
            <CardDescription>
              Choose an agent and steer it for this session.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="playground-agent">Agent</Label>
              {agentsLoading ? (
                <div className="h-8 w-full skeleton-shimmer rounded-sm" />
              ) : (
                <Select
                  value={selectedAgent?.name}
                  disabled={agents.length === 0}
                  onValueChange={(name) =>
                    setSelectedAgent(
                      agents.find((a) => a.name === name) ?? null,
                    )
                  }
                >
                  <SelectTrigger id="playground-agent">
                    <SelectValue
                      placeholder={
                        agentsError ? "Agents unavailable" : "No agents"
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {agents.map((a) => (
                      <SelectItem key={a.name} value={a.name}>
                        {agentLabel(a)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
              {selectedAgent?.description ? (
                <p className="line-clamp-2 text-caption text-neutral-fg3">
                  {selectedAgent.description}
                </p>
              ) : null}
              {!agentsLoading && agents.length === 0 ? (
                <p className="text-caption text-destructive">
                  Could not load agents. Check that the backend is running.
                </p>
              ) : null}
              {selectedAgent?.tools && selectedAgent.tools.length > 0 ? (
                <div className="flex flex-wrap gap-1 pt-1">
                  {selectedAgent.tools.slice(0, 6).map((t) => (
                    <Badge
                      key={t.name}
                      appearance="outline"
                      color="neutral"
                      size="sm"
                      className="max-w-full gap-1 font-mono"
                      title={t.description}
                    >
                      <Wrench
                        className="size-3 shrink-0"
                        strokeWidth={1.5}
                        aria-hidden
                      />
                      <span className="truncate">{t.name}</span>
                    </Badge>
                  ))}
                  {selectedAgent.tools.length > 6 ? (
                    <Badge
                      appearance="outline"
                      color="neutral"
                      size="sm"
                      className="font-mono"
                    >
                      +{selectedAgent.tools.length - 6}
                    </Badge>
                  ) : null}
                </div>
              ) : null}
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor="playground-system">System message</Label>
                <span className="font-mono text-caption text-neutral-fg3 tabular-nums">
                  {systemPrompt.length} chars
                </span>
              </div>
              <TextArea
                id="playground-system"
                value={systemPrompt}
                onChange={(e) => setSystemPrompt(e.target.value)}
                onKeyDown={handleKeyDown}
                className="min-h-[140px] resize-y scrollbar-thin font-mono text-caption"
                placeholder="e.g. Always answer in one concise sentence."
              />
              <p className="text-caption text-neutral-fg3">
                Prepended as a system message on every run.
              </p>
            </div>

            <div className="space-y-3 pt-4 hairline-t">
              <h4 className="text-body font-semibold text-neutral-fg1">
                Parameters
              </h4>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-body text-neutral-fg1">
                    Multi-turn context
                  </p>
                  <p className="text-caption text-neutral-fg3">
                    Send previous turns with each run.
                  </p>
                </div>
                <Switch
                  aria-label="Multi-turn context"
                  checked={keepContext}
                  onChange={(e) => setKeepContext(e.target.checked)}
                />
              </div>
              <p className="text-caption text-neutral-fg3">
                Model, temperature and token limits are defined by the selected
                agent.
              </p>
            </div>

            <div className="space-y-2 pt-4 hairline-t">
              <h4 className="text-body font-semibold text-neutral-fg1">
                Session
              </h4>
              <dl className="grid grid-cols-3 gap-2">
                {[
                  { label: "Turns", value: messages.length.toLocaleString() },
                  {
                    label: "Est. tokens",
                    value: totalTokens.toLocaleString(),
                  },
                  { label: "Est. cost", value: `$${totalCost.toFixed(4)}` },
                ].map((s) => (
                  <div
                    key={s.label}
                    className="min-w-0 rounded-sm border border-neutral-stroke2 bg-neutral-bg2 px-2.5 py-2"
                  >
                    <dt className="truncate text-caption text-neutral-fg3">
                      {s.label}
                    </dt>
                    <dd className="truncate font-mono text-body font-semibold text-neutral-fg1 tabular-nums">
                      {s.value}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          </CardContent>
        </Card>

        {/* Chat pane */}
        <div className="flex min-w-0 flex-col gap-4 lg:gap-6">
          <Card className="flex min-h-[480px] min-w-0 flex-col">
            <CardHeader
              className="pb-4 hairline-b"
              action={
                selectedAgent ? (
                  <Badge
                    appearance="tint"
                    color="brand"
                    className="max-w-[12rem] gap-1"
                    title={agentLabel(selectedAgent)}
                  >
                    <Bot
                      className="size-3 shrink-0"
                      strokeWidth={1.5}
                      aria-hidden
                    />
                    <span className="truncate">
                      {agentLabel(selectedAgent)}
                    </span>
                  </Badge>
                ) : null
              }
            >
              <CardTitle>Chat</CardTitle>
              <CardDescription>
                Responses come from the live agent.
              </CardDescription>
            </CardHeader>

            <div
              className="flex flex-1 flex-col p-5"
              aria-live="polite"
              aria-label="Response"
            >
              {isGenerating ? (
                <div className="space-y-2.5" aria-busy="true">
                  <div className="h-3.5 w-11/12 skeleton-shimmer rounded-sm" />
                  <div className="h-3.5 w-full skeleton-shimmer rounded-sm" />
                  <div className="h-3.5 w-4/5 skeleton-shimmer rounded-sm" />
                  <div className="h-3.5 w-2/3 skeleton-shimmer rounded-sm" />
                  <p className="pt-2 font-mono text-caption text-neutral-fg3">
                    Running {selectedAgent ? agentLabel(selectedAgent) : ""}
                    ...
                  </p>
                </div>
              ) : error ? (
                <ErrorState
                  size="sm"
                  title="Run failed"
                  description={error}
                  retry={
                    <Button size="sm" variant="outline" onClick={handleSend}>
                      <RotateCcw className="mr-1.5 size-4" strokeWidth={1.5} />
                      Retry
                    </Button>
                  }
                  className="m-auto"
                />
              ) : lastAssistant ? (
                <div className="space-y-4">
                  {lastUser ? (
                    <div className="flex gap-3">
                      <User
                        className="mt-0.5 size-4 shrink-0 text-neutral-fg3"
                        strokeWidth={1.5}
                        aria-hidden
                      />
                      <p className="min-w-0 text-body break-words whitespace-pre-wrap text-neutral-fg2">
                        {lastUser.content}
                      </p>
                    </div>
                  ) : null}
                  <div className="flex gap-3">
                    <Bot
                      className="mt-0.5 size-4 shrink-0 text-brand-foreground"
                      strokeWidth={1.5}
                      aria-hidden
                    />
                    <div className="min-w-0 animate-fade-in text-body break-words whitespace-pre-wrap text-neutral-fg1">
                      {lastAssistant.content}
                    </div>
                  </div>
                </div>
              ) : (
                <EmptyState
                  icon={MessageSquareText}
                  title="No output yet"
                  description={
                    <>
                      Pick an agent, write a prompt and press{" "}
                      <span className="font-mono">{shortcut}+Enter</span>.
                    </>
                  }
                  className="m-auto"
                />
              )}
            </div>

            {lastAssistant && !isGenerating && !error ? (
              <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-1 px-5 py-2 font-mono text-caption hairline-t">
                <MetaItem
                  label="latency"
                  value={`${lastAssistant.latency ?? 0}ms`}
                />
                <MetaItem
                  label="tokens"
                  value={`~${(lastUser?.tokens ?? 0) + (lastAssistant.tokens ?? 0)}`}
                />
                <MetaItem
                  label="cost"
                  value={`~$${(((lastUser?.tokens ?? 0) + (lastAssistant.tokens ?? 0)) * 0.003).toFixed(4)}`}
                />
                <MetaItem label="agent" value={lastAssistant.agent ?? "n/a"} />
              </div>
            ) : null}

            <div className="space-y-3 bg-neutral-bg2 p-4 hairline-t sm:p-5 dark:bg-neutral-bg1">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-caption text-neutral-fg3">
                  Presets
                </span>
                {presetPrompts.map((p) => (
                  <Button
                    key={p.label}
                    variant="outline"
                    size="xs"
                    onClick={() => {
                      setInput(p.prompt + " ");
                      promptRef.current?.focus();
                    }}
                  >
                    {p.label}
                  </Button>
                ))}
              </div>
              <TextArea
                ref={promptRef}
                aria-label="Prompt"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Type user query here"
                className="min-h-[96px] resize-y scrollbar-thin bg-card text-body"
                disabled={isGenerating}
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="flex items-center gap-1.5 text-caption text-neutral-fg3">
                  <Kbd>{shortcut}</Kbd>
                  <Kbd>Enter</Kbd>
                  <span>to run</span>
                </p>
                <Button
                  variant="primary"
                  onClick={handleSend}
                  disabled={!canRun}
                  className="w-full sm:w-auto"
                >
                  {isGenerating ? (
                    <Loader2
                      className="mr-1.5 size-4 animate-spin"
                      strokeWidth={1.5}
                    />
                  ) : (
                    <SendHorizontal
                      className="mr-1.5 size-4"
                      strokeWidth={1.5}
                    />
                  )}
                  {isGenerating ? "Running" : "Send"}
                </Button>
              </div>
            </div>
          </Card>

          {earlierTurns.length > 0 ? (
            <Card className="min-w-0">
              <CardHeader
                action={
                  <Badge
                    appearance="tint"
                    color="neutral"
                    className="font-mono"
                  >
                    {earlierTurns.length}
                  </Badge>
                }
              >
                <CardTitle>Earlier turns</CardTitle>
                <CardDescription>
                  {keepContext
                    ? "Sent as context with the next run."
                    : "Not sent while multi-turn context is off."}
                </CardDescription>
              </CardHeader>
              <CardContent className="max-h-72 scrollbar-thin space-y-1 overflow-y-auto">
                {earlierTurns.map((m) => (
                  <div
                    key={m.id}
                    className={cn(
                      "flex gap-2.5 rounded-sm px-3 py-2 text-caption",
                      m.role === "user" ? "bg-neutral-bg2" : "bg-brand-subtle",
                    )}
                  >
                    {m.role === "user" ? (
                      <User
                        className="mt-0.5 size-4 shrink-0 text-neutral-fg3"
                        strokeWidth={1.5}
                        aria-hidden
                      />
                    ) : (
                      <Bot
                        className="mt-0.5 size-4 shrink-0 text-brand-foreground"
                        strokeWidth={1.5}
                        aria-hidden
                      />
                    )}
                    <p className="line-clamp-3 min-w-0 break-words whitespace-pre-wrap text-neutral-fg1">
                      {m.content}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>
    </PageContainer>
  );
}
