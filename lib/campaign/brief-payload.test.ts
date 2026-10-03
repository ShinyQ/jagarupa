import assert from "node:assert/strict";
import { test } from "node:test";

import type { CampaignBrief, CampaignOptions } from "@/lib/types/campaign";

import fixtures from "./__fixtures__/brief-payloads.json";
import {
  briefFieldErrors,
  type BriefFormState,
  buildBrief,
  estimateInputOf,
  initialBriefState,
  precheckInputOf,
} from "./brief-payload";
import {
  BRIEF_FIELD_STEP,
  defaultBriefStep,
  defaultChannels,
  firstIssue,
  resolveBriefStep,
  stepIssue,
  stepOfField,
} from "./brief-steps";

type Fixture = {
  name: string;
  brief: CampaignBrief | null;
  patch?: Partial<BriefFormState>;
  engine?: { imageEngine: string | null; allowFallback: boolean } | null;
  fromRunId?: string | null;
  style?: { pins: Array<{ assetId: string }>; styleMemory: boolean } | null;
  revisionOf?: string | null;
  initial: BriefFormState;
  expected: unknown;
};

// Recorded from the pre-wizard `initialState` and `buildBrief` of brief-form-umkm.tsx (017 T003).
const FIXTURE_OPTIONS = fixtures.options as CampaignOptions;
const FIXTURE_CASES = fixtures.cases as unknown as Fixture[];

for (const fixture of FIXTURE_CASES) {
  test(`payload parity with the single page form: ${fixture.name}`, () => {
    const initial = initialBriefState(FIXTURE_OPTIONS, fixture.brief);
    assert.deepEqual(initial, fixture.initial);
    const state = { ...initial, ...(fixture.patch ?? {}) };
    const brief = buildBrief(
      state,
      FIXTURE_OPTIONS,
      fixture.engine ?? null,
      fixture.fromRunId ?? null,
      fixture.style ?? null,
      fixture.revisionOf ?? null,
    );
    assert.deepEqual(JSON.parse(JSON.stringify(brief)), fixture.expected);
  });
}

test("every form state field belongs to exactly one step", () => {
  for (const key of Object.keys(initialBriefState(FIXTURE_OPTIONS, null))) {
    assert.ok([1, 2, 3].includes(BRIEF_FIELD_STEP[key]), key);
  }
});

const OPTIONS: CampaignOptions = {
  fields: { visible: [], required: [] },
  goals: [{ id: "promo", labelKey: "studio.goals.promo" }],
  occasions: [{ id: "none", labelKey: "studio.occasions.none" }],
  promoTypes: [{ id: "price_cut", labelKey: "studio.promoTypes.price_cut" }],
  channels: [
    {
      id: "shopee_main",
      labelKey: "studio.channels.shopee_main",
      ratio: "1:1",
      generationMode: "cutout_on_white",
    },
    {
      id: "wa_status_9x16",
      labelKey: "studio.channels.wa_status_9x16",
      ratio: "9:16",
      generationMode: "generate",
    },
  ],
  products: [
    {
      skuClusterId: "sku-1",
      name: "Kue Lapis",
      coverAssetId: "a-1",
      cutoutReady: true,
      halalDisplayAllowed: true,
      registrations: ["PIRT"],
    },
    {
      skuClusterId: "sku-2",
      name: "Keripik",
      coverAssetId: "a-2",
      cutoutReady: false,
      halalDisplayAllowed: false,
      registrations: [],
    },
  ],
  presets: [
    { presetId: "clean", labelKey: "brand.preset.clean", isDefault: true },
    { presetId: "warm", labelKey: "brand.preset.warm", isDefault: false },
  ],
  chips: [],
  nDefault: 2,
  loopCap: 2,
  languages: ["id", "en"],
  brandReady: true,
};

const STATE: BriefFormState = {
  productSkuClusterId: "sku-1",
  goal: "promo",
  occasion: "payday",
  promoType: "price_cut",
  percent: "15",
  normalPrice: "50000",
  promoPrice: "40000",
  startDate: "2099-01-01",
  endDate: "2099-01-31",
  headline: "  Gajian hemat  ",
  price: "",
  channels: ["shopee_main", "wa_status_9x16"],
  facts: [" Tanpa pewarna ", ""],
  claims: [""],
  showHalalMark: true,
  showRegistration: "PIRT",
  useStorePhotos: false,
  presetId: "warm",
  english: true,
  keyMessage: " ",
  confirmations: {},
};

test("buildBrief keeps the single page form payload (017 wizard)", () => {
  const brief = buildBrief(
    STATE,
    OPTIONS,
    { imageEngine: "engine-a", allowFallback: true },
    "r-abc",
    { pins: [{ assetId: "as-1" }], styleMemory: false },
    null,
  );
  assert.deepEqual(brief, {
    schemaVersion: 1,
    productSkuClusterId: "sku-1",
    goal: "promo",
    occasion: "payday",
    promo: {
      type: "price_cut",
      normalPriceIdr: 50000,
      promoPriceIdr: 40000,
      startDate: "2099-01-01",
      endDate: "2099-01-31",
      headline: "Gajian hemat",
    },
    channels: ["shopee_main", "wa_status_9x16"],
    facts: ["Tanpa pewarna"],
    showHalalMark: true,
    showRegistration: "PIRT",
    useStorePhotos: false,
    presetId: "warm",
    languages: ["id", "en"],
    imageEngine: "engine-a",
    allowFallback: true,
    fromRunId: "r-abc",
    styleReferenceAssetIds: ["as-1"],
    styleMemory: false,
  });
});

