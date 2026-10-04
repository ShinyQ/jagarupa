import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { Link2Off } from "lucide-react";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { StatePanel } from "@/components/public/state-page";
import { RateFlow } from "@/components/rate/rate-flow";
import { BrandLockup } from "@/components/seller/brand-mark";
import { getStudySession } from "@/lib/actions/study/get-session";
import { STUDY_TOKEN_PATTERN } from "@/lib/types/eval";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("rate");
  // The token lives in the URL: keep it out of indexes and referrers.
  return { title: t("metaTitle"), robots: { index: false, follow: false }, referrer: "no-referrer" };
}

/**
 * Public rating page for one invite link (US6, FR-053, FR-054). No session:
 * the opaque token is the only credential and goes to the api as
 * `X-JR-Study-Token` through a Server Action. Unknown, expired and revoked
 * links all get the same neutral message.
 */
export default async function RatePage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const t = await getTranslations("rate");
  const te = await getTranslations("errors");
  const session = STUDY_TOKEN_PATTERN.test(token) ? await getStudySession(token) : null;

  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-neutral-fg1">
      <header className="flex min-h-14 items-center justify-between gap-2 px-4 py-2 sm:px-6">
        <BrandLockup />
        <div className="flex items-center gap-1">
          <LanguageToggle />
          <ThemeToggle appearance="subtle" />
        </div>
      </header>
      <main className="mx-auto w-full max-w-[560px] flex-1 px-4 pt-2 pb-10">
        {session?.ok ? (
          <div className="rounded-lg border border-neutral-stroke2 bg-card p-5 sm:p-6">
            <RateFlow token={token} initial={session.data} />
          </div>
        ) : (
          <StatePanel icon={Link2Off} tone="neutral" title={t("invalid.title")} className="py-16">
            <p>
              {session && !session.ok && session.error.code === "RATE_LIMITED"
                ? te("RATE_LIMITED")
                : te("STUDY_LINK_INVALID")}
            </p>
          </StatePanel>
        )}
      </main>
    </div>
  );
}
