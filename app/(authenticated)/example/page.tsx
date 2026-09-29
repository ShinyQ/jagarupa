"use client";

import { type ReactNode, useMemo, useState } from "react";

import {
  Activity,
  Bold,
  Coins,
  Copy,
  Download,
  Edit3,
  Filter,
  Gauge,
  Italic,
  MoreHorizontal,
  PanelRightOpen,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Share2,
  SquareStack,
  Trash2,
  Underline,
  Users,
} from "lucide-react";

import { ChartSparkline } from "@/components/charts/lazy";
import { DataTableEmptyState } from "@/components/data/data-table-empty-state";
import {
  DataTableScrollRegion,
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { SectionHeader } from "@/components/layout/section-header";
import {
  Badge,
  type BadgeAppearance,
  type BadgeColor,
} from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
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
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { HelpText } from "@/components/ui/help-text";
import { IconButton } from "@/components/ui/icon-button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Link } from "@/components/ui/link";
import { LoadingSpinner } from "@/components/ui/loading-spinner";
import { LoadingState } from "@/components/ui/loading-state";
import { MessageBar } from "@/components/ui/message-bar";
import { Persona } from "@/components/ui/persona";
import { ProgressBar } from "@/components/ui/progress-bar";
import { RadioGroup } from "@/components/ui/radio";
import { SearchInput } from "@/components/ui/search-input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { StatCard } from "@/components/ui/stat-card";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
  TableSelectionCell,
} from "@/components/ui/table";
import { TabPanel, Tabs } from "@/components/ui/tabs";
import { Tag } from "@/components/ui/tag";
import { TextArea } from "@/components/ui/textarea";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
  ToolbarGroup,
  ToolbarSpacer,
} from "@/components/ui/toolbar";
import { toast } from "@/lib/hooks/use-toast";

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

