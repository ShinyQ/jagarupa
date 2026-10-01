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

const RollbackDialog = dynamic(() => import("./rollback-dialog"), { ssr: false });

/** Versions newest first with confirmer, date, palette dots, view and rollback (FR-039, FR-040). */
export function VersionList({ versions }: { versions: KitVersionSummary[] }) {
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
      <ul className="divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
        {sorted.map((item) => (
          <li key={item.version} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-body font-semibold text-neutral-fg1 tabular-nums">
                  {t("version", { version: item.version })}
                </span>
                {item.active ? (
                  <Badge appearance="filled" color="brand" size="sm">
                    {t("active")}
                  </Badge>
                ) : null}
                <Badge appearance="outline" color="neutral" size="sm">
                  {t(`origin.${item.origin?.kind ?? "generated"}`, {
                    version: item.origin?.rollbackOf ?? 0,
                  })}
                </Badge>
              </div>
              <p className="text-caption text-neutral-fg2">
                {t("confirmedBy", {
                  name: item.confirmedByName || item.confirmedBy,
                  date: formatDateTime(item.confirmedAt, locale),
                })}
              </p>
              <ul
                aria-label={t("paletteLabel", { version: item.version })}
                className="flex gap-1"
              >
                {(item.paletteHex ?? []).slice(0, 8).map((hex, i) => (
                  <li
                    key={`${hex}-${i}`}
                    title={hex}
                    className="size-5 rounded-full border border-neutral-stroke1"
                    style={{ backgroundColor: hex }}
                  />
                ))}
              </ul>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                href={item.active ? "/app/brand" : `/app/brand?version=${item.version}`}
                className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}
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
        ))}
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
