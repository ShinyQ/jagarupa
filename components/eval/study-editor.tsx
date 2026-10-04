"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ImagePlus, Lock, Plus, Unlock, Upload } from "lucide-react";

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
import { denseTable, opsField, opsLabel } from "@/components/ops/dense";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ActionErrorPayload, ActionResult } from "@/lib/actions/action-result";
import {
  closeStudy,
  createStudy,
  generateRawBaseline,
  openStudy,
} from "@/lib/actions/ops-eval/studies";
import { localizeError } from "@/lib/i18n/error-message";
import { opsStudyHref, OPS_EVAL_HREF } from "@/lib/nav/ops-menu";
import type { EvalRunRow, StudyArm, StudyDoc } from "@/lib/types/eval";

import { num, pct } from "./eval-format";
import { EvalThumb } from "./eval-thumb";
import { useAppLocale } from "./use-app-locale";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const ARMS: readonly StudyArm[] = ["jagarupa", "raw", "canva"];
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

const fieldClass = opsField;

/** Draft a new study from a completed full-suite eval run (FR-051). */
export function StudyCreateForm({ sources }: { sources: EvalRunRow[] }) {
  const t = useTranslations("study.create");
  const te = useTranslations("errors");
  const router = useRouter();
  const ids = useId();
  const [title, setTitle] = useState("");
  const [source, setSource] = useState(sources[0]?.evalRunId ?? "");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    startTransition(async () => {
      const res = await createStudy({ title, sourceEvalRunId: source });
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setTitle("");
      if (res.data.studyId) router.push(opsStudyHref(res.data.studyId));
      else router.refresh();
    });
  }

  return (
    <Card>
      <form onSubmit={submit} className="flex flex-col gap-3 p-4 md:p-5">
        <h2 className="text-subtitle text-neutral-fg1">{t("title")}</h2>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-title`} className={opsLabel}>
            {t("name")}
          </label>
          <input
            id={`${ids}-title`}
            value={title}
            maxLength={80}
            required
            placeholder={t("namePlaceholder")}
            onChange={(e) => setTitle(e.target.value)}
            className={fieldClass}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-source`} className={opsLabel}>
            {t("source")}
          </label>
          {sources.length === 0 ? (
            <p id={`${ids}-reason`} className="text-dense text-neutral-fg3">
              {t("sourceNone")}{" "}
              <Link
                href={OPS_EVAL_HREF}
                className="font-semibold text-brand-foreground underline-offset-2 outline-hidden hover:underline focus-ring"
              >
                {t("sourceNoneLink")}
              </Link>
            </p>
          ) : (
            <select
              id={`${ids}-source`}
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className={`${fieldClass} font-mono`}
            >
              {sources.map((r) => (
                <option key={r.evalRunId} value={r.evalRunId}>
                  {r.evalRunId}
                </option>
              ))}
            </select>
          )}
        </div>
        {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
        <Button
          type="submit"
          variant="primary"
          className="self-start"
          disabled={pending || !title.trim() || !source}
          aria-describedby={source ? undefined : `${ids}-reason`}
        >
          <Plus aria-hidden />
          {pending ? t("creating") : t("submit")}
        </Button>
      </form>
    </Card>
  );
}

function CanvaUpload({ studyId, briefId, onDone }: { studyId: string; briefId: string; onDone: (error: ActionErrorPayload | null) => void }) {
  const t = useTranslations("study.editor");
  const [busy, setBusy] = useState(false);
  const inputId = useId();

  async function upload(file: File) {
    if (file.size > MAX_UPLOAD_BYTES) {
      onDone({ code: "STIMULUS_TOO_LARGE", message: "too large" });
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      body.set("file", file);
      const res = await fetch(
        `/api/v1/ops/studies/${encodeURIComponent(studyId)}/canva/${encodeURIComponent(briefId)}`,
        { method: "PUT", body },
      );
      if (!res.ok) {
        const payload = (await res.json().catch(() => null)) as { error?: ActionErrorPayload } | null;
        onDone(payload?.error ?? { code: "INTERNAL_ERROR", message: `upload ${res.status}` });
        return;
      }
      onDone(null);
    } catch {
      onDone({ code: "INTERNAL_ERROR", message: "upload failed" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <label
      htmlFor={inputId}
      className="inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-md bg-neutral-bg3 px-3 text-caption font-semibold text-neutral-fg1 transition-colors duration-150 ease-jr has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))] hover:bg-neutral-bg4 motion-reduce:transition-none pointer-fine:min-h-8"
    >
      <Upload aria-hidden className="size-4" strokeWidth={ICON_STROKE} />
      {busy ? t("uploading") : t("uploadCanva", { brief: briefId })}
      <input
        id={inputId}
        type="file"
        accept="image/jpeg"
        className="sr-only"
        disabled={busy}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) void upload(file);
        }}
      />
    </label>
  );
}

