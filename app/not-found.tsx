import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Home } from "lucide-react";

import { StateSplit } from "@/components/public/state-page";
import { Button } from "@/components/ui/button";

export default async function NotFound() {
  const t = await getTranslations("common");
  return (
    <StateSplit
      message={t("notFound.panel")}
      tileTag={t("exampleTag")}
      eyebrow={t("notFound.code")}
      title={t("notFound.title")}
      actions={
        <Button asChild variant="primary" size="lg" className="w-full">
          <Link href="/app">
            <Home aria-hidden />
            {t("notFound.home")}
          </Link>
        </Button>
      }
    >
      <p>{t("notFound.body")}</p>
    </StateSplit>
  );
}
