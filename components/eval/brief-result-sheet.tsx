"use client";

import type { ReactNode } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Activity } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { formatDateTime } from "@/lib/i18n/format";
import { opsTraceHref } from "@/lib/nav/ops-menu";
import type { EvalResultItem } from "@/lib/types/eval";

import { num } from "./eval-format";
import { EvalThumb } from "./eval-thumb";
import { useAppLocale } from "./use-app-locale";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-neutral-stroke2 pt-3">
      <h3 className="text-caption font-semibold text-neutral-fg3">{title}</h3>
      <div className="mt-1 flex flex-col gap-1 text-[14px] leading-5 text-neutral-fg1">{children}</div>
    </section>
  );
}

/** Details of one eval result: images, refusal, gates, judge, human labels and trace link (FR-016, FR-045). */
export function BriefResultSheet({
  item,
  onOpenChange,
}: {
  item: EvalResultItem | null;
  onOpenChange: (open: boolean) => void;
}) {
  const t = useTranslations("eval");
  const locale = useAppLocale();
  const r = item?.result;
  const none = t("common.noValue");
  const score = (v: number | null | undefined) => num(v, locale, 1) ?? none;

  return (
    <Drawer open={!!item} onOpenChange={onOpenChange}>
      <DrawerContent size="lg">
        {r && item ? (
          <>
            <DrawerHeader closeLabel={t("sheet.close")}>
              <DrawerTitle>{t("sheet.title", { brief: r.briefId })}</DrawerTitle>
              <DrawerDescription>
                {t("sheet.engine", { requested: r.engineRequested, served: r.engineServed ?? none })}
              </DrawerDescription>
            </DrawerHeader>
            <DrawerBody className="flex flex-col gap-3">
              {item.thumbnails.length > 0 ? (
                <Section title={t("sheet.images")}>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {item.thumbnails.map((thumb) => (
                      <figure key={thumb.channelId} className="flex flex-col gap-1">
                        <EvalThumb
                          src={thumb.url}
                          alt={t("results.thumbAlt", { brief: r.briefId, channel: thumb.channelId })}
                          fallbackLabel={t("results.noThumb")}
                          className="aspect-square w-full"
                          fit="contain"
                        />
                        <figcaption className="font-mono text-[12px] leading-4 text-neutral-fg3">
                          {thumb.channelId}
                        </figcaption>
                      </figure>
                    ))}
                  </div>
                </Section>
              ) : null}

              <Section title={t("sheet.refusal")}>
                {r.refusal.refused ? (
                  <>
                    <p>{t("sheet.refusalStage", { stage: r.refusal.stage ?? none })}</p>
                    <p className="font-mono">
                      {t("sheet.refusalRules", { rules: r.refusal.ruleIds.join(", ") || none })}
                    </p>
                  </>
                ) : (
                  <p>{t("sheet.notRefused")}</p>
                )}
              </Section>

              {r.firstPass ? (
                <Section title={t("sheet.firstPass")}>
                  <p>
                    {t(`sheet.verdict.${r.firstPass.verdict}`)}.{" "}
                    {t("sheet.scores", { brand: score(r.firstPass.brandScore), slop: score(r.firstPass.slopScore) })}
                  </p>
                </Section>
              ) : null}

              {r.finalGate ? (
                <Section title={t("sheet.finalGate")}>
                  <p>
                    {t(`sheet.verdict.${r.finalGate.verdict}`)}.{" "}
                    {t("sheet.scores", { brand: score(r.finalGate.brandScore), slop: score(r.finalGate.slopScore) })}
                  </p>
                  {r.finalGate.hardGateFailures.length > 0 ? (
                    <p className="font-mono">
                      {t("sheet.hardGateFailures", { gates: r.finalGate.hardGateFailures.join(", ") })}
                    </p>
                  ) : null}
                  <p>
                    {t("sheet.fidelity", {
                      passed: r.fidelity.passedSubjects,
                      total: r.fidelity.generatedSubjects,
                    })}
                  </p>
                  <p>
                    {t("sheet.safety", {
                      severity: r.safety.maxSeverity ?? none,
                      discards: r.safety.discards,
                    })}
                  </p>
                </Section>
              ) : null}

              <Section title={t("sheet.judgment")}>
                {r.judgment ? (
                  <>
                    <p>
                      {t("sheet.judgmentScores", {
                        result: r.judgment.pass ? t("results.judgePass") : t("results.judgeFail"),
                        brand: score(r.judgment.brandScore),
                        slop: score(r.judgment.slopScore),
                      })}
                    </p>
                    <ul className="flex flex-col gap-0.5 text-caption">
                      {r.judgment.criteria.map((c) => (
                        <li key={c.criterionId}>
                          <span className="font-mono">
                            {t("sheet.criterion", { criterion: c.criterionId, score: c.score })}
                          </span>{" "}
                          <span className="text-neutral-fg3">{c.evidence}</span>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <p>{t("results.judgeNone")}</p>
                )}
              </Section>

              <Section title={t("sheet.humanLabels")}>
                {r.humanLabels.length === 0 ? (
                  <p>{t("sheet.noLabels")}</p>
                ) : (
                  <ul className="flex flex-col gap-1">
                    {r.humanLabels.map((label) => (
                      <li key={`${label.labelerId}-${label.at}`} className="flex flex-wrap items-center gap-2">
                        <Badge appearance="tint" color={label.pass ? "success" : "danger"}>
                          {label.pass ? t("labels.pass") : t("labels.fail")}
                        </Badge>
                        <span className="text-caption text-neutral-fg3">
                          {t("sheet.humanLabel", {
                            result: formatDateTime(label.at, locale),
                            labeler: label.labelerId,
                          })}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </Section>

              {r.runId ? (
                <div className="border-t border-neutral-stroke2 pt-3">
                  <Button asChild variant="outline">
                    <Link href={opsTraceHref(r.runId)}>
                      <Activity aria-hidden />
                      {t("sheet.openTrace")}
                    </Link>
                  </Button>
                </div>
              ) : null}
            </DrawerBody>
          </>
        ) : null}
      </DrawerContent>
    </Drawer>
  );
}
