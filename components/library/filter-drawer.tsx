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
  type FilterOption,
  FilterSelect,
} from "@/components/ui/filter-dropdown";
import {
  CONSENT_STATUSES,
  CUTOUT_STATUSES,
  LIBRARY_CATEGORIES,
  type LibraryCategory,
  LIST_STATUSES,
} from "@/lib/actions/library/library.types";
import { type LibraryFilters, libraryHref } from "@/lib/library/filters";

import type { ProductOption } from "./filter-sheet";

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

  const field = (
    key: string,
    value: string,
    options: FilterOption[],
    onChange: (value: string) => void,
  ) => (
    <div className="flex flex-col gap-1.5">
      <span aria-hidden className="text-subtitle text-neutral-fg1">
        {t(`filter.${key}`)}
      </span>
      <FilterSelect
        id={`${ids}-${key}`}
        label={t(`filter.${key}`)}
        value={value}
        allValue=""
        options={[{ value: "", label: t("filter.any") }, ...options]}
        onChange={onChange}
        className="[&_select]:w-full [&_select]:max-w-none"
      />
    </div>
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

          {products.length > 0
            ? field(
                "product",
                draft.sku ?? "",
                products.map((product) => ({
                  value: product.id,
                  label: product.name,
                })),
                (value) => setDraft({ ...draft, sku: value || null }),
              )
            : null}

          {field(
            "quality",
            draft.band ?? "",
            [
              { value: "retake", label: t("filter.retake") },
              { value: "good", label: t("band.good") },
              { value: "fair", label: t("band.fair") },
              { value: "poor", label: t("band.poor") },
            ],
            (value) =>
              setDraft({
                ...draft,
                band: (value || null) as LibraryFilters["band"],
              }),
          )}

          {field(
            "cutout",
            draft.cutout ?? "",
            CUTOUT_STATUSES.map((status) => ({
              value: status,
              label: t(`cutout.status.${status}`),
            })),
            (value) =>
              setDraft({
                ...draft,
                cutout: (value || null) as LibraryFilters["cutout"],
              }),
          )}

          {field(
            "people",
            draft.people === null ? "" : draft.people ? "yes" : "no",
            [
              { value: "yes", label: t("filter.peopleYes") },
              { value: "no", label: t("filter.peopleNo") },
            ],
            (value) =>
              setDraft({
                ...draft,
                people: value === "yes" ? true : value === "no" ? false : null,
              }),
          )}

          {field(
            "consent",
            draft.consent ?? "",
            CONSENT_STATUSES.map((status) => ({
              value: status,
              label: t(`consent.status.${status}`),
            })),
            (value) =>
              setDraft({
                ...draft,
                consent: (value || null) as LibraryFilters["consent"],
              }),
          )}

          {field(
            "status",
            draft.status ?? "",
            LIST_STATUSES.map((status) => ({
              value: status,
              label: t(`status.${status}`),
            })),
            (value) =>
              setDraft({
                ...draft,
                status: (value || null) as LibraryFilters["status"],
              }),
          )}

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
