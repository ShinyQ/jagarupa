"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { MessageBar } from "@/components/ui/message-bar";
import { withdrawVoiceConsent } from "@/lib/actions/voice/voice.actions";
import type { VoiceOptions } from "@/lib/types/voice";

/**
 * "Brief suara" settings (015 US4): consent status, where voice is processed
 * and withdrawal (deletes open drafts). Withdrawal is hidden for demo sessions.
 */
export function VoiceSettings({ options, demo }: { options: VoiceOptions; demo: boolean }) {
  const t = useTranslations("voice.settings");
  const [accepted, setAccepted] = useState(options.consent.accepted);
  const [confirming, setConfirming] = useState(false);
  const [failed, setFailed] = useState(false);
  const [pending, start] = useTransition();

  function withdraw() {
    start(async () => {
      const result = await withdrawVoiceConsent();
      setConfirming(false);
      if (result.ok) setAccepted(false);
      else setFailed(true);
    });
  }

  return (
    <section
      aria-labelledby="voice-settings-title"
      className="mt-4 flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <h2 id="voice-settings-title" className="text-subtitle font-semibold text-neutral-fg1">
        {t("title")}
      </h2>
      <p className="text-body text-neutral-fg2">
        {accepted ? t("statusOn", { version: options.consent.acceptedVersion }) : t("statusOff")}
      </p>
      <p className="text-caption text-neutral-fg3">
        {t("privacy", { speechLocation: options.speechLocationLabel })}
      </p>
      {failed ? <MessageBar intent="error">{t("failed")}</MessageBar> : null}
      {accepted && !demo ? (
        <Button variant="outline" className="min-h-11 self-start" onClick={() => setConfirming(true)}>
          {t("withdraw")}
        </Button>
      ) : null}
      {!accepted ? <p className="text-caption text-neutral-fg3">{t("enableHint")}</p> : null}
      <Dialog open={confirming} onOpenChange={setConfirming}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("confirmTitle")}</DialogTitle>
            <DialogDescription>{t("confirmBody")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" className="min-h-11" onClick={() => setConfirming(false)}>
              {t("cancel")}
            </Button>
            <Button variant="destructive" className="min-h-11" disabled={pending} onClick={withdraw}>
              {t("confirm")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
