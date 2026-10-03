import Link from "next/link";

import { getTranslations } from "next-intl/server";

import { CampaignDetail } from "@/components/campaign-library/campaign-detail";
import { campaignName } from "@/components/campaign-library/campaign-meta";
import { PageContainer } from "@/components/layout/page-container";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { getLibraryCampaign } from "@/lib/actions/campaign-library/detail.actions";
import { loadCampaignFilterOptions } from "@/lib/campaign-library/filter-options";
import { labelsFromOptions } from "@/lib/campaign-library/filters";
import { localizeError } from "@/lib/i18n/error-message";
import { CAMPAIGNS_HREF } from "@/lib/nav/seller-menu";

type Params = Promise<{ campaignId: string }>;

export async function generateMetadata({ params }: { params: Params }) {
  const { campaignId } = await params;
  const t = await getTranslations("campaignLibrary");
  const detail = await getLibraryCampaign(campaignId);
  return { title: detail.ok ? campaignName(detail.data.campaign) : t("title") };
}

/** Campaign detail (011 US3 scenario 5, FR-037). Other tenants' campaigns read as not found. */
export default async function CampaignDetailPage({
  params,
}: {
  params: Params;
}) {
  const { campaignId } = await params;
  const t = await getTranslations("campaignLibrary");
  const te = await getTranslations("errors");
  const [detail, options] = await Promise.all([
    getLibraryCampaign(campaignId),
    loadCampaignFilterOptions(),
  ]);

  if (!detail.ok) {
    const missing =
      detail.error.code === "CAMPAIGN_LIBRARY_NOT_FOUND" ||
      detail.error.code === "NOT_FOUND";
    return (
      <PageContainer size="lg">
        <ErrorState
          title={
            missing ? localizeError(te, detail.error) : t("detail.loadError")
          }
          description={null}
          className="rounded-lg border border-neutral-stroke2 bg-card"
          retry={
            <Link
              href={CAMPAIGNS_HREF}
              className={buttonVariants({ variant: "primary" })}
            >
              {t("detail.back")}
            </Link>
          }
        />
      </PageContainer>
    );
  }

  return (
    <PageContainer size="xl">
      <CampaignDetail
        detail={detail.data}
        labels={labelsFromOptions(options)}
        auditHref={null}
      />
    </PageContainer>
  );
}
