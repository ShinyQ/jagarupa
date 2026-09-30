"use client";

import { Fragment, type ReactNode, useState } from "react";

import { BookOpen, RotateCcw, Search, Send, Square, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { Textarea } from "@/components/ui/textarea";
import { type AskMessage, usePlaybookAsk } from "@/lib/hooks/use-playbook-ask";
import {
  ASK_QUESTION_MAX,
  type AskCitation,
  type AskNoticeCode,
} from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import { PlaybookCitationChip } from "./playbook-citation-chip";
import { ResponsiveSheet } from "./responsive-sheet";

const CITE_SPLIT = /\{\{cite:(\d{1,3})\}\}/;
/** Shown as their own badge or notice, not in the generic notice list. */
const INLINE_NOTICES = new Set<AskNoticeCode>([
  "direct_mode",
  "answer_uncited",
]);

/** Answer text with `{{cite:N}}` markers replaced by citation chips (FR-073, FR-078). */
function AnswerText({
  text,
  citations,
}: {
  text: string;
  citations: AskCitation[];
}) {
  const parts = text.split(CITE_SPLIT);
  const nodes: ReactNode[] = [];
  parts.forEach((part, index) => {
    if (index % 2 === 0) {
      if (part) nodes.push(<Fragment key={index}>{part}</Fragment>);
      return;
    }
    const marker = Number(part);
    const position = citations.findIndex((c) => c.marker === marker);
    if (position >= 0) {
      nodes.push(
        <PlaybookCitationChip
          key={index}
          n={position + 1}
          citation={citations[position]}
        />,
      );
    }
  });
  return (
    <p className="text-body whitespace-pre-wrap text-neutral-fg1">{nodes}</p>
  );
}

function AnswerBubble({
  message,
  onRetry,
}: {
  message: AskMessage;
  onRetry: (() => void) | null;
}) {
  const t = useTranslations("playbook");
  const te = useTranslations("errors");
  const streaming = message.status === "streaming";
  const notices = message.notices.filter((code) => !INLINE_NOTICES.has(code));
  const uncited =
    message.status === "done" &&
    (message.uncited ?? message.citations.length === 0);
  const unavailable = message.errorCode === "ASK_UNAVAILABLE";

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card px-3 py-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1 text-caption font-semibold text-neutral-fg2">
          <BookOpen
            aria-hidden
            strokeWidth={1.5}
            className="size-4 text-brand-foreground"
          />
          {t("guide")}
        </span>
        {message.mode === "direct" ? (
          <Badge
            appearance="outline"
            color="neutral"
            size="sm"
            title={t("directModeHint")}
          >
            {t("directMode")}
          </Badge>
        ) : null}
      </div>

      {message.text ? (
        <AnswerText text={message.text} citations={message.citations} />
      ) : null}
      {streaming && message.searching ? (
        <p
          className="flex items-center gap-1.5 text-caption text-neutral-fg3"
          role="status"
        >
          <Search aria-hidden strokeWidth={1.5} className="size-3.5" />
          {t("tool.searching")}
        </p>
      ) : null}
      {streaming && !message.text && !message.searching ? (
        <p className="text-caption text-neutral-fg3" role="status">
          {t("sending")}
        </p>
      ) : null}

      {message.citations.length > 0 && message.status === "done" ? (
        <div className="flex flex-wrap items-center gap-1 text-caption text-neutral-fg3">
          {message.citations.map((citation, index) => (
            <PlaybookCitationChip
              key={citation.marker}
              n={index + 1}
              citation={citation}
            />
          ))}
        </div>
      ) : null}

      {uncited ? (
        <MessageBar intent="warning">{t("uncited")}</MessageBar>
      ) : null}
      {notices.map((code) => (
        <p key={code} className="text-caption text-neutral-fg3">
          {t(`notices.${code}`)}
        </p>
      ))}
      {message.toolRefused && !notices.includes("tool_refused") ? (
        <p className="text-caption text-neutral-fg3">{t("tool.refused")}</p>
      ) : null}

      {message.status === "stopped" ? (
        <p className="text-caption text-neutral-fg3">{t("stopped")}</p>
      ) : null}
      {message.status === "error" ? (
        <MessageBar
          intent={unavailable ? "warning" : "error"}
          title={unavailable ? t("unavailable") : undefined}
          actions={
            onRetry && message.retryable ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={onRetry}
              >
                <RotateCcw aria-hidden />
                {t("retry")}
              </Button>
            ) : undefined
          }
        >
          {message.errorCode && te.has(message.errorCode)
            ? te(message.errorCode)
            : t("error")}
          {message.retryAfterSeconds
            ? ` ${t("retryAfter", { seconds: message.retryAfterSeconds })}`
            : null}
        </MessageBar>
      ) : null}

      {message.status !== "streaming" ? <AdviceLabel /> : null}
    </div>
  );
}

