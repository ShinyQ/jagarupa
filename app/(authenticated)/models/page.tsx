"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  Activity,
  Bot,
  Columns3,
  Filter,
  Plus,
  RotateCw,
  Server,
  Zap,
} from "lucide-react";

import { ChartBar } from "@/components/charts/lazy";
import {
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { CopyToClipboard } from "@/components/ui/copy-to-clipboard";
import {
  Drawer,
  DrawerBody,
  DrawerClose,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Link } from "@/components/ui/link";
import { ProgressBar } from "@/components/ui/progress-bar";
import { SearchInput } from "@/components/ui/search-input";
import { StatCard } from "@/components/ui/stat-card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
  TableSelectionCell,
} from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
} from "@/components/ui/toolbar";
import {
  listModelsResultAction,
  type Model,
  type ModelStatus,
} from "@/lib/actions/models/models.actions";
import { cn } from "@/lib/utils";

const statusConfig: Record<
  ModelStatus,
  { label: string; state: string; color: BadgeColor; dot: string }
> = {
  active: {
    label: "Active",
    state: "Succeeded",
    color: "success",
    dot: "bg-success",
  },
  idle: {
    label: "Idle",
    state: "Idle",
    color: "warning",
    dot: "bg-status-warning-strong",
  },
  deploying: {
    label: "Deploying",
    state: "Creating",
    color: "informative",
    dot: "bg-primary",
  },
  error: {
    label: "Error",
    state: "Failed",
    color: "danger",
    dot: "bg-status-danger-strong",
  },
};

const STATUS_ORDER: ModelStatus[] = ["active", "deploying", "idle", "error"];

type ChartMetric = "latency" | "requests";
type SortKey =
  "name" | "version" | "provider" | "status" | "requests" | "latency" | "cost";
type SortDir = "asc" | "desc";
type OptionalColumn =
  "model" | "provider" | "state" | "requests" | "latency" | "cost" | "share";

const COLUMN_LABELS: Record<OptionalColumn, string> = {
  model: "Model version",
  provider: "Provider",
  state: "State",
  requests: "Requests",
  latency: "Latency",
  cost: "Cost / 1K",
  share: "Share",
};

const PAGE_SIZE = 10;

function formatLatency(ms: number) {
  return ms < 1000 ? `${Math.round(ms)}ms` : `${(ms / 1000).toFixed(2)}s`;
}

function costPer1k(costPerToken: number) {
  return `$${(costPerToken * 1000).toFixed(4)}`;
}

function compactNumber(n: number) {
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(n);
}

function StateLabel({ status }: { status: ModelStatus }) {
  const sc = statusConfig[status];
  return (
    <span className="inline-flex items-center gap-2 text-body text-neutral-fg1">
      <span
        aria-hidden
        className={cn("size-2 shrink-0 rounded-full", sc.dot)}
      />
      {sc.state}
    </span>
  );
}

function DetailMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-md border border-neutral-stroke2 bg-neutral-bg2 px-3 py-2">
      <dt className="truncate text-caption text-neutral-fg3">{label}</dt>
      <dd className="mt-0.5 truncate font-mono text-subtitle text-neutral-fg1 tabular-nums">
        {value}
      </dd>
    </div>
  );
}

function compareModels(a: Model, b: Model, key: SortKey) {
  switch (key) {
    case "name":
      return a.name.localeCompare(b.name);
    case "version":
      return a.version.localeCompare(b.version);
    case "provider":
      return a.provider.localeCompare(b.provider);
    case "status":
      return STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status);
    case "requests":
      return a.totalRequests - b.totalRequests;
    case "latency":
      return a.latencyMs - b.latencyMs;
    case "cost":
      return a.costPerToken - b.costPerToken;
  }
}

