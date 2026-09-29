"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  Check,
  ChevronDown,
  Download,
  Filter,
  MoreHorizontal,
  Pencil,
  RefreshCw,
  Shield,
  ShieldCheck,
  Trash2,
  UserCheck,
  UserPlus,
  Users,
  UsersRound,
  X,
} from "lucide-react";

import {
  DataTableShell,
  DataTableSkeleton,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Avatar } from "@/components/ui/avatar";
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
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Link } from "@/components/ui/link";
import { MessageBar } from "@/components/ui/message-bar";
import { Persona } from "@/components/ui/persona";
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
import { TabPanel, Tabs } from "@/components/ui/tabs";
import {
  Toolbar,
  ToolbarButton,
  ToolbarDivider,
  ToolbarSpacer,
} from "@/components/ui/toolbar";
import {
  searchUsersResultAction,
  type UserRecord,
  type UserRole,
} from "@/lib/actions/users/users.actions";
import { useDashboard } from "@/lib/dashboard-context";
import { exportToCsv, exportToExcel, exportToPdf } from "@/lib/export-utils";
import { cn } from "@/lib/utils";

const ROLES = ["admin", "editor", "viewer"] as const;

const roleColor: Record<UserRole, "purple" | "informative" | "neutral"> = {
  admin: "purple",
  editor: "informative",
  viewer: "neutral",
};

const DAY_MS = 86_400_000;

type SortKey = "name" | "email" | "role" | "status" | "lastActive";
type SortState = { key: SortKey; dir: "asc" | "desc" };

function toDate(iso: string) {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}

