"use client";

import { useState, useTransition } from "react";

import { ChannelPicker } from "@/components/campaign/channel-picker";
import { ChoiceChips, FieldShell } from "@/components/campaign/form-bits";
import { RegulatedToggles } from "@/components/campaign/regulated-toggles";
import { TextListField } from "@/components/campaign/text-list-field";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { editPlanItem } from "@/lib/actions/planner/patch-plan";
import type { ItemBriefEdit } from "@/lib/actions/planner/planner.service";
import {
  BRIEF_LIMITS,
  CAMPAIGN_GOALS,
  type ChannelOption,
  type ProductOption,
  PROMO_TYPES,
  type PromoType,
  type RegistrationDisplay,
} from "@/lib/types/campaign";
import { type Plan, type PlanItem, PROMO_TYPE_FIELDS } from "@/lib/types/planner";

import { SHEET_CLASSES } from "./occurrence-sheet";
import { PrecheckList } from "./precheck-list";
import { usePlannerText } from "./use-planner-text";

function toPrice(value: string): number | null {
  const digits = value.replace(/\D/g, "");
  return digits ? Number(digits) : null;
}

const digits = (value: string, max = 12) => value.replace(/\D/g, "").slice(0, max);

function ItemBriefForm({
  planId,
  etag,
  item,
  product,
  productName,
  channels,
  onSaved,
  onClose,
}: {
  planId: string;
  etag: string;
  item: PlanItem;
  product: ProductOption | null;
  productName: string;
  channels: ChannelOption[];
  onSaved: (plan: Plan) => void;
  onClose: () => void;
}) {
  const { t, root, error: errorText } = usePlannerText();
  const promo = item.brief.promo ?? null;
  const [goal, setGoal] = useState<string>(item.brief.goal);
  const [keyMessage, setKeyMessage] = useState(item.brief.keyMessage ?? "");
  const [promoType, setPromoType] = useState<PromoType>((promo?.type as PromoType | undefined) ?? "none");
  const [headline, setHeadline] = useState(promo?.headline ?? "");
  const [percent, setPercent] = useState(promo?.percent != null ? String(promo.percent) : "");
  const [normalPrice, setNormalPrice] = useState(promo?.normalPriceIdr != null ? String(promo.normalPriceIdr) : "");
  const [promoPrice, setPromoPrice] = useState(promo?.promoPriceIdr != null ? String(promo.promoPriceIdr) : "");
  const [startDate, setStartDate] = useState(promo?.startDate ?? "");
  const [endDate, setEndDate] = useState(promo?.endDate ?? "");
  const [facts, setFacts] = useState<string[]>(item.brief.facts?.length ? item.brief.facts : [""]);
  const [claims, setClaims] = useState<string[]>(item.brief.claims?.length ? item.brief.claims : [""]);
  const [halal, setHalal] = useState(!!item.brief.showHalalMark);
  const [registration, setRegistration] = useState<RegistrationDisplay>(item.brief.showRegistration ?? "none");
  const [english, setEnglish] = useState(item.brief.languages.includes("en"));
  const [picked, setPicked] = useState<string[]>(item.channels);
  const [startMode, setStartMode] = useState(item.startMode);
  const [confirmed, setConfirmed] = useState<string[]>(item.confirmedMajorRuleIds ?? []);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const fields: readonly string[] = PROMO_TYPE_FIELDS[promoType];
  const has = (field: string) => fields.includes(field);

  function save() {
    setError(null);
    const edit: ItemBriefEdit = {
      goal,
      keyMessage: keyMessage.trim() || null,
      promo:
        promoType === "none"
          ? null
          : {
              type: promoType,
              percent: has("percent") && percent ? Number(percent) : null,
              normalPriceIdr: has("normalPriceIdr") ? toPrice(normalPrice) : null,
              promoPriceIdr: has("promoPriceIdr") ? toPrice(promoPrice) : null,
              startDate: has("startDate") ? startDate || null : null,
              endDate: has("endDate") ? endDate || null : null,
              headline: headline.trim() || null,
            },
      facts: facts.map((f) => f.trim()).filter(Boolean),
      claims: claims.map((c) => c.trim()).filter(Boolean),
      showHalalMark: !!product?.halalDisplayAllowed && halal,
      showRegistration: registration,
      languages: english ? ["id", "en"] : ["id"],
      channels: picked,
      startMode,
      confirmedMajorRuleIds: confirmed,
    };
    startTransition(async () => {
      const result = await editPlanItem(planId, etag, item.itemId, edit);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onSaved(result.data);
      onClose();
    });
  }

  return (
    <>
      <DrawerBody className="flex flex-col gap-4">
        <p className="text-caption text-neutral-fg3">{t("brief.noPrompt")}</p>
        <FieldShell label={root("studio.goal.label")} required>
          <ChoiceChips
            name={`goal-${item.itemId}`}
            label={root("studio.goal.label")}
            choices={CAMPAIGN_GOALS.map((id) => ({ value: id, label: root(`studio.goals.${id}`) }))}
            value={goal}
            onChange={setGoal}
            disabled={pending}
          />
        </FieldShell>
        <FieldShell
          htmlFor="item-key-message"
          label={t("brief.keyMessage")}
          hint={t("brief.keyMessageHint")}
          counter={`${keyMessage.length}/${BRIEF_LIMITS.keyMessage.maxLength}`}
        >
          <Input
            id="item-key-message"
            className="min-h-11"
            value={keyMessage}
            maxLength={BRIEF_LIMITS.keyMessage.maxLength}
            onChange={(e) => setKeyMessage(e.target.value)}
            disabled={pending}
          />
        </FieldShell>
        <FieldShell label={root("studio.promo.typeLabel")}>
          <ChoiceChips
            name={`promo-type-${item.itemId}`}
            label={root("studio.promo.typeLabel")}
            choices={PROMO_TYPES.map((id) => ({ value: id, label: root(`studio.promoTypes.${id}`) }))}
            value={promoType}
            onChange={(value) => setPromoType(value as PromoType)}
            disabled={pending}
          />
        </FieldShell>
        {promoType !== "none" ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {has("percent") ? (
              <FieldShell htmlFor="item-promo-percent" label={root("studio.promo.percent")} required>
                <Input
                  id="item-promo-percent"
                  className="min-h-11"
                  inputMode="numeric"
                  value={percent}
                  onChange={(e) => setPercent(digits(e.target.value, 2))}
                  disabled={pending}
                />
              </FieldShell>
            ) : null}
            {has("normalPriceIdr") ? (
              <FieldShell htmlFor="item-normal-price" label={root("studio.promo.normalPrice")}>
                <Input
                  id="item-normal-price"
                  className="min-h-11"
                  inputMode="numeric"
                  value={normalPrice}
                  onChange={(e) => setNormalPrice(digits(e.target.value))}
                  disabled={pending}
                />
              </FieldShell>
            ) : null}
            {has("promoPriceIdr") ? (
              <FieldShell htmlFor="item-promo-price" label={root("studio.promo.promoPrice")}>
                <Input
                  id="item-promo-price"
                  className="min-h-11"
                  inputMode="numeric"
                  value={promoPrice}
                  onChange={(e) => setPromoPrice(digits(e.target.value))}
                  disabled={pending}
                />
              </FieldShell>
            ) : null}
            {has("startDate") ? (
              <FieldShell htmlFor="item-promo-start" label={root("studio.promo.startDate")}>
                <Input
                  id="item-promo-start"
                  type="date"
                  className="min-h-11"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  disabled={pending}
                />
              </FieldShell>
            ) : null}
            {has("endDate") ? (
              <FieldShell htmlFor="item-promo-end" label={root("studio.promo.endDate")}>
                <Input
                  id="item-promo-end"
                  type="date"
                  className="min-h-11"
                  value={endDate}
                  min={startDate || undefined}
                  onChange={(e) => setEndDate(e.target.value)}
                  disabled={pending}
                />
              </FieldShell>
            ) : null}
            <div className="sm:col-span-2">
              <FieldShell
                htmlFor="item-promo-headline"
                label={root("studio.promo.headline")}
                hint={root("studio.promo.headlineHint")}
                counter={`${headline.length}/${BRIEF_LIMITS.promoHeadline.maxLength}`}
              >
                <Input
                  id="item-promo-headline"
                  className="min-h-11"
                  value={headline}
                  maxLength={BRIEF_LIMITS.promoHeadline.maxLength}
                  onChange={(e) => setHeadline(e.target.value)}
                  disabled={pending}
                />
              </FieldShell>
            </div>
          </div>
        ) : null}
        <TextListField
          namespace="studio.facts"
          items={facts}
          onChange={setFacts}
          maxItems={BRIEF_LIMITS.facts.maxItems}
          maxLength={BRIEF_LIMITS.facts.maxLength}
          disabled={pending}
        />
        <TextListField
          namespace="studio.claims"
          items={claims}
          onChange={setClaims}
          maxItems={BRIEF_LIMITS.claims.maxItems}
          maxLength={BRIEF_LIMITS.claims.maxLength}
          disabled={pending}
        />
        {item.findings && item.findings.length > 0 ? (
          <div className="flex flex-col gap-2">
            <p className="text-body font-semibold text-neutral-fg1">{t("item.findings")}</p>
            <PrecheckList
              findings={item.findings}
              confirmed={confirmed}
              onConfirm={(ruleId, checked) =>
                setConfirmed((current) =>
                  checked ? [...new Set([...current, ruleId])] : current.filter((id) => id !== ruleId),
                )
              }
              disabled={pending}
            />
            <p className="text-caption text-neutral-fg3">{t("brief.recheckHint")}</p>
          </div>
        ) : null}
        <FieldShell label={root("studio.sections.display")}>
          <RegulatedToggles
            product={product}
            showHalalMark={halal}
            showRegistration={registration}
            useStorePhotos={false}
            onChange={(patch) => {
              if (patch.showHalalMark !== undefined) setHalal(patch.showHalalMark);
              if (patch.showRegistration !== undefined) setRegistration(patch.showRegistration);
            }}
            visible={(field) => field === "showHalalMark" || field === "showRegistration"}
            disabled={pending}
          />
        </FieldShell>
        <FieldShell label={root("studio.languages.label")}>
          <div className="flex flex-col gap-1">
            <Checkbox
              className="min-h-11"
              checked
              disabled
              label={`${root("studio.languages.id")} (${root("studio.languages.idNote")})`}
            />
            <Checkbox
              className="min-h-11"
              checked={english}
              disabled={pending}
              label={`${root("studio.languages.en")} (${root("studio.languages.enNote")})`}
              onChange={(e) => setEnglish(e.target.checked)}
            />
          </div>
        </FieldShell>
        <FieldShell label={t("brief.channels")} required>
          <ChannelPicker channels={channels} value={picked} onChange={setPicked} disabled={pending} />
        </FieldShell>
        <FieldShell label={t("item.startMode.label")}>
          <ChoiceChips
            name={`start-mode-${item.itemId}`}
            label={t("item.startMode.label")}
            choices={[
              { value: "scheduled", label: t("item.startMode.scheduled") },
              { value: "now", label: t("item.startMode.now") },
            ]}
            value={startMode}
            onChange={(value) => setStartMode(value === "now" ? "now" : "scheduled")}
            disabled={pending}
          />
        </FieldShell>
        {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
      </DrawerBody>
      <DrawerFooter>
        <Button
          type="button"
          className="min-h-11"
          onClick={save}
          disabled={pending || picked.length === 0 || (has("percent") && !percent)}
          aria-label={t("brief.saveFor", { name: productName })}
        >
          {pending ? t("brief.saving") : t("brief.save")}
        </Button>
        <Button type="button" variant="outline" className="min-h-11" onClick={onClose} disabled={pending}>
          {t("common.cancel")}
        </Button>
      </DrawerFooter>
    </>
  );
}

