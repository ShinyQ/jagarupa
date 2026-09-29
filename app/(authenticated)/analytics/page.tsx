"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  BarChart3,
  ChevronDown,
  Clock,
  DollarSign,
  Download,
  FileSpreadsheet,
  FileText,
  Gauge,
  RefreshCw,
  SearchX,
  Table2,
  X,
  Zap,
} from "lucide-react";

import { ChartBar, ChartDonut } from "@/components/charts/lazy";
import {
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { SearchInput } from "@/components/ui/search-input";
import { StatCard, type StatTone } from "@/components/ui/stat-card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
  TableSelectionCell,
} from "@/components/ui/table";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
  ToolbarGroup,
} from "@/components/ui/toolbar";
import {
  type AnalyticsOverview,
  getAnalyticsOverviewResultAction,
  getModelUsageResultAction,
  type ModelUsage,
  type TimeRange,
} from "@/lib/actions/analytics/analytics.actions";
import {
  exportMultipleToCsv,
  exportMultipleToExcel,
  exportMultipleToPdf,
} from "@/lib/export-utils";

import {
  type ModelDetail,
  ModelDetailDrawer,
} from "./_components/model-detail-drawer";

const timeRanges: { value: TimeRange; label: string }[] = [
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
  { value: "90d", label: "90 days" },
];

const rangeLabel: Record<TimeRange, string> = {
  "7d": "Last 7 days",
  "30d": "Last 30 days",
  "90d": "Last 90 days",
};

// Mirrors CHART_COLORS (--chart-1..8) without eagerly importing recharts.
const CHART_SWATCHES = Array.from(
  { length: 8 },
  (_, i) => `hsl(var(--chart-${i + 1}))`,
);

type Metric = "calls" | "tokens" | "cost";

const metricMeta: Record<
  Metric,
  { label: string; series: string; color: string }
> = {
  calls: { label: "Calls", series: "API calls", color: CHART_SWATCHES[0] },
  tokens: { label: "Tokens", series: "Tokens", color: CHART_SWATCHES[1] },
  cost: { label: "Cost", series: "Estimated cost", color: CHART_SWATCHES[2] },
};

type SortKey = "model" | Metric;
type SortDir = "asc" | "desc";

