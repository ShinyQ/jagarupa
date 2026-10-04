import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { LogOut } from "lucide-react";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { StateSplit } from "@/components/public/state-page";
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

  return (
    <StateSplit
      message={suspended ? t("panelSuspended") : t("panel")}
      tileTag={tc("exampleTag")}
      topEnd={
        <>
          <LanguageToggle />
          <ThemeToggle appearance="subtle" />
        </>
      }
      title={suspended ? t("suspendedTitle") : t("title")}
      actions={
        <form action={signOutAction}>
          <Button type="submit" variant="primary" size="lg" className="w-full">
            <LogOut aria-hidden />
            {session ? t("tryOther") : tc("signOut")}
          </Button>
        </form>
      }
    >
      <p className="text-neutral-fg1">
        {suspended ? t("suspendedBody") : t("body")}
      </p>
      <p>{t("guidance")}</p>
      {session?.email ? (
        <p className="mt-2 inline-flex max-w-full items-center self-start rounded-full bg-neutral-bg3 px-3 py-1 text-caption break-all text-neutral-fg2">
          {t("signedInAs", { email: session.email })}
        </p>
      ) : null}
    </StateSplit>
  );
}