/**
 * "Tanya aturan" (FR-077 to FR-083, T071): bottom sheet on the PWA, streaming
 * cited answers from the UMKM playbook, advice label on every answer, "mode
 * langsung" in direct mode, "Tanpa rujukan" when uncited, localized errors.
 */
export function PlaybookAskPanel({
  open,
  onOpenChange,
  ruleId,
  nonce,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  ruleId: string | null;
  nonce: number;
}) {
  const t = useTranslations("playbook");
  const locale = useLocale() === "en" ? "en" : "id";
  const { messages, busy, ask, stop, clear } = usePlaybookAsk(locale);
  const [question, setQuestion] = useState("");
  const [contextRule, setContextRule] = useState<string | null>(null);
  const [seenNonce, setSeenNonce] = useState<number | null>(null);

  // A new entry (for example "Tanya aturan tentang ini") sets the rule context and prefills the question.
  if (seenNonce !== nonce) {
    setSeenNonce(nonce);
    setContextRule(ruleId);
    if (ruleId) setQuestion(t("prefill", { ruleId }));
  }

  const trimmed = question.trim();
  const tooLong = question.length > ASK_QUESTION_MAX;
  const canSend = trimmed.length > 0 && !tooLong && !busy;

  function send() {
    if (!canSend) return;
    void ask(trimmed, contextRule);
    setQuestion("");
  }

  const lastUser =
    [...messages].reverse().find((m) => m.role === "user") ?? null;

  return (
    <ResponsiveSheet
      open={open}
      onOpenChange={onOpenChange}
      size="lg"
      title={t("title")}
      description={t("description")}
      closeLabel={t("close")}
      headerExtra={<AdviceLabel className="mt-1" />}
      footer={
        <form
          className="flex w-full flex-col gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          {contextRule ? (
            <span className="inline-flex w-fit items-center gap-1 rounded-sm border border-status-info-border bg-brand-subtle py-0.5 pr-0.5 pl-1.5 text-caption text-brand-subtle-foreground">
              {t("contextRule", { ruleId: contextRule })}
              <button
                type="button"
                aria-label={t("clearContext")}
                className="inline-flex size-6 items-center justify-center rounded-sm focus-ring hover:bg-subtle-hover"
                onClick={() => setContextRule(null)}
              >
                <X aria-hidden strokeWidth={1.5} className="size-3.5" />
              </button>
            </span>
          ) : null}
          <label htmlFor="playbook-question" className="sr-only">
            {t("inputLabel")}
          </label>
          <Textarea
            id="playbook-question"
            value={question}
            rows={2}
            placeholder={t("placeholder")}
            aria-invalid={tooLong}
            className="min-h-[64px] text-body"
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                send();
              }
            }}
          />
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "text-caption tabular-nums",
                tooLong ? "text-status-danger-fg" : "text-neutral-fg3",
              )}
            >
              {tooLong
                ? t("tooLong", { max: ASK_QUESTION_MAX })
                : t("counter", {
                    count: question.length,
                    max: ASK_QUESTION_MAX,
                  })}
            </span>
            <span className="flex-1" />
            {messages.length > 0 && !busy ? (
              <Button
                type="button"
                variant="subtle"
                className="min-h-11"
                onClick={clear}
              >
                <RotateCcw aria-hidden />
                {t("clear")}
              </Button>
            ) : null}
            {busy ? (
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                onClick={stop}
              >
                <Square aria-hidden />
                {t("stop")}
              </Button>
            ) : (
              <Button type="submit" className="min-h-11" disabled={!canSend}>
                <Send aria-hidden />
                {t("send")}
              </Button>
            )}
          </div>
        </form>
      }
    >
      <div className="flex flex-col gap-3 pb-2" aria-live="polite">
        {messages.length === 0 ? (
          <div className="flex flex-col gap-1 rounded-lg border border-neutral-stroke2 bg-card px-3 py-2.5">
            <p className="text-body text-neutral-fg1">{t("intro")}</p>
            <p className="text-caption text-neutral-fg3">{t("notStored")}</p>
          </div>
        ) : null}
        {messages.map((message) =>
          message.role === "user" ? (
            <div key={message.id} className="flex flex-col items-end gap-0.5">
              <span className="text-caption text-neutral-fg3">{t("you")}</span>
              <p className="max-w-[85%] rounded-lg border border-status-info-border bg-brand-subtle px-3 py-2 text-body whitespace-pre-wrap text-neutral-fg1">
                {message.text}
              </p>
            </div>
          ) : (
            <AnswerBubble
              key={message.id}
              message={message}
              onRetry={
                lastUser && !busy
                  ? () => void ask(lastUser.text, lastUser.ruleId)
                  : null
              }
            />
          ),
        )}
      </div>
    </ResponsiveSheet>
  );
}
