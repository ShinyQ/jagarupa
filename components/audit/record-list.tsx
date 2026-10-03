"use client";

import { useState } from "react";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
  ChevronLeft,
  ChevronRight,
  FileCheck2,
  SlidersHorizontal,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { badgeVariants } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterSelect } from "@/components/ui/filter-dropdown";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { inputClassName } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AUDIT_HREF, RUNS_HREF } from "@/lib/nav/seller-menu";
import {
  AUDIT_PAGE_SIZE,
  type AuditRecordFilters,
  type AuditRecordSummary,
} from "@/lib/types/audit";
import { cn } from "@/lib/utils";

import { hasAuditFilters } from "./audit-filters";
import { useAuditText } from "./use-audit-text";

// The desktop grid (Table, PaginationBar with its menu) loads on demand to keep
// the seller first-load JS budget (FR-032).
const RecordTable = dynamic(() => import("./record-table"));

export type ChannelOption = { id: string; label: string };

function hrefFor(
  basePath: string,
  extraParams: Record<string, string>,
  filters: AuditRecordFilters,
  page: number,
): string {
  const params = new URLSearchParams(extraParams);
  for (const key of ["from", "to", "brandId", "channelId", "ruleId"] as const) {
    const value = filters[key];
    if (value) params.set(key, value);
  }
  if (page > 1) params.set("page", String(page));
  const query = params.toString();
  return query ? `${basePath}?${query}` : basePath;
}

/**
 * Audit record list (010 US3, FR-042): filters by date range, channel and
 * rule id (brand through the URL), 20 per page. Cards with page links on
 * phones, a DataTableShell grid with PaginationBar from `md`. With no records
 * and no filters the filters are hidden and an empty state explains when
 * records appear (spec 017 polish); the seller list links to History. The
 * operator audit page (010 T085) passes its own `basePath`, `recordHrefBase`
 * and the tenant in `extraParams`.
 */