test("buildBrief drops a missing product and display flags the product cannot show", () => {
  const brief = buildBrief(
    { ...STATE, productSkuClusterId: null, promoType: "none", english: false },
    OPTIONS,
    null,
    null,
    null,
    "ap-1",
  );
  assert.equal("productSkuClusterId" in brief, false);
  assert.deepEqual(brief.promo, { type: "none" });
  assert.equal(brief.showHalalMark, false);
  assert.equal(brief.showRegistration, "none");
  assert.deepEqual(brief.languages, ["id"]);
  assert.equal(brief.revisionOf, "ap-1");
  assert.equal("styleMemory" in brief, false);
  assert.equal("imageEngine" in brief, false);
});

test("estimate and pre-check inputs leave out the same fields as before", () => {
  const brief = buildBrief(
    STATE,
    OPTIONS,
    { imageEngine: "engine-a", allowFallback: false },
    "r-abc",
    null,
  );
  const estimate = JSON.parse(JSON.stringify(estimateInputOf(brief)));
  for (const key of [
    "facts",
    "claims",
    "keyMessage",
    "promo",
    "fromRunId",
    "styleReferenceAssetIds",
    "styleMemory",
    "revisionOf",
  ]) {
    assert.equal(key in estimate, false, key);
  }
  assert.equal(estimate.imageEngine, "engine-a");
  const precheck = JSON.parse(JSON.stringify(precheckInputOf(brief)));
  for (const key of ["imageEngine", "allowFallback", "fromRunId", "presetId"]) {
    assert.equal(key in precheck, false, key);
  }
  assert.deepEqual(precheck.facts, ["Tanpa pewarna"]);
});

test("initialBriefState restores a brief and drops unknown channels and presets", () => {
  const restored: CampaignBrief = {
    schemaVersion: 1,
    productSkuClusterId: "sku-2",
    goal: "occasion",
    channels: ["shopee_main", "gone_channel"],
    languages: ["id", "en"],
    presetId: "removed",
    promo: { type: "percent_discount", percent: 20 },
  };
  const state = initialBriefState(OPTIONS, restored);
  assert.equal(state.productSkuClusterId, "sku-2");
  assert.deepEqual(state.channels, ["shopee_main"]);
  assert.equal(state.presetId, "clean");
  assert.equal(state.percent, "20");
  assert.equal(state.english, true);
  assert.equal(initialBriefState(OPTIONS, null).productSkuClusterId, "sku-1");
});

test("field errors and steps: every check routes to the step that owns it", () => {
  const errors = briefFieldErrors(
    { ...STATE, promoPrice: "60000" },
    "2026-10-03",
  );
  assert.deepEqual(errors, { promoPrice: "promoPriceNotLower" });
  assert.equal(stepIssue(1, STATE, {}), null);
  assert.equal(stepIssue(2, STATE, errors), "promoPrice");
  assert.equal(stepIssue(2, { ...STATE, channels: [] }, {}), "channels");
  assert.deepEqual(
    firstIssue({ ...STATE, productSkuClusterId: null, channels: [] }, {}),
    {
      step: 1,
      field: "productSkuClusterId",
    },
  );
  assert.equal(stepOfField("promo.promoPriceIdr"), 2);
  assert.equal(stepOfField("claims[1]"), 3);
  assert.equal(stepOfField("productSkuClusterId"), 1);
  assert.equal(stepOfField("imageEngine"), 3);
});

test("a requested step after an incomplete one resolves to the first incomplete step", () => {
  assert.equal(resolveBriefStep(3, { ...STATE, channels: [] }, {}), 2);
  assert.equal(resolveBriefStep(3, STATE, {}), 3);
  assert.equal(resolveBriefStep(1, { ...STATE, channels: [] }, {}), 1);
});

test("Shopee and WA Status are preselected only without prefilled channels", () => {
  assert.deepEqual(defaultChannels([], OPTIONS.channels), [
    "shopee_main",
    "wa_status_9x16",
  ]);
  assert.deepEqual(defaultChannels(["shopee_main"], OPTIONS.channels), [
    "shopee_main",
  ]);
  assert.deepEqual(defaultChannels([], OPTIONS.channels.slice(0, 1)), []);
});

test("default step: fresh briefs start at Product, prefilled ones at the first incomplete step", () => {
  assert.equal(defaultBriefStep(false, STATE, {}), 1);
  assert.equal(defaultBriefStep(true, { ...STATE, channels: [] }, {}), 2);
  assert.equal(defaultBriefStep(true, STATE, {}), 3);
  assert.equal(
    defaultBriefStep(true, { ...STATE, productSkuClusterId: null }, {}),
    1,
  );
});
