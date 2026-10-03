"use client";

import * as React from "react";

import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type MenuItem = {
  id: string;
  label: string;
  href?: string;
  icon?: React.ElementType;
  children?: MenuItem[];
};

export type NestedMenuProps = {
  items: MenuItem[];
  className?: string;
};

function MenuItemComponent({
  item,
  depth = 0,
}: {
  item: MenuItem;
  depth?: number;
}) {
  const [open, setOpen] = React.useState(false);
  const hasChildren = item.children && item.children.length > 0;
  const Icon = item.icon;

  return (
    <li>
      <button
        type="button"
        onClick={() => (hasChildren ? setOpen(!open) : undefined)}
        className={cn(
          "flex h-10 w-full items-center gap-2.5 rounded-[10px] px-3 text-body text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed",
        )}
        style={{ paddingLeft: `${depth * 12 + 12}px` }}
      >
        {Icon ? (
          <Icon
            className="size-4 shrink-0 text-neutral-fg2"
            strokeWidth={ICON_STROKE}
          />
        ) : null}
        {item.href && !hasChildren ? (
          <a href={item.href} className="flex-1 text-left">
            {item.label}
          </a>
        ) : (
          <span className="flex-1 text-left">{item.label}</span>
        )}
        {hasChildren ? (
          <ChevronDown
            className={cn(
              "size-4 text-neutral-fg2 transition-transform duration-150 ease-jr",
              open && "rotate-180",
            )}
          />
        ) : null}
      </button>
      {hasChildren && open ? (
        <ul>
          {item.children!.map((child) => (
            <MenuItemComponent key={child.id} item={child} depth={depth + 1} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

export function NestedMenu({ items, className }: NestedMenuProps) {
  return (
    <nav className={cn("w-full", className)}>
      <ul className="flex flex-col gap-0.5">
        {items.map((item) => (
          <MenuItemComponent key={item.id} item={item} />
        ))}
      </ul>
    </nav>
  );
}
