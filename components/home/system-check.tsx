import { getTranslations } from "next-intl/server";

import { ChevronDown, FlaskConical } from "lucide-react";

import { SelfTestLauncher } from "@/components/runs/self-test-launcher";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Quiet "Check the system" disclosure at the bottom of the Home (owners only). */
export async function SystemCheck({ canStart }: { canStart: boolean }) {
  const t = await getTranslations("seller.home.systemCheck");
  return (
    <details className="group rounded-lg border border-neutral-stroke2 bg-card">
      <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 rounded-lg px-4 py-2 outline-hidden focus-ring hover:bg-subtle-hover [&::-webkit-details-marker]:hidden">
        <FlaskConical aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg2" />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-body font-semibold text-neutral-fg1">{t("title")}</span>
          <span className="text-caption text-neutral-fg2">{t("body")}</span>
        </span>
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-5 shrink-0 text-neutral-fg3 transition-transform duration-150 ease-jr group-open:rotate-180 motion-reduce:transition-none"
        />
      </summary>
      <div className="border-t border-neutral-stroke2">
        <SelfTestLauncher canStart={canStart} className="rounded-t-none border-0 bg-transparent" />
      </div>
    </details>
  );
}
