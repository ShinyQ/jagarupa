"use client";

import { useTransition } from "react";

import { useRouter } from "next/navigation";

import { FilterSelect } from "@/components/ui/filter-dropdown";
import { opsAuditHref } from "@/lib/nav/ops-menu";

/**
 * Shop picker of the operator audit view: a filter pill fed by the per-shop
 * list, navigating to `?tenant=` on change. Typing an id stays as a fallback.
 */
export function TenantPicker({
  label,
  placeholder,
  options,
  value,
}: {
  label: string;
  placeholder: string;
  options: { id: string; label: string }[];
  value: string | null;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const known = value !== null && options.some((o) => o.id === value);
  return (
    <FilterSelect
      label={label}
      value={known ? value : ""}
      allValue=""
      disabled={pending || options.length === 0}
      className="max-w-full [&_select]:max-w-full sm:[&_select]:max-w-80"
      onChange={(id) => {
        if (!id) return;
        startTransition(() => router.push(opsAuditHref(id)));
      }}
      options={[
        { value: "", label: placeholder },
        ...options.map((o) => ({ value: o.id, label: o.label })),
      ]}
    />
  );
}
