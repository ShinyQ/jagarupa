"use client";

import { useTranslations } from "next-intl";

import { Input, inputClassName } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import {
  BRAND_CATEGORIES,
  BRAND_CHANNELS,
  type BrandCategory,
  type BrandChannel,
  HALAL_ANSWERS,
  type HalalAnswer,
  isOneOf,
  KIT_TARGET_BUYER_MAX_LENGTH,
  KIT_TONE_WORD_MAX_LENGTH,
  KIT_TONE_WORDS_MAX,
  REGISTRATION_ANSWERS,
  type RegistrationAnswer,
} from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

export type QuickAnswers = {
  category: BrandCategory | "";
  targetBuyer: string;
  toneWords: string;
  halal: HalalAnswer | "";
  registration: RegistrationAnswer | "";
  channels: BrandChannel[];
};

export function splitToneWords(value: string): string[] {
  return value
    .split(",")
    .map((w) => w.trim())
    .filter(Boolean);
}

export function toneWordsValid(value: string): boolean {
  const words = splitToneWords(value);
  return (
    words.length <= KIT_TONE_WORDS_MAX &&
    words.every((w) => w.length <= KIT_TONE_WORD_MAX_LENGTH)
  );
}

const selectClass = cn(inputClassName, "h-11 appearance-auto");

/** The five optional quick questions, pre-filled from the library (FR-001, FR-003, FR-004). */
export function QuickQuestions({
  value,
  onChange,
}: {
  value: QuickAnswers;
  onChange: (next: QuickAnswers) => void;
}) {
  const t = useTranslations("brand.question");
  const tb = useTranslations("brand");
  const set = <K extends keyof QuickAnswers>(key: K, v: QuickAnswers[K]) =>
    onChange({ ...value, [key]: v });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="kit-category" className="text-body font-semibold text-neutral-fg1">
          {t("category")}
        </label>
        <select
          id="kit-category"
          className={selectClass}
          value={value.category}
          onChange={(e) =>
            set("category", isOneOf(BRAND_CATEGORIES, e.target.value) ? e.target.value : "")
          }
        >
          <option value="">{t("choose")}</option>
          {BRAND_CATEGORIES.map((id) => (
            <option key={id} value={id}>
              {tb(`category.${id}`)}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="kit-buyer" className="text-body font-semibold text-neutral-fg1">
          {t("targetBuyer")}
        </label>
        <Input
          id="kit-buyer"
          value={value.targetBuyer}
          maxLength={KIT_TARGET_BUYER_MAX_LENGTH}
          placeholder={t("targetBuyerPlaceholder")}
          onChange={(e) => set("targetBuyer", e.target.value)}
          className="h-11"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor="kit-tone" className="text-body font-semibold text-neutral-fg1">
          {t("toneWords")}
        </label>
        <Input
          id="kit-tone"
          value={value.toneWords}
          placeholder={t("toneWordsPlaceholder")}
          aria-describedby="kit-tone-hint"
          aria-invalid={!toneWordsValid(value.toneWords)}
          onChange={(e) => set("toneWords", e.target.value)}
          className="h-11"
        />
        <p id="kit-tone-hint" className="text-caption text-neutral-fg2">
          {t("toneWordsHint")}
        </p>
        {!toneWordsValid(value.toneWords) ? (
          <ValidationMessage message={t("toneWordsTooMany")} />
        ) : null}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <label htmlFor="kit-halal" className="text-body font-semibold text-neutral-fg1">
            {t("halal")}
          </label>
          <select
            id="kit-halal"
            className={selectClass}
            value={value.halal}
            onChange={(e) =>
              set("halal", isOneOf(HALAL_ANSWERS, e.target.value) ? e.target.value : "")
            }
          >
            <option value="">{t("choose")}</option>
            {HALAL_ANSWERS.map((id) => (
              <option key={id} value={id}>
                {tb(`halal.${id}`)}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="kit-registration" className="text-body font-semibold text-neutral-fg1">
            {t("registration")}
          </label>
          <select
            id="kit-registration"
            className={selectClass}
            value={value.registration}
            onChange={(e) =>
              set(
                "registration",
                isOneOf(REGISTRATION_ANSWERS, e.target.value) ? e.target.value : "",
              )
            }
          >
            <option value="">{t("choose")}</option>
            {REGISTRATION_ANSWERS.map((id) => (
              <option key={id} value={id}>
                {tb(`registration.${id}`)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <fieldset>
        <legend className="text-body font-semibold text-neutral-fg1">{t("channels")}</legend>
        <div className="mt-2 flex flex-wrap gap-2">
          {BRAND_CHANNELS.map((id) => {
            const checked = value.channels.includes(id);
            return (
              <label
                key={id}
                className={cn(
                  "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4 text-body transition-colors duration-150 ease-jr has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-primary motion-reduce:transition-none",
                  checked
                    ? "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground"
                    : "border-transparent bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4",
                )}
              >
                <input
                  type="checkbox"
                  className="size-4 accent-primary outline-hidden"
                  checked={checked}
                  onChange={() =>
                    set(
                      "channels",
                      checked
                        ? value.channels.filter((c) => c !== id)
                        : [...value.channels, id],
                    )
                  }
                />
                {tb(`channel.${id}`)}
              </label>
            );
          })}
        </div>
      </fieldset>
    </div>
  );
}
