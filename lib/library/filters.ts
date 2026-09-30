import {
  CONSENT_STATUSES,
  CUTOUT_STATUSES,
  isLibraryCategory,
  LIBRARY_SKU_ID_PATTERN,
  LIST_STATUSES,
  type ListAssetsQuery,
  QUALITY_BANDS,
} from "@/lib/actions/library/library.types";

/** Library screen state kept in the URL so views are shareable and server-rendered. */
export type LibraryFilters = {
  q: string;
  view: "category" | "product";
  category: ListAssetsQuery["category"];
  sku: string | null;
  band: ListAssetsQuery["qualityBand"] | null;
  cutout: ListAssetsQuery["cutoutStatus"] | null;
  people: boolean | null;
  consent: ListAssetsQuery["consent"] | null;
  status: ListAssetsQuery["status"] | null;
  duplicates: boolean;
};

type RawParams = Record<string, string | string[] | undefined>;

function first(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function all(value: string | string[] | undefined): string[] {
  if (value === undefined) return [];
  return Array.isArray(value) ? value : [value];
}

function pick<T extends string>(list: readonly T[], value: unknown): T | null {
  return typeof value === "string" && (list as readonly string[]).includes(value)
    ? (value as T)
    : null;
}

export function parseLibraryFilters(params: RawParams): LibraryFilters {
  const sku = first(params.sku);
  const people = first(params.people);
  const band = first(params.band);
  return {
    q: (first(params.q) ?? "").trim().slice(0, 200),
    view: first(params.view) === "product" ? "product" : "category",
    category: [...new Set(all(params.category).filter(isLibraryCategory))],
    sku: sku && LIBRARY_SKU_ID_PATTERN.test(sku) ? sku : null,
    band: band === "retake" ? "retake" : pick(QUALITY_BANDS, band),
    cutout: pick(CUTOUT_STATUSES, first(params.cutout)),
    people: people === "yes" ? true : people === "no" ? false : null,
    consent: pick(CONSENT_STATUSES, first(params.consent)),
    status: pick(LIST_STATUSES, first(params.status)),
    duplicates: first(params.dups) === "1",
  };
}

/** Number of active filters (search and view excluded). */
export function activeFilterCount(filters: LibraryFilters): number {
  return (
    (filters.category?.length ?? 0) +
    [
      filters.sku,
      filters.band,
      filters.cutout,
      filters.people,
      filters.consent,
      filters.status,
    ].filter((value) => value !== null).length +
    (filters.duplicates ? 1 : 0)
  );
}

export function toListQuery(filters: LibraryFilters): ListAssetsQuery {
  return {
    ...(filters.q ? { q: filters.q } : {}),
    ...(filters.category?.length ? { category: filters.category } : {}),
    ...(filters.sku ? { skuClusterId: filters.sku } : {}),
    ...(filters.band ? { qualityBand: filters.band } : {}),
    ...(filters.cutout ? { cutoutStatus: filters.cutout } : {}),
    ...(filters.people !== null ? { people: filters.people } : {}),
    ...(filters.consent ? { consent: filters.consent } : {}),
    ...(filters.status ? { status: filters.status } : {}),
    ...(filters.duplicates ? { includeDuplicates: true } : {}),
    limit: 30,
  };
}

export function toSearchParams(filters: LibraryFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.view === "product") params.set("view", "product");
  for (const category of filters.category ?? []) params.append("category", category);
  if (filters.sku) params.set("sku", filters.sku);
  if (filters.band) params.set("band", filters.band);
  if (filters.cutout) params.set("cutout", filters.cutout);
  if (filters.people !== null) params.set("people", filters.people ? "yes" : "no");
  if (filters.consent) params.set("consent", filters.consent);
  if (filters.status) params.set("status", filters.status);
  if (filters.duplicates) params.set("dups", "1");
  return params;
}

export function libraryHref(filters: LibraryFilters): string {
  const query = toSearchParams(filters).toString();
  return query ? `/app/library?${query}` : "/app/library";
}
