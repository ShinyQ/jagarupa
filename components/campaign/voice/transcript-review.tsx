"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { TextArea } from "@/components/ui/textarea";
import type { TranscriptFinding, VoiceBrief } from "@/lib/types/voice";
import { VOICE_TRANSCRIPT_MAX } from "@/lib/types/voice";
import { cn } from "@/lib/utils";

import { useCampaignText } from "../use-campaign-text";

const SEVERITY_MARK: Record<TranscriptFinding["severity"], string> = {
  BLOCKER: "decoration-status-danger-fg",
  MAJOR: "decoration-status-warning-fg",
  MINOR: "decoration-neutral-fg3",
  INFO: "decoration-neutral-fg3",
};

type Segment = { text: string; finding?: TranscriptFinding; low?: boolean };

function segments(draft: VoiceBrief, threshold: number): Segment[] {
  const text = draft.transcript.text;
  const marks = new Array<Segment["finding"] | undefined>(text.length);
  const low = new Array<boolean>(text.length).fill(false);
  for (const f of draft.screening.findings) {
    for (let i = f.evidence.start; i < Math.min(text.length, f.evidence.end); i++) {
      if (!marks[i] || f.severity === "BLOCKER") marks[i] = f;
    }
  }
  for (const p of draft.transcript.phrases) {
    if (p.confidence >= threshold) continue;
    for (let i = p.start; i < Math.min(text.length, p.end); i++) low[i] = true;
  }
  const out: Segment[] = [];
  for (let i = 0; i < text.length; i++) {
    const last = out[out.length - 1];
    if (last && last.finding === marks[i] && !!last.low === low[i]) last.text += text[i];
    else out.push({ text: text[i], finding: marks[i], low: low[i] });
  }
  return out;
}

/** Transcript with claim highlights and low-confidence marks (FR-015, FR-018). */
export function TranscriptHighlight({ draft }: { draft: VoiceBrief }) {
  const t = useTranslations("voice.transcript");
  return (
    <p className="rounded-sm border border-neutral-stroke2 bg-neutral-bg2 px-2.5 py-2 text-body text-neutral-fg1">
      {segments(draft, 0.6).map((seg, i) =>
        seg.finding ? (
          <mark
            key={i}
            className={cn(
              "bg-transparent text-inherit underline decoration-2 underline-offset-4",
              SEVERITY_MARK[seg.finding.severity],
            )}
            title={seg.finding.ruleId}
          >
            {seg.text}
          </mark>
        ) : seg.low ? (
          <span key={i} className="underline decoration-dotted underline-offset-4" title={t("lowWord")}>
            {seg.text}
          </span>
        ) : (
          <span key={i}>{seg.text}</span>
        ),
      )}
    </p>
  );
}

function FindingRow({ finding }: { finding: TranscriptFinding }) {
  const tUi = useTranslations("findings.ui");
  const t = useTranslations("voice.transcript");
  const { findingNote } = useCampaignText();
  return (
    <li
      className={cn(
        "flex flex-col gap-0.5 rounded-sm border px-2.5 py-2 text-caption",
        finding.severity === "BLOCKER"
          ? "border-status-danger-border bg-status-danger-bg text-status-danger-fg"
          : "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
      )}
    >
      <p className="flex flex-wrap items-center gap-x-2">
        <span className="font-semibold">{tUi(`severity.${finding.severity}`)}</span>
        <span className="font-mono">{finding.ruleId}</span>
        <span>{t("quoted", { quote: finding.evidence.quote })}</span>
      </p>
      <p className="text-body text-neutral-fg1">
        {findingNote(finding.ruleId, finding.messageKey, finding.params)}
      </p>
    </li>
  );
}

/**
 * Editable transcript (at most 1,000 characters) with the screening result.
 * "Pakai teks ini" accepts it (an edit is screened again) and fills the form.
 */
export function TranscriptReview({
  draft,
  busy,
  canResend,
  onAccept,
  onRerecord,
  onDiscard,
  onResend,
}: {
  draft: VoiceBrief;
  busy: boolean;
  canResend: boolean;
  onAccept: (text: string) => void;
  onRerecord: () => void;
  onDiscard: () => void;
  onResend: () => void;
}) {
  const t = useTranslations("voice.transcript");
  const tBlocked = useTranslations("voice.blocked");
  const [text, setText] = useState(draft.transcript.text);
  const [seenText, setSeenText] = useState(draft.transcript.text);
  if (seenText !== draft.transcript.text) {
    setSeenText(draft.transcript.text);
    setText(draft.transcript.text);
  }
  const findings = draft.screening.findings;
  const blocked = draft.status === "blocked";
  const reason = draft.screening.reasonCode;
  const reasonText = tBlocked.has(`reasons.${reason}`)
    ? tBlocked(`reasons.${reason}`)
    : reason.startsWith("harm_")
      ? tBlocked("reasons.harm")
      : reason.startsWith("blocklist_")
        ? tBlocked("reasons.blocklist")
        : tBlocked("reasons.generic");

  return (
    <div className="flex flex-col gap-3">
      {draft.transcript.lowConfidence ? (
        <MessageBar intent="warning">{t("lowConfidence")}</MessageBar>
      ) : null}
      <TranscriptHighlight draft={draft} />
      {findings.length > 0 ? (
        <ul className="flex flex-col gap-1.5" aria-label={t("findingsLabel")}>
          {findings.map((f) => (
            <FindingRow key={`${f.ruleId}-${f.evidence.start}`} finding={f} />
          ))}
        </ul>
      ) : null}
      {draft.screening.adviceLabel ? (
        <p className="text-caption text-neutral-fg3">{t("advice")}</p>
      ) : null}
      {blocked ? (
        <MessageBar intent="error" layout="multiline" title={tBlocked("title")}>
          {reasonText}
        </MessageBar>
      ) : null}
      {draft.status === "screen_unavailable" ? (
        <MessageBar intent="warning">{t("screenUnavailable")}</MessageBar>
      ) : null}
      <label className="flex flex-col gap-1 text-body text-neutral-fg1" htmlFor="voice-transcript">
        <span className="font-semibold">{t("editLabel")}</span>
        <TextArea
          id="voice-transcript"
          rows={4}
          maxLength={VOICE_TRANSCRIPT_MAX}
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={busy}
        />
        <span className="text-caption text-neutral-fg3">
          {t("counter", { count: text.length, max: VOICE_TRANSCRIPT_MAX })}
        </span>
      </label>
      <div className="flex flex-wrap gap-2">
        <Button className="min-h-11" disabled={busy || !text.trim()} onClick={() => onAccept(text)}>
          {t("accept")}
        </Button>
        <Button variant="outline" className="min-h-11" disabled={busy} onClick={onRerecord}>
          {t("rerecord")}
        </Button>
        {canResend ? (
          <Button variant="outline" className="min-h-11" disabled={busy} onClick={onResend}>
            {t("resendOther")}
          </Button>
        ) : null}
        <Button variant="subtle" className="min-h-11" disabled={busy} onClick={onDiscard}>
          {t("discard")}
        </Button>
      </div>
    </div>
  );
}
