"use client";

import { useId, useMemo, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Info, Play } from "lucide-react";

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
import { opsField, opsLabel } from "@/components/ops/dense";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { startEvalRun } from "@/lib/actions/ops-eval/start-run";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { opsEvalRunHref } from "@/lib/nav/ops-menu";
import type {
  EvalOverview,
  EvalRunAccepted,
  EvalSuite,
} from "@/lib/types/eval";

import { num } from "./eval-format";
import { defaultDataset, launchBlock } from "./readiness";
import { useAppLocale } from "./use-app-locale";

/** Engine slice size per non-default engine (FR-004). */
const SLICE_BRIEFS = 5;

const fieldClass = opsField;

/** Starts a full or must-refuse eval run after showing caps and an estimate (FR-008). */
export function EvalRunLauncher({ overview }: { overview: EvalOverview }) {
  const t = useTranslations("eval");
  const te = useTranslations("errors");
  const locale = useAppLocale();
  const router = useRouter();
  const ids = useId();
  const latest = defaultDataset(overview.datasets);
  const [suite, setSuite] = useState<EvalSuite>("full");
  const [version, setVersion] = useState(latest?.datasetVersion ?? "");
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [accepted, setAccepted] = useState<EvalRunAccepted | null>(null);
  const [pending, startTransition] = useTransition();

  const dataset = overview.datasets.find((d) => d.datasetVersion === version);
  const active = overview.activeEvalRunId;

  const estimate = useMemo(() => {
    if (!dataset) return { briefs: 0, imageCalls: 0 };
    const generative = Math.max(0, dataset.briefs - dataset.mustRefuse);
    const slices = overview.engines.filter((e) => e.role === "slice").length;
    const briefs =
      suite === "full"
        ? generative + Math.min(SLICE_BRIEFS, generative) * slices + dataset.mustRefuse
        : dataset.mustRefuse;
    return {
      briefs,
      imageCalls: suite === "full" ? overview.budget.maxImageCalls : 0,
    };
  }, [dataset, overview.engines, overview.budget.maxImageCalls, suite]);

  function start() {
    setError(null);
    startTransition(async () => {
      const res = await startEvalRun({ suite, datasetVersion: version || undefined });
      setConfirmOpen(false);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setAccepted(res.data);
      router.push(opsEvalRunHref(res.data.evalRunId));
    });
  }

  const block = launchBlock(overview, dataset);
  const disabled = pending || block !== null;
  const reasonId = `${ids}-reason`;

  return (
    <Card>
      <div className="p-4 md:p-5">
        <h2 className="text-subtitle text-neutral-fg1">{t("launcher.title")}</h2>
        <p className="mt-1 text-dense text-neutral-fg3">{t("launcher.description")}</p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <div className="flex flex-col gap-1">
            <label htmlFor={`${ids}-suite`} className={opsLabel}>
              {t("launcher.suite")}
            </label>
            <select
              id={`${ids}-suite`}
              value={suite}
              disabled={pending}
              onChange={(e) => setSuite(e.target.value as EvalSuite)}
              className={fieldClass}
            >
              <option value="full">{t("common.suite.full")}</option>
              <option value="must_refuse">{t("common.suite.must_refuse")}</option>
            </select>
            <p className="text-caption text-neutral-fg3">
              {suite === "full" ? t("launcher.suiteFullHint") : t("launcher.suiteMustRefuseHint")}
            </p>
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor={`${ids}-dataset`} className={opsLabel}>
              {t("launcher.dataset")}
            </label>
            <select
              id={`${ids}-dataset`}
              value={version}
              disabled={pending}
              onChange={(e) => setVersion(e.target.value)}
              className={fieldClass}
            >
              {overview.datasets.map((d) => (
                <option key={d.datasetVersion} value={d.datasetVersion} disabled={!d.runnable}>
                  {d.runnable
                    ? t("launcher.datasetOption", { version: d.datasetVersion, briefs: d.briefs })
                    : t("launcher.datasetNotRunnable", { version: d.datasetVersion })}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-4 rounded-md bg-neutral-bg3 p-3">
          <p className={opsLabel}>{t("launcher.estimateTitle")}</p>
          <ul className="mt-1 flex flex-col gap-0.5 metric text-dense text-neutral-fg2">
            <li>{t("launcher.estimateBriefs", { count: estimate.briefs })}</li>
            <li>
              {t("launcher.estimateImageCalls", {
                count: num(estimate.imageCalls, locale, 0) ?? "0",
              })}
            </li>
          </ul>
          <p className="mt-1 text-caption text-neutral-fg3">{t("launcher.estimateNote")}</p>
        </div>

        {error ? (
          <MessageBar intent="error" layout="multiline" className="mt-3">
            {localizeError(te, error)}
          </MessageBar>
        ) : null}
        {accepted ? (
          <MessageBar intent="success" className="mt-3">
            {t("launcher.started", {
              id: accepted.evalRunId,
              usd: num(accepted.estimateUsd, locale, 2) ?? "0",
              idr: formatRupiah(accepted.estimateIdr),
              calls: accepted.estimateImageCalls,
            })}
          </MessageBar>
        ) : null}

        <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-3">
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="w-full shrink-0 sm:w-auto"
            disabled={disabled}
            aria-describedby={block ? reasonId : undefined}
            onClick={() => setConfirmOpen(true)}
          >
            <Play aria-hidden />
            {pending ? t("launcher.starting") : t("launcher.start")}
          </Button>
          {block ? (
            <p
              id={reasonId}
              className="flex min-w-0 items-start gap-1.5 text-dense text-neutral-fg2"
            >
              <Info
                aria-hidden
                strokeWidth={ICON_STROKE}
                className="mt-0.5 size-4 shrink-0 text-neutral-fg3"
              />
              <span className="min-w-0">
                {block === "active" ? (
                  <>
                    {t("launcher.activeBlocked")}{" "}
                    <Link
                      href={opsEvalRunHref(active ?? "")}
                      className="font-semibold text-brand-foreground underline-offset-2 outline-hidden hover:underline focus-ring"
                    >
                      {t("launcher.open")}
                    </Link>
                  </>
                ) : block === "noDataset" ? (
                  t("launcher.reasonNoDataset")
                ) : (
                  t("launcher.reasonNotReady", {
                    version: dataset?.datasetVersion ?? "",
                  })
                )}
              </span>
            </p>
          ) : null}
        </div>
      </div>

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("launcher.confirmTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("launcher.confirmBody")}{" "}
              {t("launcher.estimateBriefs", { count: estimate.briefs })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>{t("launcher.cancel")}</AlertDialogCancel>
            <AlertDialogAction
              disabled={pending}
              onClick={(event) => {
                event.preventDefault();
                start();
              }}
            >
              {pending ? t("launcher.starting") : t("launcher.confirm")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  );
}
