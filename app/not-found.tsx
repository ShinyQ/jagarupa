import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Compass, Home } from "lucide-react";

import { Button } from "@/components/ui/button";

export default async function NotFound() {
  const t = await getTranslations("common.notFound");
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-neutral-fg1">
      <div className="flex w-full max-w-[440px] flex-col items-center rounded-lg border border-neutral-stroke2 bg-neutral-bg1 px-6 py-11 text-center sm:px-11">
        <Compass
          className="size-12 text-brand-foreground"
          strokeWidth={1.25}
          aria-hidden
        />
        <p className="mt-4 font-mono text-caption text-neutral-fg3 tabular-nums">
          {t("code")}
        </p>
        <h1 className="mt-1 text-title2 font-semibold">{t("title")}</h1>
        <p className="mt-2 max-w-sm text-body text-neutral-fg2">{t("body")}</p>
        <div className="mt-6">
          <Button asChild variant="primary" size="lg">
            <Link href="/app">
              <Home aria-hidden />
              {t("home")}
            </Link>
          </Button>
        </div>
      </div>
    </main>
  );
}