/**
 * Edit one item's brief (FR-012, FR-013): goal, key message, promo type with its
 * fields and dates, facts, claims, halal and registration display, languages,
 * channels, start mode and MAJOR confirmations. No free prompt box.
 */
export function ItemBriefSheet({
  planId,
  etag,
  item,
  product,
  productName,
  channels,
  onOpenChange,
  onSaved,
}: {
  planId: string;
  etag: string;
  item: PlanItem | null;
  product?: ProductOption | null;
  productName: string;
  channels: ChannelOption[];
  onOpenChange: (open: boolean) => void;
  onSaved: (plan: Plan) => void;
}) {
  const { t } = usePlannerText();
  return (
    <Drawer open={item !== null} onOpenChange={onOpenChange}>
      <DrawerContent size="lg" className={SHEET_CLASSES}>
        <DrawerHeader closeLabel={t("common.close")}>
          <DrawerTitle>{t("brief.title")}</DrawerTitle>
          <DrawerDescription>{productName}</DrawerDescription>
        </DrawerHeader>
        {item ? (
          <ItemBriefForm
            key={`${item.itemId}:${etag}`}
            planId={planId}
            etag={etag}
            item={item}
            product={product ?? null}
            productName={productName}
            channels={channels}
            onSaved={onSaved}
            onClose={() => onOpenChange(false)}
          />
        ) : null}
      </DrawerContent>
    </Drawer>
  );
}
