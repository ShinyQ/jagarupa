import Link from "next/link";

import { ImagePlus } from "lucide-react";
import { useTranslations } from "next-intl";

import { buttonVariants } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

const TIPS = ["angles", "light", "brand"] as const;

/**
 * Empty library (FR-031): a big friendly upload zone with what to upload,
 * three photo tips and one upload action.
 */
export function LibraryEmptyState({ canUpload }: { canUpload: boolean }) {
  const t = useTranslations("library.empty");
  return (
    <section
      aria-labelledby="library-empty-title"
      className="flex flex-col items-center gap-5 rounded-2xl border-2 border-dashed border-clay-500 bg-card px-5 py-10 text-center md:px-10 md:py-14"
    >
      <span
        aria-hidden
        className="flex size-16 items-center justify-center rounded-lg bg-clay-500 text-white [&_svg]:size-8"
      >
        <ImagePlus strokeWidth={ICON_STROKE} />
      </span>
      <div className="flex max-w-xl flex-col gap-2">
        <h2 id="library-empty-title" className="text-title2 text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="text-body text-pretty text-neutral-fg2">{t("body")}</p>
      </div>
      <div className="w-full max-w-3xl">
        <h3 className="sr-only">{t("tipsTitle")}</h3>
        <ol className="grid gap-2 text-left sm:grid-cols-3 sm:gap-3">
          {TIPS.map((tip, index) => (
            <li
              key={tip}
              className="flex items-start gap-3 rounded-lg bg-neutral-bg3 p-3"
            >
              <span
                aria-hidden
                className="flex size-7 shrink-0 items-center justify-center rounded-full bg-card font-display metric text-body font-extrabold text-brand-foreground"
              >
                {index + 1}
              </span>
              <span className="text-body text-neutral-fg1">
                {t(`tips.${tip}`)}
              </span>
            </li>
          ))}
        </ol>
      </div>
      {canUpload ? (
        <Link
          href="/app/library/upload"
          className={cn(
            buttonVariants({ variant: "primary", size: "lg" }),
            "w-full sm:w-auto",
          )}
        >
          <ImagePlus aria-hidden />
          {t("action")}
        </Link>
      ) : null}
    </section>
  );
}
