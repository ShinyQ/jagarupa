"use client";

import { useState } from "react";

import { Menu, X } from "lucide-react";
import { useTranslations } from "next-intl";

import { AppBarButton } from "@/components/layout/app-bar-button";
import {
  Drawer,
  DrawerClose,
  DrawerContent,
  DrawerDescription,
  DrawerTitle,
} from "@/components/ui/drawer";

import { OpsNav, OpsNavFooter } from "./ops-nav";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Below md the operator rail becomes a menu sheet opened from the header. */
export function OpsMobileMenu({ hasTenant }: { hasTenant: boolean }) {
  const t = useTranslations("common.shell");
  const tEval = useTranslations("eval.shell");
  const [open, setOpen] = useState(false);
  return (
    <Drawer open={open} onOpenChange={setOpen}>
      <AppBarButton
        aria-label={t("openMenu")}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        <Menu aria-hidden strokeWidth={ICON_STROKE} />
      </AppBarButton>
      <DrawerContent side="left" size="sm" className="gap-3 p-3">
        <div className="flex items-center gap-2 pl-3">
          <div className="flex min-w-0 flex-1 flex-col">
            <DrawerTitle className="text-subtitle font-semibold">
              {tEval("title")}
            </DrawerTitle>
            <DrawerDescription className="text-caption">
              {tEval("subtitle")}
            </DrawerDescription>
          </div>
          <DrawerClose asChild>
            <AppBarButton aria-label={t("closeMenu")}>
              <X aria-hidden strokeWidth={ICON_STROKE} />
            </AppBarButton>
          </DrawerClose>
        </div>
        <div className="min-h-0 flex-1 scrollbar-thin overflow-y-auto p-1">
          <OpsNav tone="sheet" onNavigate={() => setOpen(false)} />
        </div>
        <OpsNavFooter tone="sheet" hasTenant={hasTenant} />
      </DrawerContent>
    </Drawer>
  );
}
