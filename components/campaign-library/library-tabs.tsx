import Link from "next/link";

import { useTranslations } from "next-intl";

import { CAMPAIGNS_HREF, LIBRARY_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/** Sand well of a segmented link control (same look as the `Tabs` pill). */
export const SEGMENT_WELL =
  "flex w-full gap-1 rounded-md bg-neutral-bg3 p-1 sm:inline-flex sm:w-fit";

/** One segment link; the selected one is a flat white surface. */
export function segmentClass(active: boolean) {
  return cn(
    "inline-flex h-9 min-w-0 flex-1 items-center justify-center rounded-[10px] px-4 text-body whitespace-nowrap outline-hidden focus-ring transition-[color,background-color] duration-150 ease-jr sm:flex-none",
    active
      ? "bg-card font-semibold text-neutral-fg1"
      : "text-neutral-fg2 hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5",
  );
}

/** "Foto | Kampanye" switcher shared by the library and the campaign library (011 T051). */
export function LibraryTabs({ active }: { active: "photos" | "campaigns" }) {
  const t = useTranslations("campaignLibrary.tabs");
  const tab = (id: "photos" | "campaigns", href: string) => {
    const current = active === id;
    return (
      <Link
        href={href}
        aria-current={current ? "page" : undefined}
        className={cn(segmentClass(current), "h-10")}
      >
        {t(id)}
      </Link>
    );
  };
  return (
    <nav aria-label={t("label")} className={cn(SEGMENT_WELL, "mb-5")}>
      {tab("photos", LIBRARY_HREF)}
      {tab("campaigns", CAMPAIGNS_HREF)}
    </nav>
  );
}
