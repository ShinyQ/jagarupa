"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Download, FolderPlus, Upload } from "lucide-react";

import { opsField, opsLabel } from "@/components/ops/dense";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload, ActionResult } from "@/lib/actions/action-result";
import {
  createCalibrationSet,
  exportCalibrationSet,
  harvestCalibrationImages,
  labelCalibrationImage,
} from "@/lib/actions/ops-eval/calibration";
import { localizeError } from "@/lib/i18n/error-message";
import {
  type CalibrationImage,
  type CalibrationLicense,
  type CalibrationSet,
  type CalibrationUploadClass,
  HARD_GATE_IDS,
  type HardGateId,
} from "@/lib/types/eval";
import { cn } from "@/lib/utils";

import { EvalThumb } from "./eval-thumb";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

const fieldClass = opsField;
const labelClass = opsLabel;

type Feedback = { error: ActionErrorPayload | null; message: string | null };

function useAction() {
  const router = useRouter();
  const [feedback, setFeedback] = useState<Feedback>({ error: null, message: null });
  const [pending, startTransition] = useTransition();
  function run<T>(action: () => Promise<ActionResult<T>>, onOk?: (data: T) => string | null) {
    setFeedback({ error: null, message: null });
    startTransition(async () => {
      const res = await action();
      if (!res.ok) {
        setFeedback({ error: res.error, message: null });
        return;
      }
      setFeedback({ error: null, message: onOk ? onOk(res.data) : null });
      router.refresh();
    });
  }
  return { feedback, setFeedback, pending, run, router };
}

function FeedbackBar({ feedback }: { feedback: Feedback }) {
  const te = useTranslations("errors");
  if (feedback.error) return <MessageBar intent="error">{localizeError(te, feedback.error)}</MessageBar>;
  if (feedback.message) return <MessageBar intent="success">{feedback.message}</MessageBar>;
  return null;
}