function Specimen({
  id,
  title,
  description,
  children,
  action,
}: {
  id?: string;
  title: string;
  description?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <Card id={id} className="min-w-0 scroll-mt-4">
      <CardHeader action={action}>
        <CardTitle>{title}</CardTitle>
        {description ? (
          <CardDescription className="text-caption">
            {description}
          </CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  );
}

function Row({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <div className="space-y-2">
      {label ? (
        <p className="text-caption font-semibold text-neutral-fg3">{label}</p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

const SPARK = [12, 18, 14, 22, 19, 27, 24, 31].map((value, i) => ({
  name: `D${i + 1}`,
  value,
}));

const BADGE_APPEARANCES: BadgeAppearance[] = [
  "filled",
  "tint",
  "outline",
  "ghost",
];
const BADGE_COLORS: BadgeColor[] = [
  "brand",
  "success",
  "warning",
  "danger",
  "informative",
  "neutral",
  "subtle",
];

/* ------------------------------------------------------------------ */
/* DataGrid demo                                                       */
/* ------------------------------------------------------------------ */

type Member = {
  id: string;
  name: string;
  email: string;
  role: "Admin" | "Editor" | "Viewer";
  status: "Active" | "Invited" | "Suspended";
  tokens: number;
};

const MEMBERS: Member[] = [
  ["Adele Vance", "Admin", "Active", 128400],
  ["Alex Wilber", "Editor", "Active", 92310],
  ["Diego Siciliani", "Viewer", "Invited", 0],
  ["Grady Archie", "Editor", "Active", 45120],
  ["Henrietta Mueller", "Viewer", "Suspended", 3210],
  ["Isaiah Langer", "Editor", "Active", 67002],
  ["Johanna Lorenz", "Admin", "Active", 154870],
  ["Joni Sherman", "Viewer", "Active", 12044],
  ["Lee Gu", "Editor", "Invited", 0],
  ["Lidia Holloway", "Viewer", "Active", 8750],
  ["Lynne Robbins", "Editor", "Active", 38990],
  ["Megan Bowen", "Admin", "Active", 201330],
  ["Miriam Graham", "Viewer", "Suspended", 520],
  ["Nestor Wilke", "Editor", "Active", 74215],
  [
    "Patti Fernandez with a very long display name for truncation",
    "Viewer",
    "Active",
    15300,
  ],
  ["Pradeep Gupta", "Editor", "Active", 51100],
].map(([name, role, status, tokens], i) => ({
  id: `m-${i + 1}`,
  name: name as string,
  email: `${(name as string).split(" ")[0].toLowerCase()}@contoso.com`,
  role: role as Member["role"],
  status: status as Member["status"],
  tokens: tokens as number,
}));

type SortKey = "name" | "role" | "status" | "tokens";

const STATUS_COLOR: Record<Member["status"], BadgeColor> = {
  Active: "success",
  Invited: "informative",
  Suspended: "danger",
};

function DataGridDemo() {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({
    key: "name",
    dir: "asc",
  });
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [open, setOpen] = useState<Member | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const rows = q
      ? MEMBERS.filter(
          (m) =>
            m.name.toLowerCase().includes(q) ||
            m.email.toLowerCase().includes(q),
        )
      : MEMBERS;
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = a[sort.key];
      const bv = b[sort.key];
      return (
        (typeof av === "number" && typeof bv === "number"
          ? av - bv
          : String(av).localeCompare(String(bv))) * factor
      );
    });
  }, [query, sort]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const rows = filtered.slice((safePage - 1) * pageSize, safePage * pageSize);
  const allOnPage = rows.length > 0 && rows.every((r) => selected.has(r.id));
  const someOnPage = rows.some((r) => selected.has(r.id));

  function toggleSort(key: SortKey) {
    setSort((s) =>
      s.key === key
        ? { key, dir: s.dir === "asc" ? "desc" : "asc" }
        : { key, dir: "asc" },
    );
  }

  function toggleRow(id: string, checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function togglePage(checked: boolean) {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const r of rows) {
        if (checked) next.add(r.id);
        else next.delete(r.id);
      }
      return next;
    });
  }

  const head = (key: SortKey, label: string, className?: string) => (
    <TableHead
      className={className}
      sortable
      sortDirection={sort.key === key ? sort.dir : null}
      onSort={() => toggleSort(key)}
    >
      {label}
    </TableHead>
  );

  return (
    <>
      <DataTableShell
        title="Members"
        description="Selection, client-side sort, search, pagination and a details drawer."
        toolbar={
          <Toolbar aria-label="Members commands" iconOnlyBelow="md">
            <ToolbarButton appearance="primary" icon={<Plus />}>
              Add member
            </ToolbarButton>
            <ToolbarButton icon={<RefreshCw />}>Refresh</ToolbarButton>
            <ToolbarButton icon={<Download />}>Export</ToolbarButton>
            {selected.size > 0 ? (
              <>
                <ToolbarDivider />
                <ToolbarButton
                  icon={<Trash2 />}
                  onClick={() => setSelected(new Set())}
                >
                  Clear {selected.size} selected
                </ToolbarButton>
              </>
            ) : null}
          </Toolbar>
        }
        search={
          <SearchInput
            aria-label="Search members"
            placeholder="Search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
            onClear={() => setQuery("")}
          />
        }
        footer={
          <PaginationBar
            page={safePage}
            pageSize={pageSize}
            totalItems={filtered.length}
            onPageChange={setPage}
            onPageSizeChange={(n) => {
              setPageSize(n);
              setPage(1);
            }}
          />
        }
      >
        {rows.length === 0 ? (
          <DataTableEmptyState
            title="No members found"
            description="Try a different search term."
          />
        ) : (
          <DataTableScrollRegion>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableSelectionCell
                    header
                    label="Select all rows"
                    checked={allOnPage}
                    indeterminate={!allOnPage && someOnPage}
                    onCheckedChange={togglePage}
                  />
                  {head("name", "Name", "min-w-56")}
                  {head("role", "Role")}
                  {head("status", "Status")}
                  {head("tokens", "Tokens", "text-right")}
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((m) => (
                  <TableRow
                    key={m.id}
                    selected={selected.has(m.id)}
                    className="cursor-pointer"
                    onClick={() => setOpen(m)}
                  >
                    <TableSelectionCell
                      label={`Select ${m.name}`}
                      checked={selected.has(m.id)}
                      onCheckedChange={(c) => toggleRow(m.id, c)}
                    />
                    <TableCell className="max-w-72">
                      <Persona
                        size="sm"
                        name={<span className="block truncate">{m.name}</span>}
                        fallback={m.name}
                        secondaryText={
                          <span className="block truncate">{m.email}</span>
                        }
                        avatarColor="colorful"
                      />
                    </TableCell>
                    <TableCell className="text-neutral-fg2">{m.role}</TableCell>
                    <TableCell>
                      <Badge
                        appearance="tint"
                        color={STATUS_COLOR[m.status]}
                        dot
                      >
                        {m.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {m.tokens.toLocaleString()}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </DataTableScrollRegion>
        )}
      </DataTableShell>

      <Drawer open={open !== null} onOpenChange={(o) => !o && setOpen(null)}>
        <DrawerContent size="md">
          <DrawerHeader>
            <DrawerTitle>{open?.name ?? "Member"}</DrawerTitle>
            <DrawerDescription className="truncate">
              {open?.email}
            </DrawerDescription>
          </DrawerHeader>
          <DrawerBody>
            {open ? (
              <dl className="divide-y divide-neutral-stroke2">
                {(
                  [
                    ["Role", open.role],
                    [
                      "Status",
                      <Badge
                        key="s"
                        appearance="tint"
                        color={STATUS_COLOR[open.status]}
                        dot
                      >
                        {open.status}
                      </Badge>,
                    ],
                    ["Tokens used", open.tokens.toLocaleString()],
                    ["Member ID", <code key="id">{open.id}</code>],
                  ] as [string, ReactNode][]
                ).map(([k, v]) => (
                  <div
                    key={k}
                    className="flex items-center justify-between gap-4 py-3"
                  >
                    <dt className="text-neutral-fg3">{k}</dt>
                    <dd className="truncate font-semibold text-neutral-fg1">
                      {v}
                    </dd>
                  </div>
                ))}
              </dl>
            ) : null}
          </DrawerBody>
          <DrawerFooter>
            <Button>
              <Edit3 />
              Edit
            </Button>
            <DrawerClose asChild>
              <Button variant="outline">Close</Button>
            </DrawerClose>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function ExamplePage() {
  const [tab, setTab] = useState("overview");
  const [pillTab, setPillTab] = useState("day");
  const [radio, setRadio] = useState("standard");
  const [bold, setBold] = useState(true);
  const [italic, setItalic] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [tags, setTags] = useState(["gpt-4o", "retrieval", "production"]);

  return (
    <PageContainer size="xl">
      <PageHeader
        title="Component gallery"
        description="Fluent 2 building blocks used across the dashboard. Copy these patterns when building new pages."
        commandBar={
          <Toolbar aria-label="Gallery commands" iconOnlyBelow="sm">
            <ToolbarButton
              appearance="primary"
              icon={<PanelRightOpen />}
              onClick={() => setDrawerOpen(true)}
            >
              Open drawer
            </ToolbarButton>
            <ToolbarButton
              icon={<SquareStack />}
              onClick={() =>
                toast({
                  title: "Toast notification",
                  description: "Triggered from the command bar.",
                })
              }
            >
              Show toast
            </ToolbarButton>
            <ToolbarDivider />
            <ToolbarButton icon={<RefreshCw />}>Refresh</ToolbarButton>
            <ToolbarButton icon={<Share2 />}>Share</ToolbarButton>
          </Toolbar>
        }
      />

      <div className="space-y-8 pt-6">
        {/* Overview KPIs */}
        <section className="space-y-3">
          <SectionHeader
            title="KPI tiles"
            description="StatCard with tone, delta, hint and sparkline."
          />
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Active users"
              value="1,284"
              icon={Users}
              delta="+12.4%"
              hint="vs last week"
              sparkline={<ChartSparkline data={SPARK} caption="Users trend" />}
            />
            <StatCard
              label="Requests"
              value="48.2k"
              icon={Activity}
              tone="teal"
              delta="+3.1%"
              hint="vs last week"
            />
            <StatCard
              label="Avg latency"
              value="412 ms"
              icon={Gauge}
              tone="purple"
              delta="-8.0%"
              invertDelta
              hint="lower is better"
            />
            <StatCard
              label="Spend"
              value="$2,310"
              icon={Coins}
              tone="orange"
              delta="0%"
              hint="flat"
              loading={false}
            />
          </div>
        </section>

        <div className="grid gap-6 lg:grid-cols-2">
          {/* Buttons */}
          <Specimen
            id="buttons"
            title="Buttons"
            description="Appearances: primary, outline (default), subtle, transparent, destructive, link."
          >
            <Row label="Appearance">
              <Button>Primary</Button>
              <Button variant="outline">Default</Button>
              <Button variant="subtle">Subtle</Button>
              <Button variant="transparent">Transparent</Button>
              <Button variant="destructive">Delete</Button>
              <Button variant="link">Link</Button>
            </Row>
            <Row label="Size (24 / 32 / 40)">
              <Button size="sm">Small</Button>
              <Button>Medium</Button>
              <Button size="lg">Large</Button>
              <Button variant="outline" size="sm">
                Small
              </Button>
              <Button variant="outline">Medium</Button>
              <Button variant="outline" size="lg">
                Large
              </Button>
            </Row>
            <Row label="With icon">
              <Button>
                <Plus />
                New agent
              </Button>
              <Button variant="outline">
                <Download />
                Export
              </Button>
              <Button variant="subtle">
                <Settings />
                Configure
              </Button>
            </Row>
            <Row label="Icon only">
              <Button size="icon-sm" aria-label="Add">
                <Plus />
              </Button>
              <Button size="icon" variant="outline" aria-label="Copy">
                <Copy />
              </Button>
              <Button size="icon-lg" variant="subtle" aria-label="Settings">
                <Settings />
              </Button>
              <IconButton aria-label="More" variant="subtle">
                <MoreHorizontal />
              </IconButton>
              <IconButton aria-label="Add" variant="primary">
                <Plus />
              </IconButton>
            </Row>
            <Row label="Disabled">
              <Button disabled>Primary</Button>
              <Button variant="outline" disabled>
                Default
              </Button>
              <Button variant="subtle" disabled>
                Subtle
              </Button>
            </Row>
          </Specimen>

          {/* Badges */}
          <Specimen
            id="badges"
            title="Badges and tags"
            description="appearance x color. Status is expressed with color."
          >
            <div className="scrollbar-thin overflow-x-auto">
              <table className="text-caption">
                <thead>
                  <tr>
                    <th className="pr-3 pb-2 text-left font-semibold text-neutral-fg3" />
                    {BADGE_COLORS.map((c) => (
                      <th
                        key={c}
                        className="px-1 pb-2 text-left font-semibold text-neutral-fg3"
                      >
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {BADGE_APPEARANCES.map((a) => (
                    <tr key={a}>
                      <th className="py-1 pr-3 text-left font-semibold text-neutral-fg3">
                        {a}
                      </th>
                      {BADGE_COLORS.map((c) => (
                        <td key={c} className="px-1 py-1">
                          <Badge appearance={a} color={c}>
                            Label
                          </Badge>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Row label="Shape, size and dot">
              <Badge color="brand" appearance="filled" shape="circular">
                12
              </Badge>
              <Badge color="success" shape="square">
                Square
              </Badge>
              <Badge color="warning" size="sm" dot>
                Degraded
              </Badge>
              <Badge color="danger" size="lg" dot>
                Outage
              </Badge>
            </Row>
            <Row label="Dismissible tags">
              {tags.map((t) => (
                <Tag
                  key={t}
                  onRemove={() =>
                    setTags((prev) => prev.filter((x) => x !== t))
                  }
                >
                  {t}
                </Tag>
              ))}
              <Tag variant="neutral">neutral</Tag>
              <Tag variant="success">success</Tag>
            </Row>
          </Specimen>

          {/* Inputs */}
          <Specimen
            id="inputs"
            title="Inputs"
            description="32px fields, bottom stroke turns brand on focus."
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="ex-name">Agent name</Label>
                <Input id="ex-name" placeholder="e.g. Research assistant" />
                <HelpText>Shown in the agent picker.</HelpText>
              </div>
              <div>
                <Label htmlFor="ex-search">Search</Label>
                <SearchInput id="ex-search" placeholder="Search agents" />
              </div>
              <div>
                <Label htmlFor="ex-model">Model</Label>
                <Select defaultValue="gpt-4o">
                  <SelectTrigger id="ex-model">
                    <SelectValue placeholder="Select a model" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="gpt-4o">gpt-4o</SelectItem>
                    <SelectItem value="gpt-4o-mini">gpt-4o-mini</SelectItem>
                    <SelectItem value="o3-mini">o3-mini</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label htmlFor="ex-disabled">Disabled</Label>
                <Input
                  id="ex-disabled"
                  value="Read only value"
                  disabled
                  readOnly
                />
              </div>
              <div className="sm:col-span-2">
                <Label htmlFor="ex-prompt">System prompt</Label>
                <TextArea
                  id="ex-prompt"
                  rows={3}
                  placeholder="You are a helpful assistant..."
                />
              </div>
            </div>
          </Specimen>

          {/* Selection controls */}
          <Specimen
            id="selection"
            title="Checkbox, radio and switch"
            description="Selection controls with brand fill when on."
          >
            <div className="grid gap-6 sm:grid-cols-3">
              <div className="space-y-3">
                <p className="text-caption font-semibold text-neutral-fg3">
                  Checkbox
                </p>
                <Checkbox label="Stream responses" defaultChecked />
                <Checkbox label="Mixed state" indeterminate />
                <Checkbox label="Unchecked" />
                <Checkbox label="Disabled" disabled />
              </div>
              <div className="space-y-3">
                <p className="text-caption font-semibold text-neutral-fg3">
                  Radio
                </p>
                <RadioGroup
                  name="ex-tier"
                  value={radio}
                  onChange={setRadio}
                  options={[
                    { value: "standard", label: "Standard" },
                    { value: "premium", label: "Premium" },
                    { value: "legacy", label: "Legacy", disabled: true },
                  ]}
                />
              </div>
              <div className="space-y-3">
                <p className="text-caption font-semibold text-neutral-fg3">
                  Switch
                </p>
                <Switch label="File search" defaultChecked />
                <Switch label="Telemetry" />
                <Switch label="Disabled" disabled />
              </div>
            </div>
          </Specimen>

          {/* Tabs */}
          <Specimen
            id="tabs"
            title="Tabs"
            description="TabList with a 3px brand indicator, plus the subtle pill variant."
          >
            <Tabs
              items={[
                { value: "overview", label: "Overview" },
                { value: "activity", label: "Activity" },
                { value: "settings", label: "Settings" },
                { value: "disabled", label: "Disabled", disabled: true },
              ]}
              value={tab}
              onValueChange={setTab}
            />
            <TabPanel className="py-0 text-body text-neutral-fg2">
              Selected tab: <span className="font-semibold">{tab}</span>
            </TabPanel>
            <Tabs
              variant="pill"
              size="sm"
              items={[
                { value: "day", label: "24h" },
                { value: "week", label: "7d" },
                { value: "month", label: "30d" },
              ]}
              value={pillTab}
              onValueChange={setPillTab}
            />
          </Specimen>

          {/* Toolbar */}
          <Specimen
            id="toolbar"
            title="Toolbar"
            description="Command bar with a primary command, groups, toggles and a trailing search."
          >
            <div className="rounded-md border border-neutral-stroke2 p-1">
              <Toolbar aria-label="Example commands" iconOnlyBelow="md">
                <ToolbarButton appearance="primary" icon={<Plus />}>
                  New
                </ToolbarButton>
                <ToolbarButton icon={<RefreshCw />}>Refresh</ToolbarButton>
                <ToolbarButton icon={<Filter />}>Filter</ToolbarButton>
                <ToolbarDivider />
                <ToolbarGroup aria-label="Formatting">
                  <ToolbarButton
                    aria-label="Bold"
                    icon={<Bold />}
                    pressed={bold}
                    onClick={() => setBold((v) => !v)}
                  />
                  <ToolbarButton
                    aria-label="Italic"
                    icon={<Italic />}
                    pressed={italic}
                    onClick={() => setItalic((v) => !v)}
                  />
                  <ToolbarButton
                    aria-label="Underline"
                    icon={<Underline />}
                    disabled
                  />
                </ToolbarGroup>
                <ToolbarSpacer />
                <SearchInput
                  aria-label="Search commands"
                  placeholder="Search"
                  className="w-full sm:w-48"
                />
              </Toolbar>
            </div>
            <Toolbar size="sm" aria-label="Small commands">
              <ToolbarButton icon={<Edit3 />}>Edit</ToolbarButton>
              <ToolbarButton icon={<Copy />}>Duplicate</ToolbarButton>
              <ToolbarButton icon={<Trash2 />}>Delete</ToolbarButton>
            </Toolbar>
          </Specimen>

          {/* MessageBar */}
          <Specimen
            id="message-bar"
            title="MessageBar"
            description="Inline banners for info, success, warning and error."
          >
            <MessageBar intent="info" title="Demo session">
              Changes are not saved in demo sessions.
            </MessageBar>
            <MessageBar intent="success" title="Deployed">
              Agent published to production.
            </MessageBar>
            {!dismissed ? (
              <MessageBar
                intent="warning"
                title="Quota"
                onDismiss={() => setDismissed(true)}
                actions={
                  <Button variant="outline" size="sm">
                    Review
                  </Button>
                }
              >
                You have used 85% of this month&apos;s tokens.
              </MessageBar>
            ) : (
              <Button variant="link" onClick={() => setDismissed(false)}>
                Restore dismissed message
              </Button>
            )}
            <MessageBar
              intent="error"
              title="Sync failed"
              layout="multiline"
              actions={
                <Button variant="outline" size="sm">
                  Retry
                </Button>
              }
            >
              Cosmos DB is unreachable. Threads are kept locally until the
              connection is restored.
            </MessageBar>
          </Specimen>

          {/* Card */}
          <Specimen
            id="cards"
            title="Card"
            description="Card header with a right-aligned CardAction link."
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <Card>
                <CardHeader
                  action={
                    <Link href="#cards" className="text-body">
                      View all
                    </Link>
                  }
                >
                  <CardTitle>Recommended</CardTitle>
                  <CardDescription className="text-caption">
                    Suggested next steps
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2 text-body text-neutral-fg2">
                  <p className="truncate">Enable file search for your agents</p>
                  <p className="truncate">Invite your team to the workspace</p>
                </CardContent>
              </Card>
              <Card interactive tabIndex={0}>
                <CardHeader>
                  <CardTitle>Interactive card</CardTitle>
                  <CardDescription className="text-caption">
                    Hover strengthens the border. No movement.
                  </CardDescription>
                </CardHeader>
                <CardFooter>
                  <Badge color="brand">New</Badge>
                  <span className="text-caption text-neutral-fg3">
                    Updated 2h ago
                  </span>
                </CardFooter>
              </Card>
            </div>
          </Specimen>

          {/* Overlays */}
          <Specimen
            id="overlays"
            title="Dialog and drawer"
            description="Modal dialog for confirmation, right overlay drawer for details."
          >
            <Row>
              <Dialog>
                <DialogTrigger asChild>
                  <Button variant="outline">Open dialog</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Delete agent?</DialogTitle>
                    <DialogDescription>
                      This permanently removes the agent and its configuration.
                    </DialogDescription>
                  </DialogHeader>
                  <DialogFooter>
                    <DialogClose asChild>
                      <Button variant="outline">Cancel</Button>
                    </DialogClose>
                    <DialogClose asChild>
                      <Button variant="destructive">Delete</Button>
                    </DialogClose>
                  </DialogFooter>
                </DialogContent>
              </Dialog>
              <Button variant="outline" onClick={() => setDrawerOpen(true)}>
                <PanelRightOpen />
                Open drawer
              </Button>
            </Row>
          </Specimen>

          {/* Persona + Link */}
          <Specimen
            id="persona"
            title="Persona and link"
            description="Avatar with name and secondary lines; brand and subtle links."
          >
            <div className="grid gap-4 sm:grid-cols-3">
              <Persona size="sm" name="Megan Bowen" secondaryText="Admin" />
              <Persona
                size="md"
                name="Alex Wilber"
                secondaryText="alex@contoso.com"
                avatarColor="brand"
              />
              <Persona
                size="lg"
                name="Johanna Lorenz"
                secondaryText="Product owner"
                tertiaryText="Available"
                avatarColor="colorful"
              />
            </div>
            <Row>
              <Link href="#persona">Default link</Link>
              <Link href="#persona" appearance="subtle">
                Subtle link
              </Link>
              <Link href="#persona" disabled>
                Disabled link
              </Link>
              <p className="text-body text-neutral-fg2">
                Read the{" "}
                <Link href="#persona" inline>
                  inline documentation link
                </Link>{" "}
                for details.
              </p>
            </Row>
          </Specimen>

          {/* Progress */}
          <Specimen
            id="progress"
            title="Progress and spinner"
            description="Thin brand progress bars and indeterminate spinners."
          >
            <div className="space-y-3">
              <ProgressBar value={64} showLabel />
              <ProgressBar value={92} variant="success" />
              <ProgressBar value={78} variant="warning" />
              <ProgressBar value={35} variant="destructive" size="lg" />
            </div>
            <Row>
              <LoadingSpinner size="sm" />
              <LoadingSpinner size="md" />
              <LoadingSpinner size="lg" />
            </Row>
          </Specimen>
        </div>

        {/* DataGrid */}
        <section id="data-grid" className="space-y-3">
          <SectionHeader
            title="DataGrid"
            description="DataTableShell + Table with selection, sortable headers and 44px rows. Click a row to open details."
          />
          <DataGridDemo />
        </section>

        {/* States */}
        <section id="states" className="space-y-3">
          <SectionHeader
            title="States"
            description="EmptyState, ErrorState, LoadingState and DataTableSkeleton."
          />
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <Card>
              <EmptyState
                icon={Search}
                title="No agents yet"
                description="Create your first agent to get started."
                size="sm"
                action={
                  <Button size="sm">
                    <Plus />
                    New agent
                  </Button>
                }
              />
            </Card>
            <Card>
              <ErrorState
                size="sm"
                description="We could not load this data."
                retry={
                  <Button variant="outline" size="sm">
                    <RefreshCw />
                    Retry
                  </Button>
                }
              />
            </Card>
            <Card>
              <LoadingState size="sm" label="Loading agents..." />
            </Card>
            <Card className="overflow-hidden md:col-span-2 xl:col-span-3">
              <DataTableSkeleton rows={4} columns={5} />
            </Card>
          </div>
        </section>
      </div>

      <Drawer open={drawerOpen} onOpenChange={setDrawerOpen}>
        <DrawerContent size="sm">
          <DrawerHeader>
            <DrawerTitle>Overlay drawer</DrawerTitle>
            <DrawerDescription>
              Right-side panel for details and quick edits.
            </DrawerDescription>
          </DrawerHeader>
          <DrawerBody className="space-y-4">
            <div>
              <Label htmlFor="drawer-name">Name</Label>
              <Input id="drawer-name" defaultValue="Research assistant" />
            </div>
            <Switch label="Enable file search" defaultChecked />
          </DrawerBody>
          <DrawerFooter>
            <DrawerClose asChild>
              <Button>Save</Button>
            </DrawerClose>
            <DrawerClose asChild>
              <Button variant="outline">Cancel</Button>
            </DrawerClose>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </PageContainer>
  );
}
