/**
 * Hand-written mirrors of specs/004-auto-brand-kit/contracts (openapi.brand.yaml,
 * brand-kit-version.v1, rubric.v1) and the binding api views. Replace with the
 * generated schema once `bun run gen:api` covers the brand surface.
 */

export const BRAND_DRAFT_ID_PATTERN = /^bkd-[0-9A-Za-z]{10,40}$/;
export const BRAND_CERT_ID_PATTERN = /^hc-[0-9A-Za-z]{10,40}$/;
export const HEX_PATTERN = /^#[0-9A-Fa-f]{6}$/;

export const BRAND_CATEGORIES = [
  "makanan_olahan",
  "minuman",
  "katering",
  "kosmetik",
  "fashion_batik",
  "kerajinan",
  "rumah_tangga",
  "lainnya",
] as const;
export type BrandCategory = (typeof BRAND_CATEGORIES)[number];

export const BRAND_CHANNELS = [
  "shopee",
  "tokopedia_tiktokshop",
  "instagram",
  "whatsapp",
  "facebook",
  "food_delivery",
] as const;
export type BrandChannel = (typeof BRAND_CHANNELS)[number];

export const HALAL_ANSWERS = [
  "sudah_halal",
  "sedang_proses",
  "belum",
  "tidak_perlu",
  "unknown",
] as const;
export type HalalAnswer = (typeof HALAL_ANSWERS)[number];

export const REGISTRATION_ANSWERS = ["pirt", "bpom", "none", "unknown"] as const;
export type RegistrationAnswer = (typeof REGISTRATION_ANSWERS)[number];

export const STYLE_PRESET_IDS = [
  "pagi_di_warung",
  "flatlay_pasar",
  "teras_golden_hour",
  "hp_jujur",
  "kertas_polos",
  "etalase_toko",
  "kain_batik_alas",
] as const;
export type StylePresetId = (typeof STYLE_PRESET_IDS)[number];

export const REGISTERS = ["santai_umkm", "formal_baku", "gaul_muda"] as const;
export type Register = (typeof REGISTERS)[number];

export const SAPAAN = ["kak", "kamu", "Anda"] as const;
export type Sapaan = (typeof SAPAAN)[number];

export const PALETTE_ROLES = ["primary", "secondary", "accent", "neutral"] as const;
export type PaletteRole = (typeof PALETTE_ROLES)[number];

/** Kit card sections in display order (FR-031). */
export const KIT_SECTIONS = [
  "logo",
  "palette",
  "typography",
  "tone",
  "photography",
  "presets",
  "do_dont",
  "rubric",
] as const;
export type KitSection = (typeof KIT_SECTIONS)[number];

/** Sections the seller can keep from the active version (keepFromActive). */
export const KEEPABLE_SECTIONS = [
  "logo",
  "palette",
  "typography",
  "tone",
  "photography",
  "presets",
  "do_dont",
] as const;
export type KeepableSection = (typeof KEEPABLE_SECTIONS)[number];

export const KIT_PROGRESS_STEPS = [
  "prepare",
  "logo",
  "palette",
  "photos",
  "synthesize",
  "validate",
  "render",
] as const;
export type KitProgressStep = (typeof KIT_PROGRESS_STEPS)[number];

export const KIT_TONE_WORDS_MAX = 3;
export const KIT_TONE_WORD_MAX_LENGTH = 24;
export const KIT_TARGET_BUYER_MAX_LENGTH = 120;
export const KIT_BUSINESS_NAME_MAX_LENGTH = 80;

export type ReadLink = { url: string; expiresAt: string };

export type Bilingual = { id: string; en: string };

// Status and catalog

export type BrandStatusValue = "none" | "draft_only" | "active";

export type RegulatedReminder = {
  certId: string;
  expiresAt: string;
  status: "expiring" | "expired";
};

export type BrandStatus = {
  brandId: string | null;
  name: string;
  status: BrandStatusValue;
  activeVersion: number | null;
  latestVersion: number;
  draft: {
    draftId: string;
    basedOnVersion: number | null;
    warningCount: number;
    runId: string | null;
  } | null;
  activeKitRunId: string | null;
  kitRunsRemaining24h: number;
  kitRunsResetAt: string | null;
  regulatedRevision: number;
  regulatedReminders: RegulatedReminder[];
  autoKitEnabled: boolean;
};

