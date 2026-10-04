"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Link2Off } from "lucide-react";

import { StatePanel } from "@/components/public/state-page";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getStudySession } from "@/lib/actions/study/get-session";
import { submitRating } from "@/lib/actions/study/submit-rating";
import { localizeError } from "@/lib/i18n/error-message";
import type {
  LooksAiAnswer,
  RaterSegment,
  StudyChoice,
  StudySession,
} from "@/lib/types/eval";

import { RateDone } from "./done";
import { PairCard } from "./pair-card";
import { RateProgress } from "./progress";
import { RateIntro } from "./rate-intro";

/**
 * Rater flow for one invite link: intro, one pair per screen, done. Each
 * answer is stored immediately; reopening the link resumes (FR-054).
 */
export function RateFlow({ token, initial }: { token: string; initial: StudySession }) {
  const t = useTranslations("rate");
  const te = useTranslations("errors");
  const [session, setSession] = useState(initial);
  const [started, setStarted] = useState(false);
  const [segment, setSegment] = useState<RaterSegment | null>(null);
  const [segmentSent, setSegmentSent] = useState(false);
  const [answers, setAnswers] = useState<Record<string, LooksAiAnswer>>({});
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [invalid, setInvalid] = useState(false);
  const [pending, startTransition] = useTransition();

  if (invalid) {
    return (
      <StatePanel icon={Link2Off} tone="neutral" title={t("invalid.title")} className="py-8">
        <p>{te("STUDY_LINK_INVALID")}</p>
      </StatePanel>
    );
  }

  if (session.done || !session.pair) return <RateDone />;

  if (!started) {
    return (
      <RateIntro
        total={session.progress.total}
        resuming={session.progress.rated > 0}
        segment={segment}
        onSegmentChange={setSegment}
        onStart={() => setStarted(true)}
      />
    );
  }

  const pair = session.pair;

  function choose(choice: StudyChoice) {
    setError(null);
    startTransition(async () => {
      const res = await submitRating(token, {
        pairId: pair.pairId,
        choice,
        looksAi: pair.askLooksAi
          .filter((id) => answers[id])
          .map((stimulusId) => ({ stimulusId, answer: answers[stimulusId] })),
        ...(segment && !segmentSent ? { segment } : {}),
      });
      if (res.ok) {
        setSegmentSent(true);
        setAnswers({});
        setSession(res.data);
        window.scrollTo({ top: 0 });
        return;
      }
      if (res.error.code === "STUDY_LINK_INVALID") {
        setInvalid(true);
        return;
      }
      if (res.error.code === "RATING_DUPLICATE") {
        const fresh = await getStudySession(token);
        if (fresh.ok) {
          setAnswers({});
          setSession(fresh.data);
          return;
        }
      }
      setError(res.error);
    });
  }

  return (
    <div className="flex flex-col gap-5">
      <RateProgress rated={session.progress.rated} total={session.progress.total} />
      <PairCard
        key={pair.pairId}
        pair={pair}
        answers={answers}
        onAnswer={(id, answer) => setAnswers((a) => ({ ...a, [id]: answer }))}
        onChoose={choose}
        pending={pending}
      />
      {error ? (
        <MessageBar intent="error" layout="multiline">
          {error.code === "INTERNAL_ERROR" ? t("error") : localizeError(te, error)}
        </MessageBar>
      ) : null}
    </div>
  );
}
