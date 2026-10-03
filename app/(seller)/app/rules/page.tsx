import { Scale } from "lucide-react";
import { getFormatter, getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import {
  AskRulesButton,
  PlaybookAskProvider,
} from "@/components/rules/playbook-ask-provider";
import { RulesList } from "@/components/rules/rules-list";
import { badgeVariants } from "@/components/ui/badge";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { NoticeChip } from "@/components/ui/notice-chip";
import { getActiveRules } from "@/lib/actions/rules/getActiveRules";
import { getPackVersion } from "@/lib/actions/rules/getPackVersion";
import { RULES_BACK_HREF } from "@/lib/nav/seller-menu";
import type { PackView } from "@/lib/types/rules";

export async function generateMetadata() {
  const t = await getTranslations("rules.views");
  return { title: t("title") };
}

/**
 * "Aturan yang dicek" (008 US7, FR-063, T056; spec 017 polish): the packs a
 * pre-check would use today for the seller's shop and brand, grouped by
 * topic, read only. The advice disclaimer appears once, as a chip in the
 * header meta; rows carry only severity, title and rule ID.
 */
export default async function RulesPage() {
  const t = await getTranslations("rules");
  const tAccount = await getTranslations("seller.account");
  const format = await getFormatter();
  const active = await getActiveRules();
  const back = { href: RULES_BACK_HREF, label: tAccount("title") };

  if (!active.ok) {
    return (
      <PageContainer className="pb-24 md:pb-6">
        <PageHeader back={back} title={t("views.title")} />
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
  const chip = badgeVariants({ appearance: "tint", color: "neutral" });

  return (
    <PlaybookAskProvider>
      <PageContainer className="pb-24 md:pb-6">
        <PageHeader
          back={back}
          title={t("views.title")}
          description={t("views.description")}
          actions={<AskRulesButton variant="outline" />}
          meta={
            <>
              <NoticeChip icon={Scale} title={t("adviceHint")}>
                {t("advice")}
              </NoticeChip>
              <span className={chip}>
                {t("views.ruleCount", { count: resolved.ruleCount.total })}
              </span>
              {resolved.ruleCount.unverified > 0 ? (
                <span
                  className={badgeVariants({
                    appearance: "tint",
                    color: "warning",
                  })}
                >
                  {t("views.unverifiedCount", {
                    count: resolved.ruleCount.unverified,
                  })}
                </span>
              ) : null}
              {evaluationDate ? (
                <span className="text-caption text-neutral-fg3">
                  {t("views.evaluationDate", { date: evaluationDate })}
                </span>
              ) : null}
            </>
          }
        />
        <RulesList
          packs={packs}
          lead={
            resolved.warnings.length > 0 ? (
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
            ) : null
          }
        >
          <section
            aria-labelledby="packs-title"
            className="flex flex-col gap-2"
          >
            <h2
              id="packs-title"
              className="px-1 text-caption font-semibold text-neutral-fg3"
            >
              {t("views.packsTitle")}
            </h2>
            <ul className="flex flex-col divide-y divide-neutral-stroke2 rounded-lg border border-neutral-stroke2 bg-card">
              {resolved.packs.map((pack) => (
                <li
                  key={pack.packId}
                  className="flex min-h-12 flex-wrap items-center gap-x-3 gap-y-1.5 px-4 py-2.5"
                >
                  <span className="min-w-0 flex-1 font-mono text-caption break-all text-neutral-fg1">
                    {pack.packId}
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    {pack.version ? (
                      <span className={chip}>
                        {t("views.packVersion", { version: pack.version })}
                      </span>
                    ) : null}
                    {!pack.resolved ? (
                      <span
                        className={badgeVariants({
                          appearance: "outline",
                          color: "neutral",
                        })}
                      >
                        {t("views.unresolved")}
                      </span>
                    ) : null}
                    {pack.lagging ? (
                      <span
                        className={badgeVariants({
                          appearance: "tint",
                          color: "warning",
                        })}
                      >
                        {t("views.lagging")}
                      </span>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
            <p className="px-1 text-caption text-neutral-fg3">
              {t("views.readOnly")}
            </p>
          </section>
        </RulesList>
      </PageContainer>
    </PlaybookAskProvider>
  );
}
