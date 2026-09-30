import { useTranslations } from "next-intl";
import Link from "next/link";

import { Camera } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** One to three catalogued retake tips with a "Foto ulang" action (FR-016, FR-036). */
export function RetakeTips({
  assetId,
  tipIds,
  canRetake,
  className,
}: {
  assetId: string;
  tipIds: string[];
  canRetake: boolean;
  className?: string;
}) {
  const t = useTranslations("library");
  const known = tipIds.filter((id) => t.has(`tip.${id}.title`)).slice(0, 3);
  if (known.length === 0) {
    return <p className="text-body text-neutral-fg2">{t("detail.noTips")}</p>;
  }
  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <ul className="flex flex-col gap-2">
        {known.map((id) => (
          <li
            key={id}
            className="rounded-md border border-status-warning-border bg-status-warning-bg p-3"
          >
            <p className="text-body font-semibold text-status-warning-fg">
              {t(`tip.${id}.title`)}
            </p>
            <p className="mt-0.5 text-body text-neutral-fg1">
              {t(`tip.${id}.body`)}
            </p>
          </li>
        ))}
      </ul>
      {canRetake ? (
        <Link
          href={`/app/library/upload?retakeOf=${assetId}`}
          className={cn(
            buttonVariants({ variant: "primary", size: "lg" }),
            "min-h-11 self-start",
          )}
        >
          <Camera aria-hidden />
          {t("detail.retake")}
        </Link>
      ) : null}
    </div>
  );
}