function formatLatency(ms: number) {
  return ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(2)}s`;
}

const usd = (n: number) => `$${n.toFixed(2)}`;
const count = (n: number) => n.toLocaleString();
const compact = (n: number) =>
  new Intl.NumberFormat(undefined, {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(n);

const metricFormat: Record<Metric, (n: number) => string> = {
  calls: count,
  tokens: compact,
  cost: usd,
};

const PAGE_SIZE = 8;
const LEGEND_LIMIT = 8;

const modelHeaders = [
  { key: "model", label: "Model" },
  { key: "calls", label: "Calls" },
  { key: "tokens", label: "Tokens" },
  { key: "cost", label: "Cost ($)" },
];

export default function AnalyticsPage() {
  const [range, setRange] = useState<TimeRange>("30d");
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [models, setModels] = useState<ModelUsage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [metric, setMetric] = useState<Metric>("calls");
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: SortDir }>({
    key: "calls",
    dir: "desc",
  });
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [activeModel, setActiveModel] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    (async () => {
      const [ov, mu] = await Promise.all([
        getAnalyticsOverviewResultAction(range),
        getModelUsageResultAction(range),
      ]);
      if (!active) return;
      if (ov.ok) setOverview(ov.data);
      if (mu.ok) setModels(mu.data);
      setError(
        !ov.ok && !mu.ok
          ? "Analytics data could not be loaded. The usage service may be unavailable."
          : null,
      );
      setPage(1);
      setSelected(new Set());
      setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [range, reloadKey]);

  const retry = useCallback(() => setReloadKey((k) => k + 1), []);

  const totals = useMemo(
    () =>
      models.reduce(
        (acc, m) => ({
          calls: acc.calls + m.calls,
          tokens: acc.tokens + m.tokens,
          cost: acc.cost + m.cost,
        }),
        { calls: 0, tokens: 0, cost: 0 },
      ),
    [models],
  );

  const colorOf = useMemo(() => {
    const map = new Map<string, string>();
    models.forEach((m, i) =>
      map.set(m.model, CHART_SWATCHES[i % CHART_SWATCHES.length]),
    );
    return (model: string) => map.get(model) ?? CHART_SWATCHES[0];
  }, [models]);

  const rankByCalls = useMemo(() => {
    const map = new Map<string, number>();
    [...models]
      .sort((a, b) => b.calls - a.calls)
      .forEach((m, i) => map.set(m.model, i + 1));
    return map;
  }, [models]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const rows = q
      ? models.filter((m) => m.model.toLowerCase().includes(q))
      : models;
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) =>
      sort.key === "model"
        ? a.model.localeCompare(b.model) * factor
        : (a[sort.key] - b[sort.key]) * factor,
    );
  }, [models, query, sort]);

  const pageRows = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const toggleSort = (key: SortKey) => {
    setSort((s) =>
      s.key === key
        ? { key, dir: s.dir === "asc" ? "desc" : "asc" }
        : { key, dir: key === "model" ? "asc" : "desc" },
    );
    setPage(1);
  };
  const sortDirection = (key: SortKey) => (sort.key === key ? sort.dir : null);

  const pageSelectedCount = pageRows.filter((m) =>
    selected.has(m.model),
  ).length;
  const allPageSelected =
    pageRows.length > 0 && pageSelectedCount === pageRows.length;

  const toggleRow = (model: string, checked: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(model);
      else next.delete(model);
      return next;
    });

  const togglePage = (checked: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev);
      pageRows.forEach((m) =>
        checked ? next.add(m.model) : next.delete(m.model),
      );
      return next;
    });

  const stats: {
    label: string;
    value: string;
    icon: typeof Zap;
    tone?: StatTone;
    hint: string;
  }[] = [
    {
      label: "Total API calls",
      value: overview ? overview.totalCalls.toLocaleString() : "-",
      icon: Zap,
      tone: "brand",
      hint: rangeLabel[range],
    },
    {
      label: "Avg latency",
      value: overview ? formatLatency(overview.avgLatency) : "-",
      icon: Clock,
      tone: "teal",
      hint: "Mean per turn",
    },
    {
      label: "Error rate",
      value: overview ? `${(overview.errorRate * 100).toFixed(2)}%` : "-",
      icon: Gauge,
      tone: overview && overview.errorRate > 0.02 ? "red" : "green",
      hint:
        overview && overview.errorRate > 0.02
          ? "Above 2% threshold"
          : "Within 2% threshold",
    },
    {
      label: "Total cost",
      value: overview ? `$${overview.totalCost.toFixed(2)}` : "-",
      icon: DollarSign,
      tone: "orange",
      hint: "Estimated from tokens",
    },
  ];

  const mainChartData = models.map((m) => ({
    model: m.model,
    [metric]: m[metric],
  }));
  const costChartData = models.map((m) => ({ name: m.model, value: m.cost }));
  const tokenChartData = [...models]
    .sort((a, b) => b.tokens - a.tokens)
    .map((m) => ({ model: m.model, tokens: m.tokens }));

  const buildSheets = (rows: ModelUsage[]) => [
    {
      sheetName: "Overview",
      data: stats.map((s) => ({ metric: s.label, value: s.value })),
      headers: [
        { key: "metric", label: "Metric" },
        { key: "value", label: "Value" },
      ],
    },
    { sheetName: "Model Usage", data: rows, headers: modelHeaders },
  ];
  const exportSheets = buildSheets(models);

  const exportSelectedCsv = () =>
    exportMultipleToCsv("analytics_selected_models", [
      {
        sheetName: "Model Usage",
        data: models.filter((m) => selected.has(m.model)),
        headers: modelHeaders,
      },
    ]);

  const activeUsage = activeModel
    ? models.find((m) => m.model === activeModel)
    : undefined;
  const detail: ModelDetail | null = activeUsage
    ? {
        usage: activeUsage,
        rank: rankByCalls.get(activeUsage.model) ?? 0,
        modelCount: models.length,
        color: colorOf(activeUsage.model),
      }
    : null;

  const hasData = models.length > 0;
  const showError = !loading && error !== null;
  const showEmpty = !loading && !error && !hasData;

  const commandBar = (
    <Toolbar aria-label="Analytics commands" iconOnlyBelow="sm">
      <ToolbarGroup aria-label="Time range">
        {timeRanges.map((r) => (
          <ToolbarButton
            key={r.value}
            pressed={range === r.value}
            iconOnlyBelow={false}
            onClick={() => setRange(r.value)}
            className="tabular-nums"
          >
            {r.label}
          </ToolbarButton>
        ))}
      </ToolbarGroup>
      <ToolbarDivider />
      <ToolbarButton
        icon={<RefreshCw className={loading ? "animate-spin" : undefined} />}
        onClick={retry}
        disabled={loading}
        aria-label="Refresh analytics"
      >
        Refresh
      </ToolbarButton>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton
            icon={<Download />}
            disabled={loading || (!overview && !hasData)}
            aria-label="Export analytics"
          >
            <span className="inline-flex items-center gap-1">
              Export
              <ChevronDown className="h-4 w-4" strokeWidth={1.5} />
            </span>
          </ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start">
          <DropdownMenuItem
            onClick={() =>
              exportMultipleToCsv("analytics_report", exportSheets)
            }
          >
            <Table2 className="h-4 w-4" strokeWidth={1.5} />
            Export as CSV
          </DropdownMenuItem>
          <DropdownMenuItem
            onClick={() =>
              exportMultipleToExcel("analytics_report", exportSheets)
            }
          >
            <FileSpreadsheet className="h-4 w-4" strokeWidth={1.5} />
            Export as Excel
          </DropdownMenuItem>
          <DropdownMenuItem
            onClick={() =>
              exportMultipleToPdf(
                "analytics_report",
                "Analytics Report",
                exportSheets,
              )
            }
          >
            <FileText className="h-4 w-4" strokeWidth={1.5} />
            Export as PDF
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </Toolbar>
  );

  return (
    <PageContainer>
      <PageHeader
        title="Analytics"
        description="AI model usage, performance metrics, and cost analysis."
        commandBar={commandBar}
      />

      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {stats.map((s) => (
            <StatCard
              key={s.label}
              label={s.label}
              value={s.value}
              icon={s.icon}
              tone={s.tone}
              hint={s.hint}
              loading={loading}
            />
          ))}
        </div>

        {showError ? (
          <Card>
            <ErrorState
              title="Couldn't load analytics"
              description={error}
              retry={
                <Button variant="outline" size="sm" onClick={retry}>
                  <RefreshCw className="h-4 w-4" strokeWidth={1.5} />
                  Try again
                </Button>
              }
            />
          </Card>
        ) : showEmpty ? (
          <Card>
            <EmptyState
              icon={BarChart3}
              title="No usage in this period yet"
              description={`Nothing was recorded for the ${rangeLabel[range].toLowerCase()}. Start a chat or pick a wider range.`}
              action={
                range !== "90d" ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setRange("90d")}
                  >
                    View last 90 days
                  </Button>
                ) : undefined
              }
            />
          </Card>
        ) : (
          <>
            <Card>
              <CardHeader
                className="flex-col gap-3 sm:flex-row"
                action={
                  <Toolbar size="sm" aria-label="Chart metric">
                    {(Object.keys(metricMeta) as Metric[]).map((m) => (
                      <ToolbarButton
                        key={m}
                        pressed={metric === m}
                        onClick={() => setMetric(m)}
                      >
                        {metricMeta[m].label}
                      </ToolbarButton>
                    ))}
                  </Toolbar>
                }
              >
                <CardTitle>Usage by model</CardTitle>
                <CardDescription className="text-caption">
                  {metricMeta[metric].series} per model,{" "}
                  {rangeLabel[range].toLowerCase()}
                  {loading ? null : (
                    <>
                      {" "}
                      <span aria-hidden>·</span> Total{" "}
                      <span className="font-semibold text-neutral-fg1 tabular-nums">
                        {metricFormat[metric](totals[metric])}
                      </span>
                    </>
                  )}
                </CardDescription>
              </CardHeader>
              <CardContent>
                {loading ? (
                  <div className="h-[300px] w-full skeleton-shimmer rounded-sm" />
                ) : (
                  <ChartBar
                    data={mainChartData}
                    xKey="model"
                    series={[
                      {
                        key: metric,
                        name: metricMeta[metric].series,
                        color: metricMeta[metric].color,
                      },
                    ]}
                    valueFormat={metricFormat[metric]}
                    height={300}
                    showLegend={false}
                    caption={`${metricMeta[metric].series} by model`}
                  />
                )}
              </CardContent>
            </Card>

            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Cost breakdown</CardTitle>
                  <CardDescription className="text-caption">
                    Estimated spend share by model
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {loading ? (
                    <div className="flex flex-col items-center gap-6 sm:flex-row">
                      <div className="size-48 shrink-0 skeleton-shimmer rounded-full" />
                      <div className="w-full space-y-3">
                        {Array.from({ length: 4 }).map((_, i) => (
                          <div
                            key={i}
                            className="h-4 w-full skeleton-shimmer rounded-sm"
                          />
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center gap-6 sm:flex-row">
                      <div className="w-full sm:w-1/2">
                        <ChartDonut
                          data={costChartData}
                          colors={CHART_SWATCHES}
                          valueFormat={usd}
                          caption="Estimated spend by model"
                          centerValue={usd(totals.cost)}
                          centerLabel="Total spend"
                        />
                      </div>
                      <ul className="w-full min-w-0 space-y-2 sm:w-1/2">
                        {models.slice(0, LEGEND_LIMIT).map((m) => {
                          const pct = totals.cost
                            ? (m.cost / totals.cost) * 100
                            : 0;
                          return (
                            <li
                              key={m.model}
                              className="flex items-center justify-between gap-3 text-body"
                            >
                              <span className="flex min-w-0 items-center gap-2">
                                <span
                                  aria-hidden
                                  className="inline-block size-2.5 shrink-0 rounded-sm"
                                  style={{ backgroundColor: colorOf(m.model) }}
                                />
                                <span
                                  className="truncate text-neutral-fg1"
                                  title={m.model}
                                >
                                  {m.model}
                                </span>
                              </span>
                              <span className="shrink-0 text-neutral-fg3 tabular-nums">
                                {usd(m.cost)}
                                <span className="ml-2 inline-block w-12 text-right text-caption">
                                  {pct.toFixed(1)}%
                                </span>
                              </span>
                            </li>
                          );
                        })}
                        {models.length > LEGEND_LIMIT ? (
                          <li className="text-caption text-neutral-fg3 tabular-nums">
                            +{models.length - LEGEND_LIMIT} more in the table
                            below
                          </li>
                        ) : null}
                      </ul>
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Token volume</CardTitle>
                  <CardDescription className="text-caption">
                    Total tokens consumed per model
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {loading ? (
                    <div className="h-[240px] w-full skeleton-shimmer rounded-sm" />
                  ) : (
                    <ChartBar
                      data={tokenChartData}
                      xKey="model"
                      series={[
                        {
                          key: "tokens",
                          name: "Tokens",
                          color: CHART_SWATCHES[1],
                        },
                      ]}
                      layout="horizontal"
                      valueFormat={compact}
                      height={Math.max(240, tokenChartData.length * 44)}
                      showLegend={false}
                      caption="Tokens by model"
                    />
                  )}
                </CardContent>
              </Card>
            </div>

            <DataTableShell
              title="Model breakdown"
              description="Calls, tokens and estimated cost per model. Select a row for details."
              search={
                <SearchInput
                  className="w-full sm:w-56"
                  placeholder="Search models"
                  aria-label="Search models"
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value);
                    setPage(1);
                  }}
                  onClear={() => {
                    setQuery("");
                    setPage(1);
                  }}
                />
              }
              toolbar={
                selected.size > 0 ? (
                  <Toolbar size="sm" aria-label="Selection commands">
                    <span className="px-2 text-caption text-neutral-fg2 tabular-nums">
                      {selected.size} selected
                    </span>
                    <ToolbarButton
                      icon={<Download />}
                      onClick={exportSelectedCsv}
                    >
                      Export selected
                    </ToolbarButton>
                    <ToolbarButton
                      icon={<X />}
                      onClick={() => setSelected(new Set())}
                    >
                      Clear
                    </ToolbarButton>
                  </Toolbar>
                ) : undefined
              }
              footer={
                filtered.length > PAGE_SIZE ? (
                  <PaginationBar
                    page={page}
                    pageSize={PAGE_SIZE}
                    totalItems={filtered.length}
                    onPageChange={setPage}
                  />
                ) : undefined
              }
            >
              {loading ? (
                <DataTableSkeleton rows={5} columns={5} />
              ) : filtered.length === 0 ? (
                <EmptyState
                  size="sm"
                  icon={SearchX}
                  title="No models match your search"
                  description={`Nothing matches "${query}".`}
                  action={
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setQuery("")}
                    >
                      Clear search
                    </Button>
                  }
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableSelectionCell
                        header
                        label="Select all rows on this page"
                        checked={allPageSelected}
                        indeterminate={
                          pageSelectedCount > 0 && !allPageSelected
                        }
                        onCheckedChange={togglePage}
                      />
                      <TableHead
                        sortable
                        sortDirection={sortDirection("model")}
                        onSort={() => toggleSort("model")}
                      >
                        Model
                      </TableHead>
                      <TableHead
                        className="text-right"
                        sortable
                        sortDirection={sortDirection("calls")}
                        onSort={() => toggleSort("calls")}
                      >
                        Calls
                      </TableHead>
                      <TableHead
                        className="text-right"
                        sortable
                        sortDirection={sortDirection("tokens")}
                        onSort={() => toggleSort("tokens")}
                      >
                        Tokens
                      </TableHead>
                      <TableHead
                        className="text-right"
                        sortable
                        sortDirection={sortDirection("cost")}
                        onSort={() => toggleSort("cost")}
                      >
                        Cost
                      </TableHead>
                      <TableHead className="hidden w-44 md:table-cell">
                        Share of calls
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {pageRows.map((m) => {
                      const share = totals.calls
                        ? (m.calls / totals.calls) * 100
                        : 0;
                      const isSelected = selected.has(m.model);
                      return (
                        <TableRow
                          key={m.model}
                          selected={isSelected}
                          tabIndex={0}
                          aria-label={`${m.model}, open details`}
                          className="cursor-pointer focus-ring"
                          onClick={() => setActiveModel(m.model)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              setActiveModel(m.model);
                            }
                          }}
                        >
                          <TableSelectionCell
                            label={`Select ${m.model}`}
                            checked={isSelected}
                            onCheckedChange={(c) => toggleRow(m.model, c)}
                            onKeyDown={(e) => e.stopPropagation()}
                          />
                          <TableCell className="max-w-[16rem]">
                            <span className="flex min-w-0 items-center gap-2">
                              <span
                                aria-hidden
                                className="inline-block size-2.5 shrink-0 rounded-sm"
                                style={{ backgroundColor: colorOf(m.model) }}
                              />
                              <span
                                className="truncate font-mono text-caption text-neutral-fg1"
                                title={m.model}
                              >
                                {m.model}
                              </span>
                            </span>
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {count(m.calls)}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {count(m.tokens)}
                          </TableCell>
                          <TableCell className="text-right tabular-nums">
                            {usd(m.cost)}
                          </TableCell>
                          <TableCell className="hidden md:table-cell">
                            <div className="flex items-center gap-2">
                              <div className="h-1 flex-1 overflow-hidden rounded-full bg-neutral-bg4">
                                <div
                                  className="h-full rounded-full bg-primary"
                                  style={{ width: `${share}%` }}
                                />
                              </div>
                              <span className="w-12 text-right text-caption text-neutral-fg3 tabular-nums">
                                {share.toFixed(1)}%
                              </span>
                            </div>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              )}
            </DataTableShell>
          </>
        )}
      </div>

      <ModelDetailDrawer
        detail={detail}
        totals={totals}
        rangeLabel={rangeLabel[range]}
        onOpenChange={(open) => {
          if (!open) setActiveModel(null);
        }}
      />
    </PageContainer>
  );
}
