"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  confirmKitDraft,
  discardKitDraft,
  getKitDraft,
  updateKitDraft,
} from "@/lib/actions/brand/draft.actions";
import {
  KIT_SECTIONS,
  type KeepableSection,
  type KitDraft,
  type KitDraftPatch,
} from "@/lib/actions/brand/brand.types";
import { localizeError } from "@/lib/i18n/error-message";
import { cn } from "@/lib/utils";

import { ConfirmBar } from "./confirm-bar";
import { KIT_BOARD_SPAN, KitCard } from "./kit-card";
import type { KitRunOutcome } from "./kit-progress";
import { sectionReady } from "./kit-sections";
import type { KitEditor } from "./kit-types";
import { SectionShell } from "./section-shell";
import { SectionSkeleton } from "./section-skeleton";

// Live progress shows only while a kit run is going (FR-032 budget).
const KitProgress = dynamic(() =>
  import("./kit-progress").then((m) => m.KitProgress),
);
const ConfirmDialog = dynamic(() => import("@/components/library/confirm-dialog"), {
  ssr: false,
});

const SECTION_REFETCH_DEBOUNCE_MS = 500;

/**
 * Live draft screen (US1, US2): follows the kit run, refetches the draft on
 * `brandkit.section_ready` (debounced), edits with optimistic concurrency and
 * confirms with "Pakai Brand Kit ini".
 */
