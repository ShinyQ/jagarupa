"use client";

import { type ReactNode, useState } from "react";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { ArrowLeft, CheckCircle2, FileText, Search } from "lucide-react";

import { Button, buttonVariants } from "@/components/ui/button";
import { Tag } from "@/components/ui/tag";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { formatDate } from "@/lib/i18n/format";
import { CAMPAIGNS_HREF } from "@/lib/nav/seller-menu";
import type { CampaignAsset, CampaignDetail as Detail } from "@/lib/types/campaign-library";
import { cn } from "@/lib/utils";

import { ChannelTags } from "./campaign-card";
import { appLocale, campaignName, channelName, occasionName, scoreText } from "./campaign-meta";
import { ReuseStyleButton } from "./reuse-style-button";
import { SimilarStrip } from "./similar-strip";

function byChannel(assets: CampaignAsset[], order: string[]): Array<[string, CampaignAsset[]]> {
  const groups = new Map<string, CampaignAsset[]>();
  for (const id of order) groups.set(id, []);
  for (const asset of assets) {
    groups.set(asset.channelId, [...(groups.get(asset.channelId) ?? []), asset]);
  }
  return [...groups.entries()].filter(([, items]) => items.length > 0);
}

function SummaryRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-caption text-neutral-fg3">{label}</dt>
      <dd className="min-w-0 text-body text-neutral-fg1">{children}</dd>
    </div>
  );
}

/**
 * Campaign detail (FR-037): approved assets per channel with final scores,
 * the brief summary, approval date and approver role, "Mirip ini",
 * "Pakai gayanya" and, for the owner, the audit record link.
 */
export function CampaignDetail({
  detail,
  labels,
  auditHref,
}: {
  detail: Detail;
  labels: CampaignLabels;
  /** 010 audit record route; null while that route does not exist. */
  auditHref: string | null;
}) {
  const t = useTranslations("campaignLibrary");
  const locale = appLocale(useLocale());
  const [similarFor, setSimilarFor] = useState<string | null>(null);
  const { campaign, brief, actions } = detail;
  const name = campaignName(campaign);
  const goalKey = `goal.${brief.goal || campaign.goal}`;
  const occasion = occasionName(labels, brief.occasion || campaign.occasion);
  const channelIds = brief.channelIds.length > 0 ? brief.channelIds : campaign.channelIds;
  const groups = byChannel(detail.assets, channelIds);

  return (
    <div className="flex flex-col gap-5">
      <Link
        href={CAMPAIGNS_HREF}
        className="inline-flex min-h-11 items-center gap-1.5 self-start rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
        {t("detail.back")}
      </Link>

      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="min-w-0 text-title2 font-semibold break-words text-neutral-fg1">{name}</h1>
          <Tag variant="success">
            <CheckCircle2 aria-hidden />
            {t("card.approved")}
          </Tag>
        </div>
        {campaign.label && campaign.label !== name ? (
          <p className="text-body text-neutral-fg2">{campaign.label}</p>
        ) : null}
      </header>

      <section
        aria-labelledby="campaign-summary"
        className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
      >
        <h2 id="campaign-summary" className="text-subtitle font-semibold text-neutral-fg1">
          {t("detail.summary")}
        </h2>
        <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <SummaryRow label={t("detail.goal")}>
            {t.has(goalKey) ? t(goalKey) : brief.goal || campaign.goal}
          </SummaryRow>
          <SummaryRow label={t("detail.occasion")}>{occasion ?? t("card.noOccasion")}</SummaryRow>
          <SummaryRow label={t("detail.product")}>{campaign.productName || "-"}</SummaryRow>
          <SummaryRow label={t("detail.channels")}>
            <ChannelTags channelIds={channelIds} labels={labels} max={8} />
          </SummaryRow>
          <SummaryRow label={t("detail.approvedAt")}>
            <span className="tabular-nums">{formatDate(campaign.approvedAt, locale)}</span>
          </SummaryRow>
          <SummaryRow label={t("detail.approver")}>
            {detail.approverRoles.length > 0
              ? detail.approverRoles.map((role) => t(`detail.role.${role}`)).join(", ")
              : "-"}
          </SummaryRow>
          <SummaryRow label={t("detail.bestScore")}>
            <span className="font-mono tabular-nums">{scoreText(campaign.bestFinalScore)}</span>
          </SummaryRow>
        </dl>
        {actions.canViewAudit && auditHref ? (
          <Link
            href={auditHref}
            className={cn(buttonVariants({ variant: "outline" }), "min-h-11 self-start")}
          >
            <FileText aria-hidden />
            {t("detail.audit")}
          </Link>
        ) : null}
      </section>

      <section aria-labelledby="campaign-assets" className="flex flex-col gap-4">
        <h2 id="campaign-assets" className="text-subtitle font-semibold text-neutral-fg1">
          {t("detail.assets")}
        </h2>
        {groups.length === 0 ? (
          <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
            {t("detail.noAssets")}
          </p>
        ) : null}
        {groups.map(([channelId, assets]) => {
          const channel = channelName(labels, channelId);
          const selected = assets.find((a) => a.assetId === similarFor) ?? null;
          return (
            <div
              key={channelId}
              className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
            >
              <h3 className="text-body font-semibold text-neutral-fg1">{channel}</h3>
              <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {assets.map((asset) => {
                  const ratio =
                    asset.width > 0 && asset.height > 0
                      ? `${asset.width} / ${asset.height}`
                      : "1 / 1";
                  return (
                    <li key={asset.assetId} className="flex flex-col gap-2">
                      <figure className="flex flex-col gap-1.5">
                        <div
                          className="overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3"
                          style={{ aspectRatio: ratio }}
                        >
                          {asset.url ? (
                            // Short-lived read link; next/image would cache it.
                            <img
                              src={asset.url}
                              alt={asset.altText.trim() || t("detail.assetAlt", { channel })}
                              loading="lazy"
                              decoding="async"
                              referrerPolicy="no-referrer"
                              className="size-full object-contain"
                            />
                          ) : null}
                        </div>
                        <figcaption className="text-caption text-neutral-fg2 tabular-nums">
                          {t("detail.score", { score: scoreText(asset.finalScore) })}
                        </figcaption>
                      </figure>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          className="min-h-11"
                          aria-pressed={similarFor === asset.assetId}
                          aria-label={t("detail.similarFor", { channel })}
                          onClick={() => setSimilarFor(asset.assetId)}
                        >
                          <Search aria-hidden />
                          {t("similar.action")}
                        </Button>
                        <ReuseStyleButton
                          baseAssetId={asset.baseAssetId}
                          canReuseStyle={actions.canReuseStyle}
                        />
                      </div>
                    </li>
                  );
                })}
              </ul>
              {selected ? (
                <SimilarStrip key={selected.assetId} assetId={selected.assetId} labels={labels} autoStart />
              ) : null}
            </div>
          );
        })}
      </section>
    </div>
  );
}
