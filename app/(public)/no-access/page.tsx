import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { BrandMark } from "@/components/seller/brand-mark";
import { Button } from "@/components/ui/button";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { hasPlatformOps, OPS_HOME_HREF } from "@/lib/auth/ops";

export async function generateMetadata() {
  const t = await getTranslations("auth.noAccess");
  return { title: t("title") };
}

/** Shown when the signed-in person has no tenant (FR-011). No tenant data here. */
export default async function NoAccessPage({
  searchParams,
}: {
  searchParams: Promise<{ reason?: string }>;
}) {
  const { reason } = await searchParams;
  const suspended = reason === "suspended";
  const t = await getTranslations("auth.noAccess");
  const tc = await getTranslations("common");
  const session = await readSession();
  // A platform operator without a seller tenant lands in the operator area (016).
  if (!suspended && hasPlatformOps(session)) redirect(OPS_HOME_HREF);
  // Operators not on the seller allowlist continue to the operator area (013 T071).
  if (session?.platformOps && !session.activeTenantId && !suspended) {
    redirect("/ops/health");
  }

  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-neutral-fg1">
      <div className="flex items-center justify-end gap-2 px-3 py-2">
        <LanguageToggle />
        <ThemeToggle appearance="subtle" />
      </div>
      <main className="flex flex-1 items-start justify-center px-4 pt-4 pb-10 sm:items-center sm:pt-0">
        <div className="w-full max-w-[420px] rounded-lg border border-neutral-stroke2 bg-card p-6 sm:p-8">
          <div className="flex items-center gap-2">
            <BrandMark />
            <span className="text-subtitle font-semibold">
              {tc("appName")}
            </span>
          </div>
          <h1 className="mt-6 text-title2 font-semibold">
            {suspended ? t("suspendedTitle") : t("title")}
          </h1>
          <p className="mt-2 text-body text-neutral-fg1">
            {suspended ? t("suspendedBody") : t("body")}
          </p>
          <p className="mt-2 text-body text-neutral-fg2">{t("guidance")}</p>
          {session?.email ? (
            <p className="mt-4 text-caption text-neutral-fg3">
              {t("signedInAs", { email: session.email })}
            </p>
          ) : null}
          <form action={signOutAction} className="mt-6">
            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="min-h-11 w-full"
            >
              {session ? t("tryOther") : tc("signOut")}
            </Button>
          </form>
        </div>
      </main>
    </div>
  );
}
