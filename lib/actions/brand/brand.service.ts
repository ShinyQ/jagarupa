import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";
import {
  LIBRARY_ASSET_ID_PATTERN,
  LIBRARY_SKU_ID_PATTERN,
} from "@/lib/actions/library/library.types";

import {
  BRAND_CATEGORIES,
  BRAND_CERT_ID_PATTERN,
  BRAND_CHANNELS,
  type BrandKitRunInput,
  HALAL_ANSWERS,
  HEX_PATTERN,
  isOneOf,
  KEEPABLE_SECTIONS,
  KIT_BUSINESS_NAME_MAX_LENGTH,
  KIT_TARGET_BUYER_MAX_LENGTH,
  KIT_TONE_WORD_MAX_LENGTH,
  KIT_TONE_WORDS_MAX,
  type KitAnswers,
  type KitDraftPatch,
  PALETTE_ROLES,
  type PaletteAssign,
  REGISTERS,
  REGISTRATION_ANSWERS,
  REGISTRATION_TYPES,
  type RegulatedProfilePut,
  SAPAAN,
  STYLE_PRESET_IDS,
} from "./brand.types";

const PALETTE_KEY_PATTERN = /^[a-z][a-z0-9_]{1,40}$/;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

/** Every brand action needs a signed session with an active tenant. */
export async function requireBrandSession(): Promise<void> {
  const session = await readSession();
  if (!session) throw new ActionError("UNAUTHENTICATED");
  if (!session.activeTenantId) throw new ActionError("NO_ACCESS");
}

export function assertEtag(etag: unknown): asserts etag is string {
  if (typeof etag !== "string" || etag.length === 0 || etag.length > 200) {
    throw new ActionError("VALIDATION_ERROR");
  }
}

export function assertVersion(version: unknown): asserts version is number {
  if (
    typeof version !== "number" ||
    !Number.isInteger(version) ||
    version < 1 ||
    version > 999_999
  ) {
    throw new ActionError("NOT_FOUND");
  }
}

function invalid(field: string): never {
  throw new ActionError("VALIDATION_ERROR", undefined, { field });
}

function cleanText(value: unknown, max: number, field: string): string {
  if (typeof value !== "string") invalid(field);
  const text = value.trim();
  if (text.length > max) invalid(field);
  return text;
}

function cleanList(
  value: unknown,
  { min, max, itemMax, field }: { min: number; max: number; itemMax: number; field: string },
): string[] {
  if (!Array.isArray(value) || value.length < min || value.length > max) invalid(field);
  return value.map((item) => {
    const text = cleanText(item, itemMax, field);
    if (!text) invalid(field);
    return text;
  });
}

function sanitizeAnswers(answers: KitAnswers | undefined): KitAnswers | undefined {
  if (!answers || typeof answers !== "object") return undefined;
  const out: KitAnswers = {};
  if (answers.category !== undefined) {
    if (!isOneOf(BRAND_CATEGORIES, answers.category)) invalid("answers.category");
    out.category = answers.category;
  }
  if (answers.targetBuyer !== undefined) {
    const text = cleanText(answers.targetBuyer, KIT_TARGET_BUYER_MAX_LENGTH, "answers.targetBuyer");
    if (text) out.targetBuyer = text;
  }
  if (answers.toneWords !== undefined) {
    const words = (Array.isArray(answers.toneWords) ? answers.toneWords : [])
      .map((w) => (typeof w === "string" ? w.trim() : ""))
      .filter(Boolean);
    if (words.length > KIT_TONE_WORDS_MAX) invalid("answers.toneWords");
    if (words.some((w) => w.length > KIT_TONE_WORD_MAX_LENGTH)) invalid("answers.toneWords");
    out.toneWords = words;
  }
  if (answers.halal !== undefined) {
    if (!isOneOf(HALAL_ANSWERS, answers.halal)) invalid("answers.halal");
    out.halal = answers.halal;
  }
  if (answers.registration !== undefined) {
    if (!isOneOf(REGISTRATION_ANSWERS, answers.registration)) {
      invalid("answers.registration");
    }
    out.registration = answers.registration;
  }
  if (answers.channels !== undefined) {
    const channels = Array.isArray(answers.channels) ? answers.channels : [];
    if (!channels.every((c) => isOneOf(BRAND_CHANNELS, c))) invalid("answers.channels");
    out.channels = [...new Set(channels)];
  }
  return out;
}

