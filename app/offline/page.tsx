import { getTranslations } from "next-intl/server";

import { WifiOff } from "lucide-react";

import { StatePage, StatePanel } from "@/components/public/state-page";

import { OfflineRetry } from "./offline-retry";

export async function generateMetadata() {
  const t = await getTranslations({ locale: "en", namespace: "common.offline" });
  return { title: t("title") };
}

/**
 * Offline fallback served by `public/sw.js`. It is cached once at install
 * time, so it shows both English (default) and Bahasa Indonesia (FR-028).
 */
export default async function OfflinePage() {
  const tId = await getTranslations({ locale: "id", namespace: "common.offline" });
  const tEn = await getTranslations({ locale: "en", namespace: "common.offline" });

  return (
    <StatePage>
      <StatePanel
        icon={WifiOff}
        tone="neutral"
        title={<span lang="en">{tEn("title")}</span>}
        actions={<OfflineRetry label={`${tEn("retry")} / ${tId("retry")}`} />}
      >
        <p lang="en">{tEn("body")}</p>
        <section
          lang="id"
          className="mt-4 border-t border-neutral-stroke2 pt-4"
        >
          <h2 className="text-subtitle text-neutral-fg1">{tId("title")}</h2>
          <p className="mt-1">{tId("body")}</p>
        </section>
      </StatePanel>
    </StatePage>
  );
}
