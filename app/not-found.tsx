import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Compass, Home } from "lucide-react";

import { StatePage, StatePanel } from "@/components/public/state-page";
import { Button } from "@/components/ui/button";

export default async function NotFound() {
  const t = await getTranslations("common.notFound");
  return (
    <StatePage>
      <StatePanel
        icon={Compass}
        tone="brand"
        eyebrow={t("code")}
        title={t("title")}
        actions={
          <Button
            asChild
            variant="primary"
            size="lg"
            className="w-full sm:w-auto"
          >
            <Link href="/app">
              <Home aria-hidden />
              {t("home")}
            </Link>
          </Button>
        }
      >
        <p>{t("body")}</p>
      </StatePanel>
    </StatePage>
  );
}
