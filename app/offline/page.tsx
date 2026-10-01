import { getTranslations } from "next-intl/server";

import { WifiOff } from "lucide-react";

import { BrandMark } from "@/components/seller/brand-mark";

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
    <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-neutral-fg1">
      <div className="w-full max-w-[420px] rounded-lg border border-neutral-stroke2 bg-card p-6 text-center sm:p-8">
        <div className="flex justify-center">
          <BrandMark />
        </div>
        <WifiOff
          aria-hidden
          strokeWidth={1.25}
          className="mx-auto mt-6 size-12 text-neutral-fg3"
        />
        <section lang="en" className="mt-4">
          <h1 className="text-title2 font-semibold">{tEn("title")}</h1>
          <p className="mt-2 text-body text-neutral-fg2">{tEn("body")}</p>
        </section>
        <section lang="id" className="mt-4 border-t border-neutral-stroke2 pt-4">
          <h2 className="text-subtitle font-semibold">{tId("title")}</h2>
          <p className="mt-2 text-body text-neutral-fg2">{tId("body")}</p>
        </section>
        <OfflineRetry label={`${tEn("retry")} / ${tId("retry")}`} />
      </div>
    </main>
  );
}
