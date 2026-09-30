import { useTranslations } from "next-intl";
import Link from "next/link";

import { CAMPAIGNS_HREF, LIBRARY_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/** "Foto | Kampanye" switcher shared by the library and the campaign library (011 T051). */
export function LibraryTabs({ active }: { active: "photos" | "campaigns" }) {
  const t = useTranslations("campaignLibrary.tabs");
  const tab = (id: "photos" | "campaigns", href: string) => {
    const current = active === id;
    return (
      <Link
        href={href}
        aria-current={current ? "page" : undefined}
        className={cn(
          "inline-flex min-h-11 flex-1 items-center justify-center px-4 text-body outline-hidden focus-ring transition-colors duration-100 sm:flex-none",
          current
            ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
            : "bg-card text-neutral-fg2 hover:bg-subtle-hover active:bg-subtle-pressed",
        )}
      >
        {t(id)}
      </Link>
    );
  };
  return (
    <nav
      aria-label={t("label")}
      className="mb-4 flex overflow-hidden rounded-sm border border-neutral-stroke1 sm:inline-flex sm:self-start"
    >
      {tab("photos", LIBRARY_HREF)}
      {tab("campaigns", CAMPAIGNS_HREF)}
    </nav>
  );
}
