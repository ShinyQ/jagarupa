"use client";

import { useEffect, useMemo, useState } from "react";

import NextLink from "next/link";

import {
  Bot,
  Cpu,
  Filter,
  LayoutGrid,
  List,
  Loader2,
  MoreHorizontal,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Users,
  Wrench,
} from "lucide-react";

import {
  AgentCard,
  AgentIcon,
  BUILT_IN_AGENT,
  formatAgentDate,
} from "@/components/agents/agent-card";
import {
  DataTableScrollRegion,
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Link } from "@/components/ui/link";
import { MessageBar } from "@/components/ui/message-bar";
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
  ToolbarGroup,
} from "@/components/ui/toolbar";
import {
  type AgentDefinition,
  deleteAgent,
  fetchAgents,
} from "@/lib/agents/types";
import { useDashboard } from "@/lib/dashboard-context";
import { toast } from "@/lib/hooks/use-toast";

type ViewMode = "grid" | "table";
type SourceFilter = "all" | "built-in" | "custom";
type SortKey = "name" | "model" | "tools" | "source" | "updated";
type SortState = { key: SortKey; dir: "asc" | "desc" } | null;
type Row = { agent: AgentDefinition; builtIn: boolean };

const GRID_PAGE_SIZES = [12, 24, 48] as const;
const TABLE_PAGE_SIZES = [10, 15, 25, 50] as const;

const SOURCE_LABELS: Record<SourceFilter, string> = {
  all: "All sources",
  "built-in": "Built-in",
  custom: "Custom",
};

function matches(agent: AgentDefinition, q: string) {
  return (
    (agent.displayName || agent.name).toLowerCase().includes(q) ||
    agent.name.toLowerCase().includes(q) ||
    (agent.description ?? "").toLowerCase().includes(q) ||
    (agent.model ?? "").toLowerCase().includes(q)
  );
}

function sortValue(row: Row, key: SortKey): string | number {
  const { agent, builtIn } = row;
  switch (key) {
    case "name":
      return (agent.displayName || agent.name).toLowerCase();
    case "model":
      return (agent.model ?? "").toLowerCase();
    case "tools":
      return builtIn ? -1 : (agent.tools?.length ?? 0);
    case "source":
      return builtIn ? "built-in" : "custom";
    case "updated": {
      const t = agent.updatedAt ? new Date(agent.updatedAt).getTime() : 0;
      return Number.isNaN(t) ? 0 : t;
    }
  }
}

function Property({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid grid-cols-[120px_minmax(0,1fr)] gap-3 py-2 hairline-b last:border-b-0">
      <dt className="text-body text-neutral-fg3">{label}</dt>
      <dd className="min-w-0 text-body break-words text-neutral-fg1">
        {children}
      </dd>
    </div>
  );
}

