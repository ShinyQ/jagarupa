"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { ImageOff } from "lucide-react";

import { getLibraryAsset } from "@/lib/actions/library/assets.actions";
import { ASSET_ID_PATTERN, type EventParams } from "@/lib/types/campaign";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const ROLES = ["product_cutout", "style", "store", "prop", "previous_candidate"] as const;
type Role = (typeof ROLES)[number];
type RefItem = { role: Role; assetId: string };

/**
 * Reference items from the `references` agent step params. Event params are
 * flat scalars (max 8), so the engine sends `count`, `fallback` and
 * `ref1..ref6` as `"<role>:<assetId>"` in send order.
 */
export function referenceItems(params: EventParams | undefined): RefItem[] {
  const items: RefItem[] = [];
  for (let i = 1; i <= 6; i += 1) {
    const raw = params?.[`ref${i}`];
    if (typeof raw !== "string") continue;
    const [role, assetId] = raw.split(":");
    if ((ROLES as readonly string[]).includes(role) && ASSET_ID_PATTERN.test(assetId ?? "")) {
      items.push({ role: role as Role, assetId });
    }
  }
  return items;
}

function countRole(items: RefItem[], role: Role): number {
  return items.filter((item) => item.role === role).length;
}

type ThumbState = { status: "loading" } | { status: "ready"; url: string } | { status: "gone" };

function ReferenceThumb({ item }: { item: RefItem }) {
  const t = useTranslations("timeline.references");
  const [thumb, setThumb] = useState<ThumbState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    void getLibraryAsset(item.assetId).then((result) => {
      if (cancelled) return;
      const url = result.ok ? result.data.links?.thumb : null;
      setThumb(url ? { status: "ready", url } : { status: "gone" });
    });
    return () => {
      cancelled = true;
    };
  }, [item.assetId]);

  const role = t(`role.${item.role}`);
  return (
    <figure className="flex w-20 flex-col gap-1">
      <div className="relative aspect-square w-20 overflow-hidden rounded-sm border border-neutral-stroke2 bg-neutral-bg3">
        {thumb.status === "ready" ? (
          // Short-lived read link; next/image would cache it.
          <img
            src={thumb.url}
            alt={t("thumbAlt", { role })}
            loading="lazy"
            decoding="async"
            referrerPolicy="no-referrer"
            className="size-full object-cover"
          />
        ) : thumb.status === "gone" ? (
          <span
            role="img"
            aria-label={t("unavailable")}
            className="flex size-full items-center justify-center text-neutral-fg3"
          >
            <ImageOff aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
          </span>
        ) : null}
      </div>
      <figcaption className="truncate text-caption text-neutral-fg2">{role}</figcaption>
    </figure>
  );
}

/**
 * Library-first reference set used for the drafts (US3, T049): thumbnails with
 * roles ("Foto produk kamu" first), the fallback note when no approved assets
 * exist and the reminder that logos are never references.
 */
export function ReferencesStep({ params }: { params?: EventParams }) {
  const t = useTranslations("timeline.references");
  const items = referenceItems(params);
  const fallback = params?.fallback === true;
  return (
    <div className="mt-2 flex flex-col gap-2">
      {items.length > 0 ? (
        <p className="text-caption text-neutral-fg2">
          {t("summary", {
            product: countRole(items, "product_cutout"),
            style: countRole(items, "style"),
            store: countRole(items, "store"),
            prop: countRole(items, "prop"),
          })}
        </p>
      ) : null}
      {items.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {items.map((item) => (
            <ReferenceThumb key={`${item.role}-${item.assetId}`} item={item} />
          ))}
        </div>
      ) : null}
      {fallback ? <p className="text-caption text-neutral-fg2">{t("fallbackNote")}</p> : null}
      <p className="text-caption text-neutral-fg3">{t("noLogo")}</p>
    </div>
  );
}
