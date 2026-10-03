import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { SettingsForm } from "@/components/tenancy/settings-form";
import { ErrorState } from "@/components/ui/error-state";
import { getSettingsData } from "@/lib/actions/tenancy/settings.actions";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("tenancy.settings");
  return { title: t("title") };
}

export default async function SettingsPage() {
  const t = await getTranslations("tenancy.settings");
  const tAccount = await getTranslations("seller.account");
  const data = await getSettingsData();

  return (
    <PageContainer size="sm">
      <div className="pt-3">
        <Link
          href="/app/account"
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-[18px]" />
          {tAccount("title")}
        </Link>
      </div>
      <PageHeader
        title={t("title")}
        description={t("description")}
        className="pt-1 md:pt-1"
      />
      {data.ok ? (
        <SettingsForm
          settings={data.data.tenant.settings}
          canEdit={data.data.canEdit}
          demo={data.data.demo}
        />
      ) : (
        <ErrorState
          title={t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
