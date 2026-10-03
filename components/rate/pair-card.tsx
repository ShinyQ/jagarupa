"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { LooksAiAnswer, StudyChoice, StudySession } from "@/lib/types/eval";

import { LooksAiQuestion } from "./looks-ai-question";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Pair = NonNullable<StudySession["pair"]>;

function Stimulus({ url, label }: { url: string; label: string }) {
  const [broken, setBroken] = useState(false);
  return (
    <figure className="flex flex-col gap-1">
      <div className="flex aspect-square w-full items-center justify-center overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3">
        {broken ? (
          <ImageIcon aria-hidden className="size-6 text-neutral-fg3" strokeWidth={ICON_STROKE} />
        ) : (
          <img
            src={url}
            alt={label}
            decoding="async"
            referrerPolicy="no-referrer"
            draggable={false}
            onError={() => setBroken(true)}
            className="size-full object-cover"
          />
        )}
      </div>
      <figcaption className="text-center text-caption text-neutral-fg3">{label}</figcaption>
    </figure>
  );
}

/**
 * One pair per screen (FR-054). Sides come from the api; no arm, engine or
 * file name is ever shown. Choice buttons unlock once every first-shown image
 * has its "buatan AI atau foto asli?" answer.
 */
export function PairCard({
  pair,
  answers,
  onAnswer,
  onChoose,
  pending,
}: {
  pair: Pair;
  answers: Record<string, LooksAiAnswer>;
  onAnswer: (stimulusId: string, answer: LooksAiAnswer) => void;
  onChoose: (choice: StudyChoice) => void;
  pending: boolean;
}) {
  const t = useTranslations("rate.pair");
  const sides = [
    { side: "left" as const, stimulus: pair.left, label: t("imageLeft") },
    { side: "right" as const, stimulus: pair.right, label: t("imageRight") },
  ];
  const missing = pair.askLooksAi.some((id) => !answers[id]);

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-title3 text-neutral-fg1">{t("question")}</h1>
      <div className="grid grid-cols-2 gap-2 sm:gap-4">
        {sides.map(({ side, stimulus, label }) => (
          <div key={side} className="flex min-w-0 flex-col gap-2">
            <Stimulus url={stimulus.url} label={label} />
            {pair.askLooksAi.includes(stimulus.stimulusId) ? (
              <LooksAiQuestion
                imageLabel={label}
                value={answers[stimulus.stimulusId]}
                onChange={(answer) => onAnswer(stimulus.stimulusId, answer)}
                disabled={pending}
              />
            ) : null}
          </div>
        ))}
      </div>
      {missing ? (
        <p className="text-caption text-neutral-fg3" aria-live="polite">
          {t("answerFirst")}
        </p>
      ) : null}
      <div className="grid grid-cols-3 gap-2">
        <Button
          type="button"
          variant="primary"
          className="min-h-12 whitespace-normal px-2 text-center leading-tight"
          disabled={pending || missing}
          onClick={() => onChoose("left")}
        >
          {t("chooseLeft")}
        </Button>
        <Button
          type="button"
          variant="outline"
          className="min-h-12 whitespace-normal px-2 text-center leading-tight"
          disabled={pending || missing}
          onClick={() => onChoose("tie")}
        >
          {t("tie")}
        </Button>
        <Button
          type="button"
          variant="primary"
          className="min-h-12 whitespace-normal px-2 text-center leading-tight"
          disabled={pending || missing}
          onClick={() => onChoose("right")}
        >
          {t("chooseRight")}
        </Button>
      </div>
      {pending ? (
        <p className="text-center text-caption text-neutral-fg3" aria-live="polite">
          {t("saving")}
        </p>
      ) : null}
    </div>
  );
}
