import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { buildDisplayFindings, fixHref, fixSummary, pickShownVerdict } from "@/components/guardian/guardian-model";
import { PackGrid, type PackExtras } from "@/components/listing-pack/pack-grid";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";
import { getGuardianReport } from "@/lib/actions/guardian/get-guardian-report";
import { getListingPack } from "@/lib/actions/listing-pack/listing-pack.actions";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("listingPack");
  return { title: t("title") };
}

/** "9:16" or "1.91:1" -> "9 / 16"; null when unusable. */
function cssRatio(ratio: string | undefined): string | null {
  const match = ratio?.match(/^(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)$/);
  return match ? `${match[1]} / ${match[2]}` : null;
}

/**
 * Listing pack of a campaign run (009 US3, T043; 017 B5): every channel of
 * the brief at its real aspect ratio (a "not made in this run" card for a
 * chosen channel the pack does not carry), captions in a sticky rail, and a
 * slim amber bar with "Fix N things" while the files are locked. The brief,
 * the channel ratios and the Guardian findings are read only for display.
 */
export default async function ListingPackPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("listingPack");
  const locale = await getLocale();
  const [pack, detail, options, report] = await Promise.all([
    getListingPack(id, locale === "en" ? "en" : "id"),
    getCampaignRun(id),
    getCampaignOptions(),
    getGuardianReport(id),
  ]);

  const ratios: Record<string, string> = {};
  if (options.ok) {
    for (const channel of options.data.channels) {
      const ratio = cssRatio(channel.ratio);
      if (ratio) ratios[channel.id] = ratio;
    }
  }
  let fix: PackExtras["fix"] = null;
  if (report.ok) {
    const candidateId = detail.ok ? (detail.data.result?.candidateId ?? null) : null;
    const summary = fixSummary(buildDisplayFindings(report.data, pickShownVerdict(report.data, candidateId)));
    if (summary.count > 0) fix = { count: summary.count, href: fixHref(id, summary.step) };
  } else if (detail.ok && detail.data.result?.findings) {
    const { blocker, major } = detail.data.result.findings;
    if (blocker + major > 0) fix = { count: blocker + major, href: fixHref(id, 3) };
  }
  const extras: PackExtras = {
    briefChannels: detail.ok ? detail.data.brief.channels : [],
    ratios,
    fix,
  };

  return (
    <PageContainer className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href={studioRunHref(id)}
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader title={t("title")} description={t("intro")} className="pt-1 md:pt-1" />
      {pack.ok ? (
        <PackGrid pack={pack.data} extras={extras} />
      ) : (
        <ErrorState
          title={pack.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
