"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";

import dynamic from "next/dynamic";

import { MessageCircleQuestion } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button, type ButtonProps } from "@/components/ui/button";
import { cn } from "@/lib/utils";

// Loaded on first open only, to keep the seller first-load JS budget (FR-032).
const PlaybookAskPanel = dynamic(
  () => import("./playbook-ask-panel").then((m) => m.PlaybookAskPanel),
  {
    ssr: false,
  },
);

type AskEntry = { openAsk: (ruleId?: string | null) => void };

const AskContext = createContext<AskEntry | null>(null);

type PanelState = { open: boolean; ruleId: string | null; nonce: number };

/**
 * Hosts one "Tanya aturan" panel per page (FR-077) so the Studio, finding
 * cards and the rules page open the same conversation. The conversation stays
 * in this tab only (FR-083).
 */
export function PlaybookAskProvider({ children }: { children: ReactNode }) {
  const [panel, setPanel] = useState<PanelState | null>(null);
  const openAsk = useCallback((ruleId: string | null = null) => {
    setPanel((s) => ({ open: true, ruleId, nonce: (s?.nonce ?? 0) + 1 }));
  }, []);
  const value = useMemo(() => ({ openAsk }), [openAsk]);
  return (
    <AskContext.Provider value={value}>
      {children}
      {panel ? (
        <PlaybookAskPanel
          open={panel.open}
          ruleId={panel.ruleId}
          nonce={panel.nonce}
          onOpenChange={(open) => setPanel((s) => (s ? { ...s, open } : s))}
        />
      ) : null}
    </AskContext.Provider>
  );
}

/** Null outside a provider: entry points hide themselves then. */
export function useAskEntry(): AskEntry | null {
  return useContext(AskContext);
}

/** "Tanya aturan" or, with a rule id, "Tanya aturan tentang ini". */
export function AskRulesButton({
  ruleId = null,
  className,
  variant = "outline",
  size,
}: {
  ruleId?: string | null;
  className?: string;
  variant?: ButtonProps["variant"];
  size?: ButtonProps["size"];
}) {
  const t = useTranslations("playbook");
  const entry = useAskEntry();
  if (!entry) return null;
  return (
    <Button
      type="button"
      variant={variant}
      size={size}
      className={cn("min-h-11", className)}
      onClick={() => entry.openAsk(ruleId)}
    >
      <MessageCircleQuestion aria-hidden />
      {ruleId ? t("askAbout") : t("open")}
    </Button>
  );
}
