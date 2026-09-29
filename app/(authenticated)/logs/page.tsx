"use client";

import { type ReactNode, useEffect, useMemo, useState } from "react";

import {
  AlertTriangle,
  Ban,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  Coins,
  Copy,
  Download,
  FileSpreadsheet,
  FileText,
  ListFilter,
  MessageSquare,
  RotateCw,
  Search,
  Table as TableIcon,
  XCircle,
  Zap,
} from "lucide-react";

import {
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CopyToClipboard } from "@/components/ui/copy-to-clipboard";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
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
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
} from "@/components/ui/toolbar";
import {
  type AnalyticsOverview,
  getAnalyticsOverviewResultAction,
} from "@/lib/actions/analytics/analytics.actions";
import {
  type ConversationLog,
  type LogStatus,
  searchLogsResultAction,
} from "@/lib/actions/logs/logs.actions";
import { exportToCsv, exportToExcel, exportToPdf } from "@/lib/export-utils";
import { cn } from "@/lib/utils";

const statusConfig: Record<
  LogStatus,
  {
    label: string;
    color: NonNullable<BadgeProps["color"]>;
    icon: typeof CheckCircle2;
  }
> = {
  success: { label: "Success", color: "success", icon: CheckCircle2 },
  error: { label: "Error", color: "danger", icon: XCircle },
  timeout: { label: "Timeout", color: "warning", icon: Clock },
  filtered: { label: "Filtered", color: "neutral", icon: Ban },
};

const STATUS_FILTERS = [
  "all",
  "success",
  "error",
  "timeout",
  "filtered",
] as const;
type StatusFilter = (typeof STATUS_FILTERS)[number];

type SortKey =
  "timestamp" | "status" | "model" | "userId" | "tokens" | "latencyMs" | "cost";
type SortState = { key: SortKey; dir: "asc" | "desc" } | null;

const PAGE_SIZE = 20;

function formatLatency(ms: number) {
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

function parseDate(iso: string) {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

function formatWhen(iso: string) {
  const d = parseDate(iso);
  return d ? d.toLocaleString() : iso || "-";
}

function formatStamp(iso: string) {
  const d = parseDate(iso);
  if (!d) return { date: iso || "-", time: "" };
  return {
    date: d.toLocaleDateString(undefined, { month: "short", day: "2-digit" }),
    time: d.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    }),
  };
}

function latencyTone(ms: number) {
  if (ms >= 10_000) return "text-tone-red-fg";
  if (ms >= 5_000) return "text-status-warning-fg";
  return "text-neutral-fg1";
}

function sortValue(log: ConversationLog, key: SortKey): number | string {
  switch (key) {
    case "timestamp":
      return parseDate(log.timestamp)?.getTime() ?? 0;
    case "tokens":
      return log.inputTokens + log.outputTokens;
    case "latencyMs":
      return log.latencyMs;
    case "cost":
      return log.cost;
    default:
      return String(log[key] ?? "").toLowerCase();
  }
}

function StatusBadge({ status }: { status: LogStatus }) {
  const sc = statusConfig[status] ?? statusConfig.filtered;
  const Icon = sc.icon;
  return (
    <Badge appearance="tint" color={sc.color}>
      <Icon strokeWidth={1.5} />
      {sc.label}
    </Badge>
  );
}

/* Drawer building blocks */
function DetailField({
  label,
  value,
  mono = false,
  title,
}: {
  label: string;
  value: ReactNode;
  mono?: boolean;
  title?: string;
}) {
  return (
    <div className="min-w-0">
      <dt className="text-caption text-neutral-fg3">{label}</dt>
      <dd
        title={title}
        className={cn(
          "mt-0.5 truncate text-body text-neutral-fg1 tabular-nums",
          mono && "font-mono",
        )}
      >
        {value}
      </dd>
    </div>
  );
}

function PayloadBlock({ label, body }: { label: string; body: string }) {
  return (
    <section className="flex min-w-0 flex-col overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg2">
      <div className="flex h-9 items-center justify-between border-b border-neutral-stroke2 pr-1 pl-3">
        <h4 className="text-caption font-semibold text-neutral-fg2">{label}</h4>
        {body ? <CopyToClipboard text={body} /> : null}
      </div>
      <pre className="max-h-80 scrollbar-thin overflow-auto px-3 py-2.5 font-mono text-caption break-words whitespace-pre-wrap text-neutral-fg1">
        {body || <span className="text-neutral-fg3 italic">Empty</span>}
      </pre>
    </section>
  );
}

