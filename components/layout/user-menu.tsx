"use client";

import Image from "next/image";
import Link from "next/link";

import { LogOut, Settings } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";

const ORG_NAME = "Mitra Integrasi Informatika";

export type UserMenuUser = {
  name?: string;
  email?: string;
  image?: string;
  demo?: boolean;
};

function getInitials(name?: string) {
  return (name?.trim() || "U")
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function UserAvatar({
  user,
  size = "md",
  className,
}: {
  user?: UserMenuUser | null;
  /** `md` 32px (app bar), `lg` 64px (persona flyout). */
  size?: "md" | "lg";
  className?: string;
}) {
  return (
    <span
      className={cn(
        "relative flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-primary font-semibold text-primary-foreground",
        size === "lg" ? "size-16" : "size-8",
        className,
      )}
    >
      {user?.image ? (
        <Image
          src={user.image}
          alt={user.name ?? "User"}
          width={64}
          height={64}
          className="size-full object-cover"
        />
      ) : (
        <span className={size === "lg" ? "text-title3" : "text-caption"}>
          {getInitials(user?.name)}
        </span>
      )}
    </span>
  );
}

export function DemoBadge({ className }: { className?: string }) {
  return (
    <Badge variant="warning" size="sm" className={className}>
      Demo
    </Badge>
  );
}

/**
 * Microsoft 365 style persona flyout: organisation + sign out on top, then a
 * large avatar with name, email, demo state and a "View account" link.
 */
export function UserMenu({
  user,
  onSignOut,
}: {
  user?: UserMenuUser | null;
  onSignOut?: () => void;
}) {
  const showEmail = Boolean(user?.email && user.email !== user.name);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label="Account manager"
          title={user?.name ?? "Account"}
          className="group inline-flex size-10 shrink-0 items-center justify-center rounded-md outline-hidden focus-ring-appbar transition-colors duration-150 ease-fluent hover:bg-appbar-hover active:bg-appbar-pressed data-[state=open]:bg-appbar-hover"
        >
          <UserAvatar
            user={user}
            className="bg-appbar-avatar-bg text-appbar-avatar-fg"
          />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        sideOffset={4}
        className="w-80 max-w-[calc(100vw-1rem)] rounded-lg border border-border-strong bg-popover p-0"
      >
        <div className="flex items-center justify-between gap-2 py-1 pr-1 pl-4">
          <span className="truncate text-caption font-semibold text-neutral-fg2">
            {ORG_NAME}
          </span>
          <DropdownMenuItem
            className="shrink-0 gap-1.5 rounded-md px-2 py-1.5 text-caption"
            onSelect={() => onSignOut?.()}
          >
            <LogOut strokeWidth={1.5} className="size-4 text-neutral-fg3" />
            Sign out
          </DropdownMenuItem>
        </div>
        <DropdownMenuLabel className="flex items-center gap-4 px-4 pt-2 pb-4 font-normal">
          <UserAvatar user={user} size="lg" />
          <span className="min-w-0 flex-1 space-y-0.5">
            <span className="flex items-center gap-1.5">
              <span className="truncate text-subtitle text-foreground">
                {user?.name ?? "User"}
              </span>
              {user?.demo ? <DemoBadge className="shrink-0" /> : null}
            </span>
            {showEmail ? (
              <span className="block truncate text-body text-neutral-fg2">
                {user?.email}
              </span>
            ) : null}
            <DropdownMenuItem
              asChild
              className="-ml-2 w-fit rounded-md px-2 py-0.5 text-body text-brand-foreground focus:text-brand-foreground"
            >
              <Link href="/settings">View account</Link>
            </DropdownMenuItem>
          </span>
        </DropdownMenuLabel>
        {user?.demo ? (
          <p className="mx-4 mb-3 rounded-md border border-status-warning-border bg-status-warning-bg px-3 py-2 text-caption text-status-warning-fg">
            Read-only demo session. Chat stays fully interactive.
          </p>
        ) : null}
        <DropdownMenuSeparator className="mx-0 my-0" />
        <div className="p-1">
          <DropdownMenuItem asChild className="gap-2 rounded-md">
            <Link href="/settings">
              <Settings
                strokeWidth={1.5}
                className="size-4 text-muted-foreground"
              />
              Settings
            </Link>
          </DropdownMenuItem>
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
