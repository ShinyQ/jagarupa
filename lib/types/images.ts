/**
 * Hand-written mirrors of specs/005-image-engine-providers/contracts/openapi.images.yaml
 * and the run event additions in run-event.images.patch.json.
 */

export const ENGINE_ID_PATTERN = /^[a-z0-9][a-z0-9.-]{2,40}$/;
export const GENERATION_ID_PATTERN = /^g-[0-9A-Za-z]{10,40}$/;
export const PROBE_SCENE_ID_PATTERN = /^[a-z0-9-]{3,40}$/;

export const ENGINE_SPEEDS = ["fast", "standard", "slow"] as const;
export type EngineSpeed = (typeof ENGINE_SPEEDS)[number];

export const ENGINE_CAPABILITY_BADGES = [
  "edit_precise",
  "product_reference",
  "multi_reference",
  "mask",
  "native_story_size",
  "text_rendering",
  "preview",
  "experimental",
] as const;
export type EngineCapabilityBadge = (typeof ENGINE_CAPABILITY_BADGES)[number];

export type EngineAvailability = "available" | "not_deployed" | "no_quota";
export type EngineParityStatus = "measured" | "unmeasured";
export type EngineSettingsNotice =
  | "engine_default_unavailable"
  | "engine_allowed_unavailable";

export type CostEstimate = {
  engineId: string;
  /** Maximum plan (refines at the iteration cap). */
  credits: number;
  /** Typical plan, rounded up to Rp10. */
  idr: number;
  usd: number;
  approximate: boolean;
  priceTableVersion: string;
};

export type ImageEngine = {
  id: string;
  labelKey: string;
  speedBadge: EngineSpeed;
  capabilityBadges: EngineCapabilityBadge[];
  maxReferenceImages?: number;
  preview: boolean;
  parityStatus: EngineParityStatus;
  allowed: boolean;
  isDefault: boolean;
  availability: EngineAvailability;
  estimate: CostEstimate;
};

export type ImageEngineList = {
  items: ImageEngine[];
  effectiveDefault: string;
  autoFallback: boolean;
  autoFallbackPlatform: boolean;
  settingsNotice: EngineSettingsNotice | null;
};

export type RenderTarget = {
  ratio: string;
  width: number;
  height: number;
  genWidth?: number;
  genHeight?: number;
};

export type RenderPlanInput = {
  targets: RenderTarget[];
  draftsPerTarget?: number;
  finalsPerTarget?: number;
  referenceImages?: number;
};

export type EstimateList = { items: CostEstimate[]; fxIdrPerUsd: number };

export const PROBE_RATIOS = ["1:1", "4:5", "9:16"] as const;
export type ProbeRatio = (typeof PROBE_RATIOS)[number];

export type ProbeScene = { id: string; labelKey: string; ratios: ProbeRatio[] };
export type ProbeSceneList = { items: ProbeScene[] };

export type ImageProbeInput = {
  engineId: string;
  sceneId: string;
  ratio: ProbeRatio;
  allowFallback?: boolean;
};

export type GenerationStage = "draft" | "refine" | "final" | "probe";
export type SafetyAction = "pass" | "needs_review" | "discarded" | "not_required";

export type GenerationSummary = {
  generationId: string;
  engineId: string;
  fallbackFrom?: string | null;
  stage: GenerationStage;
  operation: "generate" | "edit";
  quality: "low" | "medium" | "fixed";
  target: { width: number; height: number };
  status: "pending" | "succeeded" | "discarded" | "failed";
  safetyAction: SafetyAction;
  c2paManifestPresent?: boolean;
  costIdr: number;
  createdAt: string;
};

export type GenerationList = { items: GenerationSummary[] };

export type GenerationLinkVariant = "fit" | "raw" | "partial";
export type ReadLink = { url: string; expiresAt: string };

export type EngineSettingsPatch = {
  imageEngineDefault?: string;
  imageEnginesAllowed?: string[];
  imageAutoFallback?: boolean;
};

/** Value reported by the engine picker to its host (006 Studio create screen). */
export type EngineSelection = {
  imageEngine: string | null;
  allowFallback: boolean;
  estimate: CostEstimate | null;
  /** False while the estimate loads or when none can be computed (FR-014). */
  canStart: boolean;
};

/* Run event payloads (run-event.images.patch.json). */

export type SwitchReason = "throttled" | "unavailable" | "capacity_zero";

export type EngineSwitchedData = {
  from: string;
  to: string;
  reason: SwitchReason;
  estimate: { credits: number; idr: number; approximate: boolean };
};

export type ImagePartialData = {
  generationId: string;
  engineId: string;
  index: number;
  ref: string;
};

export type ImageGeneratedData = {
  generationId: string;
  engineId: string;
  stage: GenerationStage;
  operation: "generate" | "edit";
  quality: "low" | "medium" | "fixed";
  width: number;
  height: number;
  safetyAction: "pass" | "needs_review" | "not_required";
  ref: string;
  costIdr?: number;
};

export type ImageProbeResult = {
  generationId: string;
  costIdr: number;
  safetyAction: SafetyAction;
};

/**
 * Engine id to label key, mirroring `labelKey` in services/api/config/image_engines.yaml.
 * Run events carry engine ids only; the catalog response carries the key itself.
 */
export const ENGINE_LABEL_KEYS: Readonly<Record<string, string>> = {
  "gpt-image-2": "images.engine.standar",
  "gpt-image-2.5-flare": "images.engine.cepat",
  "flux-2-pro": "images.engine.gayaAlternatif",
  "flux-1-kontext-pro": "images.engine.editKonsisten",
  "gpt-image-1-mini": "images.engine.hemat",
  "gpt-image-1.5": "images.engine.klasik",
  "mai-image-2.6-flash": "images.engine.eksperimental",
};

/** Engines that show the processing-region note (MAI processes images in East US). */
export const ENGINE_REGION_NOTE_IDS: readonly string[] = ["mai-image-2.6-flash"];

/** Engines without precise edit or mask composite the real product photo in code. */
export function compositesInCode(badges: readonly EngineCapabilityBadge[]): boolean {
  return !badges.includes("edit_precise") && !badges.includes("mask");
}