/** Validate the kit run input before it reaches the api (tenant never sent). */
export function sanitizeKitRunInput(input: BrandKitRunInput): BrandKitRunInput {
  if (!input || typeof input !== "object") invalid("input");
  const noLogo = input.noLogo === true;
  let logoAssetId: string | null = null;
  if (!noLogo) {
    if (typeof input.logoAssetId !== "string" || !LIBRARY_ASSET_ID_PATTERN.test(input.logoAssetId)) {
      invalid("logoAssetId");
    }
    logoAssetId = input.logoAssetId;
  }
  const productAssetIds = Array.isArray(input.productAssetIds)
    ? [...new Set(input.productAssetIds)]
    : [];
  if (productAssetIds.length < 3 || productAssetIds.length > 10) {
    throw new ActionError("BRANDKIT_NOT_ENOUGH_PRODUCTS", undefined, {
      min: 3,
      selected: productAssetIds.length,
    });
  }
  if (!productAssetIds.every((id) => typeof id === "string" && LIBRARY_ASSET_ID_PATTERN.test(id))) {
    invalid("productAssetIds");
  }
  const body: BrandKitRunInput = { logoAssetId, noLogo, productAssetIds };
  if (input.businessName !== undefined) {
    const name = cleanText(input.businessName, KIT_BUSINESS_NAME_MAX_LENGTH, "businessName");
    if (name) body.businessName = name;
  }
  const answers = sanitizeAnswers(input.answers);
  if (answers && Object.keys(answers).length > 0) body.answers = answers;
  if (input.replaceDraft === true) body.replaceDraft = true;
  return body;
}

function sanitizeAssign(item: PaletteAssign): PaletteAssign {
  if (!item || typeof item !== "object") invalid("palette.assign");
  if (typeof item.key !== "string" || !PALETTE_KEY_PATTERN.test(item.key)) {
    invalid("palette.assign.key");
  }
  if (!isOneOf(PALETTE_ROLES, item.role)) invalid("palette.assign.role");
  const out: PaletteAssign = { key: item.key, role: item.role };
  if (item.candidateIndex !== undefined) {
    if (!Number.isInteger(item.candidateIndex) || item.candidateIndex < 0 || item.candidateIndex > 7) {
      invalid("palette.assign.candidateIndex");
    }
    out.candidateIndex = item.candidateIndex;
  }
  if (item.customHex !== undefined) {
    if (typeof item.customHex !== "string" || !HEX_PATTERN.test(item.customHex)) {
      invalid("palette.assign.customHex");
    }
    out.customHex = item.customHex.toUpperCase();
  }
  if (item.nameId !== undefined) {
    const name = cleanText(item.nameId, 40, "palette.assign.nameId");
    if (name) out.nameId = name;
  }
  return out;
}

/** Shape-check a draft edit (KitDraftPatch); the api enforces the kit rules. */
export function sanitizeDraftPatch(patch: KitDraftPatch): KitDraftPatch {
  if (!patch || typeof patch !== "object") invalid("patch");
  const out: KitDraftPatch = {};
  if (patch.name !== undefined) {
    const name = cleanText(patch.name, 80, "name");
    if (!name) invalid("name");
    out.name = name;
  }
  if (patch.tagline !== undefined) {
    out.tagline = { id: cleanText(patch.tagline?.id ?? "", 60, "tagline.id") };
  }
  if (patch.palette?.assign !== undefined) {
    const assign = Array.isArray(patch.palette.assign) ? patch.palette.assign : [];
    if (assign.length > 8) invalid("palette.assign");
    out.palette = { assign: assign.map(sanitizeAssign) };
  }
  if (patch.fontPairingIndex !== undefined) {
    const index = patch.fontPairingIndex;
    if (!Number.isInteger(index) || index < 0 || index > 2) invalid("fontPairingIndex");
    out.fontPairingIndex = index;
  }
  if (patch.tone !== undefined) {
    const tone = patch.tone ?? {};
    const next: NonNullable<KitDraftPatch["tone"]> = {};
    if (tone.register !== undefined) {
      if (!isOneOf(REGISTERS, tone.register)) invalid("tone.register");
      next.register = tone.register;
    }
    if (tone.sapaan !== undefined) {
      if (!isOneOf(SAPAAN, tone.sapaan)) invalid("tone.sapaan");
      next.sapaan = tone.sapaan;
    }
    if (tone.emojiMax !== undefined) {
      if (!Number.isInteger(tone.emojiMax) || tone.emojiMax < 0 || tone.emojiMax > 3) {
        invalid("tone.emojiMax");
      }
      next.emojiMax = tone.emojiMax;
    }
    if (tone.principles !== undefined) {
      next.principles = cleanList(tone.principles, {
        min: 3,
        max: 3,
        itemMax: 40,
        field: "tone.principles",
      });
    }
    if (tone.voiceSamples !== undefined) {
      next.voiceSamples = cleanList(tone.voiceSamples, {
        min: 0,
        max: 10,
        itemMax: 600,
        field: "tone.voiceSamples",
      });
    }
    out.tone = next;
  }
  if (patch.presets !== undefined) {
    const presets = patch.presets ?? {};
    const next: NonNullable<KitDraftPatch["presets"]> = {};
    if (presets.selected !== undefined) {
      const selected = Array.isArray(presets.selected) ? [...new Set(presets.selected)] : [];
      if (selected.length < 4 || selected.length > 6) invalid("presets.selected");
      if (!selected.every((id) => isOneOf(STYLE_PRESET_IDS, id))) invalid("presets.selected");
      next.selected = selected;
    }
    if (presets.defaultPresetId !== undefined) {
      if (!isOneOf(STYLE_PRESET_IDS, presets.defaultPresetId)) {
        invalid("presets.defaultPresetId");
      }
      next.defaultPresetId = presets.defaultPresetId;
    }
    out.presets = next;
  }
  if (patch.do !== undefined) {
    out.do = cleanList(patch.do, { min: 5, max: 5, itemMax: 120, field: "do" });
  }
  if (patch.dont !== undefined) {
    out.dont = cleanList(patch.dont, { min: 5, max: 5, itemMax: 120, field: "dont" });
  }
  if (patch.customBannedTerms !== undefined) {
    out.customBannedTerms = cleanList(patch.customBannedTerms, {
      min: 0,
      max: 50,
      itemMax: 80,
      field: "customBannedTerms",
    });
  }
  if (patch.keepFromActive !== undefined) {
    const keep = Array.isArray(patch.keepFromActive) ? [...new Set(patch.keepFromActive)] : [];
    if (!keep.every((s) => isOneOf(KEEPABLE_SECTIONS, s))) invalid("keepFromActive");
    out.keepFromActive = keep;
  }
  if (Object.keys(out).length === 0) invalid("patch");
  return out;
}

