import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa data table container: a white card (16px radius, 1px warm line)
  with an optional title row, a command bar row (toolbar left, actions +
  search right), the table itself and a footer (usually PaginationBar).
*/

export type DataTableShellProps = {
  children: ReactNode;
  className?: string;
  /** Optional heading rendered in the header row. */
  title?: ReactNode;
  /** Muted caption under the title. */
  description?: ReactNode;
  /** Left side of the command bar (Toolbar, filters, chips, search). */
  toolbar?: ReactNode;
  /** Right side of the command bar (export, primary action). */
  actions?: ReactNode;
  /** Search box pinned to the far right of the command bar. */
  search?: ReactNode;
  /** Content aligned right of the title (e.g. a "View all" link). */
  headerActions?: ReactNode;
  /** Rendered after the table body, e.g. a PaginationBar. */
  footer?: ReactNode;
};

export function DataTableShell({
  children,
  className,
  title,
  description,
  toolbar,
  actions,
  search,
  headerActions,
  footer,
}: DataTableShellProps) {
  const hasHeader = Boolean(
    title || description || toolbar || actions || search || headerActions,
  );
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card text-card-foreground",
        className,
      )}
    >
      {hasHeader ? (
        <DataTableToolbar
          title={title}
          description={description}
          actions={actions}
          search={search}
          headerActions={headerActions}
        >
          {toolbar}
        </DataTableToolbar>
      ) : null}
      {children}
      {footer}
    </div>
  );
}

export type DataTableToolbarProps = {
  children?: ReactNode;
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  search?: ReactNode;
  headerActions?: ReactNode;
  className?: string;
};

/** Header of a DataTableShell: title row, then a command bar (left commands, right actions + search). */
export function DataTableToolbar({
  children,
  title,
  description,
  actions,
  search,
  headerActions,
  className,
}: DataTableToolbarProps) {
  // Without left-side commands, actions and search join the title row so the
  // header does not waste a whole row on a lone search box.
  const inlineCommands = !children && Boolean(title || description);
  const hasTitle = Boolean(title || description || headerActions);
  const hasCommands = !inlineCommands && Boolean(children || actions || search);
  return (
    <div
      className={cn(
        "flex flex-col gap-3 border-b border-neutral-stroke2 px-4 pt-4 pb-3 md:px-5",
        !hasCommands && "pb-4",
        className,
      )}
    >
      {hasTitle ? (
        <div className="flex min-w-0 items-start justify-between gap-3">
          <div className="min-w-0">
            {title ? (
              <h3 className="truncate text-subtitle text-neutral-fg1">
                {title}
              </h3>
            ) : null}
            {description ? (
              <p className="mt-0.5 truncate text-caption text-neutral-fg3">
                {description}
              </p>
            ) : null}
          </div>
          {headerActions || (inlineCommands && (actions || search)) ? (
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
              {headerActions}
              {inlineCommands ? actions : null}
              {inlineCommands && search ? (
                <div className="w-40 sm:w-56 [&>*]:w-full">{search}</div>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
      {hasCommands ? (
        <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          {children ? (
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
              {children}
            </div>
          ) : (
            <div className="hidden flex-1 sm:block" />
          )}
          {actions || search ? (
            <div className="flex shrink-0 flex-wrap items-center gap-2 sm:justify-end">
              {actions}
              {search ? (
                <div className="w-full sm:w-56 [&>*]:w-full">{search}</div>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export function DataTableScrollRegion({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("min-w-0 scrollbar-thin overflow-x-auto", className)}>
      {children}
    </div>
  );
}

export type DataTableSkeletonProps = {
  rows?: number;
  columns?: number;
  className?: string;
};

/** Pulsing placeholder rows sized like the Table primitive (40px header, 48px rows), for loading states. */
export function DataTableSkeleton({
  rows = 6,
  columns = 4,
  className,
}: DataTableSkeletonProps) {
  return (
    <div
      role="status"
      aria-label="Loading"
      className={cn("divide-y divide-neutral-stroke2", className)}
    >
      <div className="flex h-10 items-center gap-6 bg-neutral-bg3 px-3">
        {Array.from({ length: columns }, (_, c) => (
          <div
            key={c}
            className="h-3 flex-1 shimmer rounded-full bg-neutral-bg5"
            style={{ maxWidth: c === 0 ? 160 : 96 }}
          />
        ))}
      </div>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} className="flex h-12 items-center gap-6 px-3">
          {Array.from({ length: columns }, (_, c) => (
            <div
              key={c}
              className="h-3 flex-1 shimmer rounded-full bg-neutral-bg4"
              style={{
                maxWidth:
                  c === 0
                    ? 200 - ((r * 37) % 60)
                    : 120 - ((r * 23 + c * 11) % 50),
              }}
            />
          ))}
        </div>
      ))}
      <span className="sr-only">Loading...</span>
    </div>
  );
}
