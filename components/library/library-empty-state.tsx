import { useTranslations } from "next-intl";
import Link from "next/link";

import { ImagePlus } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/utils";

/** Empty library (FR-031): what to upload, one example, one upload action. */
export function LibraryEmptyState({ canUpload }: { canUpload: boolean }) {
  const t = useTranslations("library.empty");
  return (
    <EmptyState
      icon={ImagePlus}
      title={t("title")}
      description={
        <span className="flex flex-col gap-2">
          <span>{t("body")}</span>
          <span className="text-neutral-fg3">{t("example")}</span>
        </span>
      }
      action={
        canUpload ? (
          <Link
            href="/app/library/upload"
            className={cn(
              buttonVariants({ variant: "primary", size: "lg" }),
              "min-h-11",
            )}
          >
            <ImagePlus aria-hidden />
            {t("action")}
          </Link>
        ) : undefined
      }
      className="rounded-lg border border-neutral-stroke2 bg-card"
    />
  );
}
