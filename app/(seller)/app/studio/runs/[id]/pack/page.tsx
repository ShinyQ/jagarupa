import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PackGrid } from "@/components/listing-pack/pack-grid";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { getListingPack } from "@/lib/actions/listing-pack/listing-pack.actions";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("listingPack");
  return { title: t("title") };
}

/** Listing pack of a campaign run (009 US3, T043): previews, checks, captions, export. */
export default async function ListingPackPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("listingPack");
  const locale = await getLocale();
  const pack = await getListingPack(id, locale === "en" ? "en" : "id");

  return (
    <PageContainer size="xl" className="pb-24 md:pb-6">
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
        <PackGrid pack={pack.data} />
      ) : (
        <ErrorState
          title={pack.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
