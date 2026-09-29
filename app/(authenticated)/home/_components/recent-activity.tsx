import NextLink from "next/link";

import { Activity } from "lucide-react";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type {
  ConversationLog,
  LogStatus,
} from "@/lib/actions/logs/logs.actions";

import { timeAgo } from "./home-utils";

const statusColor: Record<LogStatus, BadgeColor> = {
  success: "success",
  error: "danger",
  timeout: "warning",
  filtered: "neutral",
};

const statusLabel: Record<LogStatus, string> = {
  success: "Success",
  error: "Error",
  timeout: "Timeout",
  filtered: "Filtered",
};

export function RecentActivity({
  logs,
  loading,
  failed,
}: {
  logs: ConversationLog[];
  loading: boolean;
  failed: boolean;
}) {
  if (loading) {
    return (
      <div className="divide-y divide-neutral-stroke2" aria-hidden>
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="flex h-11 items-center gap-4 px-5">
            <div className="h-3.5 flex-1 skeleton-shimmer rounded-sm" />
            <div className="h-3.5 w-24 skeleton-shimmer rounded-sm" />
            <div className="h-3.5 w-12 skeleton-shimmer rounded-sm" />
          </div>
        ))}
      </div>
    );
  }
  if (failed) {
    return (
      <ErrorState
        size="sm"
        title="Activity unavailable"
        description="Recent conversations couldn't be loaded."
      />
    );
  }
  if (logs.length === 0) {
    return (
      <EmptyState
        size="sm"
        icon={Activity}
        title="No activity yet"
        description="Your latest conversations will show up here."
        action={
          <Button asChild size="sm" variant="outline">
            <NextLink href="/chat">Start a chat</NextLink>
          </Button>
        }
      />
    );
  }

  return (
    <Table className="min-w-[520px] table-fixed">
      <TableHeader>
        <TableRow>
          <TableHead className="pl-5">Prompt</TableHead>
          <TableHead className="w-[30%]">Model</TableHead>
          <TableHead className="w-24">Status</TableHead>
          <TableHead className="w-20 pr-5 text-right">Time</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {logs.map((log) => (
          <TableRow key={log.id}>
            <TableCell className="truncate pl-5">
              {log.input?.trim() || (
                <span className="text-neutral-fg3">No prompt text</span>
              )}
            </TableCell>
            <TableCell className="truncate text-neutral-fg2">
              {log.model}
              <span className="ml-1.5 text-caption text-neutral-fg3">
                {(log.inputTokens + log.outputTokens).toLocaleString()} tok
              </span>
            </TableCell>
            <TableCell>
              <Badge
                appearance="tint"
                color={statusColor[log.status]}
                size="sm"
              >
                {statusLabel[log.status]}
              </Badge>
            </TableCell>
            <TableCell className="pr-5 text-right text-caption text-neutral-fg3">
              {timeAgo(log.timestamp)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