function CopyJsonButton({ json }: { json: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="outline"
      onClick={async () => {
        await navigator.clipboard.writeText(json);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }}
    >
      {copied ? (
        <Check className="h-4 w-4 text-status-success-fg" strokeWidth={1.5} />
      ) : (
        <Copy className="h-4 w-4" strokeWidth={1.5} />
      )}
      {copied ? "Copied" : "Copy JSON"}
    </Button>
  );
}

function LogDetailDrawer({
  log,
  open,
  onOpenChange,
}: {
  log: ConversationLog | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const json = useMemo(() => (log ? JSON.stringify(log, null, 2) : ""), [log]);
  return (
    <Drawer open={open && log !== null} onOpenChange={onOpenChange}>
      <DrawerContent size="lg">
        {log ? (
          <>
            <DrawerHeader>
              <DrawerTitle>Log entry</DrawerTitle>
              <DrawerDescription className="flex min-w-0 items-center gap-1">
                <span className="truncate font-mono text-caption">
                  {log.id}
                </span>
                <CopyToClipboard text={log.id} className="shrink-0" />
              </DrawerDescription>
            </DrawerHeader>
            <DrawerBody className="space-y-5 pb-4">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={log.status} />
                <span className="font-mono text-caption text-neutral-fg3">
                  {formatWhen(log.timestamp)}
                </span>
              </div>

              <dl className="grid grid-cols-1 gap-x-6 gap-y-4 rounded-lg border border-neutral-stroke2 p-4 sm:grid-cols-2">
                <DetailField
                  label="Timestamp"
                  value={formatWhen(log.timestamp)}
                  mono
                />
                <DetailField
                  label="Model"
                  value={log.model}
                  title={log.model}
                />
                <DetailField
                  label="User"
                  value={log.userId}
                  title={log.userId}
                  mono
                />
                <DetailField
                  label="Tokens (in / out)"
                  value={`${log.inputTokens.toLocaleString()} / ${log.outputTokens.toLocaleString()}`}
                />
                <DetailField
                  label="Latency"
                  value={
                    <span className={latencyTone(log.latencyMs)}>
                      {formatLatency(log.latencyMs)}
                    </span>
                  }
                />
                <DetailField label="Cost" value={`$${log.cost.toFixed(4)}`} />
              </dl>

              <PayloadBlock label="Request body" body={log.input} />
              <PayloadBlock label="Response body" body={log.output} />
            </DrawerBody>
            <DrawerFooter className="border-t border-neutral-stroke2">
              <CopyJsonButton json={json} />
            </DrawerFooter>
          </>
        ) : null}
      </DrawerContent>
    </Drawer>
  );
}

export default function LogsPage() {
  const [logs, setLogs] = useState<ConversationLog[]>([]);
  const [total, setTotal] = useState(0);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [sort, setSort] = useState<SortState>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [page, setPage] = useState(1);

  // Summary cards come from the analytics overview (fetched once).
  useEffect(() => {
    let active = true;
    getAnalyticsOverviewResultAction("30d").then((res) => {
      if (!active) return;
      if (res.ok) setOverview(res.data);
      setOverviewLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  // Debounce the search box; reset to the first page when it changes.
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchQuery);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchQuery]);

  // Reset to the first page when the status filter changes.
  useEffect(() => {
    setPage(1);
  }, [statusFilter]);

  // Server-side paginated log fetch (re-runs on page / search / status change).
  useEffect(() => {
    let active = true;
    setLoading(true);
    searchLogsResultAction({
      query: debouncedSearch || undefined,
      status: statusFilter === "all" ? undefined : statusFilter,
      page,
      pageSize: PAGE_SIZE,
    }).then((res) => {
      if (!active) return;
      if (res.ok) {
        setLogs(res.data.logs);
        setTotal(res.data.total);
        setSelected(new Set());
        setError(false);
      } else {
        setError(true);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [page, debouncedSearch, statusFilter, reloadKey]);

  const overviewStats = useMemo(
    () => [
      {
        label: "Total requests",
        value: overview ? overview.totalCalls.toLocaleString() : "-",
        icon: MessageSquare,
        tone: "brand" as const,
        hint: "Last 30 days",
      },
      {
        label: "Avg latency",
        value: overview ? formatLatency(Math.round(overview.avgLatency)) : "-",
        icon: Zap,
        tone: "teal" as const,
        hint: "Across all calls",
      },
      {
        label: "Error rate",
        value: overview ? `${(overview.errorRate * 100).toFixed(1)}%` : "-",
        icon: AlertTriangle,
        tone:
          overview && overview.errorRate >= 0.01
            ? ("red" as const)
            : ("green" as const),
        hint: "Target below 1%",
      },
      {
        label: "Total cost",
        value: overview ? `$${overview.totalCost.toFixed(2)}` : "-",
        icon: Coins,
        tone: "orange" as const,
        hint: "Estimated spend",
      },
    ],
    [overview],
  );

  const sortedLogs = useMemo(() => {
    if (!sort) return logs;
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...logs].sort((a, b) => {
      const av = sortValue(a, sort.key);
      const bv = sortValue(b, sort.key);
      if (av < bv) return -1 * factor;
      if (av > bv) return 1 * factor;
      return 0;
    });
  }, [logs, sort]);

  const toggleSort = (key: SortKey) =>
    setSort((s) =>
      !s || s.key !== key
        ? { key, dir: "asc" }
        : s.dir === "asc"
          ? { key, dir: "desc" }
          : null,
    );
  const sortDir = (key: SortKey) => (sort?.key === key ? sort.dir : null);

  const showLog = (id: string) => {
    setOpenId(id);
    setDrawerOpen(true);
  };

  const openLog = useMemo(
    () => logs.find((l) => l.id === openId) ?? null,
    [logs, openId],
  );

  const allSelected = logs.length > 0 && selected.size === logs.length;
  const someSelected = selected.size > 0 && !allSelected;
  const toggleAll = (checked: boolean) =>
    setSelected(checked ? new Set(logs.map((l) => l.id)) : new Set());
  const toggleOne = (id: string, checked: boolean) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });

  const hasFilters = Boolean(debouncedSearch) || statusFilter !== "all";
  const clearFilters = () => {
    setSearchQuery("");
    setStatusFilter("all");
  };

  // Export the selected rows when any are checked, otherwise the current page.
  const exportRows =
    selected.size > 0 ? logs.filter((l) => selected.has(l.id)) : logs;
  const exportDisabled = exportRows.length === 0;
  const refresh = () => setReloadKey((k) => k + 1);

  return (
    <PageContainer>
      <PageHeader
        title="Logs"
        description="Monitor AI conversations, track costs and debug issues."
        commandBar={
          <Toolbar aria-label="Logs commands" iconOnlyBelow="sm">
            <ToolbarButton
              icon={
                <RotateCw
                  strokeWidth={1.5}
                  className={cn(loading && "animate-spin")}
                />
              }
              onClick={refresh}
              disabled={loading}
            >
              Refresh
            </ToolbarButton>
            <ToolbarDivider />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <ToolbarButton
                  icon={<Download strokeWidth={1.5} />}
                  disabled={exportDisabled}
                >
                  {selected.size > 0 ? `Export (${selected.size})` : "Export"}
                  <ChevronDown
                    strokeWidth={1.5}
                    className="ml-0.5 inline h-4 w-4 text-neutral-fg2"
                  />
                </ToolbarButton>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start">
                <DropdownMenuItem
                  onClick={() =>
                    exportToCsv("logs", exportRows, [
                      { key: "timestamp", label: "Timestamp" },
                      { key: "status", label: "Status" },
                      { key: "model", label: "Model" },
                      { key: "inputTokens", label: "Input Tokens" },
                      { key: "outputTokens", label: "Output Tokens" },
                      { key: "latencyMs", label: "Latency (ms)" },
                      { key: "cost", label: "Cost ($)" },
                      { key: "userId", label: "User ID" },
                    ])
                  }
                >
                  <FileText className="h-4 w-4" strokeWidth={1.5} />
                  Export as CSV
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={() =>
                    exportToExcel("logs", exportRows, [
                      { key: "timestamp", label: "Timestamp" },
                      { key: "status", label: "Status" },
                      { key: "model", label: "Model" },
                      { key: "inputTokens", label: "Input Tokens" },
                      { key: "outputTokens", label: "Output Tokens" },
                      { key: "latencyMs", label: "Latency (ms)" },
                      { key: "cost", label: "Cost" },
                      { key: "userId", label: "User ID" },
                    ])
                  }
                >
                  <FileSpreadsheet className="h-4 w-4" strokeWidth={1.5} />
                  Export as Excel
                </DropdownMenuItem>
                <DropdownMenuItem
                  onClick={() =>
                    exportToPdf("logs", "Logs Report", exportRows, [
                      { key: "timestamp", label: "Time" },
                      { key: "status", label: "Status" },
                      { key: "model", label: "Model" },
                      { key: "latencyMs", label: "Latency" },
                      { key: "cost", label: "Cost" },
                      { key: "userId", label: "User ID" },
                    ])
                  }
                >
                  <TableIcon className="h-4 w-4" strokeWidth={1.5} />
                  Export as PDF
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
            {hasFilters ? (
              <>
                <ToolbarDivider />
                <ToolbarButton
                  icon={<ListFilter strokeWidth={1.5} />}
                  onClick={clearFilters}
                >
                  Clear filters
                </ToolbarButton>
              </>
            ) : null}
          </Toolbar>
        }
      />

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {overviewStats.map((s) => (
          <StatCard
            key={s.label}
            label={s.label}
            value={s.value}
            icon={s.icon}
            tone={s.tone}
            hint={s.hint}
            loading={overviewLoading}
          />
        ))}
      </div>

      <DataTableShell
        className="mt-6 mb-8"
        title="Conversation log"
        description={
          loading && logs.length === 0 ? (
            "Loading entries..."
          ) : (
            <span className="tabular-nums">
              {total.toLocaleString()} {total === 1 ? "entry" : "entries"}
              {hasFilters ? " matching filters" : ""}
              {selected.size > 0 ? `, ${selected.size} selected` : ""}
            </span>
          )
        }
        toolbar={
          <Toolbar
            aria-label="Filter by status"
            size="sm"
            className="scrollbar-none flex-nowrap overflow-x-auto"
          >
            {STATUS_FILTERS.map((s) => {
              const Icon = s === "all" ? null : statusConfig[s].icon;
              return (
                <ToolbarButton
                  key={s}
                  pressed={statusFilter === s}
                  onClick={() => setStatusFilter(s)}
                  icon={Icon ? <Icon strokeWidth={1.5} /> : undefined}
                  className="aria-pressed:font-semibold"
                >
                  {s === "all" ? "All" : statusConfig[s].label}
                </ToolbarButton>
              );
            })}
          </Toolbar>
        }
        search={
          <SearchInput
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onClear={() => setSearchQuery("")}
            placeholder="Search logs"
            aria-label="Search logs"
          />
        }
        footer={
          total > 0 && !error ? (
            <PaginationBar
              page={page}
              pageSize={PAGE_SIZE}
              totalItems={total}
              onPageChange={setPage}
            />
          ) : null
        }
      >
        {error && !loading ? (
          <ErrorState
            title="Could not load logs"
            description="The logs service did not respond. Check that the backend is running, then try again."
            retry={
              <Button variant="outline" size="sm" onClick={refresh}>
                <RotateCw className="h-4 w-4" strokeWidth={1.5} />
                Retry
              </Button>
            }
          />
        ) : loading && logs.length === 0 ? (
          <DataTableSkeleton rows={8} columns={7} />
        ) : logs.length === 0 ? (
          <EmptyState
            icon={Search}
            title={hasFilters ? "No matching logs" : "No logs yet"}
            description={
              hasFilters
                ? "Try a different search term or status filter."
                : "Start a conversation in Chat. Completed turns appear here."
            }
            action={
              hasFilters ? (
                <Button variant="outline" size="sm" onClick={clearFilters}>
                  Clear filters
                </Button>
              ) : undefined
            }
          />
        ) : (
          <Table
            className={cn(
              "transition-opacity duration-200 ease-fluent",
              loading && "opacity-60",
            )}
          >
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableSelectionCell
                  header
                  checked={allSelected}
                  indeterminate={someSelected}
                  onCheckedChange={toggleAll}
                  label="Select all rows"
                />
                <TableHead
                  sortable
                  sortDirection={sortDir("timestamp")}
                  onSort={() => toggleSort("timestamp")}
                >
                  Timestamp
                </TableHead>
                <TableHead
                  sortable
                  sortDirection={sortDir("status")}
                  onSort={() => toggleSort("status")}
                >
                  Status
                </TableHead>
                <TableHead
                  sortable
                  sortDirection={sortDir("model")}
                  onSort={() => toggleSort("model")}
                >
                  Model
                </TableHead>
                <TableHead
                  className="hidden md:table-cell"
                  sortable
                  sortDirection={sortDir("userId")}
                  onSort={() => toggleSort("userId")}
                >
                  User
                </TableHead>
                <TableHead
                  className="text-right"
                  sortable
                  sortDirection={sortDir("tokens")}
                  onSort={() => toggleSort("tokens")}
                >
                  Tokens
                </TableHead>
                <TableHead
                  className="text-right"
                  sortable
                  sortDirection={sortDir("latencyMs")}
                  onSort={() => toggleSort("latencyMs")}
                >
                  Latency
                </TableHead>
                <TableHead
                  className="hidden pr-4 text-right sm:table-cell"
                  sortable
                  sortDirection={sortDir("cost")}
                  onSort={() => toggleSort("cost")}
                >
                  Cost
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sortedLogs.map((log) => {
                const stamp = formatStamp(log.timestamp);
                const isChecked = selected.has(log.id);
                return (
                  <TableRow
                    key={log.id}
                    selected={isChecked || (drawerOpen && openId === log.id)}
                    className="cursor-pointer"
                    tabIndex={0}
                    aria-label={`Open log entry from ${formatWhen(log.timestamp)}`}
                    onClick={() => showLog(log.id)}
                    onKeyDown={(e) => {
                      if (e.target !== e.currentTarget) return;
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        showLog(log.id);
                      }
                    }}
                  >
                    <TableSelectionCell
                      checked={isChecked}
                      onCheckedChange={(c) => toggleOne(log.id, c)}
                      label={`Select log ${log.id}`}
                    />
                    <TableCell className="font-mono text-caption whitespace-nowrap">
                      <span className="text-neutral-fg3">{stamp.date}</span>{" "}
                      <span className="text-neutral-fg1">{stamp.time}</span>
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={log.status} />
                    </TableCell>
                    <TableCell className="max-w-[14rem]">
                      <div className="flex min-w-0 items-center gap-2">
                        <Bot
                          className="h-4 w-4 shrink-0 text-brand-foreground"
                          strokeWidth={1.5}
                        />
                        <span
                          className="truncate text-neutral-fg1"
                          title={log.model}
                        >
                          {log.model}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell className="hidden max-w-[12rem] md:table-cell">
                      <span
                        className="block truncate text-neutral-fg2"
                        title={log.userId}
                      >
                        {log.userId}
                      </span>
                    </TableCell>
                    <TableCell
                      className="text-right whitespace-nowrap tabular-nums"
                      title={`${log.inputTokens.toLocaleString()} in / ${log.outputTokens.toLocaleString()} out`}
                    >
                      {(log.inputTokens + log.outputTokens).toLocaleString()}
                    </TableCell>
                    <TableCell
                      className={cn(
                        "text-right whitespace-nowrap tabular-nums",
                        latencyTone(log.latencyMs),
                      )}
                    >
                      {formatLatency(log.latencyMs)}
                    </TableCell>
                    <TableCell className="hidden pr-4 text-right whitespace-nowrap text-neutral-fg2 tabular-nums sm:table-cell">
                      ${log.cost.toFixed(4)}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </DataTableShell>

      <LogDetailDrawer
        log={openLog}
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
      />
    </PageContainer>
  );
}