/** Shape-check the regulated profile; number formats are validated by the api. */
export function sanitizeRegulatedPut(input: RegulatedProfilePut): RegulatedProfilePut {
  if (!input || typeof input !== "object") invalid("input");
  if (input.attestation !== true) throw new ActionError("REGULATED_ATTESTATION_REQUIRED");
  const certs = Array.isArray(input.halalCertificates) ? input.halalCertificates : [];
  const regs = Array.isArray(input.registrations) ? input.registrations : [];
  if (certs.length > 20 || regs.length > 100) invalid("items");
  return {
    attestation: true,
    halalCertificates: certs.map((cert, i) => {
      const field = `halalCertificates.${i}`;
      const number = cleanText(cert?.number, 40, `${field}.number`).toUpperCase();
      if (!number) invalid(`${field}.number`);
      if (cert.issuer !== "BPJPH" && cert.issuer !== "MUI_legacy") invalid(`${field}.issuer`);
      if (typeof cert.expiresAt !== "string" || !DATE_PATTERN.test(cert.expiresAt)) {
        invalid(`${field}.expiresAt`);
      }
      const issuedAt =
        typeof cert.issuedAt === "string" && cert.issuedAt ? cert.issuedAt : null;
      if (issuedAt && !DATE_PATTERN.test(issuedAt)) invalid(`${field}.issuedAt`);
      const skuClusterIds = Array.isArray(cert.skuClusterIds)
        ? [...new Set(cert.skuClusterIds)]
        : [];
      if (
        skuClusterIds.length < 1 ||
        skuClusterIds.length > 100 ||
        !skuClusterIds.every((id) => LIBRARY_SKU_ID_PATTERN.test(id))
      ) {
        invalid(`${field}.skuClusterIds`);
      }
      const photoAssetId =
        typeof cert.photoAssetId === "string" && cert.photoAssetId ? cert.photoAssetId : null;
      if (photoAssetId && !LIBRARY_ASSET_ID_PATTERN.test(photoAssetId)) {
        invalid(`${field}.photoAssetId`);
      }
      return {
        ...(cert.certId && BRAND_CERT_ID_PATTERN.test(cert.certId)
          ? { certId: cert.certId }
          : {}),
        number,
        issuer: cert.issuer,
        issuedAt,
        expiresAt: cert.expiresAt,
        skuClusterIds,
        photoAssetId,
      };
    }),
    registrations: regs.map((reg, i) => {
      const field = `registrations.${i}`;
      if (typeof reg?.skuClusterId !== "string" || !LIBRARY_SKU_ID_PATTERN.test(reg.skuClusterId)) {
        invalid(`${field}.skuClusterId`);
      }
      if (!isOneOf(REGISTRATION_TYPES, reg.type)) invalid(`${field}.type`);
      const number = cleanText(reg.number, 40, `${field}.number`);
      if (!number) invalid(`${field}.number`);
      return { skuClusterId: reg.skuClusterId, type: reg.type, number };
    }),
  };
}