export type BrandCatalog = {
  version: number;
  categories: Array<{ id: string; labelKey: string }>;
  channels: Array<{ id: string; labelKey: string }>;
  fonts: Array<{ family: string; weights: number[]; classification: string }>;
  presets: Array<{
    id: string;
    labelKey: string;
    descriptionKey: string;
    categories: string[];
  }>;
  registers: Array<{
    id: string;
    labelKey: string;
    sapaan: string[];
    emojiMax: number;
  }>;
  halalAnswers: Array<{ id: string; labelKey: string }>;
  registrationAnswers: Array<{ id: string; labelKey: string }>;
};

// Suggestions and run input

export type KitAnswers = {
  category?: BrandCategory;
  targetBuyer?: string;
  toneWords?: string[];
  halal?: HalalAnswer;
  registration?: RegistrationAnswer;
  channels?: BrandChannel[];
};

export type KitBlockedReason = "not_enough_products" | "run_active" | "cap_reached";

export type KitSuggestions = {
  logoAssetId: string | null;
  productAssetIds: string[];
  answers: KitAnswers;
  eligibleProductCount: number;
  minProducts: number;
  maxProducts: number;
  canStart: boolean;
  blockedReason: KitBlockedReason | null;
  activeKitRunId: string | null;
  draftExists: boolean;
  candidates: {
    logos: Array<{ assetId: string; thumbUrl: string | null }>;
    products: Array<{
      assetId: string;
      skuClusterId: string | null;
      productName: string | null;
      thumbUrl: string | null;
      qualityScore: number | null;
    }>;
  };
  businessName: string;
};

export type BrandKitRunInput = {
  logoAssetId: string | null;
  noLogo: boolean;
  productAssetIds: string[];
  businessName?: string;
  answers?: KitAnswers;
  replaceDraft?: boolean;
};

// Profile (brand-kit-version.v1 $defs/profile)

export type PaletteColor = {
  key: string;
  role: PaletteRole;
  hex: string;
  nameId: string;
  nameEn: string;
  provenance: "extracted" | "derived" | "seller";
  areaShare: number;
};

export type PaletteCandidate = {
  index: number;
  hex: string;
  areaShare: number;
  from: "logo" | "product" | "both";
};

export type ApprovedPair = { text: string; background: string; ratio: number };

export type FontRole = { family: string; weight: number };

export type FontPairing = { headline: FontRole; body: FontRole; legal: FontRole };

export type LutRecipe = {
  base: string;
  temperatureK: number;
  tint: number;
  saturation: number;
  contrast: number;
  blackLift: number;
  grainSigma: number;
  vignettePct: number;
  sharpenPercent: number;
  paperColorKey?: string;
};

export type StylePreset = {
  presetId: StylePresetId;
  default: boolean;
  lut: LutRecipe;
};

export type BrandProfile = {
  name: string;
  tagline: Bilingual;
  category: BrandCategory;
  targetBuyer: Bilingual;
  toneWords: string[];
  channels: BrandChannel[];
  halalAnswer: HalalAnswer;
  registrationAnswer: RegistrationAnswer;
  logo: {
    source: "upload" | "wordmark";
    assetId: string | null;
    quality: {
      status: "ok" | "needs_retake" | "not_applicable";
      tipIds: string[];
      shortEdgePx?: number;
      foregroundRatio?: number;
    };
    lettering: string;
  };
  palette: {
    colors: PaletteColor[];
    candidates: PaletteCandidate[];
    approvedPairs: ApprovedPair[];
  };
  typography: FontPairing & { alternates: FontPairing[] };
  tone: {
    principles: Bilingual[];
    register: Register;
    sapaan: Sapaan;
    emojiMax: number;
    exclamationMax: number;
    captionMaxWords: number;
    samples: Bilingual[];
    voiceSamples: string[];
    reviewFlag: boolean;
  };
  photography: {
    lighting: Bilingual;
    backgrounds: Bilingual[];
    props: Bilingual[];
    angle: Bilingual;
    grade: Bilingual;
    sceneLibrary: Bilingual[];
  };
  stylePresets: StylePreset[];
  do: Bilingual[];
  dont: Bilingual[];
  products: Array<{ skuClusterId: string; coverAssetId: string; name: string }>;
  bannedTerms: { custom: string[] };
};

export type RubricHardGate = {
  id: string;
  method: string;
  check: string;
  source?: "template" | "category" | "channel";
};

export type RubricCriterion = { id: string; weight: number; method: string[] };

export type Rubric = {
  id: string;
  version: string;
  brand: string;
  scoring: { pass_threshold: number; min_criterion_ratio: number };
  refine: { max_loops: number };
  hard_gates: RubricHardGate[];
  criteria: RubricCriterion[];
};

