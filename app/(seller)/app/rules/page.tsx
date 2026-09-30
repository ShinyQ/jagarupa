import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getFormatter, getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { AdviceLabel } from "@/components/rules/advice-label";
import {
  AskRulesButton,
  PlaybookAskProvider,
} from "@/components/rules/playbook-ask-provider";
import { RulesList } from "@/components/rules/rules-list";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getActiveRules } from "@/lib/actions/rules/getActiveRules";
import { getPackVersion } from "@/lib/actions/rules/getPackVersion";
import { RULES_BACK_HREF } from "@/lib/nav/seller-menu";
import type { PackView } from "@/lib/types/rules";

export async function generateMetadata() {
  const t = await getTranslations("rules.views");
  return { title: t("title") };
}

/**
 * "Aturan yang dicek" (008 US7, FR-063, T056): the packs a pre-check would use
 * today for the seller's shop and brand, grouped by topic, read only, with the
 * advice label once at the top and a "Tanya aturan" entry.
 */
export default async function RulesPage() {
  const t = await getTranslations("rules");
  const tAccount = await getTranslations("seller.account");
  const format = await getFormatter();
  const active = await getActiveRules();

  const back = (
    <div className="pt-3">
      <Link
        href={RULES_BACK_HREF}
        className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
        {tAccount("title")}
      </Link>
    </div>
  );

  if (!active.ok) {
    return (
      <PageContainer size="md" className="pb-24 md:pb-6">
        {back}
        <PageHeader title={t("views.title")} className="pt-1 md:pt-1" />
        <ErrorState
          title={t("views.loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  const resolved = active.data;
  const packResults = await Promise.all(
    resolved.packs
      .filter(
        (pack) => pack.resolved && pack.version && pack.layer !== "channel",
      )
      .map((pack) => {
        const [namespace, name] = pack.packId.split("/");
        return getPackVersion(namespace ?? "", name ?? "", pack.version ?? 0);
      }),
  );
  const packs: PackView[] = packResults.flatMap((r) => (r.ok ? [r.data] : []));
  const evaluationDate = /^\d{4}-\d{2}-\d{2}$/.test(resolved.evaluationDate)
    ? format.dateTime(new Date(`${resolved.evaluationDate}T00:00:00+07:00`), {
        day: "numeric",
        month: "long",
        year: "numeric",
        timeZone: "Asia/Jakarta",
      })
    : null;

  return (
    <PlaybookAskProvider>
      <PageContainer size="md" className="pb-24 md:pb-6">
        {back}
        <PageHeader
          title={t("views.title")}
          description={t("views.description")}
          className="pt-1 md:pt-1"
          actions={<AskRulesButton variant="outline" />}
        />
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4">
            <AdviceLabel withHint />
            <p className="text-caption text-neutral-fg2">
              {t("views.readOnly")}
            </p>
            <p className="flex flex-wrap gap-x-3 text-caption text-neutral-fg3">
              {evaluationDate ? (
                <span>
                  {t("views.evaluationDate", { date: evaluationDate })}
                </span>
              ) : null}
              <span>
                {t("views.ruleCount", { count: resolved.ruleCount.total })}
              </span>
              {resolved.ruleCount.unverified > 0 ? (
                <span>
                  {t("views.unverifiedCount", {
                    count: resolved.ruleCount.unverified,
                  })}
                </span>
              ) : null}
            </p>
          </div>

          {resolved.warnings.length > 0 ? (
            <MessageBar
              intent="info"
              title={t("warnings.title")}
              layout="multiline"
            >
              <ul className="flex flex-col gap-0.5">
                {[...new Set(resolved.warnings.map((w) => w.code))].map(
                  (code) => (
                    <li key={code}>{t(`warnings.${code}`)}</li>
                  ),
                )}
              </ul>
            </MessageBar>
          ) : null}

          <RulesList packs={packs} />

          <section
            aria-labelledby="packs-title"
            className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4"
          >
            <h2
              id="packs-title"
              className="text-subtitle font-semibold text-neutral-fg1"
            >
              {t("views.packsTitle")}
            </h2>
            <ul className="flex flex-col divide-y divide-neutral-stroke2">
              {resolved.packs.map((pack) => (
                <li
                  key={pack.packId}
                  className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-caption"
                >
                  <span className="font-mono text-neutral-fg1">
                    {pack.packId}
                  </span>
                  {pack.version ? (
                    <span className="text-neutral-fg2">
                      {t("views.packVersion", { version: pack.version })}
                    </span>
                  ) : null}
                  {!pack.resolved ? (
                    <span className="text-neutral-fg3">
                      {t("views.unresolved")}
                    </span>
                  ) : null}
                  {pack.lagging ? (
                    <span className="text-status-warning-fg">
                      {t("views.lagging")}
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          </section>
        </div>
      </PageContainer>
    </PlaybookAskProvider>
  );
}
