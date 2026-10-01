/**
 * Turns an asset audit record (asset-audit-record.v1) into localized
 * sections of label/value rows and tables. Shared by the record view and the
 * PDF renderer so both show the same content (FR-044). All copy comes from
 * the caller's translator (`audit.*` keys); values are record data.
 */
import type { AssetAuditRecord, AuditDecision, AuditFinding } from "@/lib/types/audit";

export type AuditTranslate = (key: string, values?: Record<string, string | number>) => string;

export type AuditViewContext = {
  /** Translator over the `audit` namespace. */
  t: AuditTranslate;
  dateTime: (iso: string) => string;
  channelLabel: (channelId: string) => string;
  rupiah: (amount: number) => string;
  /** Localized decision action label (`approval.actions.*`). */
  actionLabel: (action: string) => string;
  /** Localized reason chip label. */
  chipLabel: (chip: string) => string;
};

export type AuditRow = { label: string; value: string; mono?: boolean };

export type AuditTable = {
  title?: string;
  columns: string[];
  rows: string[][];
  /** Column indexes printed in a monospace font (ids and hashes). */
  monoColumns?: number[];
};

export type AuditSectionId =
  | "request"
  | "run"
  | "brief"
  | "libraryAssets"
  | "rules"
  | "models"
  | "guardian"
  | "clearances"
  | "safety"
  | "asset"
  | "provenance"
  | "cost"
  | "chain";

export type AuditSection = {
  id: AuditSectionId;
  title: string;
  rows: AuditRow[];
  tables: AuditTable[];
};

function text(ctx: AuditViewContext, value: unknown): string {
  if (value === undefined || value === null || value === "") return ctx.t("values.none");
  if (typeof value === "boolean") return ctx.t(value ? "values.yes" : "values.no");
  if (Array.isArray(value)) return value.length ? value.map(String).join(", ") : ctx.t("values.none");
  return String(value);
}

function date(ctx: AuditViewContext, value: string | null | undefined): string {
  return value ? ctx.dateTime(value) || value : ctx.t("values.none");
}

function row(ctx: AuditViewContext, key: string, value: unknown, mono = false): AuditRow {
  return { label: ctx.t(`fields.${key}`), value: text(ctx, value), mono };
}

function findingRows(ctx: AuditViewContext, findings: AuditFinding[]): string[][] {
  return findings.map((f) => [
    f.ruleId,
    f.severity,
    f.stage,
    text(ctx, f.evidence),
    text(ctx, f.verified),
  ]);
}

/** Decision history rows (request history), shared with the PDF. */
export function decisionTable(ctx: AuditViewContext, decisions: AuditDecision[]): AuditTable {
  return {
    title: ctx.t("fields.decisions"),
    columns: ["action", "actor", "role", "at", "round", "reason"].map((k) => ctx.t(`fields.${k}`)),
    rows: decisions.map((d) => [
      ctx.actionLabel(d.action),
      d.demo ? `${d.actorName} (${ctx.t("values.demo")})` : d.actorName,
      ctx.t(`roles.${d.actorRole}`),
      date(ctx, d.at),
      String(d.round),
      [
        (d.reasonChips ?? []).map((c) => ctx.chipLabel(c)).join(", "),
        d.note ?? "",
        d.comment ?? "",
      ]
        .filter(Boolean)
        .join(". ") || ctx.t("values.none"),
    ]),
  };
}

