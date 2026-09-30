import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { VoiceSettings } from "@/components/campaign/voice/voice-settings";
import { SettingsForm } from "@/components/tenancy/settings-form";
import { ErrorState } from "@/components/ui/error-state";
import { getSettingsData } from "@/lib/actions/tenancy/settings.actions";
import { getVoiceOptions } from "@/lib/actions/voice/voice.actions";

export async function generateMetadata() {
  const t = await getTranslations("tenancy.settings");
  return { title: t("title") };
}

export default async function SettingsPage() {
  const t = await getTranslations("tenancy.settings");
  const tAccount = await getTranslations("seller.account");
  const [data, voice] = await Promise.all([getSettingsData(), getVoiceOptions()]);

  return (
    <PageContainer size="sm">
      <div className="pt-3">
        <Link
          href="/app/account"
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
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
      {voice.ok && voice.data.disabledReason !== "feature_off" ? (
        <VoiceSettings options={voice.data} demo={data.ok ? data.data.demo : false} />
      ) : null}
    </PageContainer>
  );
}
