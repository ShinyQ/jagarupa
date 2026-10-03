import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, Repeat } from "lucide-react";

import { ReplaysList } from "@/components/campaign/replays-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { listCampaignReplays } from "@/lib/actions/campaign/replays.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { STUDIO_HREF } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("replays");
  return { title: t("title") };
}

/** Pinned campaign replays (US9, T074). */
export default async function StudioReplaysPage() {
  const t = await getTranslations("replays");
  const [ctx, list] = await Promise.all([getTenantContext(), listCampaignReplays()]);
  const permissions = ctx.ok ? ctx.data.permissions : [];
  const demo = ctx.ok ? ctx.data.demo : false;
  const canPlay = permissions.includes("runs.start");

  return (
    <PageContainer size="md" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href={STUDIO_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("title")}
        description={t("description")}
        meta={
          list.ok ? (
            <span className="text-caption text-neutral-fg3 tabular-nums">
              {t("limit", { count: list.data.items.length, limit: list.data.limit })}
            </span>
          ) : null
        }
      />
      <div className="flex flex-col gap-3">
        <MessageBar intent="info" layout="multiline">
          {t("note")}
        </MessageBar>
        {demo ? <p className="text-caption text-neutral-fg3">{t("demoNote")}</p> : null}
        {!list.ok ? (
          <ErrorState
            title={t("loadError")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        ) : list.data.items.length === 0 ? (
          <EmptyState
            icon={Repeat}
            title={t("emptyTitle")}
            description={t("emptyBody")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        ) : (
          <ReplaysList items={list.data.items} canPlay={canPlay} canManage={!demo && canPlay} />
        )}
      </div>
    </PageContainer>
  );
}
