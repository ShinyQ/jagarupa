"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Link2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CopyToClipboard } from "@/components/ui/copy-to-clipboard";
import { MessageBar } from "@/components/ui/message-bar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { issueInvites, revokeInvite } from "@/lib/actions/ops-eval/studies";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDateTime } from "@/lib/i18n/format";
import type { IssuedInvite, StudyInvite, StudyState } from "@/lib/types/eval";

import { useAppLocale } from "./use-app-locale";

const fieldClass =
  "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong";

/**
 * Rater invites (FR-053): issue links (shown once, kept only in this
 * component's memory), list them and revoke. The web never stores a token.
 */
export function InviteList({
  studyId,
  state,
  invites,
}: {
  studyId: string;
  state: StudyState;
  invites: StudyInvite[];
}) {
  const t = useTranslations("study.invites");
  const te = useTranslations("errors");
  const locale = useAppLocale();
  const router = useRouter();
  const ids = useId();
  const [count, setCount] = useState(5);
  const [validDays, setValidDays] = useState(14);
  const [issued, setIssued] = useState<IssuedInvite[]>([]);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const [revoking, setRevoking] = useState<string | null>(null);

  function issue(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    startTransition(async () => {
      const res = await issueInvites(studyId, { count, validDays });
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setIssued(res.data.invites);
      router.refresh();
    });
  }

  function revoke(raterId: string) {
    setError(null);
    setRevoking(raterId);
    startTransition(async () => {
      const res = await revokeInvite(studyId, raterId);
      setRevoking(null);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setIssued((list) => list.filter((i) => i.raterId !== raterId));
      router.refresh();
    });
  }

  const canIssue = state !== "closed";

  return (
    <Card>
      <div className="flex flex-col gap-3 p-4">
        <div>
          <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("title")}</h2>
          <p className="text-caption text-neutral-fg3">{t("description")}</p>
        </div>
        {canIssue ? (
          <form onSubmit={issue} className="grid grid-cols-2 items-end gap-2 sm:grid-cols-[1fr_1fr_auto]">
            <div className="flex flex-col gap-1">
              <label htmlFor={`${ids}-count`} className="text-body font-semibold text-neutral-fg1">
                {t("count")}
              </label>
              <input
                id={`${ids}-count`}
                type="number"
                min={1}
                max={30}
                value={count}
                onChange={(e) => setCount(Number(e.target.value))}
                className={fieldClass}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor={`${ids}-days`} className="text-body font-semibold text-neutral-fg1">
                {t("validDays")}
              </label>
              <input
                id={`${ids}-days`}
                type="number"
                min={1}
                max={30}
                value={validDays}
                onChange={(e) => setValidDays(Number(e.target.value))}
                className={fieldClass}
              />
            </div>
            <Button type="submit" variant="primary" className="col-span-2 min-h-11 sm:col-span-1" disabled={pending}>
              <Link2 aria-hidden />
              {pending && !revoking ? t("issuing") : t("issue")}
            </Button>
          </form>
        ) : null}
        {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}

        {issued.length > 0 ? (
          <div className="rounded-md border border-status-warning-border bg-status-warning-bg p-3">
            <p className="text-body font-semibold text-neutral-fg1">{t("issuedTitle")}</p>
            <p className="text-caption text-neutral-fg2">{t("issuedWarning")}</p>
            <ul className="mt-2 flex flex-col gap-1.5">
              {issued.map((invite) => (
                <li key={invite.raterId} className="flex min-w-0 items-center gap-2 rounded-sm border border-neutral-stroke2 bg-card px-2 py-1">
                  <span className="shrink-0 font-mono text-caption text-neutral-fg3">{invite.raterId}</span>
                  <code className="min-w-0 flex-1 truncate font-mono text-caption text-neutral-fg1">
                    {invite.link}
                  </code>
                  <CopyToClipboard text={invite.link} />
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {invites.length === 0 ? (
          <p className="text-body text-neutral-fg3">{t("empty")}</p>
        ) : (
          <div className="scrollbar-thin overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("colRater")}</TableHead>
                  <TableHead>{t("colProgress")}</TableHead>
                  <TableHead>{t("colExpires")}</TableHead>
                  <TableHead>{t("colState")}</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {invites.map((invite) => {
                  const status = invite.revoked ? "revoked" : invite.completedAt ? "completed" : "active";
                  return (
                    <TableRow key={invite.raterId}>
                      <TableCell className="font-mono">{invite.raterId}</TableCell>
                      <TableCell className="metric">
                        {t("progressValue", { rated: invite.progress.rated, total: invite.progress.total })}
                      </TableCell>
                      <TableCell className="whitespace-nowrap">{formatDateTime(invite.expiresAt, locale)}</TableCell>
                      <TableCell>
                        <Badge
                          appearance="tint"
                          color={status === "revoked" ? "neutral" : status === "completed" ? "success" : "brand"}
                        >
                          {t(status)}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        {status === "active" ? (
                          <Button
                            type="button"
                            variant="subtle"
                            size="sm"
                            aria-label={t("revokeLabel", { rater: invite.raterId })}
                            disabled={pending}
                            onClick={() => revoke(invite.raterId)}
                          >
                            {revoking === invite.raterId ? t("revoking") : t("revoke")}
                          </Button>
                        ) : null}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
        )}
      </div>
    </Card>
  );
}