export function buildAuditSections(record: AssetAuditRecord, ctx: AuditViewContext): AuditSection[] {
  const { t } = ctx;
  const section = (id: AuditSectionId, rows: AuditRow[], tables: AuditTable[] = []): AuditSection => ({
    id,
    title: t(`sections.${id}`),
    rows,
    tables,
  });
  const g = record.guardian;
  const final = g.final;

  return [
    section(
      "request",
      [
        row(ctx, "approvalId", record.request.approvalId, true),
        row(ctx, "rounds", record.request.rounds),
        row(ctx, "finalState", record.request.finalState),
        row(ctx, "policySteps", record.request.policySteps),
        row(ctx, "workflowVersion", record.request.workflowVersion),
        row(ctx, "revisionOf", record.request.revisionOf, true),
      ],
      [decisionTable(ctx, record.decisions)],
    ),
    section("run", [
      row(ctx, "runId", record.run.runId, true),
      row(ctx, "resultId", record.run.resultId, true),
      row(ctx, "candidateId", record.run.candidateId, true),
      row(ctx, "pickedCandidateId", record.run.pickedCandidateId, true),
      row(ctx, "startedBy", record.run.startedBy),
      { label: t("fields.startedAt"), value: date(ctx, record.run.startedAt) },
      { label: t("fields.endedAt"), value: date(ctx, record.run.endedAt) },
      row(ctx, "outcome", record.run.outcome),
      {
        label: t("fields.loops"),
        value: t("values.loops", { used: record.run.loopsUsed, cap: record.run.loopCap }),
      },
      ...(record.run.traceId ? [row(ctx, "traceCode", record.run.traceId.slice(0, 8), true)] : []),
    ]),
    section("brief", [
      {
        label: t("fields.campaignBrief"),
        value: JSON.stringify(record.brief.campaignBrief, null, 2),
        mono: true,
      },
      {
        label: t("fields.structuredBrief"),
        value: JSON.stringify(record.brief.structuredBrief, null, 2),
        mono: true,
      },
    ]),
    section(
      "libraryAssets",
      [],
      [
        {
          columns: ["assetId", "role", "category", "contentHash", "consentAtUse", "status"].map((k) =>
            t(`fields.${k}`),
          ),
          rows: record.libraryAssets.map((a) => [
            a.assetId,
            a.role,
            text(ctx, a.category),
            a.contentHash,
            a.consentAtUse,
            a.deleted ? t("fields.deleted") : t("values.available"),
          ]),
          monoColumns: [0, 3],
        },
      ],
    ),
    section(
      "rules",
      [
        row(ctx, "rulesFingerprint", record.rules.rulesFingerprint, true),
        row(ctx, "channelCatalogVersion", record.rules.channelCatalogVersion),
        row(
          ctx,
          "packGroups",
          (record.rules.packGroups ?? []).map((p) => `${p.groupId} v${p.version}`),
        ),
        row(
          ctx,
          "rubric",
          record.rules.rubricId ? `${record.rules.rubricId} v${record.rules.rubricVersion ?? ""}` : null,
        ),
        row(ctx, "slopDefinitionVersion", record.rules.slopDefinitionVersion),
        row(ctx, "calibrationVersion", record.rules.calibrationVersion),
      ],
      [
        {
          title: t("fields.packs"),
          columns: ["packId", "version", "verified"].map((k) => t(`fields.${k}`)),
          rows: record.rules.packs.map((p) => [p.packId, String(p.version), text(ctx, p.verified)]),
        },
      ],
    ),
    section(
      "models",
      [
        row(ctx, "engineRequested", record.imageEngine.requested),
        row(ctx, "engineServed", record.imageEngine.served),
        row(ctx, "modelVersion", record.imageEngine.modelVersion),
        row(ctx, "fallback", record.imageEngine.fallback),
        row(ctx, "generationIds", record.imageEngine.generationIds, true),
      ],
      [
        {
          columns: ["role", "deployment", "model", "version", "reasoningEffort"].map((k) => t(`fields.${k}`)),
          rows: record.models.map((m) => [
            m.role,
            m.deployment,
            m.model,
            text(ctx, m.version),
            text(ctx, m.reasoningEffort),
          ]),
        },
      ],
    ),
    section(
      "guardian",
      [
        row(ctx, "verdict", final.verdict),
        row(ctx, "judge", final.judge),
        {
          label: t("fields.score"),
          value:
            final.score !== undefined
              ? t("values.score", { score: final.score, passMark: final.passMark ?? "" })
              : t("values.none"),
        },
        row(ctx, "slopScore", final.slopScore !== undefined ? `${final.slopScore} (${final.slopBand ?? ""})` : null),
        row(ctx, "gates", (final.gates ?? []).map((gate) => `${gate.gateId}: ${gate.status}`)),
      ],
      [
        {
          title: t("fields.inLoop"),
          columns: ["loop", "verdict", "score", "slopScore"].map((k) => t(`fields.${k}`)),
          rows: (g.inLoop ?? []).map((l) => [
            String(l.loop),
            l.verdict,
            text(ctx, l.score),
            text(ctx, l.slopScore),
          ]),
        },
        {
          title: t("fields.findings"),
          columns: ["ruleId", "severity", "stage", "evidence", "verified"].map((k) => t(`fields.${k}`)),
          rows: findingRows(ctx, [...final.findings, ...(g.runFindings ?? [])]),
        },
      ],
    ),
    section(
      "clearances",
      [],
      [
        {
          columns: ["ruleId", "severity", "reason", "actor", "role", "at", "status"].map((k) => t(`fields.${k}`)),
          rows: record.clearances.map((c) => [
            `${c.ruleId} (${c.packId} v${c.packVersion})`,
            c.severity,
            c.reasonText ? `${c.reasonId}: ${c.reasonText}` : c.reasonId,
            c.confirmedByName ?? c.confirmedBy,
            c.confirmedRole,
            date(ctx, c.confirmedAt),
            c.status,
          ]),
        },
      ],
    ),
    section("safety", [
      row(ctx, "worstSeverity", record.safety.worstSeverity),
      row(ctx, "source", record.safety.source),
      row(ctx, "acknowledgedBy", record.safety.acknowledgedBy),
      { label: t("fields.acknowledgedAt"), value: date(ctx, record.safety.acknowledgedAt) },
    ]),
    section("asset", [
      row(ctx, "composedAssetId", record.asset.composedAssetId, true),
      { label: t("fields.channel"), value: ctx.channelLabel(record.asset.channelId) },
      {
        label: t("fields.size"),
        value: t("values.size", { width: record.asset.width, height: record.asset.height }),
      },
      row(ctx, "format", record.asset.format),
      row(ctx, "bytes", record.asset.bytes),
      row(ctx, "contentHash", record.asset.contentHash, true),
      row(ctx, "generationMode", record.asset.generationMode),
      { label: t("fields.approvedAt"), value: date(ctx, record.asset.approvedAt) },
    ]),
    section("provenance", [
      row(ctx, "rawGenerationRefs", record.provenance.rawGenerationRefs, true),
      row(ctx, "c2paManifestPresent", record.provenance.c2paManifestPresent),
      row(ctx, "iptcDigitalSourceType", record.provenance.iptcDigitalSourceType),
      row(ctx, "xmpLineageWritten", record.provenance.xmpLineageWritten),
      row(ctx, "lineageRef", record.provenance.lineageRef, true),
      row(ctx, "composedContentHash", record.provenance.composedContentHash, true),
      row(ctx, "fontsUsed", record.provenance.fontsUsed),
      row(ctx, "logoVariant", record.provenance.logoVariant),
      row(ctx, "operations", record.provenance.operations),
    ]),
    section("cost", [
      row(ctx, "credits", record.cost.credits),
      { label: t("fields.idr"), value: ctx.rupiah(record.cost.idr) },
      row(ctx, "usdEstimate", record.cost.usdEstimate),
    ]),
    section("chain", [
      row(ctx, "seq", record.chain.seq),
      row(ctx, "prevHash", record.chain.prevHash, true),
      row(ctx, "hash", record.chain.hash, true),
      { label: t("fields.retainUntil"), value: date(ctx, record.chain.retainUntil) },
    ]),
  ];
}

/** Header rows of a record: id, sealed time, shop and brand. */
export function recordHeaderRows(record: AssetAuditRecord, ctx: AuditViewContext): AuditRow[] {
  return [
    row(ctx, "recordId", record.recordId, true),
    { label: ctx.t("fields.sealedAt"), value: date(ctx, record.sealedAt) },
    row(ctx, "tenant", record.tenant.name),
    row(
      ctx,
      "brand",
      record.brand.kitVersion !== undefined
        ? ctx.t("values.brandKit", { name: record.brand.name, version: record.brand.kitVersion })
        : record.brand.name,
    ),
  ];
}