function CreateSetForm() {
  const t = useTranslations("eval.calibration");
  const ids = useId();
  const [setId, setSetId] = useState("");
  const { feedback, pending, run } = useAction();
  return (
    <Card>
      <form
        className="flex flex-col gap-3 p-4 md:p-5"
        onSubmit={(e) => {
          e.preventDefault();
          run(() => createCalibrationSet(setId), () => {
            setSetId("");
            return null;
          });
        }}
      >
        <h2 className="text-subtitle text-neutral-fg1">{t("create.title")}</h2>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-id`} className={labelClass}>
            {t("create.setId")}
          </label>
          <input
            id={`${ids}-id`}
            value={setId}
            required
            pattern="[a-z0-9\-]{3,40}"
            onChange={(e) => setSetId(e.target.value.toLowerCase())}
            className={`${fieldClass} font-mono`}
          />
          <p className="text-caption text-neutral-fg3">{t("create.setIdHint")}</p>
        </div>
        <FeedbackBar feedback={feedback} />
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Button
            type="submit"
            variant="primary"
            disabled={pending || !setId}
            aria-describedby={setId ? undefined : `${ids}-reason`}
          >
            <FolderPlus aria-hidden />
            {pending ? t("create.creating") : t("create.submit")}
          </Button>
          {setId ? null : (
            <p id={`${ids}-reason`} className="text-caption text-neutral-fg3">
              {t("create.reasonNoId")}
            </p>
          )}
        </div>
      </form>
    </Card>
  );
}

function UploadForm({ setId }: { setId: string }) {
  const t = useTranslations("eval.calibration.upload");
  const ids = useId();
  const router = useRouter();
  const [cls, setCls] = useState<CalibrationUploadClass>("real");
  const [license, setLicense] = useState<CalibrationLicense>("team_owned");
  const [people, setPeople] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>({ error: null, message: null });

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const file = form.get("file");
    if (file instanceof File && file.size > MAX_UPLOAD_BYTES) {
      setFeedback({ error: { code: "STIMULUS_TOO_LARGE", message: "too large" }, message: null });
      return;
    }
    form.set("peoplePresent", people ? "true" : "false");
    if (!people) form.delete("peopleConsentTag");
    setBusy(true);
    setFeedback({ error: null, message: null });
    try {
      const res = await fetch(`/api/v1/ops/calibration/sets/${encodeURIComponent(setId)}/images`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) {
        const payload = (await res.json().catch(() => null)) as { error?: ActionErrorPayload } | null;
        setFeedback({ error: payload?.error ?? { code: "INTERNAL_ERROR", message: String(res.status) }, message: null });
        return;
      }
      (event.target as HTMLFormElement).reset();
      setPeople(false);
      router.refresh();
    } catch {
      setFeedback({ error: { code: "INTERNAL_ERROR", message: "upload failed" }, message: null });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <h3 className="text-caption font-semibold text-neutral-fg3">{t("title")}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1 sm:col-span-2">
          <label htmlFor={`${ids}-file`} className={labelClass}>{t("file")}</label>
          <input id={`${ids}-file`} name="file" type="file" accept="image/jpeg" required className={`${fieldClass} py-2.5 text-dense`} />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-class`} className={labelClass}>{t("class")}</label>
          <select id={`${ids}-class`} name="class" value={cls} onChange={(e) => setCls(e.target.value as CalibrationUploadClass)} className={fieldClass}>
            <option value="real">{t("classReal")}</option>
            <option value="hard_gate">{t("classHardGate")}</option>
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-license`} className={labelClass}>{t("license")}</label>
          <select id={`${ids}-license`} name="license" value={license} onChange={(e) => setLicense(e.target.value as CalibrationLicense)} className={fieldClass}>
            <option value="team_owned">{t("licenseTeamOwned")}</option>
            <option value="written_consent">{t("licenseWrittenConsent")}</option>
            <option value="public_domain">{t("licensePublicDomain")}</option>
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-photographer`} className={labelClass}>{t("photographer")}</label>
          <input id={`${ids}-photographer`} name="photographer" required maxLength={80} className={fieldClass} />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-date`} className={labelClass}>{t("consentDate")}</label>
          <input id={`${ids}-date`} name="consentDate" type="date" required className={fieldClass} />
        </div>
        <label className="flex min-h-11 items-center gap-2 text-dense text-neutral-fg1">
          <input type="checkbox" checked={people} onChange={(e) => setPeople(e.target.checked)} className="size-4 rounded-sm accent-[hsl(var(--primary))]" />
          {t("peoplePresent")}
        </label>
        {people ? (
          <div className="flex flex-col gap-1">
            <label htmlFor={`${ids}-tag`} className={labelClass}>{t("peopleConsentTag")}</label>
            <input id={`${ids}-tag`} name="peopleConsentTag" required maxLength={80} className={fieldClass} />
          </div>
        ) : null}
      </div>
      <FeedbackBar feedback={feedback} />
      <Button type="submit" variant="outline" className="self-start" disabled={busy}>
        <Upload aria-hidden />
        {busy ? t("uploading") : t("submit")}
      </Button>
    </form>
  );
}

function HarvestForm({ setId }: { setId: string }) {
  const t = useTranslations("eval.calibration.harvest");
  const ids = useId();
  const [evalRunId, setEvalRunId] = useState("");
  const [maxGenerated, setMaxGenerated] = useState(60);
  const [maxPairs, setMaxPairs] = useState(40);
  const { feedback, pending, run } = useAction();
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        run(() => harvestCalibrationImages(setId, { evalRunId, maxGenerated, maxPairs }));
      }}
    >
      <h3 className="text-caption font-semibold text-neutral-fg3">{t("title")}</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-run`} className={labelClass}>{t("evalRun")}</label>
          <input id={`${ids}-run`} value={evalRunId} required onChange={(e) => setEvalRunId(e.target.value.trim())} className={`${fieldClass} font-mono`} />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-gen`} className={labelClass}>{t("maxGenerated")}</label>
          <input id={`${ids}-gen`} type="number" min={0} max={60} value={maxGenerated} onChange={(e) => setMaxGenerated(Number(e.target.value))} className={fieldClass} />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-pairs`} className={labelClass}>{t("maxPairs")}</label>
          <input id={`${ids}-pairs`} type="number" min={0} max={40} value={maxPairs} onChange={(e) => setMaxPairs(Number(e.target.value))} className={fieldClass} />
        </div>
      </div>
      <FeedbackBar feedback={feedback} />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Button
          type="submit"
          variant="outline"
          disabled={pending || !evalRunId}
          aria-describedby={evalRunId ? undefined : `${ids}-reason`}
        >
          {pending ? t("submitting") : t("submit")}
        </Button>
        {evalRunId ? null : (
          <p id={`${ids}-reason`} className="text-caption text-neutral-fg3">
            {t("reasonNoRun")}
          </p>
        )}
      </div>
    </form>
  );
}

