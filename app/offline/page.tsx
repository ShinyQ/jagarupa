import { getTranslations } from "next-intl/server";

import { StateSplit } from "@/components/public/state-page";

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
  const tId = await getTranslations({ locale: "id", namespace: "common" });
  const tEn = await getTranslations({ locale: "en", namespace: "common" });

  return (
    <StateSplit
      message={
        <>
          <p lang="en">{tEn("offline.panel")}</p>
          <p lang="id" className="mt-3 font-sans text-subtitle">
            {tId("offline.panel")}
          </p>
        </>
      }
      tileTag={tEn("exampleTag")}
      title={<span lang="en">{tEn("offline.title")}</span>}
      actions={
        <OfflineRetry
          label={`${tEn("offline.retry")} / ${tId("offline.retry")}`}
        />
      }
    >
      <p lang="en">{tEn("offline.body")}</p>
      <section lang="id" className="mt-4 border-t border-neutral-stroke2 pt-4">
        <h2 className="text-subtitle text-neutral-fg1">
          {tId("offline.title")}
        </h2>
        <p className="mt-1">{tId("offline.body")}</p>
      </section>
    </StateSplit>
  );
}
