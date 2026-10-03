"use client";

import { useTranslations } from "next-intl";

import { ValidationMessage } from "@/components/ui/validation-message";

import { ProductPicker } from "../product-picker";
import type { BriefForm } from "./use-brief-form";

/** Step 1, Product (017 design 4.1): one product from the library, plus an upload shortcut. */
export function StepProduct({
  form,
  thumbs,
}: {
  form: BriefForm;
  thumbs: Record<string, string | null>;
}) {
  const t = useTranslations("studio");
  const { options, state, patch, visible, showErrors } = form;
  const missing = showErrors && !state.productSkuClusterId;

  if (!visible("productSkuClusterId")) return null;
  return (
    <div data-brief-field="productSkuClusterId" className="flex flex-col gap-3">
      <p className="text-body text-neutral-fg2">{t("product.hint")}</p>
      <ProductPicker
        products={options.products}
        thumbs={thumbs}
        value={state.productSkuClusterId}
        onChange={(id) =>
          patch({
            productSkuClusterId: id,
            showHalalMark: false,
            showRegistration: "none",
          })
        }
        showUploadTile
      />
      {missing ? (
        <ValidationMessage message={t("steps.errors.product")} />
      ) : null}
    </div>
  );
}
