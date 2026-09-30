/**
 * Revision reason chips (FR-014), mirroring `services/api/config/revision_reasons.yaml`
 * (the api validates chip ids against that file). Labels live in the message
 * files under `revision.chips.*` or the 006 `chips.*`.
 */
export type RevisionChip = {
  id: string;
  labelKey: string;
  requiresNote?: boolean;
};

export const REVISION_CHIPS: readonly RevisionChip[] = [
  { id: "harga_salah", labelKey: "revision.chips.harga_salah" },
  { id: "teks_kurang_pas", labelKey: "revision.chips.teks_kurang_pas" },
  { id: "ganti_gaya", labelKey: "revision.chips.ganti_gaya" },
  { id: "terlalu_ai", labelKey: "chips.terlalu_ai" },
  { id: "warna_norak", labelKey: "chips.warna_norak" },
  { id: "produknya_beda", labelKey: "chips.produknya_beda" },
  { id: "kurang_lokal", labelKey: "chips.kurang_lokal" },
  { id: "terlalu_ramai", labelKey: "chips.terlalu_ramai" },
  { id: "teks_tidak_natural", labelKey: "chips.teks_tidak_natural" },
  { id: "lainnya", labelKey: "revision.chips.lainnya", requiresNote: true },
];

export const REVISION_CHIP_IDS: readonly string[] = REVISION_CHIPS.map((c) => c.id);

export function revisionChipLabelKey(id: string): string | null {
  return REVISION_CHIPS.find((c) => c.id === id)?.labelKey ?? null;
}

/** True when the picked chips need a note (for example "lainnya"). */
export function revisionNeedsNote(chips: readonly string[]): boolean {
  return REVISION_CHIPS.some((c) => c.requiresNote && chips.includes(c.id));
}

/**
 * Confirmation reasons offered for an open MAJOR finding (FR-013). The per-rule
 * 008 reason catalog is not exposed yet, so the dialog offers `other` with a
 * written reason for every rule plus the BPOM approval reason for BPOM rules.
 * Labels live under `approval.clearance.reasons.*`.
 */
export const OTHER_REASON_ID = "other";

export function confirmationReasonIds(ruleId: string | undefined): string[] {
  return ruleId?.startsWith("BPOM-") ? ["approved_by_bpom", OTHER_REASON_ID] : [OTHER_REASON_ID];
}
