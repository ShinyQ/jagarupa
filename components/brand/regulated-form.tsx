"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { Plus } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import type {
  RegulatedFormatIssue,
  RegulatedProfile,
} from "@/lib/actions/brand/brand.types";
import { saveRegulatedProfile } from "@/lib/actions/brand/regulated.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDate, formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

import { HalalCertificateCard } from "./halal-certificate-card";
import { RegistrationRow } from "./registration-row";
import {
  type CertDraft,
  normalizeIssuePath,
  type PhotoOption,
  type ProductOption,
  type RegDraft,
} from "./regulated-types";

const AttestationDialog = dynamic(() => import("./attestation-dialog"), { ssr: false });

let keySeq = 0;
const nextKey = () => `k${++keySeq}`;

function toDrafts(profile: RegulatedProfile) {
  return {
    certs: (profile.halalCertificates ?? []).map((c) => ({ ...c, key: nextKey() })),
    regs: (profile.registrations ?? []).map((r) => ({ ...r, key: nextKey() })),
  };
}

/**
 * Halal certificates and registrations (US4, FR-048 to FR-052). Every save
 * needs the attestation; the api validates formats and answers with
 * per-field issues. Demo sessions are refused (DEMO_READ_ONLY).
 */
export function RegulatedForm({
  initial,
  products,
  photos,
  demo,
}: {
  initial: RegulatedProfile;
  products: ProductOption[];
  photos: PhotoOption[];
  demo: boolean;
}) {
  const t = useTranslations("brand.regulated");
  const te = useTranslations("errors");
  const tr = useTranslations("brand.review");
  const tb = useTranslations("brand");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const router = useRouter();
  const [profile, setProfile] = useState(initial);
  const [certs, setCerts] = useState<CertDraft[]>(() => toDrafts(initial).certs);
  const [regs, setRegs] = useState<RegDraft[]>(() => toDrafts(initial).regs);
  const [issues, setIssues] = useState<Record<string, string>>({});
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState<number | null>(null);
  const [attesting, setAttesting] = useState(false);
  const [pending, setPending] = useState(false);

  async function save() {
    setPending(true);
    setError(null);
    setIssues({});
    const result = await saveRegulatedProfile(profile.etag, {
      attestation: true,
      halalCertificates: certs.map(({ key: _key, status: _status, ...cert }) => cert),
      registrations: regs.map(({ key: _key, ...reg }) => reg),
    });
    setPending(false);
    setAttesting(false);
    if (result.ok) {
      setProfile(result.data);
      const drafts = toDrafts(result.data);
      setCerts(drafts.certs);
      setRegs(drafts.regs);
      setSaved(result.data.revision);
      router.refresh();
      return;
    }
    if (result.error.code === "REGULATED_FORMAT_INVALID") {
      const items = (result.error.details?.items ?? []) as RegulatedFormatIssue[];
      const next: Record<string, string> = {};
      for (const item of items) {
        if (typeof item?.path !== "string") continue;
        next[normalizeIssuePath(item.path)] = item.expected
          ? t("formatIssue", { expected: item.expected })
          : t("formatIssueGeneric");
      }
      setIssues(next);
    }
    setError(result.error);
  }

  const warningCodes = [...new Set((profile.warnings ?? []).map((w) => w.code))];

  return (
    <div className="flex flex-col gap-5">
      <MessageBar intent="warning" layout="multiline">
        {t("advice")}
      </MessageBar>
      {demo ? <MessageBar intent="info">{t("demo")}</MessageBar> : null}
      {warningCodes.map((code) => (
        <MessageBar key={code} intent="warning">
          {tb.has(`warning.${code}`) ? tb(`warning.${code}`) : code}
        </MessageBar>
      ))}
      <p className="text-caption text-neutral-fg2 tabular-nums">
        {t("revision", { revision: profile.revision })}
        {profile.attestedAt
          ? ` · ${t("attestedAt", { date: formatDateTime(profile.attestedAt, locale) })}`
          : ""}
      </p>

      <section aria-labelledby="reg-certs" className="flex flex-col gap-3">
        <h2 id="reg-certs" className="text-subtitle font-semibold text-neutral-fg1">
          {t("certificates")}
        </h2>
        {certs.length === 0 ? (
          <p className="text-body text-neutral-fg2">{t("noCertificates")}</p>
        ) : null}
        {certs.map((cert, index) => (
          <HalalCertificateCard
            key={cert.key}
            index={index}
            cert={cert}
            products={products}
            photos={photos}
            errors={issues}
            onChange={(next) =>
              setCerts((current) => current.map((c) => (c.key === cert.key ? next : c)))
            }
            onRemove={() => setCerts((current) => current.filter((c) => c.key !== cert.key))}
          />
        ))}
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="min-h-11 self-start"
          disabled={certs.length >= 20}
          onClick={() =>
            setCerts((current) => [
              ...current,
              {
                key: nextKey(),
                number: "",
                issuer: "BPJPH",
                issuedAt: null,
                expiresAt: "",
                skuClusterIds: [],
                photoAssetId: null,
              },
            ])
          }
        >
          <Plus aria-hidden />
          {t("addCertificate")}
        </Button>
      </section>

      <section aria-labelledby="reg-registrations" className="flex flex-col gap-3">
        <h2 id="reg-registrations" className="text-subtitle font-semibold text-neutral-fg1">
          {t("registrations")}
        </h2>
        {regs.length === 0 ? (
          <p className="text-body text-neutral-fg2">{t("noRegistrations")}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {regs.map((reg, index) => (
              <RegistrationRow
                key={reg.key}
                index={index}
                reg={reg}
                products={products}
                errors={issues}
                onChange={(next) =>
                  setRegs((current) => current.map((r) => (r.key === reg.key ? next : r)))
                }
                onRemove={() => setRegs((current) => current.filter((r) => r.key !== reg.key))}
              />
            ))}
          </ul>
        )}
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="min-h-11 self-start"
          disabled={regs.length >= 100 || products.length === 0}
          onClick={() =>
            setRegs((current) => [
              ...current,
              { key: nextKey(), skuClusterId: "", type: "PIRT", number: "" },
            ])
          }
        >
          <Plus aria-hidden />
          {t("addRegistration")}
        </Button>
      </section>

      {(profile.products ?? []).length > 0 ? (
        <Card className="p-4">
          <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("productStatus")}</h2>
          <ul className="mt-2 divide-y divide-neutral-stroke2">
            {profile.products.map((product) => (
              <li key={product.skuClusterId} className="flex flex-wrap items-center gap-2 py-2">
                <span className="flex-1 text-body text-neutral-fg1">{product.name}</span>
                <Badge
                  appearance="tint"
                  color={
                    product.halal.status === "valid"
                      ? "success"
                      : product.halal.status === "expiring"
                        ? "warning"
                        : product.halal.status === "expired"
                          ? "danger"
                          : "neutral"
                  }
                  size="sm"
                >
                  {t(`status.${product.halal.status}`)}
                  {product.halal.expiresAt
                    ? ` · ${formatDate(product.halal.expiresAt, locale)}`
                    : ""}
                </Badge>
                {product.registrations.map((reg) => (
                  <Badge key={`${reg.type}-${reg.number}`} appearance="outline" color="neutral" size="sm">
                    {`${t(`type.${reg.type}`)} ${reg.number}`}
                  </Badge>
                ))}
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {error ? (
        <MessageBar
          intent="error"
          layout="multiline"
          onDismiss={() => setError(null)}
          actions={
            error.code === "BRANDKIT_CONFLICT" ? (
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                onClick={() => window.location.reload()}
              >
                {tr("refresh")}
              </Button>
            ) : undefined
          }
        >
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      {saved !== null ? (
        <MessageBar intent="success" onDismiss={() => setSaved(null)}>
          {t("saved", { revision: saved })}
        </MessageBar>
      ) : null}

      <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 border-t border-neutral-stroke2 bg-card px-4 py-3 md:bottom-0 md:mx-0 md:rounded-lg md:border">
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="min-h-12 w-full sm:w-auto"
          disabled={pending}
          onClick={() => setAttesting(true)}
        >
          {pending ? t("saving") : t("save")}
        </Button>
      </div>

      {attesting ? (
        <AttestationDialog
          pending={pending}
          onConfirm={save}
          onClose={() => setAttesting(false)}
        />
      ) : null}
    </div>
  );
}
