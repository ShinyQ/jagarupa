"use client";

import { useEffect, useState, useTransition } from "react";

import { ArrowLeft, ImageIcon, X } from "lucide-react";

import { PresetPicker } from "@/components/campaign/preset-picker";
import { EnginePicker } from "@/components/images/engine-picker";
import { FallbackToggle } from "@/components/images/fallback-toggle";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { listLibraryCampaigns } from "@/lib/actions/campaign-library/campaigns.actions";
import { getLibraryCampaign } from "@/lib/actions/campaign-library/detail.actions";
import { patchPlan } from "@/lib/actions/planner/patch-plan";
import type { PresetOption } from "@/lib/types/campaign";
import { type CampaignAsset, type CampaignCard, MAX_STYLE_REFS } from "@/lib/types/campaign-library";
import type { ImageEngineList } from "@/lib/types/images";
import type { Plan, SeriesLook } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { SHEET_CLASSES } from "./occurrence-sheet";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const PICK_LIMIT = 12;

/** Approved campaigns (011 "Kampanye"), then their base assets as style references. */
function StyleRefPicker({ onPick, disabled }: { onPick: (assetId: string, url: string) => void; disabled: boolean }) {
  const { t } = usePlannerText();
  const [campaigns, setCampaigns] = useState<CampaignCard[] | null>(null);
  const [assets, setAssets] = useState<CampaignAsset[] | null>(null);
  const [error, setError] = useState(false);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    let cancelled = false;
    void listLibraryCampaigns({ limit: PICK_LIMIT }).then((result) => {
      if (cancelled) return;
      if (result.ok) setCampaigns(result.data.items);
      else setError(true);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  function open(campaignId: string) {
    startTransition(async () => {
      const detail = await getLibraryCampaign(campaignId);
      if (detail.ok) setAssets(detail.data.assets.filter((a) => !!a.baseAssetId));
      else setError(true);
    });
  }

  if (error) return <MessageBar intent="warning">{t("look.refsLoadError")}</MessageBar>;
  if (!campaigns) return <p className="text-caption text-neutral-fg3">{t("look.refsLoading")}</p>;
  if (campaigns.length === 0) return <p className="text-caption text-neutral-fg3">{t("look.refsEmpty")}</p>;

  if (assets) {
    return (
      <div className="flex flex-col gap-2">
        <Button type="button" variant="subtle" className="min-h-11 self-start" onClick={() => setAssets(null)}>
          <ArrowLeft aria-hidden />
          {t("look.refsBack")}
        </Button>
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
          {assets.map((asset) => (
            <button
              key={asset.assetId}
              type="button"
              disabled={disabled}
              onClick={() => onPick(asset.baseAssetId, asset.url)}
              className="overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3 focus-ring hover:border-border-strong disabled:opacity-60"
              aria-label={t("look.refsPick", { name: asset.altText || asset.channelId })}
            >
              {/* Short-lived read link; next/image would cache it. */}
              <img src={asset.url} alt="" loading="lazy" referrerPolicy="no-referrer" className="aspect-square w-full object-cover" />
            </button>
          ))}
        </div>
      </div>
    );
  }

  return (
    <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3" aria-busy={pending}>
      {campaigns.map((campaign) => (
        <li key={campaign.campaignId}>
          <button
            type="button"
            disabled={pending || disabled}
            onClick={() => open(campaign.campaignId)}
            className="flex w-full flex-col overflow-hidden rounded-md border border-neutral-stroke2 bg-card text-left focus-ring hover:border-border-strong disabled:opacity-60"
          >
            <span className="block aspect-square w-full bg-neutral-bg3">
              {campaign.coverUrl ? (
                <img src={campaign.coverUrl} alt="" loading="lazy" referrerPolicy="no-referrer" className="size-full object-cover" />
              ) : (
                <span className="flex size-full items-center justify-center text-neutral-fg3">
                  <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
                </span>
              )}
            </span>
            <span className="line-clamp-2 min-h-11 px-2 py-1.5 text-caption text-neutral-fg1">
              {campaign.label || campaign.productName}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

/**
 * Series look editor (FR-032): preset, store photos, up to 2 style references
 * from approved campaigns, image engine and automatic fallback. Saves with
 * `PATCH {seriesLook}`; unstarted items follow the new look.
 */
export function SeriesLookEditor({
  plan,
  presets,
  engineCatalog,
  focus,
  onOpenChange,
  onSaved,
}: {
  plan: Plan;
  presets: PresetOption[];
  engineCatalog: ImageEngineList | null;
  focus?: "engine" | null;
  onOpenChange: (open: boolean) => void;
  onSaved: (plan: Plan) => void;
}) {
  const { t, error: errorText } = usePlannerText();
  const [look, setLook] = useState<SeriesLook>({
    ...plan.seriesLook,
    styleReferenceAssetIds: plan.seriesLook.styleReferenceAssetIds ?? [],
  });
  const [thumbs, setThumbs] = useState<Record<string, string>>({});
  const [picking, setPicking] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const refs = look.styleReferenceAssetIds ?? [];

  useEffect(() => {
    if (focus === "engine") document.getElementById("look-engine")?.scrollIntoView({ block: "start" });
  }, [focus]);

  function save() {
    setError(null);
    startTransition(async () => {
      const result = await patchPlan(plan.planId, plan.etag, { seriesLook: look });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onSaved(result.data);
      onOpenChange(false);
    });
  }

  return (
    <Drawer open onOpenChange={onOpenChange}>
      <DrawerContent size="lg" className={SHEET_CLASSES}>
        <DrawerHeader closeLabel={t("common.close")}>
          <DrawerTitle>{t("look.title")}</DrawerTitle>
          <DrawerDescription>{t("look.editHint")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-5">
          <PresetPicker
            presets={presets}
            value={look.presetId}
            onChange={(presetId) => setLook({ ...look, presetId })}
            disabled={pending}
          />
          <div className="flex flex-col gap-1">
            <Switch
              className="min-h-11"
              checked={look.useStorePhotos}
              disabled={pending}
              label={t("look.storePhotos")}
              onChange={(e) => setLook({ ...look, useStorePhotos: e.target.checked })}
            />
            <p className="text-caption text-neutral-fg3">{t("look.storePhotosHint")}</p>
          </div>

          <section aria-labelledby="look-refs" className="flex flex-col gap-2">
            <h3 id="look-refs" className="text-body font-semibold text-neutral-fg1">
              {t("look.refs")}
            </h3>
            <p className="text-caption text-neutral-fg3">{t("look.refsHint", { max: MAX_STYLE_REFS })}</p>
            {refs.length === 0 ? <p className="text-caption text-neutral-fg2">{t("look.refsNone")}</p> : null}
            <ul className="flex flex-wrap gap-2">
              {refs.map((assetId, index) => (
                <li
                  key={assetId}
                  className="flex items-center gap-2 rounded-md border border-neutral-stroke2 bg-card py-1 pr-1 pl-1"
                >
                  <span className="size-10 overflow-hidden rounded-sm bg-neutral-bg3">
                    {thumbs[assetId] ? (
                      <img src={thumbs[assetId]} alt="" referrerPolicy="no-referrer" className="size-full object-cover" />
                    ) : (
                      <span className="flex size-full items-center justify-center text-neutral-fg3">
                        <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
                      </span>
                    )}
                  </span>
                  <span className="text-caption text-neutral-fg1">{t("look.refN", { n: index + 1 })}</span>
                  <Button
                    type="button"
                    variant="subtle"
                    size="icon-lg"
                    className="size-11"
                    aria-label={t("look.refRemove", { n: index + 1 })}
                    disabled={pending}
                    onClick={() =>
                      setLook({ ...look, styleReferenceAssetIds: refs.filter((id) => id !== assetId) })
                    }
                  >
                    <X aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
            {refs.length < MAX_STYLE_REFS ? (
              picking ? (
                <StyleRefPicker
                  disabled={pending}
                  onPick={(assetId, url) => {
                    if (refs.includes(assetId)) return;
                    setThumbs((current) => ({ ...current, [assetId]: url }));
                    setLook({ ...look, styleReferenceAssetIds: [...refs, assetId].slice(0, MAX_STYLE_REFS) });
                    setPicking(false);
                  }}
                />
              ) : (
                <Button type="button" variant="outline" className="min-h-11 self-start" onClick={() => setPicking(true)}>
                  {t("look.refsAdd")}
                </Button>
              )
            ) : null}
          </section>

          <section id="look-engine" aria-label={t("look.engine")} className={cn("flex flex-col gap-2", focus === "engine" && "scroll-mt-4")}>
            {engineCatalog ? (
              <EnginePicker
                key={`${plan.planId}:${plan.seriesLook.imageEngine}`}
                catalog={{
                  ...engineCatalog,
                  effectiveDefault: plan.seriesLook.imageEngine,
                  autoFallback: plan.seriesLook.allowFallback,
                }}
                disabled={pending}
                onChange={(selection) =>
                  setLook((current) =>
                    selection.imageEngine &&
                    (selection.imageEngine !== current.imageEngine || selection.allowFallback !== current.allowFallback)
                      ? { ...current, imageEngine: selection.imageEngine, allowFallback: selection.allowFallback }
                      : current,
                  )
                }
              />
            ) : (
              <>
                <MessageBar intent="warning">{t("look.engineUnavailable")}</MessageBar>
                <FallbackToggle
                  checked={look.allowFallback}
                  onCheckedChange={(allowFallback) => setLook({ ...look, allowFallback })}
                  disabled={pending}
                />
              </>
            )}
          </section>
          {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
        </DrawerBody>
        <DrawerFooter>
          <Button type="button" className="min-h-11" onClick={save} disabled={pending}>
            {pending ? t("common.saving") : t("look.save")}
          </Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => onOpenChange(false)} disabled={pending}>
            {t("common.cancel")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
