"use client";

import { type ReactNode, useState } from "react";

import { useTranslations } from "next-intl";

import { Check, Copy } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { Tabs } from "@/components/ui/tabs";
import type { BriefLanguage, CopyPack, CopyVariant } from "@/lib/types/campaign";

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Wraps flagged phrases in a marked span (case-insensitive, whole text kept). */
function highlight(text: string, flags: string[]): ReactNode {
  const phrases = flags.map((f) => f.trim()).filter((f) => f.length > 1);
  if (phrases.length === 0) return text;
  const pattern = new RegExp(`(${phrases.map(escapeRegExp).join("|")})`, "gi");
  return text.split(pattern).map((part, i) =>
    i % 2 === 1 ? (
      <mark
        key={i}
        className="rounded-[2px] border-b-2 border-status-warning-strong bg-status-warning-bg px-0.5 text-neutral-fg1"
      >
        {part}
      </mark>
    ) : (
      part
    ),
  );
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const t = useTranslations("copy");
  const [copied, setCopied] = useState(false);
  async function onCopy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <Button
      type="button"
      variant="subtle"
      size="icon-lg"
      className="size-11 shrink-0"
      aria-label={copied ? t("copied") : t("copy", { part: label })}
      onClick={onCopy}
    >
      {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
    </Button>
  );
}

function Part({ label, text, flags }: { label: string; text: string; flags: string[] }) {
  if (!text.trim()) return null;
  return (
    <div className="flex items-start gap-2">
      <div className="min-w-0 flex-1">
        <p className="text-caption font-semibold text-neutral-fg3">{label}</p>
        <p className="whitespace-pre-line text-body text-neutral-fg1">{highlight(text, flags)}</p>
      </div>
      <CopyButton text={text} label={label} />
    </div>
  );
}

function fullText(v: CopyVariant): string {
  return [v.headline, v.caption, v.cta, v.hashtags.map((h) => (h.startsWith("#") ? h : `#${h}`)).join(" ")]
    .filter((part) => part && part.trim())
    .join("\n\n");
}

/**
 * Copy card (US7, T068): Bahasa and English tabs, flagged phrases highlighted,
 * rules-hook disclaimers shown separately and never merged into the caption,
 * copy to clipboard per part.
 */
export function CopyCard({ copy }: { copy: CopyPack }) {
  const t = useTranslations("copy");
  const languages = (["id", "en"] as BriefLanguage[]).filter((lang) => copy.languages[lang]);
  const [lang, setLang] = useState<BriefLanguage>(languages[0] ?? "id");
  const variant = copy.languages[lang];
  const flags = copy.flags ?? [];
  const disclaimers = (copy.disclaimers ?? []).filter((d) => d.lang === lang || languages.length === 1);

  if (!variant) {
    return (
      <section className="rounded-lg border border-neutral-stroke2 bg-card p-4">
        <h3 className="text-subtitle font-semibold text-neutral-fg1">{t("title")}</h3>
        <p className="mt-1 text-body text-neutral-fg2">{t("empty")}</p>
      </section>
    );
  }

  const hashtags = variant.hashtags.map((h) => (h.startsWith("#") ? h : `#${h}`)).join(" ");
  const placeholders = variant.placeholders ?? [];

  return (
    <section className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4" aria-label={t("title")}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">{t("title")}</h3>
        {copy.register ? (
          <span className="text-caption text-neutral-fg3">{t(`register.${copy.register}`)}</span>
        ) : null}
      </div>
      {languages.length > 1 ? (
        <Tabs
          className="[&_[role=tab]]:min-h-11"
          value={lang}
          onValueChange={(value) => setLang(value as BriefLanguage)}
          items={languages.map((l) => ({ value: l, label: t(`tabs.${l}`) }))}
        />
      ) : null}
      {flags.length > 0 ? <MessageBar intent="warning" layout="multiline">{t("flagged")}</MessageBar> : null}
      <div className="flex flex-col gap-3" role="tabpanel">
        <Part label={t("headline")} text={variant.headline} flags={flags} />
        <Part label={t("caption")} text={variant.caption} flags={flags} />
        <Part label={t("cta")} text={variant.cta} flags={flags} />
        <Part label={t("hashtags")} text={hashtags} flags={flags} />
      </div>
      {placeholders.length > 0 ? (
        <p className="text-caption text-neutral-fg3">{t("placeholders", { example: placeholders[0] })}</p>
      ) : null}
      {disclaimers.length > 0 ? (
        <div className="flex flex-col gap-1 rounded-sm border border-neutral-stroke2 bg-neutral-bg2 p-3">
          <p className="text-caption font-semibold text-neutral-fg2">{t("disclaimers")}</p>
          <p className="text-caption text-neutral-fg3">{t("disclaimersHint")}</p>
          <ul className="flex flex-col gap-1">
            {disclaimers.map((d) => (
              <li key={`${d.ruleId}-${d.lang}`} className="text-body text-neutral-fg1">
                {d.text}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <div className="flex justify-end">
        <CopyAll text={fullText(variant)} />
      </div>
    </section>
  );
}

function CopyAll({ text }: { text: string }) {
  const t = useTranslations("copy");
  const [copied, setCopied] = useState(false);
  return (
    <Button
      type="button"
      variant="outline"
      className="min-h-11"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        } catch {
          setCopied(false);
        }
      }}
    >
      {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
      {copied ? t("copied") : t("copyAll")}
    </Button>
  );
}