/** Study stimuli per brief, raw baseline, Canva upload, open and close (FR-051, FR-052). */
export function StudyEditor({ study }: { study: StudyDoc }) {
  const t = useTranslations("study");
  const te = useTranslations("errors");
  const router = useRouter();
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [confirmClose, setConfirmClose] = useState(false);
  const [pending, startTransition] = useTransition();
  const draft = study.state === "draft";

  function run(action: () => Promise<ActionResult<unknown>>) {
    setError(null);
    startTransition(async () => {
      const res = await action();
      setConfirmClose(false);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      router.refresh();
    });
  }

  return (
    <Card>
      <div className="flex flex-col gap-3 p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-subtitle text-neutral-fg1">{t("editor.stimuli")}</h2>
            <p className="text-caption text-neutral-fg3">{t("editor.stimuliHint")}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {draft ? (
              <>
                <Button
                  type="button"
                  variant="outline"
                  disabled={pending}
                  onClick={() => run(() => generateRawBaseline(study.studyId))}
                >
                  <ImagePlus aria-hidden />
                  {pending ? t("editor.generating") : t("editor.generateRaw")}
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  disabled={pending}
                  onClick={() => run(() => openStudy(study.studyId))}
                >
                  <Unlock aria-hidden />
                  {t("editor.openStudy")}
                </Button>
              </>
            ) : null}
            {study.state === "open" ? (
              <Button
                type="button"
                variant="outline"
                disabled={pending}
                onClick={() => setConfirmClose(true)}
              >
                <Lock aria-hidden />
                {t("editor.closeStudy")}
              </Button>
            ) : null}
          </div>
        </div>
        {draft ? (
          <p className="text-caption text-neutral-fg3">
            {t("editor.generateRawHint")} {t("editor.uploadHint")}
          </p>
        ) : null}
        {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}

        <div className="-mx-4 scrollbar-thin overflow-x-auto border-t border-neutral-stroke2 md:-mx-5">
          <Table className="text-dense">
            <TableHeader>
              <TableRow>
                <TableHead>{t("editor.colBrief")}</TableHead>
                {ARMS.map((arm) => (
                  <TableHead key={arm}>{t(`arm.${arm}`)}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {study.briefs.map((brief) => (
                <TableRow key={brief.briefId}>
                  <TableCell className="align-top font-mono text-[13px]">{brief.briefId}</TableCell>
                  {ARMS.map((arm) => {
                    const stimulus = brief.stimuli.find((s) => s.armId === arm);
                    return (
                      <TableCell key={arm} className="align-top">
                        <div className="flex flex-col items-start gap-1.5 py-1">
                          {stimulus ? (
                            <EvalThumb
                              src={stimulus.url}
                              alt={t("editor.stimulusAlt", { arm: t(`arm.${arm}`), brief: brief.briefId })}
                              fallbackLabel={t("editor.stimulusAlt", { arm: t(`arm.${arm}`), brief: brief.briefId })}
                              className="size-24 md:size-28"
                            />
                          ) : (
                            <Badge appearance="tint" color="warning">
                              {t("editor.missing")}
                            </Badge>
                          )}
                          {arm === "canva" && draft ? (
                            <CanvaUpload
                              studyId={study.studyId}
                              briefId={brief.briefId}
                              onDone={(err) => {
                                setError(err);
                                if (!err) router.refresh();
                              }}
                            />
                          ) : null}
                        </div>
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </div>

      <AlertDialog open={confirmClose} onOpenChange={setConfirmClose}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("editor.closeConfirmTitle")}</AlertDialogTitle>
            <AlertDialogDescription>{t("editor.closeConfirmBody")}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>{t("editor.cancel")}</AlertDialogCancel>
            <AlertDialogAction
              disabled={pending}
              onClick={(event) => {
                event.preventDefault();
                run(() => closeStudy(study.studyId));
              }}
            >
              {t("editor.confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  );
}

/** Study results (FR-055): per pair wins, losses, ties, win rate with Wilson 95%, Bradley-Terry order, looks-AI share. */
export function StudyResultsPanel({ study }: { study: StudyDoc }) {
  const t = useTranslations("study");
  const locale = useAppLocale();
  const r = study.results;
  const share = (v: number | null) => {
    const p = pct(v, locale);
    return p === null ? "-" : `${p}%`;
  };

  return (
    <Card>
      <div className="flex flex-col gap-3 p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-subtitle text-neutral-fg1">{t("results.title")}</h2>
          {r ? (
            <Badge appearance="tint" color={r.sufficient ? "success" : "warning"} dot>
              {r.sufficient ? t("list.sufficient") : t("list.insufficient")}
            </Badge>
          ) : null}
        </div>
        {!r ? (
          <p className="text-dense text-neutral-fg3">{t("results.none")}</p>
        ) : (
          <>
            <p className="metric text-dense text-neutral-fg2">{t("results.raters", { count: r.raters })}</p>
            {!r.sufficient ? (
              <MessageBar intent="warning">{t("results.insufficient", { min: study.minRaters })}</MessageBar>
            ) : null}
            <div className="-mx-4 scrollbar-thin overflow-x-auto border-y border-neutral-stroke2 md:-mx-5">
              <Table className={denseTable}>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("results.colPair")}</TableHead>
                    <TableHead className="text-right">{t("results.colWins")}</TableHead>
                    <TableHead className="text-right">{t("results.colLosses")}</TableHead>
                    <TableHead className="text-right">{t("results.colTies")}</TableHead>
                    <TableHead className="text-right">{t("results.colWinRate")}</TableHead>
                    <TableHead className="text-right">{t("results.colCi")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {r.abTests.map((row) => (
                    <TableRow key={row.pair}>
                      <TableCell>{t(`results.pair.${row.pair}`)}</TableCell>
                      <TableCell className="text-right">{row.wins}</TableCell>
                      <TableCell className="text-right">{row.losses}</TableCell>
                      <TableCell className="text-right">{row.ties}</TableCell>
                      <TableCell className="text-right font-semibold">{share(row.winRate)}</TableCell>
                      <TableCell className="text-right whitespace-nowrap text-neutral-fg2">
                        {t("results.ciValue", { low: share(row.ciLow), high: share(row.ciHigh) })}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <h3 className="text-caption font-semibold text-neutral-fg3">{t("results.ranking")}</h3>
                <ol className="mt-1 flex flex-col gap-0.5 text-dense text-neutral-fg1">
                  {[...r.bradleyTerry]
                    .sort((a, b) => a.rank - b.rank)
                    .map((row) => (
                      <li key={row.armId}>
                        {t("results.rankItem", { rank: row.rank, arm: t(`arm.${row.armId}`) })}{" "}
                        <span className="metric text-caption text-neutral-fg3">{num(row.strength, locale, 2)}</span>
                      </li>
                    ))}
                </ol>
              </div>
              <div>
                <h3 className="text-caption font-semibold text-neutral-fg3">{t("results.looksAi")}</h3>
                <ul className="mt-1 flex flex-col gap-0.5 metric text-dense text-neutral-fg1">
                  {r.detectability.map((row) => (
                    <li key={row.armId}>
                      {t("results.looksAiValue", {
                        arm: t(`arm.${row.armId}`),
                        share: share(row.looksAiShare),
                        n: row.n,
                      })}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </>
        )}
      </div>
    </Card>
  );
}
