"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useRouter } from "next/navigation";

import { Loader2, Wrench } from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { HelpText } from "@/components/ui/help-text";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { MultiSelect } from "@/components/ui/multi-select";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { TextArea } from "@/components/ui/textarea";
import { ValidationMessage } from "@/components/ui/validation-message";
import {
  type AgentDefinition,
  type AgentInput,
  type AvailableTool,
  createAgent,
  fetchAvailableTools,
  updateAgent,
} from "@/lib/agents/types";
import { toast } from "@/lib/hooks/use-toast";
import { cn } from "@/lib/utils";

const NAME_RE = /^[a-z0-9][a-z0-9-]*$/;
const DEFAULT_PROVIDER = "__default__";
const PROVIDERS = [
  { value: "azure-openai", label: "Azure OpenAI" },
  { value: "azure-foundry", label: "Azure AI Foundry" },
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
  { value: "bedrock", label: "Amazon Bedrock" },
] as const;

type Field = "name" | "displayName" | "instructions";

type AgentFormProps = {
  /** When provided, the form is in edit mode and `name` is read-only. */
  initial?: AgentDefinition;
};

type Snapshot = {
  name: string;
  displayName: string;
  description: string;
  instructions: string;
  tools: string[];
  provider: string;
  model: string;
};

function snapshotOf(initial?: AgentDefinition): Snapshot {
  return {
    name: initial?.name ?? "",
    displayName: initial?.displayName ?? "",
    description: initial?.description ?? "",
    instructions: initial?.instructions ?? "",
    tools: initial?.tools ?? [],
    provider: initial?.provider ?? "",
    model: initial?.model ?? "",
  };
}

function sameSnapshot(a: Snapshot, b: Snapshot) {
  return (
    a.name === b.name &&
    a.displayName === b.displayName &&
    a.description === b.description &&
    a.instructions === b.instructions &&
    a.provider === b.provider &&
    a.model === b.model &&
    a.tools.length === b.tools.length &&
    a.tools.every((t, i) => t === b.tools[i])
  );
}

function FormSection({
  id,
  title,
  description,
  children,
}: {
  id: string;
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <Card role="region" aria-labelledby={`${id}-title`}>
      <div className="px-5 pt-5 pb-4 hairline-b sm:px-6">
        <h2 id={`${id}-title`} className="text-subtitle text-neutral-fg1">
          {title}
        </h2>
        <p className="mt-0.5 text-body text-neutral-fg3">{description}</p>
      </div>
      <div className="space-y-5 px-5 py-5 sm:px-6">{children}</div>
    </Card>
  );
}

function FieldLabel({
  htmlFor,
  required,
  optional,
  children,
}: {
  htmlFor?: string;
  required?: boolean;
  optional?: boolean;
  children: React.ReactNode;
}) {
  return (
    <Label htmlFor={htmlFor} className="inline-flex items-baseline gap-1">
      {children}
      {required ? (
        <span aria-hidden className="text-status-danger-fg">
          *
        </span>
      ) : null}
      {optional ? (
        <span className="font-normal text-neutral-fg3">(optional)</span>
      ) : null}
    </Label>
  );
}

function Hint({ id, children }: { id?: string; children: React.ReactNode }) {
  return <HelpText id={id}>{children}</HelpText>;
}

