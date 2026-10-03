import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { KitSetupForm } from "@/components/brand/kit-setup-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getKitSuggestions } from "@/lib/actions/brand/suggestions.actions";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("brand.setup");
  return { title: t("title") };
}

/** Setup screen (T036, US1): `?noLogo=1` starts from the wordmark choice. */
export default async function BrandSetupPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const preferNoLogo = params.noLogo === "1";
  const t = await getTranslations("brand");
  const [suggestions, status] = await Promise.all([getKitSuggestions(), getBrand()]);
  const firstRun =
    status.ok && status.data.latestVersion === 0 && !status.data.draft;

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
        title={t("setup.title")}
        description={t("setup.description")}
      />
      {suggestions.ok ? (
        <KitSetupForm
          suggestions={suggestions.data}
          firstRun={firstRun}
          preferNoLogo={preferNoLogo}
        />
      ) : (
        <MessageBar intent="error">{t("setup.loadError")}</MessageBar>
      )}
    </PageContainer>
  );
}