export type RulesPackRef = {
  packId: string;
  version: number;
  scope: "global" | "category" | "channel" | "brand";
  reason: string;
  resolved: boolean;
};

// Draft

export type SectionState = {
  provenance: "generated" | "seller" | "kept_from_active";
  changedFromActive: boolean;
  status: "pending" | "ready" | "warning";
};

export type KitWarning = {
  code: string;
  section: string;
  params?: Record<string, string | number>;
};

export type KitBlocker = { code: string; section: string; term: string };

export type KitLinks = Partial<Record<string, ReadLink>>;

export type KitDraft = {
  draftId: string;
  brandId: string;
  etag: string;
  basedOnVersion: number | null;
  runId: string | null;
  profile: BrandProfile;
  rubric: Rubric;
  rulesPacks: RulesPackRef[];
  fontPairings: FontPairing[];
  selectedPairing: number;
  sections: Partial<Record<KitSection, SectionState>>;
  warnings: KitWarning[];
  blockers: KitBlocker[];
  links: KitLinks;
};

export type PaletteAssign = {
  key: string;
  role: PaletteRole;
  candidateIndex?: number;
  customHex?: string;
  nameId?: string;
};

export type KitDraftPatch = {
  name?: string;
  tagline?: { id?: string };
  palette?: { assign?: PaletteAssign[] };
  fontPairingIndex?: number;
  tone?: {
    register?: Register;
    sapaan?: Sapaan;
    emojiMax?: number;
    principles?: string[];
    voiceSamples?: string[];
  };
  presets?: { selected?: StylePresetId[]; defaultPresetId?: StylePresetId };
  do?: string[];
  dont?: string[];
  customBannedTerms?: string[];
  keepFromActive?: KeepableSection[];
};

// Versions

export type KitOrigin = {
  kind: "generated" | "edited" | "rollback" | "seed";
  rollbackOf: number | null;
  basedOnVersion: number | null;
};

export type KitVersionSummary = {
  version: number;
  active: boolean;
  origin: KitOrigin;
  confirmedBy: string;
  confirmedByName?: string;
  confirmedAt: string;
  paletteHex: string[];
};

export type KitVersionList = { items: KitVersionSummary[] };

export type KitVersionView = {
  version: number;
  active: boolean;
  kit: {
    brandId: string;
    version: number;
    source: string;
    profile: BrandProfile;
    rubric: Rubric;
    rulesPacks: RulesPackRef[];
    origin: KitOrigin;
    confirmedBy: string;
    confirmedAt: string;
    meta?: Record<string, unknown>;
  };
  links: KitLinks;
};

export type ResolvedBrand = {
  brandId: string;
  kitVersion: number;
  source: string;
  profile: BrandProfile;
  rubric: Rubric;
  rules_packs: RulesPackRef[];
  [key: string]: unknown;
};

// Regulated

export type HalalIssuer = "BPJPH" | "MUI_legacy";
export type RegistrationType = "PIRT" | "BPOM_MD" | "BPOM_ML" | "BPOM_NA";
export const REGISTRATION_TYPES: readonly RegistrationType[] = [
  "PIRT",
  "BPOM_MD",
  "BPOM_ML",
  "BPOM_NA",
];

export type HalalCertificate = {
  certId?: string;
  number: string;
  issuer: HalalIssuer;
  issuedAt: string | null;
  expiresAt: string;
  skuClusterIds: string[];
  photoAssetId: string | null;
  status?: "valid" | "expiring" | "expired";
};

export type Registration = {
  skuClusterId: string;
  type: RegistrationType;
  number: string;
};

export type RegulatedProduct = {
  skuClusterId: string;
  name: string;
  halal: {
    status: "valid" | "expiring" | "expired" | "none";
    certNumber?: string;
    issuer?: HalalIssuer;
    expiresAt?: string;
  };
  registrations: Array<{ type: RegistrationType; number: string }>;
};

export type RegulatedProfile = {
  etag: string;
  revision: number;
  verified: false;
  halalCertificates: HalalCertificate[];
  registrations: Registration[];
  products: RegulatedProduct[];
  attestedBy: string | null;
  attestedAt: string | null;
  warnings: Array<{ code: string; path: string }>;
};

export type RegulatedProfilePut = {
  halalCertificates: HalalCertificate[];
  registrations: Registration[];
  attestation: true;
};

export type RegulatedFormatIssue = {
  path: string;
  reason: string;
  expected?: string;
};

export function isOneOf<T extends string>(
  list: readonly T[],
  value: unknown,
): value is T {
  return typeof value === "string" && (list as readonly string[]).includes(value);
}
