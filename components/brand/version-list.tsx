"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { RotateCcw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import type { KitVersionSummary } from "@/lib/actions/brand/brand.types";
import { rollbackKitVersion } from "@/lib/actions/brand/versions.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

import type { VersionDetailSlots } from "./version-detail";

const RollbackDialog = dynamic(() => import("./rollback-dialog"), { ssr: false });

/**
 * Versions newest first as cards (FR-039, FR-040, spec 017 B8): logo
 * preview, named swatches and what changed (server-rendered `details`), the
 * confirmer and date, view and rollback.
 */
export function VersionList({
  versions,
  details = {},
}: {
  versions: KitVersionSummary[];
  details?: Record<number, VersionDetailSlots>;
}) {
  const t = useTranslations("brand.history");
  const te = useTranslations("errors");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const router = useRouter();
  const [target, setTarget] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [done, setDone] = useState<number | null>(null);

  async function rollback() {
    if (target === null) return;
    setPending(true);
    setError(null);
    const result = await rollbackKitVersion(target);
    setPending(false);
    setTarget(null);
    if (result.ok) {
      setDone(result.data.version);
      router.refresh();
    } else {
      setError(result.error);
    }
  }

  const sorted = [...versions].sort((a, b) => b.version - a.version);

  return (
    <div className="flex flex-col gap-3">
      {done !== null ? (
        <MessageBar intent="success" onDismiss={() => setDone(null)}>
          {t("rolledBack", { version: done })}
        </MessageBar>
      ) : null}
      {error ? (
        <MessageBar intent="error" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      <ul className="flex flex-col gap-3">
        {sorted.map((item) => {
          const detail = details[item.version];
          return (
            <li
              key={item.version}
              className={cn(
                "flex flex-col gap-4 rounded-lg border bg-card p-4 md:flex-row md:items-start md:p-5",
                item.active ? "border-teal-500" : "border-neutral-stroke2",
              )}
            >
              <div className="grid min-w-0 flex-1 grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-3">
                {detail ? <div className="md:row-span-2">{detail.logo}</div> : null}
                <div className={cn("flex min-w-0 flex-col gap-1", !detail && "col-span-2")}>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-display text-title3 text-neutral-fg1 tabular-nums">
                      {t("version", { version: item.version })}
                    </span>
                    {item.active ? (
                      <Badge appearance="tint" color="success" size="sm">
                        {t("active")}
                      </Badge>
                    ) : null}
                    <Badge appearance="tint" color="neutral" size="sm">
                      {t(`origin.${item.origin?.kind ?? "generated"}`, {
                        version: item.origin?.rollbackOf ?? 0,
                      })}
                    </Badge>
                  </div>
                  <p className="text-caption text-neutral-fg2">
                    {item.confirmedByName
                      ? t("confirmedBy", {
                          name: item.confirmedByName,
                          date: formatDateTime(item.confirmedAt, locale),
                        })
                      : t("confirmedOn", { date: formatDateTime(item.confirmedAt, locale) })}
                  </p>
                </div>
                <div className="col-span-2 min-w-0 md:col-span-1 md:col-start-2">
                  {detail ? (
                    detail.body
                  ) : (
                    <ul
                      aria-label={t("paletteLabel", { version: item.version })}
                      className="flex h-10 w-full max-w-64 overflow-hidden rounded-md"
                    >
                      {(item.paletteHex ?? []).slice(0, 8).map((hex, i) => (
                        <li
                          key={`${hex}-${i}`}
                          title={hex}
                          className="h-full flex-1"
                          style={{ backgroundColor: hex }}
                        />
                      ))}
                    </ul>
                  )}
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2 md:flex md:shrink-0">
                <Link
                  href={item.active ? "/app/brand" : `/app/brand?version=${item.version}`}
                  className={cn(
                    buttonVariants({ variant: "outline" }),
                    "min-h-11",
                    item.active && "col-span-2",
                  )}
                >
                  {t("view")}
                </Link>
                {!item.active ? (
                  <Button
                    type="button"
                    variant="subtle"
                    className="min-h-11"
                    disabled={pending}
                    onClick={() => setTarget(item.version)}
                  >
                    <RotateCcw aria-hidden />
                    {t("rollback")}
                  </Button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      {target !== null ? (
        <RollbackDialog
          version={target}
          pending={pending}
          onConfirm={rollback}
          onClose={() => setTarget(null)}
        />
      ) : null}
    </div>
  );
}