export default function AgentsPage() {
  const { user } = useDashboard();
  const isDemo = user?.demo === true;

  const [agents, setAgents] = useState<AgentDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<AgentDefinition | null>(
    null,
  );
  const [deleting, setDeleting] = useState(false);
  const [search, setSearch] = useState("");
  const [source, setSource] = useState<SourceFilter>("all");
  const [view, setView] = useState<ViewMode>("table");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(TABLE_PAGE_SIZES[0]);
  const [sort, setSort] = useState<SortState>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [detail, setDetail] = useState<Row | null>(null);

  const q = search.trim().toLowerCase();

  const filtered = useMemo(() => {
    if (source === "built-in") return [];
    return q ? agents.filter((a) => matches(a, q)) : agents;
  }, [agents, q, source]);

  const showBuiltIn = source !== "custom" && (!q || matches(BUILT_IN_AGENT, q));

  const rows = useMemo<Row[]>(() => {
    const all: Row[] = [
      ...(showBuiltIn ? [{ agent: BUILT_IN_AGENT, builtIn: true }] : []),
      ...filtered.map((agent) => ({ agent, builtIn: false })),
    ];
    if (!sort) return all;
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...all].sort((a, b) => {
      const av = sortValue(a, sort.key);
      const bv = sortValue(b, sort.key);
      if (av < bv) return -1 * factor;
      if (av > bv) return 1 * factor;
      return 0;
    });
  }, [filtered, showBuiltIn, sort]);

  const paged = rows.slice((page - 1) * pageSize, page * pageSize);

  const stats = useMemo(() => {
    const unique = new Set(agents.flatMap((a) => a.tools ?? []));
    const totalTools = agents.reduce((n, a) => n + (a.tools?.length ?? 0), 0);
    return {
      total: agents.length + 1,
      custom: agents.length,
      uniqueTools: unique.size,
      avgTools: agents.length ? totalTools / agents.length : 0,
    };
  }, [agents]);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setAgents(await fetchAgents());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load agents");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function confirmDelete() {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await deleteAgent(pendingDelete.name);
      toast({ title: "Agent deleted", description: pendingDelete.name });
      const removed = pendingDelete.id;
      setSelected((prev) => {
        const next = new Set(prev);
        next.delete(removed);
        return next;
      });
      setDetail((d) => (d?.agent.id === removed ? null : d));
      setPendingDelete(null);
      await load();
    } catch (e) {
      toast({
        variant: "destructive",
        title: "Delete failed",
        description: e instanceof Error ? e.message : "Unknown error",
      });
    } finally {
      setDeleting(false);
    }
  }

  function changeView(next: ViewMode) {
    if (next === view) return;
    setView(next);
    setPageSize(next === "grid" ? GRID_PAGE_SIZES[0] : TABLE_PAGE_SIZES[0]);
    setPage(1);
  }

  function toggleSort(key: SortKey) {
    setSort((prev) =>
      prev?.key !== key
        ? { key, dir: "asc" }
        : prev.dir === "asc"
          ? { key, dir: "desc" }
          : null,
    );
    setPage(1);
  }

  function clearSearch() {
    setSearch("");
    setPage(1);
  }

  const selectableOnPage = paged.filter((r) => !r.builtIn);
  const selectedOnPage = selectableOnPage.filter((r) =>
    selected.has(r.agent.id),
  ).length;
  const selectedCustom = agents.filter((a) => selected.has(a.id));
  const singleSelected = selectedCustom.length === 1 ? selectedCustom[0] : null;

  function toggleAllOnPage(checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const r of selectableOnPage) {
        if (checked) next.add(r.agent.id);
        else next.delete(r.agent.id);
      }
      return next;
    });
  }

  function toggleOne(id: string, checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  const commandBar = (
    <Toolbar aria-label="Agent commands" iconOnlyBelow="sm">
      <ToolbarButton appearance="primary" asChild>
        <NextLink href="/agents/new">
          <Plus />
          <span className="max-sm:sr-only">New agent</span>
        </NextLink>
      </ToolbarButton>
      <ToolbarButton icon={<RefreshCw />} onClick={load} disabled={loading}>
        Refresh
      </ToolbarButton>
      {singleSelected ? (
        <>
          <ToolbarButton asChild>
            <NextLink href={`/agents/${singleSelected.name}/edit`}>
              <Pencil />
              <span className="max-sm:sr-only">Edit</span>
            </NextLink>
          </ToolbarButton>
          <ToolbarButton
            icon={<Trash2 />}
            onClick={() => setPendingDelete(singleSelected)}
          >
            Delete
          </ToolbarButton>
        </>
      ) : null}
      <ToolbarDivider />
      <ToolbarGroup aria-label="View">
        <ToolbarButton
          icon={<List />}
          pressed={view === "table"}
          onClick={() => changeView("table")}
        >
          List
        </ToolbarButton>
        <ToolbarButton
          icon={<LayoutGrid />}
          pressed={view === "grid"}
          onClick={() => changeView("grid")}
        >
          Grid
        </ToolbarButton>
      </ToolbarGroup>
      <ToolbarDivider />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton icon={<Filter />} pressed={source !== "all"}>
            {source === "all" ? "Filter" : SOURCE_LABELS[source]}
          </ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start">
          <DropdownMenuLabel>Source</DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={source}
            onValueChange={(v) => {
              setSource(v as SourceFilter);
              setPage(1);
            }}
          >
            {(Object.keys(SOURCE_LABELS) as SourceFilter[]).map((key) => (
              <DropdownMenuRadioItem key={key} value={key}>
                {SOURCE_LABELS[key]}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
        </DropdownMenuContent>
      </DropdownMenu>
    </Toolbar>
  );

  const agentActions = (agent: AgentDefinition) => (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="subtle"
          size="icon-sm"
          aria-label={`Actions for ${agent.displayName || agent.name}`}
          onClick={(e) => e.stopPropagation()}
        >
          <MoreHorizontal strokeWidth={1.5} className="size-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" onClick={(e) => e.stopPropagation()}>
        <DropdownMenuItem asChild>
          <NextLink href={`/agents/${agent.name}/edit`}>
            <Pencil strokeWidth={1.5} className="size-4" />
            Edit
          </NextLink>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          className="text-destructive"
          onClick={() => setPendingDelete(agent)}
        >
          <Trash2 strokeWidth={1.5} className="size-4" />
          Delete
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );

  const nothingToShow = rows.length === 0;
  const sortDir = (key: SortKey) => (sort?.key === key ? sort.dir : null);

  function renderBody() {
    if (loading) {
      return view === "grid" ? (
        <div
          role="status"
          aria-label="Loading agents"
          className="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-3"
        >
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="h-[188px] skeleton-shimmer rounded-lg" />
          ))}
        </div>
      ) : (
        <DataTableSkeleton rows={6} columns={6} />
      );
    }
    if (error) {
      return (
        <ErrorState
          title="Could not load agents"
          description={error}
          retry={
            <Button variant="outline" size="sm" onClick={load}>
              Retry
            </Button>
          }
        />
      );
    }
    if (nothingToShow) {
      return q ? (
        <EmptyState
          icon={Bot}
          tone="neutral"
          title="No agents match your search"
          description="Try a different name, identifier or model."
          action={
            <Button variant="outline" size="sm" onClick={clearSearch}>
              Clear search
            </Button>
          }
        />
      ) : (
        <EmptyState
          icon={Bot}
          title="No custom agents yet"
          description="Create your first one. It becomes selectable in chat as soon as it is saved."
          action={
            <Button asChild size="sm">
              <NextLink href="/agents/new">
                <Plus strokeWidth={1.5} />
                New agent
              </NextLink>
            </Button>
          }
        />
      );
    }

    if (view === "grid") {
      return (
        <div className="grid gap-4 bg-neutral-bg2 p-4 sm:grid-cols-2 xl:grid-cols-3 dark:bg-transparent">
          {paged.map((row) => (
            <AgentCard
              key={row.agent.id}
              agent={row.agent}
              builtIn={row.builtIn}
              actions={row.builtIn ? undefined : agentActions(row.agent)}
              onOpen={() => setDetail(row)}
            />
          ))}
          {!q && source !== "built-in" && agents.length === 0 ? (
            <NextLink
              href="/agents/new"
              className="flex min-h-[188px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-neutral-stroke1 p-5 text-center text-body text-neutral-fg2 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover hover:text-neutral-fg1"
            >
              <span className="flex size-10 items-center justify-center rounded-md bg-brand-subtle text-brand-subtle-foreground">
                <Plus strokeWidth={1.5} className="size-5" />
              </span>
              <span className="font-semibold">
                Create your first custom agent
              </span>
            </NextLink>
          ) : null}
        </div>
      );
    }

    return (
      <DataTableScrollRegion>
        <Table>
          <TableHeader>
            <TableRow>
              <TableSelectionCell
                header
                label="Select all agents on this page"
                checked={
                  selectableOnPage.length > 0 &&
                  selectedOnPage === selectableOnPage.length
                }
                indeterminate={
                  selectedOnPage > 0 && selectedOnPage < selectableOnPage.length
                }
                disabled={selectableOnPage.length === 0}
                onCheckedChange={toggleAllOnPage}
              />
              <TableHead
                sortable
                sortDirection={sortDir("name")}
                onSort={() => toggleSort("name")}
              >
                Name
              </TableHead>
              <TableHead
                sortable
                sortDirection={sortDir("model")}
                onSort={() => toggleSort("model")}
              >
                Model
              </TableHead>
              <TableHead
                sortable
                sortDirection={sortDir("tools")}
                onSort={() => toggleSort("tools")}
              >
                Tools
              </TableHead>
              <TableHead
                sortable
                sortDirection={sortDir("source")}
                onSort={() => toggleSort("source")}
              >
                Source
              </TableHead>
              <TableHead
                sortable
                sortDirection={sortDir("updated")}
                onSort={() => toggleSort("updated")}
                className="hidden md:table-cell"
              >
                Updated
              </TableHead>
              <TableHead className="w-12">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {paged.map((row) => {
              const { agent, builtIn } = row;
              const label = agent.displayName || agent.name;
              const isSelected = selected.has(agent.id);
              return (
                <TableRow
                  key={agent.id}
                  selected={isSelected}
                  onClick={() => setDetail(row)}
                  className="cursor-pointer"
                >
                  <TableSelectionCell
                    label={`Select ${label}`}
                    checked={isSelected}
                    disabled={builtIn}
                    onCheckedChange={(c) => toggleOne(agent.id, c)}
                  />
                  <TableCell className="max-w-[320px]">
                    <div className="flex min-w-0 items-center gap-2.5">
                      <AgentIcon agent={agent} builtIn={builtIn} size="sm" />
                      <div className="min-w-0">
                        <Link asChild className="block max-w-full truncate">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              setDetail(row);
                            }}
                          >
                            {label}
                          </button>
                        </Link>
                        <p className="truncate font-mono text-caption text-neutral-fg3">
                          {agent.name}
                        </p>
                      </div>
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <span className="block truncate font-mono text-caption text-neutral-fg2">
                      {agent.model || "default"}
                    </span>
                  </TableCell>
                  <TableCell className="text-neutral-fg2 tabular-nums">
                    {builtIn ? "Platform" : (agent.tools?.length ?? 0)}
                  </TableCell>
                  <TableCell>
                    <Badge
                      appearance="tint"
                      color={builtIn ? "informative" : "teal"}
                    >
                      {builtIn ? "Built-in" : "Custom"}
                    </Badge>
                  </TableCell>
                  <TableCell className="hidden text-neutral-fg2 tabular-nums md:table-cell">
                    {formatAgentDate(agent.updatedAt) ??
                      (builtIn ? "Read-only" : "Not set")}
                  </TableCell>
                  <TableCell className="text-right">
                    {builtIn ? null : agentActions(agent)}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </DataTableScrollRegion>
    );
  }

  const showPagination = !loading && !error && rows.length > 0;
  const count = rows.length;
  const detailAgent = detail?.agent;
  const detailUpdated = formatAgentDate(detailAgent?.updatedAt ?? null);
  const detailCreated = formatAgentDate(detailAgent?.createdAt ?? null);

  return (
    <PageContainer>
      <PageHeader
        title="Agents"
        description="Create and manage the assistants available in chat. The built-in AI-ME Assistant is always available and cannot be edited here."
        commandBar={commandBar}
      />

      {isDemo ? (
        <MessageBar
          intent="info"
          title="Demo session"
          className="mt-4"
          layout="multiline"
        >
          Demo sessions are read-only. You can browse agents and their details,
          but creating, editing and deleting agents is blocked.
        </MessageBar>
      ) : null}

      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total agents"
          value={stats.total}
          icon={Users}
          loading={loading}
          hint="Including built-in"
        />
        <StatCard
          label="Custom agents"
          value={stats.custom}
          icon={Sparkles}
          tone="purple"
          loading={loading}
          hint="Managed in this workspace"
        />
        <StatCard
          label="Tools in use"
          value={stats.uniqueTools}
          icon={Wrench}
          tone="teal"
          loading={loading}
          hint="Unique across custom agents"
        />
        <StatCard
          label="Avg tools per agent"
          value={stats.avgTools.toFixed(1)}
          icon={Cpu}
          tone="orange"
          loading={loading}
          hint="Custom agents only"
        />
      </div>

      <DataTableShell
        className="mt-4"
        title="Agent catalog"
        description={
          loading ? "Loading..." : `${count} agent${count === 1 ? "" : "s"}`
        }
        search={
          <SearchInput
            placeholder="Search agents"
            aria-label="Search agents"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            onClear={clearSearch}
            className="w-full sm:w-[260px]"
          />
        }
        footer={
          showPagination ? (
            <PaginationBar
              page={page}
              pageSize={pageSize}
              totalItems={rows.length}
              onPageChange={setPage}
              onPageSizeChange={(size) => {
                setPageSize(size);
                setPage(1);
              }}
              pageSizeOptions={
                view === "grid" ? GRID_PAGE_SIZES : TABLE_PAGE_SIZES
              }
            />
          ) : null
        }
      >
        {renderBody()}
      </DataTableShell>

      <Drawer
        open={detail !== null}
        onOpenChange={(open) => !open && setDetail(null)}
      >
        <DrawerContent size="md">
          {detail && detailAgent ? (
            <>
              <DrawerHeader>
                <div className="flex min-w-0 items-center gap-3">
                  <AgentIcon agent={detailAgent} builtIn={detail.builtIn} />
                  <div className="min-w-0">
                    <DrawerTitle>
                      {detailAgent.displayName || detailAgent.name}
                    </DrawerTitle>
                    <p className="truncate font-mono text-caption text-neutral-fg3">
                      {detailAgent.name}
                    </p>
                  </div>
                </div>
                <DrawerDescription className="pt-2">
                  {detailAgent.description || "No description provided."}
                </DrawerDescription>
              </DrawerHeader>
              <DrawerBody className="space-y-6 pb-4">
                {detail.builtIn ? (
                  <MessageBar intent="info">
                    Built-in agents are managed by the platform and are
                    read-only.
                  </MessageBar>
                ) : null}

                <section aria-labelledby="agent-properties">
                  <h3
                    id="agent-properties"
                    className="mb-1 text-subtitle text-neutral-fg1"
                  >
                    Properties
                  </h3>
                  <dl>
                    <Property label="Source">
                      <Badge
                        appearance="tint"
                        color={detail.builtIn ? "informative" : "teal"}
                      >
                        {detail.builtIn ? "Built-in" : "Custom"}
                      </Badge>
                    </Property>
                    <Property label="Provider">
                      {detailAgent.provider || "Platform default"}
                    </Property>
                    <Property label="Model">
                      <span className="font-mono">
                        {detailAgent.model || "default"}
                      </span>
                    </Property>
                    {detailCreated ? (
                      <Property label="Created">{detailCreated}</Property>
                    ) : null}
                    {detailUpdated ? (
                      <Property label="Updated">{detailUpdated}</Property>
                    ) : null}
                  </dl>
                </section>

                <section aria-labelledby="agent-tools">
                  <h3
                    id="agent-tools"
                    className="mb-2 flex items-center gap-2 text-subtitle text-neutral-fg1"
                  >
                    Tools
                    {!detail.builtIn ? (
                      <Badge appearance="tint" color="neutral">
                        {detailAgent.tools?.length ?? 0}
                      </Badge>
                    ) : null}
                  </h3>
                  {detail.builtIn ? (
                    <p className="text-body text-neutral-fg2">
                      Uses the platform tool set.
                    </p>
                  ) : detailAgent.tools?.length ? (
                    <ul className="divide-y divide-neutral-stroke2 rounded-md border border-neutral-stroke2">
                      {detailAgent.tools.map((t) => (
                        <li
                          key={t}
                          className="flex min-w-0 items-center gap-2 px-3 py-2"
                        >
                          <Wrench
                            aria-hidden
                            strokeWidth={1.5}
                            className="size-4 shrink-0 text-brand-foreground"
                          />
                          <span className="truncate font-mono text-caption text-neutral-fg1">
                            {t}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-body text-neutral-fg2">
                      No tools. The agent answers from its instructions only.
                    </p>
                  )}
                </section>

                {!detail.builtIn ? (
                  <section aria-labelledby="agent-instructions">
                    <h3
                      id="agent-instructions"
                      className="mb-2 text-subtitle text-neutral-fg1"
                    >
                      Instructions
                    </h3>
                    {detailAgent.instructions ? (
                      <pre className="max-h-72 scrollbar-thin overflow-auto rounded-md border border-neutral-stroke2 bg-neutral-bg2 p-3 font-mono text-caption break-words whitespace-pre-wrap text-neutral-fg1">
                        {detailAgent.instructions}
                      </pre>
                    ) : (
                      <p className="text-body text-neutral-fg2">
                        No instructions set.
                      </p>
                    )}
                  </section>
                ) : null}
              </DrawerBody>
              {!detail.builtIn ? (
                <DrawerFooter className="hairline-t">
                  <Button asChild>
                    <NextLink href={`/agents/${detailAgent.name}/edit`}>
                      <Pencil strokeWidth={1.5} />
                      Edit
                    </NextLink>
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => setPendingDelete(detailAgent)}
                  >
                    <Trash2 strokeWidth={1.5} />
                    Delete
                  </Button>
                </DrawerFooter>
              ) : null}
            </>
          ) : (
            <DrawerHeader>
              <DrawerTitle>Agent details</DrawerTitle>
            </DrawerHeader>
          )}
        </DrawerContent>
      </Drawer>

      <AlertDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => !open && setPendingDelete(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete agent?</AlertDialogTitle>
            <AlertDialogDescription>
              This permanently removes{" "}
              <strong className="break-all">
                {pendingDelete?.displayName || pendingDelete?.name}
              </strong>{" "}
              and it will no longer appear in chat. This cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={(e) => {
                e.preventDefault();
                confirmDelete();
              }}
              disabled={deleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleting ? <Loader2 className="size-4 animate-spin" /> : null}
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
