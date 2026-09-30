/**
 * Voice brief types (feature 015, contracts/voice/*.schema.json). No tenant or
 * user ids, no audio; transcripts are shown only to their owner.
 */
import type { CampaignBrief } from "@/lib/types/campaign";

export const VOICE_BRIEF_ID_PATTERN = /^vb-[0-9A-Za-z]{10,40}$/;
export const VOICE_LOCALES = ["id-ID", "en-US"] as const;
export type VoiceLocale = (typeof VOICE_LOCALES)[number];
export const VOICE_LOCALE_STORAGE_KEY = "jr.voice.locale";
export const VOICE_TRANSCRIPT_MAX = 1000;

export type VoiceDisabledReason = "none" | "feature_off" | "limit_reached" | "consent_withdrawn";

export type VoiceOptions = {
  enabled: boolean;
  disabledReason: VoiceDisabledReason;
  maxSeconds: number;
  minSeconds: number;
  maxBytes: number;
  acceptedMime: string[];
  locales: VoiceLocale[];
  consent: { currentVersion: string; accepted: boolean; acceptedVersion: string };
  limits: { dailyLimit: number; dailyUsed: number; resetAt: string };
  sampleAvailable: boolean;
  speechLocationLabel: string;
};

export type VoiceStatus =
  | "transcribed"
  | "screened"
  | "blocked"
  | "screen_unavailable"
  | "mapping"
  | "mapped"
  | "map_failed"
  | "confirmed"
  | "used";

export type TranscriptFinding = {
  ruleId: string;
  severity: "BLOCKER" | "MAJOR" | "MINOR" | "INFO";
  messageKey: string;
  params?: Record<string, string | number | boolean>;
  evidence: { quote: string; start: number; end: number };
  suggestion?: string;
  verified?: boolean;
};

export type VoiceFieldName =
  | "product"
  | "goal"
  | "occasion"
  | "occasionLabel"
  | "promoType"
  | "percent"
  | "normalPriceIdr"
  | "promoPriceIdr"
  | "startDate"
  | "endDate"
  | "promoHeadline"
  | "keyMessage"
  | "channels"
  | "facts"
  | "claims"
  | "useStorePhotos"
  | "languages"
  | "showHalalMark"
  | "showRegistration"
  | "presetId"
  | "imageEngine";

export type FieldState = {
  field: VoiceFieldName;
  status: "said" | "inferred" | "from_settings" | "missing" | "not_supported";
  confidence: number;
  quote: string;
  highlight: boolean;
  highlightReason:
    | "none"
    | "inferred"
    | "low_confidence"
    | "low_speech_confidence"
    | "ambiguous"
    | "missing_required";
  suggestion: boolean;
  confirmed?: "no" | "confirmed" | "edited";
};

export type VoiceBrief = {
  schemaVersion: 1;
  voiceBriefId: string;
  status: VoiceStatus;
  createdAt: string;
  expiresAt: string;
  spokenLocale: VoiceLocale;
  durationMs: number;
  sample: boolean;
  runId?: string;
  transcript: {
    text: string;
    edited: boolean;
    confidence: number;
    lowConfidence: boolean;
    phrases: Array<{ start: number; end: number; confidence: number }>;
    maskedSpans: Array<{ start: number; end: number; kind: "phone" | "email" }>;
  };
  screening: {
    decision: "allow" | "block" | "unavailable";
    reasonCode: string;
    gateVersion: string;
    findings: TranscriptFinding[];
    packVersions: Array<{ packId: string; version: number }>;
    adviceLabel: boolean;
  };
  mapping?: {
    proposedBrief: Partial<CampaignBrief> & { voiceBriefId: string };
    fieldStates: FieldState[];
    productCandidates: Array<{
      skuClusterId: string;
      name: string;
      confidence: number;
      cutoutReady: boolean;
    }>;
    notUsable: Array<{ kind: string; quote: string; reasonKey: string }>;
    degraded: boolean;
    openHighlights: number;
  };
};

export type TouchedField = { field: string; value: string };
export type FieldConfirmation = { field: VoiceFieldName; action: "confirmed" | "edited" };
