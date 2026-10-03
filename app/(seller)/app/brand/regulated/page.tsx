import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { RegulatedForm } from "@/components/brand/regulated-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { getRegulatedProfile } from "@/lib/actions/brand/regulated.actions";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("brand.regulated");
  return { title: t("title") };
}

/** Halal and registration data (T051, US4): advice, not legal clearance. */
export default async function BrandRegulatedPage() {
  const t = await getTranslations("brand");
  const [ctx, profile, skus, assets] = await Promise.all([
    getTenantContext(),
    getRegulatedProfile(),
    listSkuClusters(),
    listLibraryAssets({ limit: 30 }),
  ]);

  const products = skus.ok ? skus.data.map((s) => ({ id: s.id, name: s.name })) : [];
  const photos = assets.ok
    ? assets.data.items.map((a) => ({ id: a.id, thumb: a.thumb ?? null }))
    : [];

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href="/app/brand"
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("regulated.title")}
        description={t("regulated.description")}
      />
      {profile.ok ? (
        <RegulatedForm
          initial={profile.data}
          products={products}
          photos={photos}
          demo={ctx.ok ? ctx.data.demo : false}
        />
      ) : (
        <MessageBar intent="error">{t("regulated.loadError")}</MessageBar>
      )}
    </PageContainer>
  );
}
