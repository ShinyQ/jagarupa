"use client";

import { BRIEF_LIMITS } from "@/lib/types/campaign";

import { TextListField } from "./text-list-field";

/**
 * Claims of the brief (FR-010). The rules pre-check runs on its own as the
 * brief changes and shows its findings in the pre-check panel (008 T032).
 */
export function ClaimsField({
  claims,
  onChange,
  disabled = false,
  required = false,
  error,
}: {
  claims: string[];
  onChange: (next: string[]) => void;
  disabled?: boolean;
  required?: boolean;
  error?: string | null;
}) {
  return (
    <TextListField
      namespace="studio.claims"
      items={claims}
      onChange={onChange}
      maxItems={BRIEF_LIMITS.claims.maxItems}
      maxLength={BRIEF_LIMITS.claims.maxLength}
      required={required}
      disabled={disabled}
      error={error}
    />
  );
}
