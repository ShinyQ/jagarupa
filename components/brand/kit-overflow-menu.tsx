"use client";

import Link from "next/link";

import { MoreHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

import { KIT_SECONDARY_LINKS } from "./kit-links";

export type KitOverflowLabels = {
  more: string;
  regenerate: string;
  history: string;
  regulated: string;
};

/**
 * The "more" menu next to Edit below the desktop width: Regenerate, Version
 * history and Halal and registrations. Loaded with next/dynamic so the Radix
 * menu stays out of the brand page first load.
 */
export default function KitOverflowMenu({ labels }: { labels: KitOverflowLabels }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" variant="secondary" size="icon" aria-label={labels.more}>
          <MoreHorizontal aria-hidden strokeWidth={ICON_STROKE} />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-60">
        {KIT_SECONDARY_LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <DropdownMenuItem key={item.id} asChild className="h-11">
              <Link href={item.href}>
                <Icon aria-hidden strokeWidth={ICON_STROKE} />
                {labels[item.id]}
              </Link>
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
