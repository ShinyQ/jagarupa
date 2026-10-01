"use client";

import { type ReactNode, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { RotateCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/**
 * One dashboard section (FR-054): title, "updated at" stamp, and either the
 * content, a sized loading skeleton or a localized error with retry. Sections
 * load and fail independently; retry re-renders the page on the server.
 */
export function SectionFrame({
  id,
  title,
  description,
  computedAt,
  error,
  actions,
  children,
  className,
  bare = false,
}: {
  id: string;
  title: ReactNode;
  description?: ReactNode;
  computedAt?: string | null;
  error?: ActionErrorPayload | null;
  actions?: ReactNode;
  children?: ReactNode;
  className?: string;
  /** Render the content without the card surface (content brings its own cards). */
  bare?: boolean;
}) {
  const t = useTranslations("health");
  const te = useTranslations("errors");
  const raw = useLocale();
  const locale = isLocale(raw) ? raw : DEFAULT_LOCALE;
  const headingId = `${id}-title`;

  return (
    <section
      aria-labelledby={headingId}
      className={cn("flex min-w-0 flex-col gap-3", className)}
    >
      <div className="flex min-w-0 flex-wrap items-end justify-between gap-x-3 gap-y-1">
        <div className="min-w-0">
          <h2
            id={headingId}
            className="text-subtitle font-semibold text-neutral-fg1"
          >
            {title}
          </h2>
          {description ? (
            <p className="text-caption text-neutral-fg3">{description}</p>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {computedAt && !error ? (
            <p className="text-caption text-neutral-fg3 tabular-nums">
              {t("updatedAt", { time: formatDateTime(computedAt, locale) })}
            </p>
          ) : null}
          {actions}
        </div>
      </div>
      {error ? (
        <SectionError
          message={te.has(error.code) ? te(error.code) : te("INTERNAL_ERROR")}
        />
      ) : bare ? (
        children
      ) : (
        <div className="min-w-0 rounded-lg border border-neutral-stroke2 bg-card p-4">
          {children}
        </div>
      )}
    </section>
  );
}

function SectionError({ message }: { message: string }) {
  const t = useTranslations("health");
  const tc = useTranslations("common");
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="min-w-0">
        <p className="text-body font-semibold text-neutral-fg1">
          {t("sectionError")}
        </p>
        <p className="text-caption text-neutral-fg3">{message}</p>
      </div>
      <Button
        type="button"
        variant="outline"
        className="min-h-11 shrink-0"
        disabled={pending}
        onClick={() => startTransition(() => router.refresh())}
      >
        <RotateCw aria-hidden className={cn(pending && "animate-spin")} />
        {tc("retry")}
      </Button>
    </div>
  );
}

/** Loading placeholder of a section, sized to avoid layout shift. */
export function SectionSkeleton({
  title,
  height = 160,
  className,
}: {
  title?: ReactNode;
  height?: number;
  className?: string;
}) {
  const tc = useTranslations("common");
  return (
    <div
      role="status"
      aria-busy
      className={cn("flex min-w-0 flex-col gap-3", className)}
    >
      {title ? (
        <p className="text-subtitle font-semibold text-neutral-fg1">{title}</p>
      ) : (
        <div className="h-5 w-40 skeleton-shimmer rounded-sm" />
      )}
      <div
        className="w-full skeleton-shimmer rounded-lg"
        style={{ height }}
      />
      <span className="sr-only">{tc("loading")}</span>
    </div>
  );
}