function formatDate(iso: string) {
  const d = toDate(iso);
  if (!d) return iso || "-";
  return d.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function formatDateTime(iso: string) {
  const d = toDate(iso);
  if (!d) return iso || "-";
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

function formatRelative(iso: string) {
  const d = toDate(iso);
  if (!d) return iso || "-";
  const diffSec = Math.round((d.getTime() - Date.now()) / 1000);
  const abs = Math.abs(diffSec);
  if (abs < 60) return "just now";
  if (abs < 3600) return rtf.format(Math.round(diffSec / 60), "minute");
  if (abs < 86_400) return rtf.format(Math.round(diffSec / 3600), "hour");
  if (abs < 86_400 * 30) return rtf.format(Math.round(diffSec / 86_400), "day");
  if (abs < 86_400 * 365)
    return rtf.format(Math.round(diffSec / (86_400 * 30)), "month");
  return rtf.format(Math.round(diffSec / (86_400 * 365)), "year");
}

function capitalize(value: string) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function percent(part: number, total: number) {
  return total === 0 ? "0%" : `${Math.round((part / total) * 100)}%`;
}

function sortValue(u: UserRecord, key: SortKey): string | number {
  if (key === "lastActive") return toDate(u.lastActive)?.getTime() ?? 0;
  return (u[key] || "").toLowerCase();
}

const exportCols = [
  { key: "name" as const, label: "Name" },
  { key: "email" as const, label: "Email" },
  { key: "role" as const, label: "Role" },
  { key: "status" as const, label: "Status" },
  { key: "lastActive" as const, label: "Last Active" },
  { key: "joined" as const, label: "Joined" },
];

function StatusText({ status }: { status: UserRecord["status"] }) {
  return (
    <Badge
      appearance="tint"
      color={status === "active" ? "success" : "neutral"}
      dot
    >
      {capitalize(status)}
    </Badge>
  );
}

function RoleBadge({ role }: { role: UserRole }) {
  return (
    <Badge appearance="tint" color={roleColor[role]}>
      {role === "admin" ? <Shield strokeWidth={1.5} /> : null}
      {capitalize(role)}
    </Badge>
  );
}

function FieldRow({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="grid grid-cols-1 gap-1 border-b border-neutral-stroke2 py-3 last:border-b-0 sm:grid-cols-[140px_minmax(0,1fr)] sm:gap-4">
      <dt className="text-caption text-neutral-fg3 sm:text-body">{label}</dt>
      <dd className="min-w-0 text-body break-words text-neutral-fg1">
        {children}
      </dd>
    </div>
  );
}

function UserDetailsDrawer({
  user,
  onOpenChange,
}: {
  user: UserRecord | null;
  onOpenChange: (open: boolean) => void;
}) {
  const [tab, setTab] = useState("account");

  useEffect(() => {
    if (user) setTab("account");
  }, [user]);

  const joined = user ? toDate(user.joined) : null;
  const tenureDays = joined
    ? Math.max(0, Math.floor((Date.now() - joined.getTime()) / DAY_MS))
    : null;

  return (
    <Drawer open={user !== null} onOpenChange={onOpenChange}>
      <DrawerContent size="md">
        {user ? (
          <>
            <DrawerHeader>
              <div className="flex min-w-0 items-center gap-4">
                <Avatar
                  size="xl"
                  color="colorful"
                  fallback={user.name || "?"}
                />
                <div className="min-w-0">
                  <DrawerTitle>{user.name}</DrawerTitle>
                  <DrawerDescription
                    className={cn("truncate", !user.email && "font-mono")}
                  >
                    {user.email || user.id}
                  </DrawerDescription>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <RoleBadge role={user.role} />
                    <StatusText status={user.status} />
                  </div>
                </div>
              </div>
            </DrawerHeader>
            <div className="border-b border-neutral-stroke2 px-4">
              <Tabs
                items={[
                  { value: "account", label: "Account" },
                  { value: "activity", label: "Activity" },
                ]}
                value={tab}
                onValueChange={setTab}
              />
            </div>
            <DrawerBody>
              {tab === "account" ? (
                <TabPanel className="py-2">
                  <dl>
                    <FieldRow label="Display name">{user.name || "-"}</FieldRow>
                    <FieldRow label="Email">{user.email || "-"}</FieldRow>
                    <FieldRow label="User ID">
                      <span className="font-mono text-caption">{user.id}</span>
                    </FieldRow>
                    <FieldRow label="Role">
                      <RoleBadge role={user.role} />
                    </FieldRow>
                    <FieldRow label="Status">
                      <StatusText status={user.status} />
                    </FieldRow>
                  </dl>
                </TabPanel>
              ) : (
                <TabPanel className="py-2">
                  <dl>
                    <FieldRow label="Last active">
                      <time dateTime={user.lastActive}>
                        {formatRelative(user.lastActive)}
                      </time>
                      <span className="block text-caption text-neutral-fg3">
                        {formatDateTime(user.lastActive)}
                      </span>
                    </FieldRow>
                    <FieldRow label="Joined">
                      <time dateTime={user.joined}>
                        {formatDate(user.joined)}
                      </time>
                    </FieldRow>
                    <FieldRow label="Member for">
                      {tenureDays === null
                        ? "-"
                        : `${tenureDays} ${tenureDays === 1 ? "day" : "days"}`}
                    </FieldRow>
                  </dl>
                </TabPanel>
              )}
            </DrawerBody>
            <DrawerFooter className="hairline-t">
              <Button variant="primary">
                <Pencil />
                Edit
              </Button>
              <Button variant="outline">
                <ShieldCheck />
                Change role
              </Button>
              <Button variant="destructive" className="sm:ml-auto">
                <Trash2 />
                Remove
              </Button>
            </DrawerFooter>
          </>
        ) : (
          <DrawerTitle className="sr-only">User details</DrawerTitle>
        )}
      </DrawerContent>
    </Drawer>
  );
}

export default function UsersPage() {
  const { user: sessionUser } = useDashboard();
  const isDemo = sessionUser?.demo === true;

  const [users, setUsers] = useState<UserRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [roleFilter, setRoleFilter] = useState<UserRole | null>(null);
  const [sort, setSort] = useState<SortState>({ key: "name", dir: "asc" });
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const [detailsId, setDetailsId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      const res = await searchUsersResultAction({ pageSize: 1000 });
      if (!active) return;
      if (res.ok) {
        setUsers(res.data.users);
        setError(null);
      } else {
        setError(res.error.message || "The users directory is unavailable.");
      }
      setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const retry = useCallback(() => {
    setLoading(true);
    setError(null);
    setSelected(new Set());
    setReloadKey((k) => k + 1);
  }, []);

  const filtered = useMemo(() => {
    let list = users;
    if (search) {
      const q = search.toLowerCase();
      list = list.filter(
        (u) =>
          u.name.toLowerCase().includes(q) || u.email.toLowerCase().includes(q),
      );
    }
    if (roleFilter) {
      list = list.filter((u) => u.role === roleFilter);
    }
    return list;
  }, [users, search, roleFilter]);

  const sorted = useMemo(() => {
    const factor = sort.dir === "asc" ? 1 : -1;
    return [...filtered].sort((a, b) => {
      const av = sortValue(a, sort.key);
      const bv = sortValue(b, sort.key);
      if (av < bv) return -1 * factor;
      if (av > bv) return 1 * factor;
      return 0;
    });
  }, [filtered, sort]);

  const stats = useMemo(() => {
    const total = users.length;
    const active = users.filter((u) => u.status === "active").length;
    const admins = users.filter((u) => u.role === "admin").length;
    const cutoff = Date.now() - 30 * DAY_MS;
    const recent = users.filter((u) => {
      const d = toDate(u.joined);
      return d ? d.getTime() >= cutoff : false;
    }).length;
    const roleCounts = Object.fromEntries(
      ROLES.map((r) => [r, users.filter((u) => u.role === r).length]),
    ) as Record<UserRole, number>;
    return { total, active, admins, recent, roleCounts };
  }, [users]);

  const paged = sorted.slice((page - 1) * pageSize, page * pageSize);
  const hasFilters = Boolean(search || roleFilter);
  const selectedUsers = useMemo(
    () => users.filter((u) => selected.has(u.id)),
    [users, selected],
  );
  const exportRows = selectedUsers.length > 0 ? selectedUsers : filtered;
  const detailsUser = users.find((u) => u.id === detailsId) ?? null;

  const pageSelectedCount = paged.filter((u) => selected.has(u.id)).length;
  const allPageSelected =
    paged.length > 0 && pageSelectedCount === paged.length;
  const somePageSelected = pageSelectedCount > 0 && !allPageSelected;

  const toggleRow = (id: string, checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (checked) next.add(id);
      else next.delete(id);
      return next;
    });
  };

  const togglePage = (checked: boolean) => {
    setSelected((prev) => {
      const next = new Set(prev);
      for (const u of paged) {
        if (checked) next.add(u.id);
        else next.delete(u.id);
      }
      return next;
    });
  };

  const toggleSort = (key: SortKey) => {
    setSort((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "asc" ? "desc" : "asc" }
        : { key, dir: "asc" },
    );
    setPage(1);
  };

  const sortDir = (key: SortKey) => (sort.key === key ? sort.dir : null);

  const applyRole = (role: UserRole | null) => {
    setRoleFilter(role);
    setPage(1);
  };

  const clearFilters = () => {
    setSearch("");
    setRoleFilter(null);
    setPage(1);
  };

  const commandBar = (
    <Toolbar aria-label="Users commands" iconOnlyBelow="sm">
      <ToolbarButton appearance="primary" icon={<UserPlus />}>
        Add a user
      </ToolbarButton>
      <ToolbarButton
        icon={<RefreshCw className={cn(loading && "animate-spin")} />}
        onClick={retry}
        disabled={loading}
      >
        Refresh
      </ToolbarButton>
      <ToolbarDivider />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton
            icon={<Download />}
            disabled={loading || exportRows.length === 0}
          >
            Export
            <ChevronDown className="ml-0.5 inline size-4" strokeWidth={1.5} />
          </ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start">
          <DropdownMenuLabel className="text-caption font-normal text-neutral-fg3">
            {selectedUsers.length > 0
              ? `${selectedUsers.length} selected users`
              : `${filtered.length} users in view`}
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuItem
            onClick={() => exportToCsv("users", exportRows, exportCols)}
          >
            Export as CSV
          </DropdownMenuItem>
          <DropdownMenuItem
            onClick={() => exportToExcel("users", exportRows, exportCols)}
          >
            Export as Excel
          </DropdownMenuItem>
          <DropdownMenuItem
            onClick={() =>
              exportToPdf("users", "Users Report", exportRows, exportCols)
            }
          >
            Export as PDF
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <ToolbarButton icon={<Filter />} pressed={roleFilter !== null}>
            {roleFilter ? `Role: ${capitalize(roleFilter)}` : "Filter by role"}
            <ChevronDown className="ml-0.5 inline size-4" strokeWidth={1.5} />
          </ToolbarButton>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-48">
          <DropdownMenuItem onClick={() => applyRole(null)}>
            <Check
              className={cn("size-4", roleFilter && "opacity-0")}
              strokeWidth={1.5}
            />
            All roles
            <span className="ml-auto text-caption text-neutral-fg3 tabular-nums">
              {stats.total}
            </span>
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          {ROLES.map((r) => (
            <DropdownMenuItem key={r} onClick={() => applyRole(r)}>
              <Check
                className={cn("size-4", roleFilter !== r && "opacity-0")}
                strokeWidth={1.5}
              />
              {capitalize(r)}
              <span className="ml-auto text-caption text-neutral-fg3 tabular-nums">
                {stats.roleCounts[r]}
              </span>
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      {selected.size > 0 ? (
        <>
          <ToolbarSpacer />
          <span
            className="px-2 text-body text-neutral-fg2 tabular-nums"
            aria-live="polite"
          >
            {selected.size} selected
          </span>
          <ToolbarButton
            icon={<X />}
            onClick={() => setSelected(new Set())}
            iconOnlyBelow={false}
            aria-label="Clear selection"
          />
        </>
      ) : null}
    </Toolbar>
  );

  const tableBody = (() => {
    if (loading) return <DataTableSkeleton rows={6} columns={5} />;
    if (error) {
      return (
        <ErrorState
          className="py-12"
          title="Could not load users"
          description={error}
          retry={
            <Button variant="outline" size="sm" onClick={retry}>
              Try again
            </Button>
          }
        />
      );
    }
    if (filtered.length === 0) {
      return hasFilters ? (
        <EmptyState
          className="py-12"
          icon={Filter}
          title="No users match your filters"
          description="Try a different name, email or role."
          action={
            <Button variant="outline" size="sm" onClick={clearFilters}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          className="py-12"
          icon={UsersRound}
          title="No users yet"
          description="People appear here once they start using the assistant."
        />
      );
    }
    return (
      <Table>
        <TableHeader>
          <TableRow>
            <TableSelectionCell
              header
              label="Select all users on this page"
              checked={allPageSelected}
              indeterminate={somePageSelected}
              onCheckedChange={togglePage}
            />
            <TableHead
              sortDirection={sortDir("name")}
              onSort={() => toggleSort("name")}
            >
              Display name
            </TableHead>
            <TableHead
              className="hidden md:table-cell"
              sortDirection={sortDir("email")}
              onSort={() => toggleSort("email")}
            >
              Email
            </TableHead>
            <TableHead
              className="hidden sm:table-cell"
              sortDirection={sortDir("role")}
              onSort={() => toggleSort("role")}
            >
              Roles
            </TableHead>
            <TableHead
              sortDirection={sortDir("status")}
              onSort={() => toggleSort("status")}
            >
              Status
            </TableHead>
            <TableHead
              className="hidden lg:table-cell"
              sortDirection={sortDir("lastActive")}
              onSort={() => toggleSort("lastActive")}
            >
              Last active
            </TableHead>
            <TableHead className="w-12 text-right">
              <span className="sr-only">Actions</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {paged.map((u) => {
            const isSelected = selected.has(u.id);
            return (
              <TableRow
                key={u.id}
                selected={isSelected}
                className="cursor-pointer"
                onClick={() => setDetailsId(u.id)}
              >
                <TableSelectionCell
                  label={`Select ${u.name}`}
                  checked={isSelected}
                  onCheckedChange={(c) => toggleRow(u.id, c)}
                />
                <TableCell className="max-w-[14rem] sm:max-w-[18rem]">
                  <Persona
                    size="sm"
                    name={
                      <Link asChild>
                        <button
                          type="button"
                          className="max-w-full truncate text-left"
                          onClick={(e) => {
                            e.stopPropagation();
                            setDetailsId(u.id);
                          }}
                        >
                          {u.name}
                        </button>
                      </Link>
                    }
                    fallback={u.name || "?"}
                    secondaryText={
                      <span className="md:hidden">{u.email || u.id}</span>
                    }
                  />
                </TableCell>
                <TableCell className="hidden max-w-[16rem] md:table-cell">
                  <span
                    className={cn(
                      "block truncate text-neutral-fg2",
                      !u.email && "font-mono text-caption",
                    )}
                    title={u.email || u.id}
                  >
                    {u.email || u.id}
                  </span>
                </TableCell>
                <TableCell className="hidden sm:table-cell">
                  <RoleBadge role={u.role} />
                </TableCell>
                <TableCell>
                  <StatusText status={u.status} />
                </TableCell>
                <TableCell className="hidden text-neutral-fg2 tabular-nums lg:table-cell">
                  <time
                    dateTime={u.lastActive}
                    title={formatDateTime(u.lastActive)}
                  >
                    {formatRelative(u.lastActive)}
                  </time>
                </TableCell>
                <TableCell
                  className="text-right"
                  onClick={(e) => e.stopPropagation()}
                >
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        variant="subtle"
                        size="icon-sm"
                        aria-label={`Actions for ${u.name}`}
                      >
                        <MoreHorizontal strokeWidth={1.5} />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-44">
                      <DropdownMenuLabel className="truncate text-caption font-normal text-neutral-fg3">
                        {u.email || u.name}
                      </DropdownMenuLabel>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem onClick={() => setDetailsId(u.id)}>
                        <Users className="size-4" strokeWidth={1.5} />
                        View details
                      </DropdownMenuItem>
                      <DropdownMenuItem>
                        <Pencil className="size-4" strokeWidth={1.5} />
                        Edit
                      </DropdownMenuItem>
                      <DropdownMenuItem>
                        <ShieldCheck className="size-4" strokeWidth={1.5} />
                        Change role
                      </DropdownMenuItem>
                      <DropdownMenuSeparator />
                      <DropdownMenuItem className="text-destructive focus:text-destructive">
                        <Trash2 className="size-4" strokeWidth={1.5} />
                        Remove
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    );
  })();

  return (
    <PageContainer>
      <div className="space-y-5 pb-8">
        <PageHeader
          title="Active users"
          description="People who have used the assistant, from real activity."
          commandBar={commandBar}
        />

        {isDemo ? (
          <MessageBar intent="info" title="Demo session">
            You are viewing the users directory in read-only demo mode. Adding,
            editing or removing users is disabled.
          </MessageBar>
        ) : null}

        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          <StatCard
            label="Total users"
            value={String(stats.total)}
            icon={Users}
            loading={loading}
            lift={false}
            hint="Everyone in the directory"
          />
          <StatCard
            label="Active"
            value={String(stats.active)}
            icon={UserCheck}
            tone="green"
            loading={loading}
            lift={false}
            hint={`${percent(stats.active, stats.total)} of all users`}
          />
          <StatCard
            label="Admins"
            value={String(stats.admins)}
            icon={Shield}
            tone="purple"
            loading={loading}
            lift={false}
            hint={`${stats.roleCounts.editor} editors, ${stats.roleCounts.viewer} viewers`}
          />
          <StatCard
            label="New in 30 days"
            value={String(stats.recent)}
            icon={UserPlus}
            tone="orange"
            loading={loading}
            lift={false}
            hint="Joined in the last 30 days"
          />
        </div>

        <DataTableShell
          title="Users"
          description={
            loading
              ? "Loading users..."
              : error
                ? "Directory unavailable"
                : `${filtered.length} of ${users.length} users`
          }
          toolbar={
            hasFilters ? (
              <Button
                variant="subtle"
                size="sm"
                className="text-neutral-fg2"
                onClick={clearFilters}
              >
                <X strokeWidth={1.5} />
                Clear filters
              </Button>
            ) : undefined
          }
          search={
            <SearchInput
              placeholder="Search name or email"
              aria-label="Search users"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              onClear={() => {
                setSearch("");
                setPage(1);
              }}
            />
          }
          footer={
            !loading && !error && filtered.length > 0 ? (
              <PaginationBar
                page={page}
                pageSize={pageSize}
                totalItems={filtered.length}
                onPageChange={setPage}
                onPageSizeChange={(size) => {
                  setPageSize(size);
                  setPage(1);
                }}
              />
            ) : null
          }
        >
          {tableBody}
        </DataTableShell>
      </div>

      <UserDetailsDrawer
        user={detailsUser}
        onOpenChange={(open) => {
          if (!open) setDetailsId(null);
        }}
      />
    </PageContainer>
  );
}