function ImageLabeler({ setId, image }: { setId: string; image: CalibrationImage }) {
  const t = useTranslations("eval");
  const [gates, setGates] = useState<Record<HardGateId, "pass" | "fail">>({
    "SLP-G01": "pass",
    "SLP-G02": "pass",
    "SLP-G03": "pass",
  });
  const { feedback, pending, run } = useAction();
  return (
    <li className="flex flex-col gap-3 rounded-lg bg-neutral-bg2 p-3 sm:flex-row">
      <EvalThumb
        src={image.url}
        alt={t("calibration.label.imageAlt", { id: image.imageId })}
        fallbackLabel={t("calibration.label.imageAlt", { id: image.imageId })}
        className="aspect-square w-full bg-neutral-bg3 sm:size-40"
        fit="contain"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-caption text-neutral-fg2">{image.imageId}</span>
          <Badge appearance="tint" color={image.labelStatus === "disputed" ? "warning" : "neutral"} dot>
            {t(`calibration.label.status.${image.labelStatus}`)}
          </Badge>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {HARD_GATE_IDS.map((gateId) => {
            const failed = gates[gateId] === "fail";
            return (
              <button
                key={gateId}
                type="button"
                aria-pressed={failed}
                onClick={() => setGates((g) => ({ ...g, [gateId]: failed ? "pass" : "fail" }))}
                className={cn(
                  "min-h-11 rounded-md px-3 text-dense outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  failed
                    ? "bg-status-danger-bg font-semibold text-status-danger-fg"
                    : "bg-card text-neutral-fg1 hover:bg-subtle-hover",
                )}
              >
                {t(`labels.gate.${gateId}`)}: {failed ? t("labels.gateFail") : t("labels.gatePass")}
              </button>
            );
          })}
        </div>
        <FeedbackBar feedback={feedback} />
        <Button
          type="button"
          variant="dark"
          className="self-start"
          disabled={pending}
          onClick={() =>
            run(() =>
              labelCalibrationImage(
                setId,
                image.imageId,
                HARD_GATE_IDS.map((gateId) => ({ gateId, result: gates[gateId] })),
              ),
            )
          }
        >
          {t("calibration.label.submit")}
        </Button>
      </div>
    </li>
  );
}

function SetCard({ set }: { set: CalibrationSet }) {
  const t = useTranslations("eval.calibration");
  const { feedback, pending, run } = useAction();
  const pendingImages = (set.images ?? []).filter((i) => i.labelStatus !== "agreed");
  const counts: Array<[string, number]> = [
    [t("counts.real"), set.counts.real],
    [t("counts.generated"), set.counts.generated],
    [t("counts.fidelityPairs"), set.counts.fidelityPairs],
    [t("counts.hardGate"), set.counts.hardGate],
  ];
  const editable = set.state !== "exported";

  return (
    <Card>
      <div className="flex flex-col gap-4 p-4 md:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-mono text-subtitle text-neutral-fg1">{set.setId}</h2>
            <Badge appearance="tint" color="neutral">{t("version", { version: set.version })}</Badge>
            <Badge
              appearance="tint"
              color={set.state === "ready" || set.state === "exported" ? "success" : "informative"}
              dot
            >
              {t(`state.${set.state}`)}
            </Badge>
          </div>
          <Button
            type="button"
            variant="outline"
            disabled={pending}
            onClick={() => run(() => exportCalibrationSet(set.setId), (d) => (d.manifestPath ? t("exported", { path: d.manifestPath }) : null))}
          >
            <Download aria-hidden />
            {pending ? t("exporting") : t("export")}
          </Button>
        </div>
        <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-stroke2 sm:grid-cols-4">
          {counts.map(([label, value]) => (
            <div key={label} className="flex min-w-0 flex-col gap-0.5 bg-card px-3 py-2">
              <dt className="truncate text-caption text-neutral-fg3">{label}</dt>
              <dd className="font-display text-title3 metric text-neutral-fg1">{value}</dd>
            </div>
          ))}
        </dl>
        {set.manifestPath ? (
          <p className="font-mono text-caption text-neutral-fg2">{t("exported", { path: set.manifestPath })}</p>
        ) : null}
        <FeedbackBar feedback={feedback} />
        {editable ? (
          <div className="grid gap-4 border-t border-neutral-stroke2 pt-4 lg:grid-cols-2">
            <UploadForm setId={set.setId} />
            <HarvestForm setId={set.setId} />
          </div>
        ) : null}
        <div className="border-t border-neutral-stroke2 pt-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-subtitle text-neutral-fg1">{t("label.title")}</h3>
            {set.images ? (
              <span className="metric text-caption text-neutral-fg3">{t("label.pending", { count: pendingImages.length })}</span>
            ) : null}
          </div>
          {!set.images ? (
            <p className="mt-1 text-dense text-neutral-fg3">{t("label.imagesUnavailable")}</p>
          ) : pendingImages.length === 0 ? (
            <p className="mt-1 text-dense text-neutral-fg3">{t("label.none")}</p>
          ) : (
            <ul className="mt-2 flex flex-col gap-2">
              {pendingImages.slice(0, 20).map((image) => (
                <ImageLabeler key={image.imageId} setId={set.setId} image={image} />
              ))}
            </ul>
          )}
        </div>
      </div>
    </Card>
  );
}

/** Calibration datasets for the Guardian thresholds (FR-062 to FR-064): create, upload with consent, harvest, label, export. */
export function CalibrationBuilder({ sets }: { sets: CalibrationSet[] }) {
  const t = useTranslations("eval.calibration");
  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
      <div className="flex flex-col gap-4 lg:col-span-2">
        {sets.length === 0 ? (
          <EmptyState
            title={t("empty")}
            description={t("emptyBody")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        ) : (
          sets.map((set) => <SetCard key={`${set.setId}-${set.version}`} set={set} />)
        )}
      </div>
      <CreateSetForm />
    </div>
  );
}