export default function ModelsPage() {
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [chartMetric, setChartMetric] = useState<ChartMetric>("latency");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<Set<ModelStatus>>(
    () => new Set(),
  );
  const [hidden, setHidden] = useState<Set<OptionalColumn>>(() => new Set());
  const [sort, setSort] = useState<{ key: SortKey; dir: SortDir }>({
    key: "requests",
    dir: "desc",
  });
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [detailId, setDetailId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const load = useCallback(async (isActive: () => boolean = () => true) => {
    setLoading(true);
    setError(null);
    const res = await listModelsResultAction();
    if (!isActive()) return;
    if (res.ok) setModels(res.data);
    else setError(res.error.message || "Unable to load models.");
    setLoading(false);
  }, []);

  useEffect(() => {
    let active = true;
    void load(() => active);
    return () => {
      active = false;
    };
  }, [load]);

  const totalRequests = useMemo(
    () => models.reduce((s, m) => s + m.totalRequests, 0),
    [models],
  );

  const overviewStats = useMemo(() => {
    const activeCount = models.filter((m) => m.status === "active").length;
    const withReqs = models.filter((m) => m.totalRequests > 0);
    const avgLatency = withReqs.length
      ? Math.round(
          withReqs.reduce((s, m) => s + m.latencyMs, 0) / withReqs.length,
        )
      : 0;
    return [
      {
        label: "Total deployments",
        value: String(models.length),
        icon: Bot,
        tone: "brand" as const,
      },
      {
        label: "Active deployments",
        value: String(activeCount),
        icon: Activity,
        tone: "green" as const,
        hint: models.length ? `of ${models.length} observed` : undefined,
      },
      {
        label: "Avg latency",
        value: formatLatency(avgLatency),
        icon: Zap,
        tone: "teal" as const,
      },
      {
        label: "Total requests",
        value: totalRequests.toLocaleString(),
        icon: Server,
        tone: "purple" as const,
      },
    ];
  }, [models, totalRequests]);

  const byTraffic = useMemo(
    () => [...models].sort((a, b) => b.totalRequests - a.totalRequests),
    [models],
  );

  const chartData = useMemo(
    () =>
      byTraffic.slice(0, 8).map((m) => ({
        name: m.name.length > 18 ? `${m.name.slice(0, 17)}\u2026` : m.name,
        value: chartMetric === "latency" ? m.latencyMs : m.totalRequests,
      })),
    [byTraffic, chartMetric],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const rows = models.filter((m) => {
      if (statusFilter.size > 0 && !statusFilter.has(m.status)) return false;
      if (!q) return true;
      return [m.name, m.id, m.provider, m.version].some((v) =>
        v.toLowerCase().includes(q),
      );
    });
    const mult = sort.dir === "asc" ? 1 : -1;
    return rows.sort((a, b) => compareModels(a, b, sort.key) * mult);
  }, [models, query, statusFilter, sort]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pageCount);
  const pageRows = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE,
  );

  const shareOf = (m: Model) =>
    totalRequests > 0 ? (m.totalRequests / totalRequests) * 100 : 0;

  const toggleSort = (key: SortKey) => {
    setSort((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "asc" ? "desc" : "asc" }
        : {
            key,
            dir: ["name", "version", "provider", "status"].includes(key)
              ? "asc"
              : "desc",
          },
    );
  };

  const sortProps = (key: SortKey) => ({
    sortable: true,
    sortDirection: sort.key === key ? sort.dir : undefined,
    onSort: () => toggleSort(key),
  });

  const show = (c: OptionalColumn) => !hidden.has(c);

  const toggleColumn = (c: OptionalColumn, visible: boolean) => {
    setHidden((prev) => {
      const next = new Set(prev);
      if (visible) next.delete(c);
      else next.add(c);
      return next;
    });
  };

  const toggleStatus = (s: ModelStatus, on: boolean) => {
    setStatusFilter((prev) => {
      const next = new Set(prev);
      if (on) next.add(s);
      else next.delete(s);
      return next;
    });
    setPage(1);
  };

  const pageIds = pageRows.map((m) => m.id);
  const selectedOnPage = pageIds.filter((id) => selected.has(id)).length;
  const allOnPageSelected =
    pageIds.length > 0 && selectedOnPage === pageIds.length;

  const toggleAll = (checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const id of pageIds) {
        if (checked) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  };

  const toggleRow = (id: string, checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  };

  const openDetails = (id: string) => {
    setDetailId(id);
    setDrawerOpen(true);
  };

  const detail = detailId ? models.find((m) => m.id === detailId) : undefined;

  const visibleColumnCount =
    2 + (Object.keys(COLUMN_LABELS) as OptionalColumn[]).filter(show).length;

  const showEmpty = !loading && !error && models.length === 0;
  const showError = !loading && !!error && models.length === 0;

  const commandBar = (
    <Toolbar aria-label="Model commands" iconOnlyBelow="sm">
      <ToolbarButton appearance="primary" icon={<Plus />}>
        Deploy model
      </ToolbarButton>
      <ToolbarButton
        icon={<RotateCw />}
        onClick={() => void load()}
        disabled={loading}
      >
        Refresh
      </ToolbarButton>
      <ToolbarDivider />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton icon={<Columns3 />}>Columns</ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-48">
          <DropdownMenuLabel>Visible columns</DropdownMenuLabel>
          <DropdownMenuSeparator />
          {(Object.keys(COLUMN_LABELS) as OptionalColumn[]).map((c) => (
            <DropdownMenuCheckboxItem
              key={c}
              checked={show(c)}
              onCheckedChange={(v) => toggleColumn(c, v === true)}
              onSelect={(e) => e.preventDefault()}
            >
              {COLUMN_LABELS[c]}
            </DropdownMenuCheckboxItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton icon={<Filter />} pressed={statusFilter.size > 0}>
            {statusFilter.size > 0 ? `Filter (${statusFilter.size})` : "Filter"}
          </ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-48">
          <DropdownMenuLabel>Filter by status</DropdownMenuLabel>
          <DropdownMenuSeparator />
          {STATUS_ORDER.map((s) => (
            <DropdownMenuCheckboxItem
              key={s}
              checked={statusFilter.has(s)}
              onCheckedChange={(v) => toggleStatus(s, v === true)}
              onSelect={(e) => e.preventDefault()}
            >
              {statusConfig[s].label}
            </DropdownMenuCheckboxItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
    </Toolbar>
  );

  return (
    <PageContainer>
      <PageHeader
        title="Models"
        description="Monitor the model deployments serving your assistant."
        commandBar={commandBar}
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {overviewStats.map((s) => (
          <StatCard
            key={s.label}
            label={s.label}
            value={s.value}
            icon={s.icon}
            tone={s.tone}
            hint={s.hint}
            loading={loading}
            lift={false}
          />
        ))}
      </div>

      {showError ? (
        <Card className="mt-6">
          <ErrorState
            title="Could not load models"
            description={error}
            retry={
              <Button size="sm" variant="outline" onClick={() => void load()}>
                <RotateCw className="mr-1.5 size-4" strokeWidth={1.5} />
                Try again
              </Button>
            }
          />
        </Card>
      ) : null}

      {showEmpty ? (
        <Card className="mt-6">
          <EmptyState
            icon={Bot}
            title="No model usage recorded yet"
            description="Deployments appear here once your assistant starts serving requests."
          />
        </Card>
      ) : null}

      {loading && models.length === 0 ? (
        <DataTableShell className="mt-6" title="Deployments">
          <DataTableSkeleton rows={5} columns={6} />
        </DataTableShell>
      ) : null}

      {models.length > 0 ? (
        <>
          <DataTableShell
            className="mt-6"
            title="Deployments"
            description={
              selected.size > 0
                ? `${selected.size} selected of ${models.length} deployments`
                : `${models.length} deployments observed in usage telemetry`
            }
            search={
              <SearchInput
                aria-label="Search deployments"
                placeholder="Search deployments"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
                onClear={() => {
                  setQuery("");
                  setPage(1);
                }}
                className="w-full sm:w-64"
              />
            }
            footer={
              filtered.length > PAGE_SIZE ? (
                <PaginationBar
                  page={currentPage}
                  pageSize={PAGE_SIZE}
                  totalItems={filtered.length}
                  onPageChange={setPage}
                />
              ) : null
            }
          >
            <Table>
              <TableHeader>
                <TableRow>
                  <TableSelectionCell
                    header
                    label="Select all deployments on this page"
                    checked={allOnPageSelected}
                    indeterminate={selectedOnPage > 0 && !allOnPageSelected}
                    onCheckedChange={toggleAll}
                    disabled={pageIds.length === 0}
                  />
                  <TableHead {...sortProps("name")}>Deployment name</TableHead>
                  {show("model") ? (
                    <TableHead
                      className="hidden md:table-cell"
                      {...sortProps("version")}
                    >
                      Model version
                    </TableHead>
                  ) : null}
                  {show("provider") ? (
                    <TableHead
                      className="hidden sm:table-cell"
                      {...sortProps("provider")}
                    >
                      Provider
                    </TableHead>
                  ) : null}
                  {show("state") ? (
                    <TableHead {...sortProps("status")}>State</TableHead>
                  ) : null}
                  {show("requests") ? (
                    <TableHead
                      className="hidden text-right lg:table-cell"
                      {...sortProps("requests")}
                    >
                      Requests
                    </TableHead>
                  ) : null}
                  {show("latency") ? (
                    <TableHead
                      className="hidden text-right sm:table-cell"
                      {...sortProps("latency")}
                    >
                      Latency
                    </TableHead>
                  ) : null}
                  {show("cost") ? (
                    <TableHead
                      className="hidden text-right lg:table-cell"
                      {...sortProps("cost")}
                    >
                      Cost / 1K
                    </TableHead>
                  ) : null}
                  {show("share") ? (
                    <TableHead
                      className="hidden w-40 xl:table-cell"
                      {...sortProps("requests")}
                    >
                      Share
                    </TableHead>
                  ) : null}
                </TableRow>
              </TableHeader>
              <TableBody>
                {pageRows.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={visibleColumnCount} className="p-0">
                      <EmptyState
                        icon={Filter}
                        title="No matching deployments"
                        description="Try a different search term or clear the status filter."
                      />
                    </TableCell>
                  </TableRow>
                ) : (
                  pageRows.map((m) => {
                    const isSelected = selected.has(m.id);
                    const share = shareOf(m);
                    return (
                      <TableRow
                        key={m.id}
                        selected={isSelected}
                        onClick={() => openDetails(m.id)}
                        className="cursor-pointer"
                      >
                        <TableSelectionCell
                          label={`Select ${m.name}`}
                          checked={isSelected}
                          onCheckedChange={(c) => toggleRow(m.id, c)}
                        />
                        <TableCell className="max-w-[16rem]">
                          <Link asChild>
                            <button
                              type="button"
                              className="block max-w-full truncate text-left font-semibold"
                              title={m.name}
                              onClick={(e) => {
                                e.stopPropagation();
                                openDetails(m.id);
                              }}
                            >
                              {m.name}
                            </button>
                          </Link>
                          <div
                            className="truncate font-mono text-caption text-neutral-fg3"
                            title={m.id}
                          >
                            {m.id}
                          </div>
                        </TableCell>
                        {show("model") ? (
                          <TableCell className="hidden max-w-[10rem] md:table-cell">
                            <span
                              className="block truncate font-mono text-neutral-fg2"
                              title={m.version || undefined}
                            >
                              {m.version || "Default"}
                            </span>
                          </TableCell>
                        ) : null}
                        {show("provider") ? (
                          <TableCell className="hidden sm:table-cell">
                            <Badge
                              appearance="tint"
                              color="neutral"
                              className="max-w-[10rem]"
                            >
                              <span className="truncate">{m.provider}</span>
                            </Badge>
                          </TableCell>
                        ) : null}
                        {show("state") ? (
                          <TableCell>
                            <Badge
                              appearance="tint"
                              color={statusConfig[m.status].color}
                              dot
                            >
                              {statusConfig[m.status].state}
                            </Badge>
                          </TableCell>
                        ) : null}
                        {show("requests") ? (
                          <TableCell className="hidden text-right font-mono tabular-nums lg:table-cell">
                            {m.totalRequests.toLocaleString()}
                          </TableCell>
                        ) : null}
                        {show("latency") ? (
                          <TableCell className="hidden text-right font-mono tabular-nums sm:table-cell">
                            {formatLatency(m.latencyMs)}
                          </TableCell>
                        ) : null}
                        {show("cost") ? (
                          <TableCell className="hidden text-right font-mono tabular-nums lg:table-cell">
                            {costPer1k(m.costPerToken)}
                          </TableCell>
                        ) : null}
                        {show("share") ? (
                          <TableCell className="hidden xl:table-cell">
                            <div className="flex items-center gap-2">
                              <ProgressBar
                                value={share}
                                size="md"
                                className="flex-1"
                                aria-label={`${m.name} share of usage`}
                              />
                              <span className="w-12 text-right font-mono text-caption text-neutral-fg2 tabular-nums">
                                {share.toFixed(1)}%
                              </span>
                            </div>
                          </TableCell>
                        ) : null}
                      </TableRow>
                    );
                  })
                )}
              </TableBody>
            </Table>
          </DataTableShell>

          <Card className="mt-6 mb-8">
            <CardHeader
              action={
                <Tabs
                  size="sm"
                  items={[
                    { value: "latency", label: "Latency" },
                    { value: "requests", label: "Requests" },
                  ]}
                  value={chartMetric}
                  onValueChange={(v) => setChartMetric(v as ChartMetric)}
                />
              }
            >
              <CardTitle>Deployment comparison</CardTitle>
              <CardDescription>
                {chartMetric === "latency"
                  ? "Average latency per deployment (top 8 by traffic)"
                  : "Total requests per deployment (top 8 by traffic)"}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ChartBar
                data={chartData}
                xKey="name"
                series={[
                  {
                    key: "value",
                    name:
                      chartMetric === "latency" ? "Avg latency" : "Requests",
                  },
                ]}
                layout="horizontal"
                height={Math.max(180, chartData.length * 40)}
                valueFormat={
                  chartMetric === "latency" ? formatLatency : compactNumber
                }
                caption="Deployment comparison"
              />
            </CardContent>
          </Card>
        </>
      ) : null}

      <Drawer open={drawerOpen} onOpenChange={setDrawerOpen}>
        <DrawerContent side="right" size="md">
          <DrawerHeader>
            <DrawerTitle>{detail?.name ?? "Deployment details"}</DrawerTitle>
            <DrawerDescription>
              {detail
                ? [detail.provider, detail.version]
                    .filter(Boolean)
                    .join(" \u00b7 ")
                : "Deployment"}
            </DrawerDescription>
          </DrawerHeader>
          {detail ? (
            <DrawerBody className="space-y-6">
              <section className="space-y-2">
                <h3 className="text-subtitle text-neutral-fg1">Status</h3>
                <div className="flex flex-wrap items-center gap-3">
                  <StateLabel status={detail.status} />
                  <Badge
                    appearance="tint"
                    color={statusConfig[detail.status].color}
                    dot
                  >
                    {statusConfig[detail.status].label}
                  </Badge>
                </div>
              </section>

              <section className="space-y-2">
                <h3 className="text-subtitle text-neutral-fg1">Endpoint</h3>
                <div className="flex items-center gap-2 rounded-md border border-neutral-stroke2 bg-neutral-bg2 py-1 pr-1 pl-3">
                  <code
                    className="flex-1 truncate font-mono text-caption text-neutral-fg2"
                    title={detail.id}
                  >
                    {detail.id}
                  </code>
                  <CopyToClipboard text={detail.id} />
                </div>
              </section>

              <section className="space-y-2">
                <h3 className="text-subtitle text-neutral-fg1">Metrics</h3>
                <dl className="grid grid-cols-2 gap-2">
                  <DetailMetric
                    label="Avg latency"
                    value={formatLatency(detail.latencyMs)}
                  />
                  <DetailMetric
                    label="Throughput"
                    value={compactNumber(detail.throughput)}
                  />
                  <DetailMetric
                    label="Uptime"
                    value={`${detail.uptime.toFixed(2)}%`}
                  />
                  <DetailMetric
                    label="Requests"
                    value={detail.totalRequests.toLocaleString()}
                  />
                  <DetailMetric
                    label="Cost / 1K tokens"
                    value={costPer1k(detail.costPerToken)}
                  />
                  <DetailMetric
                    label="Share of usage"
                    value={`${shareOf(detail).toFixed(1)}%`}
                  />
                </dl>
                <ProgressBar
                  value={shareOf(detail)}
                  size="md"
                  aria-label={`${detail.name} share of usage`}
                />
              </section>
            </DrawerBody>
          ) : null}
          <DrawerFooter>
            <DrawerClose asChild>
              <Button variant="outline">Close</Button>
            </DrawerClose>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </PageContainer>
  );
}