export function AgentForm({ initial }: AgentFormProps) {
  const router = useRouter();
  const isEdit = Boolean(initial);
  const baseline = useMemo(() => snapshotOf(initial), [initial]);

  const [name, setName] = useState(baseline.name);
  const [displayName, setDisplayName] = useState(baseline.displayName);
  const [description, setDescription] = useState(baseline.description);
  const [instructions, setInstructions] = useState(baseline.instructions);
  const [tools, setTools] = useState<string[]>(baseline.tools);
  const [provider, setProvider] = useState(baseline.provider);
  const [model, setModel] = useState(baseline.model);

  const [availableTools, setAvailableTools] = useState<AvailableTool[]>([]);
  const [toolsLoading, setToolsLoading] = useState(true);
  const [toolsError, setToolsError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState<Record<Field, boolean>>({
    name: false,
    displayName: false,
    instructions: false,
  });
  const [attempted, setAttempted] = useState(false);
  const [pendingHref, setPendingHref] = useState<string | null>(null);
  const savedRef = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);

  const loadTools = useCallback(() => {
    setToolsLoading(true);
    setToolsError(null);
    fetchAvailableTools()
      .then(setAvailableTools)
      .catch((e) =>
        setToolsError(e instanceof Error ? e.message : "Failed to load tools"),
      )
      .finally(() => setToolsLoading(false));
  }, []);

  useEffect(() => {
    loadTools();
  }, [loadTools]);

  const current: Snapshot = {
    name,
    displayName,
    description,
    instructions,
    tools,
    provider,
    model,
  };
  const dirty = !sameSnapshot(current, baseline);

  const fieldErrors: Partial<Record<Field, string>> = {};
  if (!isEdit && !NAME_RE.test(name)) {
    fieldErrors.name = name
      ? "Name must be lowercase alphanumeric with hyphens (e.g. my-agent)."
      : "Name is required.";
  }
  if (!displayName.trim())
    fieldErrors.displayName = "Display name is required.";
  if (!instructions.trim())
    fieldErrors.instructions = "Instructions are required.";

  const showError = (field: Field) =>
    (touched[field] || attempted) && fieldErrors[field]
      ? fieldErrors[field]
      : undefined;

  const touch = (field: Field) =>
    setTouched((prev) => (prev[field] ? prev : { ...prev, [field]: true }));

  useEffect(() => {
    if (!dirty) return;
    function onBeforeUnload(event: BeforeUnloadEvent) {
      if (savedRef.current) return;
      event.preventDefault();
      event.returnValue = "";
    }
    function onClickCapture(event: MouseEvent) {
      if (savedRef.current || event.defaultPrevented) return;
      if (event.button !== 0 || event.metaKey || event.ctrlKey) return;
      if (event.shiftKey || event.altKey) return;
      const anchor = (event.target as Element | null)?.closest?.("a[href]");
      if (!(anchor instanceof HTMLAnchorElement)) return;
      if (anchor.target && anchor.target !== "_self") return;
      const url = new URL(anchor.href, window.location.href);
      if (url.origin !== window.location.origin) return;
      if (url.pathname === window.location.pathname) return;
      event.preventDefault();
      event.stopPropagation();
      setPendingHref(`${url.pathname}${url.search}${url.hash}`);
    }
    window.addEventListener("beforeunload", onBeforeUnload);
    document.addEventListener("click", onClickCapture, true);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      document.removeEventListener("click", onClickCapture, true);
    };
  }, [dirty]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setAttempted(true);

    const firstInvalid = (
      ["name", "displayName", "instructions"] as const
    ).find((f) => fieldErrors[f]);
    if (firstInvalid) {
      document.getElementById(firstInvalid)?.focus();
      return;
    }

    const payload: AgentInput = {
      displayName: displayName.trim(),
      description: description.trim(),
      instructions,
      tools,
      provider: provider || null,
      model: model.trim() || null,
    };

    setSubmitting(true);
    try {
      if (isEdit && initial) {
        await updateAgent(initial.name, payload);
        toast({ title: "Agent updated", description: initial.name });
      } else {
        await createAgent({ ...payload, name: name.trim() });
        toast({ title: "Agent created", description: name.trim() });
      }
      savedRef.current = true;
      router.push("/agents");
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleCancel() {
    if (dirty) setPendingHref("/agents");
    else router.push("/agents");
  }

  function discardAndLeave() {
    const href = pendingHref ?? "/agents";
    savedRef.current = true;
    setPendingHref(null);
    router.push(href);
  }

  const lineCount = instructions ? instructions.split("\n").length : 0;
  const toolDescriptions = new Map(
    availableTools.map((t) => [t.name, t.description]),
  );

  return (
    <form
      ref={formRef}
      onSubmit={handleSubmit}
      onKeyDown={(e) => {
        if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
          e.preventDefault();
          formRef.current?.requestSubmit();
        }
      }}
      noValidate
      className="mt-4"
    >
      <div className="space-y-4">
        <FormSection
          id="basics"
          title="Basics"
          description="How the agent is identified and presented in the chat agent picker."
        >
          <div>
            <FieldLabel htmlFor="name" required={!isEdit}>
              Name
            </FieldLabel>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onBlur={() => touch("name")}
              placeholder="code-assistant"
              disabled={isEdit}
              required={!isEdit}
              autoComplete="off"
              spellCheck={false}
              aria-invalid={Boolean(showError("name"))}
              aria-describedby="name-hint"
              className="mt-1 font-mono"
            />
            {showError("name") ? (
              <ValidationMessage message={showError("name")!} />
            ) : (
              <Hint id="name-hint">
                Lowercase, hyphenated, unique identifier. Cannot be changed
                after creation.
              </Hint>
            )}
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div className="min-w-0">
              <FieldLabel htmlFor="displayName" required>
                Display name
              </FieldLabel>
              <Input
                id="displayName"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                onBlur={() => touch("displayName")}
                placeholder="Code Assistant"
                required
                aria-invalid={Boolean(showError("displayName"))}
                className="mt-1"
              />
              {showError("displayName") ? (
                <ValidationMessage message={showError("displayName")!} />
              ) : (
                <Hint>Shown in the agent picker and chat header.</Hint>
              )}
            </div>
            <div className="min-w-0">
              <FieldLabel htmlFor="description" optional>
                Description
              </FieldLabel>
              <Input
                id="description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Coding helper that emits runnable code samples."
                className="mt-1"
              />
              <Hint>One line summary shown on agent cards.</Hint>
            </div>
          </div>
        </FormSection>

        <FormSection
          id="model"
          title="Model"
          description="Optionally pin a provider and model deployment. Leave on default to use the platform configuration."
        >
          <div className="grid gap-5 md:grid-cols-2">
            <div className="min-w-0">
              <FieldLabel htmlFor="provider">Provider</FieldLabel>
              <Select
                value={provider || DEFAULT_PROVIDER}
                onValueChange={(v) =>
                  setProvider(v === DEFAULT_PROVIDER ? "" : v)
                }
              >
                <SelectTrigger id="provider" className="mt-1">
                  <SelectValue placeholder="Platform default" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={DEFAULT_PROVIDER}>
                    Platform default
                  </SelectItem>
                  {PROVIDERS.map((p) => (
                    <SelectItem key={p.value} value={p.value}>
                      {p.label}
                    </SelectItem>
                  ))}
                  {provider && !PROVIDERS.some((p) => p.value === provider) ? (
                    <SelectItem value={provider}>{provider}</SelectItem>
                  ) : null}
                </SelectContent>
              </Select>
              <Hint>Falls back to the backend default provider.</Hint>
            </div>
            <div className="min-w-0">
              <FieldLabel htmlFor="model">Model deployment</FieldLabel>
              <Input
                id="model"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="gpt-4o-mini"
                autoComplete="off"
                spellCheck={false}
                className="mt-1 font-mono"
              />
              <Hint>Leave blank to use the provider default deployment.</Hint>
            </div>
          </div>
        </FormSection>

        <FormSection
          id="instructions-section"
          title="Instructions"
          description="The system prompt. Describe the role, tone, rules and output format this agent must follow."
        >
          <div>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <FieldLabel htmlFor="instructions" required>
                System prompt
              </FieldLabel>
              <span className="font-mono text-caption text-neutral-fg3 tabular-nums">
                {instructions.length.toLocaleString()} chars, {lineCount} lines
              </span>
            </div>
            <TextArea
              id="instructions"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              onBlur={() => touch("instructions")}
              placeholder="You are a focused coding assistant. Rules: ..."
              className="mt-1 min-h-[280px] resize-y font-mono text-caption leading-relaxed"
              spellCheck={false}
              required
              aria-invalid={Boolean(showError("instructions"))}
            />
            {showError("instructions") ? (
              <ValidationMessage message={showError("instructions")!} />
            ) : (
              <Hint>Markdown is supported. Changes apply to new chats.</Hint>
            )}
          </div>
        </FormSection>

        <FormSection
          id="tools"
          title="Tools"
          description="Functions this agent may call during a conversation. Only grant what it needs."
        >
          <div>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <FieldLabel>Tools</FieldLabel>
              <Badge appearance="tint" color="neutral" className="tabular-nums">
                {tools.length} selected
              </Badge>
            </div>
            {toolsError ? (
              <MessageBar
                intent="warning"
                title="Could not load available tools"
                className="mt-1"
                actions={
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={loadTools}
                  >
                    Retry
                  </Button>
                }
              >
                <span className="break-words">{toolsError}</span>
              </MessageBar>
            ) : null}
            <MultiSelect
              className="mt-1"
              options={availableTools.map((t) => ({
                value: t.name,
                label: t.name,
              }))}
              value={tools}
              onChange={setTools}
              disabled={toolsLoading && availableTools.length === 0}
              placeholder={
                toolsLoading
                  ? "Loading tools..."
                  : "Select tools this agent can use..."
              }
            />
            {tools.length > 0 ? (
              <ul className="mt-3 divide-y divide-neutral-stroke2 overflow-hidden rounded-md border border-neutral-stroke2">
                {tools.map((t) => (
                  <li
                    key={t}
                    className="flex min-w-0 items-start gap-3 px-3 py-2"
                  >
                    <Wrench
                      aria-hidden
                      strokeWidth={1.5}
                      className="mt-0.5 size-4 shrink-0 text-brand-foreground"
                    />
                    <div className="min-w-0">
                      <p className="truncate font-mono text-caption text-neutral-fg1">
                        {t}
                      </p>
                      {toolDescriptions.get(t) ? (
                        <p className="truncate text-caption text-neutral-fg3">
                          {toolDescriptions.get(t)}
                        </p>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Hint>
                No tools selected. The agent will answer from its instructions
                only.
              </Hint>
            )}
          </div>
        </FormSection>

        {error ? (
          <MessageBar intent="error" title="Could not save agent">
            <span className="break-words">{error}</span>
          </MessageBar>
        ) : null}
      </div>

      <div className="sticky bottom-0 z-20 -mx-4 mt-6 border-t border-neutral-stroke2 bg-neutral-bg1 px-4 py-3 sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8">
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" disabled={submitting || (isEdit && !dirty)}>
            {submitting ? <Loader2 className="animate-spin" /> : null}
            {isEdit ? "Save" : "Create"}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={handleCancel}
            disabled={submitting}
          >
            Cancel
          </Button>
          <p
            aria-live="polite"
            className="ml-auto flex items-center gap-2 text-caption text-neutral-fg3"
          >
            <span
              aria-hidden
              className={cn(
                "size-2 rounded-full",
                dirty ? "bg-status-warning-accent" : "bg-neutral-stroke1",
              )}
            />
            {dirty ? "Unsaved changes" : "No changes"}
            <span className="hidden md:inline">
              <kbd className="font-mono">Ctrl/Cmd + Enter</kbd> to save
            </span>
          </p>
        </div>
      </div>

      <AlertDialog
        open={pendingHref !== null}
        onOpenChange={(open) => !open && setPendingHref(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Discard unsaved changes?</AlertDialogTitle>
            <AlertDialogDescription>
              You have edits that have not been saved. Leaving this page will
              discard them.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep editing</AlertDialogCancel>
            <AlertDialogAction
              onClick={discardAndLeave}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              Discard
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </form>
  );
}
