"use client";

import { BriefWizard, type BriefWizardProps } from "./brief/brief-wizard";

export type { BriefStyleRefs } from "./brief/use-brief-form";

/**
 * UMKM Studio brief (FR-001 to FR-011, T038, T044): structured fields only,
 * no free prompt; the estimate is refreshed while the form changes and Start
 * stays disabled without one. Since 017 it is a 3-step wizard (Product, Promo,
 * Style) over one shared form state; see `./brief/brief-wizard.tsx`.
 */
export function BriefFormUmkm(props: BriefWizardProps) {
  return <BriefWizard {...props} />;
}
