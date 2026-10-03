import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Palette } from "lucide-react";

import { BrandTabs } from "@/components/brand/brand-tabs";
import { BrandbookDownload } from "@/components/brand/brandbook-download";
import { KitActions } from "@/components/brand/kit-actions";
import { KitCard } from "@/components/brand/kit-card";
import { ReminderChips } from "@/components/brand/reminder-chips";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getKitVersion } from "@/lib/actions/brand/versions.actions";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("brand");
  return { title: t("title") };
}

function intParam(value: string | string[] | undefined): number | null {
  const raw = Array.isArray(value) ? value[0] : value;
  if (!raw || !/^[1-9][0-9]{0,5}$/.test(raw)) return null;
  return Number(raw);
}

/**
 * Brand home (T024, T043): the active kit card in read mode with "Ubah",
 * "Buat ulang", history, regulated data and the brand book; empty state to
 * setup when there is no kit; `?version=n` views an older version.
 */
export default async function BrandPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const t = await getTranslations("brand");
  const status = await getBrand();

  if (!status.ok) {
    return (
      <PageContainer size="lg" className="pb-24 md:pb-6">
        <PageHeader title={t("title")} description={t("description")} />
        <BrandTabs />
        <MessageBar className="mt-4" intent="error">
          {t("page.loadError")}
        </MessageBar>
      </PageContainer>
    );
  }

  const brand = status.data;
  const confirmed = intParam(params.confirmed);
  const requested = intParam(params.version);
  const shownVersion = requested ?? brand.activeVersion;
  const version = shownVersion ? await getKitVersion(shownVersion) : null;
  const viewingOld =
    requested !== null && brand.activeVersion !== null && requested !== brand.activeVersion;
  const primaryLink = cn(buttonVariants({ variant: "primary", size: "lg" }), "min-h-11");
  const outlineLink = cn(buttonVariants({ variant: "outline" }), "min-h-11");

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
        meta={
          brand.activeVersion ? (
            <p className="inline-flex h-7 items-center rounded-full bg-status-success-bg px-3 text-caption font-semibold text-status-success-fg tabular-nums">
              {t("page.activeVersion", { version: brand.activeVersion })}
            </p>
          ) : undefined
        }
      />
      <BrandTabs />

      <div className="mt-4 flex flex-col gap-3 empty:hidden">
        {confirmed ? (
          <MessageBar intent="success">
            {t("review.confirmed", { version: confirmed })}
          </MessageBar>
        ) : null}
        {brand.activeKitRunId ? (
          <MessageBar
            intent="info"
            layout="multiline"
            actions={
              <Link
                href={`/app/brand/review?run=${brand.activeKitRunId}`}
                className={outlineLink}
              >
                {t("page.openRun")}
              </Link>
            }
          >
            {t("page.runningBanner")}
          </MessageBar>
        ) : null}
        {brand.draft && !brand.activeKitRunId ? (
          <MessageBar
            intent="info"
            layout="multiline"
            actions={
              <Link href="/app/brand/review" className={outlineLink}>
                {t("page.openDraft")}
              </Link>
            }
          >
            {t("page.draftBanner")}
            {brand.draft.warningCount > 0
              ? ` ${t("page.draftWarnings", { count: brand.draft.warningCount })}`
              : ""}
          </MessageBar>
        ) : null}
        <ReminderChips reminders={brand.regulatedReminders ?? []} />
      </div>

      <div className="mt-4 flex flex-col gap-4 md:gap-5">
        {!brand.activeVersion ? (
          brand.activeKitRunId || brand.draft ? null : (
            <EmptyState
              icon={Palette}
              title={t("page.emptyTitle")}
              description={t("page.emptyBody")}
              action={
                <Link href="/app/brand/setup" className={primaryLink}>
                  {t("page.emptyAction")}
                </Link>
              }
              className="rounded-lg border border-neutral-stroke2 bg-card py-12"
            />
          )
        ) : !version?.ok ? (
          <MessageBar intent="error">{t("page.loadError")}</MessageBar>
        ) : (
          <>
            {viewingOld ? (
              <MessageBar
                intent="info"
                layout="multiline"
                actions={
                  <Link href="/app/brand" className={outlineLink}>
                    {t("history.backToActive")}
                  </Link>
                }
              >
                {t("history.viewing", { version: version.data.version })}
              </MessageBar>
            ) : (
              <KitActions hasDraft={!!brand.draft} />
            )}
            <KitCard
              data={{
                profile: version.data.kit.profile,
                rubric: version.data.kit.rubric,
                rulesPacks: version.data.kit.rulesPacks ?? [],
                links: version.data.links ?? {},
              }}
            />
            <BrandbookDownload version={version.data.version} />
            {!viewingOld ? (
              <p className="text-caption text-neutral-fg3 tabular-nums">
                {t("page.runsLeft", { count: brand.kitRunsRemaining24h })}
              </p>
            ) : null}
          </>
        )}
      </div>
    </PageContainer>
  );
}
