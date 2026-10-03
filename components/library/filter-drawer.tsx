"use client";

import { useId, useState } from "react";

import { useRouter } from "next/navigation";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import {
  CONSENT_STATUSES,
  CUTOUT_STATUSES,
  LIBRARY_CATEGORIES,
  type LibraryCategory,
  LIST_STATUSES,
} from "@/lib/actions/library/library.types";
import { type LibraryFilters, libraryHref } from "@/lib/library/filters";

import type { ProductOption } from "./filter-sheet";

const FIELD =
  "h-11 w-full rounded-md border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong";

/** Filter drawer body, loaded on demand by `FilterSheet`. */
export default function FilterDrawer({
  filters,
  products,
  onClose,
}: {
  filters: LibraryFilters;
  products: ProductOption[];
  onClose: () => void;
}) {
  const t = useTranslations("library");
  const tc = useTranslations("common");
  const router = useRouter();
  const ids = useId();
  const [draft, setDraft] = useState<LibraryFilters>(filters);

  function toggleCategory(category: LibraryCategory, checked: boolean) {
    setDraft((current) => {
      const set = new Set(current.category ?? []);
      if (checked) set.add(category);
      else set.delete(category);
      return {
        ...current,
        category: LIBRARY_CATEGORIES.filter((c) => set.has(c)),
      };
    });
  }

  function apply(next: LibraryFilters) {
    onClose();
    router.push(libraryHref({ ...next, view: "category" }));
  }

  function clear() {
    apply({
      ...filters,
      category: [],
      sku: null,
      band: null,
      cutout: null,
      people: null,
      consent: null,
      status: null,
      duplicates: false,
    });
  }

  const label = (key: string) => (
    <label htmlFor={`${ids}-${key}`} className="text-subtitle text-neutral-fg1">
      {t(`filter.${key}`)}
    </label>
  );

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DrawerContent size="md" aria-describedby={undefined}>
        <DrawerHeader closeLabel={tc("back")}>
          <DrawerTitle>{t("filter.title")}</DrawerTitle>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-5">
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-subtitle text-neutral-fg1">
              {t("filter.category")}
            </legend>
            <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
              {LIBRARY_CATEGORIES.map((category) => (
                <Checkbox
                  key={category}
                  className="min-h-11"
                  label={t(`category.${category}`)}
                  checked={draft.category?.includes(category) ?? false}
                  onChange={(e) => toggleCategory(category, e.target.checked)}
                />
              ))}
            </div>
          </fieldset>

          {products.length > 0 ? (
            <div className="flex flex-col gap-1">
              {label("product")}
              <select
                id={`${ids}-product`}
                className={FIELD}
                value={draft.sku ?? ""}
                onChange={(e) =>
                  setDraft({ ...draft, sku: e.target.value || null })
                }
              >
                <option value="">{t("filter.any")}</option>
                {products.map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name}
                  </option>
                ))}
              </select>
            </div>
          ) : null}

          <div className="flex flex-col gap-1">
            {label("quality")}
            <select
              id={`${ids}-quality`}
              className={FIELD}
              value={draft.band ?? ""}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  band: (e.target.value || null) as LibraryFilters["band"],
                })
              }
            >
              <option value="">{t("filter.any")}</option>
              <option value="retake">{t("filter.retake")}</option>
              <option value="good">{t("band.good")}</option>
              <option value="fair">{t("band.fair")}</option>
              <option value="poor">{t("band.poor")}</option>
            </select>
          </div>

          <div className="flex flex-col gap-1">
            {label("cutout")}
            <select
              id={`${ids}-cutout`}
              className={FIELD}
              value={draft.cutout ?? ""}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  cutout: (e.target.value || null) as LibraryFilters["cutout"],
                })
              }
            >
              <option value="">{t("filter.any")}</option>
              {CUTOUT_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {t(`cutout.status.${status}`)}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            {label("people")}
            <select
              id={`${ids}-people`}
              className={FIELD}
              value={draft.people === null ? "" : draft.people ? "yes" : "no"}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  people:
                    e.target.value === "yes"
                      ? true
                      : e.target.value === "no"
                        ? false
                        : null,
                })
              }
            >
              <option value="">{t("filter.any")}</option>
              <option value="yes">{t("filter.peopleYes")}</option>
              <option value="no">{t("filter.peopleNo")}</option>
            </select>
          </div>

          <div className="flex flex-col gap-1">
            {label("consent")}
            <select
              id={`${ids}-consent`}
              className={FIELD}
              value={draft.consent ?? ""}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  consent: (e.target.value ||
                    null) as LibraryFilters["consent"],
                })
              }
            >
              <option value="">{t("filter.any")}</option>
              {CONSENT_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {t(`consent.status.${status}`)}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            {label("status")}
            <select
              id={`${ids}-status`}
              className={FIELD}
              value={draft.status ?? ""}
              onChange={(e) =>
                setDraft({
                  ...draft,
                  status: (e.target.value || null) as LibraryFilters["status"],
                })
              }
            >
              <option value="">{t("filter.any")}</option>
              {LIST_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {t(`status.${status}`)}
                </option>
              ))}
            </select>
          </div>

          <Checkbox
            className="min-h-11"
            label={t("filter.duplicates")}
            checked={draft.duplicates}
            onChange={(e) =>
              setDraft({ ...draft, duplicates: e.target.checked })
            }
          />
        </DrawerBody>
        <DrawerFooter>
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="flex-1"
            onClick={() => apply(draft)}
          >
            {t("filter.apply")}
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="lg"
            className="flex-1"
            onClick={clear}
          >
            {t("filter.clear")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
