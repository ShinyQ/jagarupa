import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { EngineProbeLauncher } from "@/components/images/engine-probe-launcher";
import { EngineSettingsForm } from "@/components/images/engine-settings-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { SHOP_SETTINGS_HREF } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("images.settings");
  return { title: t("title") };
}

/** "Mesin gambar" (005 US1, US5): engine settings plus the engine probe. */
export default async function EngineSettingsPage() {
  const t = await getTranslations("images.settings");
  const tSettings = await getTranslations("tenancy.settings");
  const [ctx, catalog] = await Promise.all([
    getTenantContext(),
    getEngineCatalog(),
  ]);

  return (
    <PageContainer size="md">
      <div className="pt-3">
        <Link
          href={SHOP_SETTINGS_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-[18px]" />
          {tSettings("title")}
        </Link>
      </div>
      <PageHeader
        title={t("title")}
        description={t("description")}
        className="pt-1 md:pt-1"
      />
      {ctx.ok && catalog.ok ? (
        <div className="flex flex-col gap-8">
          <EngineSettingsForm
            catalog={catalog.data}
            settings={ctx.data.tenant.settings}
            canEdit={ctx.data.permissions.includes("settings.update")}
            demo={ctx.data.demo}
          />
          <section aria-labelledby="engine-probe-heading">
            <Card className="p-4 md:p-5">
              <h2
                id="engine-probe-heading"
                className="text-subtitle font-semibold text-neutral-fg1"
              >
                {t("tryTitle")}
              </h2>
              <p className="mt-1 mb-4 text-caption text-neutral-fg3">
                {t("tryHint")}
              </p>
              <EngineProbeLauncher
                catalog={catalog.data}
                canStart={ctx.data.permissions.includes("runs.start")}
              />
            </Card>
          </section>
        </div>
      ) : (
        <ErrorState
          title={t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