export function RecordList({
  items,
  page,
  total,
  filters,
  channels,
  basePath = AUDIT_HREF,
  recordHrefBase = AUDIT_HREF,
  extraParams = {},
}: {
  items: AuditRecordSummary[];
  page: number;
  total: number;
  filters: AuditRecordFilters;
  channels: ChannelOption[];
  basePath?: string;
  recordHrefBase?: string;
  extraParams?: Record<string, string>;
}) {
  const t = useTranslations("audit");
  const text = useAuditText();
  const router = useRouter();
  const [channelId, setChannelId] = useState(filters.channelId ?? "");
  const title = (r: AuditRecordSummary) =>
    text.title(r.titleKey, r.titleParams);

  if (total === 0 && items.length === 0 && !hasAuditFilters(filters)) {
    return (
      <EmptyState
        icon={FileCheck2}
        tone="neutral"
        title={t("empty")}
        description={t("emptyHint")}
        action={
          basePath === AUDIT_HREF ? (
            <Link
              href={RUNS_HREF}
              className={buttonVariants({ variant: "outline" })}
            >
              {t("emptyAction")}
            </Link>
          ) : undefined
        }
        className="rounded-lg border border-neutral-stroke2 bg-card"
      />
    );
  }

  const filterForm = (
    <form
      method="get"
      action={basePath}
      className="flex w-full flex-col gap-3"
      aria-label={t("filters.label")}
    >
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        <div className="flex flex-col gap-1">
          <Label htmlFor="audit-from" className="text-caption">
            {t("filters.from")}
          </Label>
          <input
            id="audit-from"
            name="from"
            type="date"
            defaultValue={filters.from}
            className={cn(inputClassName, "min-h-11")}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="audit-to" className="text-caption">
            {t("filters.to")}
          </Label>
          <input
            id="audit-to"
            name="to"
            type="date"
            defaultValue={filters.to}
            className={cn(inputClassName, "min-h-11")}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="audit-channel" className="text-caption">
            {t("filters.channel")}
          </Label>
          <FilterSelect
            id="audit-channel"
            label={t("filters.channel")}
            value={channelId}
            allValue=""
            onChange={setChannelId}
            options={[
              { value: "", label: t("filters.all") },
              ...channels.map((c) => ({ value: c.id, label: c.label })),
            ]}
            className="[&_select]:w-full [&_select]:max-w-none"
          />
          {channelId ? (
            <input type="hidden" name="channelId" value={channelId} />
          ) : null}
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="audit-rule" className="text-caption">
            {t("filters.rule")}
          </Label>
          <input
            id="audit-rule"
            name="ruleId"
            maxLength={40}
            defaultValue={filters.ruleId}
            placeholder={t("filters.rulePlaceholder")}
            className={cn(inputClassName, "min-h-11")}
          />
        </div>
      </div>
      {filters.brandId ? (
        <input type="hidden" name="brandId" value={filters.brandId} />
      ) : null}
      {Object.entries(extraParams).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      <div className="flex gap-2">
        <Button type="submit" variant="dark" className="flex-1 sm:flex-none">
          <SlidersHorizontal aria-hidden />
          {t("filters.apply")}
        </Button>
        <Link
          href={hrefFor(basePath, extraParams, {}, 1)}
          className={buttonVariants({ variant: "subtle" })}
        >
          {t("filters.reset")}
        </Link>
      </div>
    </form>
  );

  const pages = Math.max(1, Math.ceil(total / AUDIT_PAGE_SIZE));
  const pagerLink =
    "inline-flex min-h-11 items-center gap-1 rounded-md px-3 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none";

  return (
    <div className="flex flex-col gap-4">
      <section className="rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
        {filterForm}
      </section>

      <div className="flex flex-col gap-2 md:hidden">
        {items.length === 0 ? (
          <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
            {t("emptyFiltered")}
          </p>
        ) : (
          <ul className="flex flex-col gap-2">
            {items.map((r) => (
              <li key={r.recordId}>
                <Link
                  href={`${recordHrefBase}/${encodeURIComponent(r.recordId)}`}
                  className="flex items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none"
                >
                  <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                    <span className="text-body font-semibold break-words text-neutral-fg1">
                      {title(r)}
                    </span>
                    <span className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={badgeVariants({
                          appearance: "tint",
                          color: "neutral",
                        })}
                      >
                        {text.channelLabel(r.channelId)}
                      </span>
                      {r.brandName ? (
                        <span className="truncate text-caption text-neutral-fg3">
                          {r.brandName}
                        </span>
                      ) : null}
                    </span>
                    <span className="text-caption text-neutral-fg3 tabular-nums">
                      {t("seqLine", {
                        seq: r.seq,
                        date: text.dateTime(r.sealedAt),
                      })}
                    </span>
                    <span className="truncate font-mono text-caption text-neutral-fg3">
                      {r.recordId}
                    </span>
                  </span>
                  <ChevronRight
                    aria-hidden
                    strokeWidth={ICON_STROKE}
                    className="size-4 shrink-0 text-neutral-fg3"
                  />
                </Link>
              </li>
            ))}
          </ul>
        )}
        {pages > 1 ? (
          <nav
            aria-label={t("pagination.label")}
            className="flex items-center justify-between gap-2 rounded-lg border border-neutral-stroke2 bg-card px-1 py-1"
          >
            {page > 1 ? (
              <Link
                href={hrefFor(basePath, extraParams, filters, page - 1)}
                className={pagerLink}
              >
                <ChevronLeft
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-4"
                />
                {t("pagination.previous")}
              </Link>
            ) : (
              <span />
            )}
            <span className="text-caption text-neutral-fg3 tabular-nums">
              {t("pagination.page", { page, pages })}
            </span>
            {page < pages ? (
              <Link
                href={hrefFor(basePath, extraParams, filters, page + 1)}
                className={pagerLink}
              >
                {t("pagination.next")}
                <ChevronRight
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-4"
                />
              </Link>
            ) : (
              <span />
            )}
          </nav>
        ) : null}
      </div>

      <div className="hidden md:block">
        <RecordTable
          items={items}
          page={page}
          total={total}
          recordHrefBase={recordHrefBase}
          emptyText={t("emptyFiltered")}
          onPageChange={(next) =>
            router.push(hrefFor(basePath, extraParams, filters, next))
          }
        />
      </div>
    </div>
  );
}
