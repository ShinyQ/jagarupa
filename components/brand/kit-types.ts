import type {
  BrandProfile,
  FontPairing,
  KeepableSection,
  KitBlocker,
  KitDraft,
  KitDraftPatch,
  KitLinks,
  Rubric,
  RulesPackRef,
} from "@/lib/actions/brand/brand.types";

/** What the kit card renders, from a draft or a confirmed version. */
export type KitCardData = {
  profile: BrandProfile;
  rubric: Rubric | null;
  rulesPacks: RulesPackRef[];
  links: KitLinks;
  sections?: KitDraft["sections"];
  blockers?: KitBlocker[];
  fontPairings?: FontPairing[];
  selectedPairing?: number;
  basedOnVersion?: number | null;
};

/** Edit hooks for the draft kit card; absent in read mode. */
export type KitEditor = {
  pending: boolean;
  /** Sends a KitDraftPatch; resolves true when the api accepted it. */
  patch: (patch: KitDraftPatch) => Promise<boolean>;
  keepFromActive: (section: KeepableSection) => void;
};
