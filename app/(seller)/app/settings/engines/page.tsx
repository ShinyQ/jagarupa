import { getTranslations } from "next-intl/server";

import { EngineProbeLauncher } from "@/components/images/engine-probe-launcher";
import { EngineSettingsForm } from "@/components/images/engine-settings-form";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { NoticeChip } from "@/components/ui/notice-chip";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";

import { ACCOUNT_SHOP_HREF } from "../../account/account-links";

export async function generateMetadata() {
  const t = await getTranslations("images.settings");
  return { title: t("title") };
}

/** "Mesin gambar" (005 US1, US5): engine settings, then the engine probe. */
export default async function EngineSettingsPage() {
  const t = await getTranslations("images.settings");
  const tAccount = await getTranslations("seller.account");
  const [ctx, catalog] = await Promise.all([
    getTenantContext(),
    getEngineCatalog(),
  ]);
  const ok = ctx.ok && catalog.ok;
  const demo = ctx.ok && ctx.data.demo;
  const canEdit = ctx.ok && ctx.data.permissions.includes("settings.update");

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        back={{ href: ACCOUNT_SHOP_HREF, label: tAccount("title") }}
        title={t("title")}
        description={t("description")}
        meta={
          ok && (demo || !canEdit) ? (
            <NoticeChip>{demo ? t("demoNotice") : t("ownerOnly")}</NoticeChip>
          ) : undefined
        }
      />
      {ctx.ok && catalog.ok ? (
        <div className="flex flex-col gap-8">
          <EngineSettingsForm
            catalog={catalog.data}
            settings={ctx.data.tenant.settings}
            canEdit={canEdit}
            demo={ctx.data.demo}
          />
          <Card className="p-4 md:p-5">
            <section aria-labelledby="engine-probe-heading">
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
            </section>
          </Card>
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
