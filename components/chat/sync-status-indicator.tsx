"use client";

import { useEffect, useState } from "react";

import { CloudOff, RefreshCw } from "lucide-react";

import {
  getPendingCount,
  isOnline,
  isSyncing,
  subscribeSyncStatus,
} from "@/lib/chat/sync-outbox";
import { cn } from "@/lib/utils";

/**
 * Subtle caption that surfaces chat sync state: hidden when online and fully
 * synced, otherwise shows offline / syncing / unsynced-count. Writes are never
 * lost: they queue in the outbox and replay on reconnect.
 */
export function SyncStatusIndicator({ className }: { className?: string }) {
  const [state, setState] = useState({
    pending: 0,
    online: true,
    syncing: false,
  });

  useEffect(() => {
    const update = () =>
      setState({
        pending: getPendingCount(),
        online: isOnline(),
        syncing: isSyncing(),
      });
    update();
    return subscribeSyncStatus(update);
  }, []);

  const { pending, online, syncing } = state;
  if (online && pending === 0) return null;

  const label = !online
    ? pending
      ? `Offline · ${pending} unsynced`
      : "Offline"
    : syncing
      ? "Syncing"
      : `${pending} unsynced`;

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "inline-flex h-6 max-w-44 animate-fade-in items-center gap-1.5 text-caption",
        !online ? "text-warning" : "text-muted-foreground",
        className,
      )}
      title="Chat changes save locally and sync to the server when possible."
    >
      {!online ? (
        <CloudOff className="size-3.5 shrink-0" strokeWidth={1.5} />
      ) : (
        <RefreshCw
          strokeWidth={1.5}
          className={cn("size-3.5 shrink-0", syncing && "animate-spin")}
        />
      )}
      <span className="truncate metric">{label}</span>
    </div>
  );
}
