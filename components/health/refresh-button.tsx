"use client";

import { useEffect, useTransition } from "react";

import { useTranslations } from "next-intl";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { RotateCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * Force a recompute (FR-012): navigates with `refresh=1`, which the page
 * passes to the api; the api returns the cached snapshot when the last
 * compute is younger than 30 s. The flag is then dropped from the address
 * so a reload or shared link does not force again.
 */
export function RefreshButton() {
  const t = useTranslations("health");
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    if (!searchParams.has("refresh")) return;
    const next = new URLSearchParams(searchParams.toString());
    next.delete("refresh");
    const query = next.toString();
    window.history.replaceState(null, "", query ? `${pathname}?${query}` : pathname);
  }, [pathname, searchParams]);

  function refresh() {
    const next = new URLSearchParams(searchParams.toString());
    next.set("refresh", "1");
    startTransition(() =>
      router.push(`${pathname}?${next.toString()}`, { scroll: false }),
    );
  }

  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-11"
      disabled={pending}
      onClick={refresh}
    >
      <RotateCw aria-hidden className={cn(pending && "animate-spin")} />
      {t("refresh")}
    </Button>
  );
}