export function KitReview({
  initialDraft,
  runId,
}: {
  initialDraft: KitDraft | null;
  runId: string | null;
}) {
  const t = useTranslations("brand");
  const te = useTranslations("errors");
  const router = useRouter();
  const [draft, setDraft] = useState<KitDraft | null>(initialDraft);
  const [runFinished, setRunFinished] = useState(!runId);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [conflict, setConflict] = useState(false);
  const [saved, setSaved] = useState(false);
  const [discardOpen, setDiscardOpen] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const refetch = useCallback(async () => {
    // While a kit run is in progress the draft is partial; after a failed run
    // it is removed and this returns null (404).
    const result = await getKitDraft();
    if (result.ok) {
      setDraft(result.data);
      setConflict(false);
    }
  }, []);

  const onSectionReady = useCallback(() => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void refetch(), SECTION_REFETCH_DEBOUNCE_MS);
  }, [refetch]);

  const onTerminal = useCallback(
    (_outcome: KitRunOutcome) => {
      setRunFinished(true);
      if (timer.current) clearTimeout(timer.current);
      void refetch();
    },
    [refetch],
  );

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  const handleFailure = useCallback((failure: ActionErrorPayload) => {
    if (failure.code === "BRANDKIT_CONFLICT") {
      setConflict(true);
      setError(null);
    } else {
      setError(failure);
    }
  }, []);

  const patch = useCallback(
    async (body: KitDraftPatch) => {
      if (!draft) return false;
      setPending(true);
      setError(null);
      setSaved(false);
      const result = await updateKitDraft(draft.etag, body);
      setPending(false);
      if (result.ok) {
        setDraft(result.data);
        setSaved(true);
        return true;
      }
      handleFailure(result.error);
      return false;
    },
    [draft, handleFailure],
  );

  const keptSections = draft
    ? (Object.entries(draft.sections ?? {})
        .filter(([, state]) => state?.provenance === "kept_from_active")
        .map(([section]) => section) as KeepableSection[])
    : [];

  const editor: KitEditor | undefined =
    draft && runFinished
      ? {
          pending,
          patch,
          keepFromActive: (section) =>
            void patch({ keepFromActive: [...new Set([...keptSections, section])] }),
        }
      : undefined;

  async function confirm() {
    if (!draft) return;
    setPending(true);
    setError(null);
    const result = await confirmKitDraft(draft.etag);
    if (result.ok) {
      router.push(`/app/brand?confirmed=${result.data.version}`);
      return;
    }
    setPending(false);
    handleFailure(result.error);
    if (result.error.code === "BRANDKIT_BLOCKED_TERMS") void refetch();
  }

  async function discard() {
    if (!draft) return;
    setPending(true);
    const result = await discardKitDraft(draft.etag);
    setPending(false);
    setDiscardOpen(false);
    if (result.ok) {
      router.push("/app/brand");
      return;
    }
    handleFailure(result.error);
  }

  const cardData = draft
    ? {
        profile: draft.profile ?? ({} as KitDraft["profile"]),
        rubric: draft.rubric ?? null,
        rulesPacks: draft.rulesPacks ?? [],
        links: draft.links ?? {},
        sections: draft.sections,
        blockers: draft.blockers ?? [],
        fontPairings: draft.fontPairings ?? [],
        selectedPairing: draft.selectedPairing,
        basedOnVersion: draft.basedOnVersion,
      }
    : null;
  const pendingSections = cardData
    ? KIT_SECTIONS.some((s) => !sectionReady(cardData, s))
    : true;
  const blockers = draft?.blockers ?? [];
  const warningCodes = [...new Set((draft?.warnings ?? []).map((w) => w.code))];

  return (
    <div className="flex flex-col gap-4 md:gap-5">
      {runId ? (
        <KitProgress runId={runId} onSectionReady={onSectionReady} onTerminal={onTerminal} />
      ) : null}

      {conflict ? (
        <MessageBar
          intent="warning"
          layout="multiline"
          actions={
            <button
              type="button"
              onClick={() => void refetch()}
              className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}
            >
              {t("review.refresh")}
            </button>
          }
        >
          {t("review.conflict")}
        </MessageBar>
      ) : null}
      {error ? (
        <MessageBar intent="error" layout="multiline" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      {saved && !error ? (
        <MessageBar intent="success" onDismiss={() => setSaved(false)}>
          {t("review.saved")}
        </MessageBar>
      ) : null}

      {warningCodes.length > 0 ? (
        <MessageBar intent="warning" layout="multiline">
          <span className="font-semibold">{t("review.warningsTitle")}</span>
          <ul className="mt-1 list-disc pl-5">
            {warningCodes.map((code) => (
              <li key={code}>
                {t.has(`warning.${code}`) ? t(`warning.${code}`) : code}
              </li>
            ))}
          </ul>
        </MessageBar>
      ) : null}

      {cardData ? (
        <KitCard data={cardData} editor={editor} />
      ) : runId && !runFinished ? (
        <div className="grid grid-cols-1 gap-3 md:gap-4 lg:grid-cols-12">
          {KIT_SECTIONS.map((section) => (
            <SectionShell
              key={section}
              id={section}
              title={t(`section.${section}`)}
              className={KIT_BOARD_SPAN[section]}
            >
              <SectionSkeleton label={t("review.pending")} />
            </SectionShell>
          ))}
        </div>
      ) : (
        <MessageBar
          intent="info"
          layout="multiline"
          actions={
            <Link
              href="/app/brand/setup"
              className={cn(buttonVariants({ variant: "primary" }), "min-h-11")}
            >
              {t("setup.start")}
            </Link>
          }
        >
          {t("review.noDraft")}
        </MessageBar>
      )}

      {draft ? (
        <ConfirmBar
          disabled={!runFinished || pendingSections || blockers.length > 0 || conflict}
          pending={pending}
          blocked={blockers.length > 0}
          onConfirm={confirm}
          onDiscard={() => setDiscardOpen(true)}
        />
      ) : null}

      {discardOpen ? (
        <ConfirmDialog
          title={t("review.discardTitle")}
          body={t("review.discardBody")}
          confirmLabel={t("review.discardConfirm")}
          cancelLabel={t("cancel")}
          pending={pending}
          onConfirm={discard}
          onClose={() => setDiscardOpen(false)}
        />
      ) : null}
    </div>
  );
}
